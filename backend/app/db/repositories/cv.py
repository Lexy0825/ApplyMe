"""CV document and version persistence.

Versions are append-only: an approved version is never rewritten. Tailoring
produces a new draft version that the user must review.
"""

from __future__ import annotations

from typing import Any

from app.core import errors
from app.core.time import to_iso, utcnow
from app.db.repositories.base import Repository
from app.models.enums import CvVersionStatus

DOCUMENT_COLUMNS = (
    "id,title,mime_type,byte_size,sha256,original_filename,status,created_at,updated_at"
)
VERSION_COLUMNS = (
    "id,document_id,parent_version_id,version_no,content,storage_path,status,"
    "change_summary,job_id,provenance,created_at,approved_at"
)


class CvDocumentRepository(Repository):
    table = "cv_documents"

    def list_documents(self, *, limit: int = 50) -> list[dict[str, Any]]:
        return self._execute(
            self._scope(self._table().select(DOCUMENT_COLUMNS))
            .eq("status", "active")
            .order("created_at", desc=True)
            .limit(limit)
        )

    def active_stats(self) -> dict[str, int]:
        """Count and stored bytes of the user's active documents."""
        rows = self._execute(
            self._scope(self._table().select("byte_size")).eq("status", "active")
        )
        return {
            "count": len(rows),
            "bytes": sum(int(row.get("byte_size") or 0) for row in rows),
        }

    def find_by_sha(self, sha256: str) -> dict[str, Any] | None:
        """Existing document for the same file, whatever its status: the
        unique (user_id, sha256) constraint makes re-upload a no-op."""
        rows = self._execute(
            self._scope(self._table().select(DOCUMENT_COLUMNS))
            .eq("sha256", sha256)
            .limit(1)
        )
        return rows[0] if rows else None

    def soft_delete(self, document_id: str) -> None:
        self.update(document_id, {"status": "deleted"})


class CvVersionRepository(Repository):
    table = "cv_versions"

    def list_for_document(self, document_id: str) -> list[dict[str, Any]]:
        return self._execute(
            self._scope(self._table().select(VERSION_COLUMNS))
            .eq("document_id", document_id)
            .order("version_no", desc=True)
            .limit(100)
        )

    def next_version_no(self, document_id: str) -> int:
        rows = self._execute(
            self._scope(self._table().select("version_no"))
            .eq("document_id", document_id)
            .order("version_no", desc=True)
            .limit(1)
        )
        return int(rows[0]["version_no"]) + 1 if rows else 1

    def create_version(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.create(payload)

    def approve(self, version_id: str) -> dict[str, Any]:
        version = self.require(version_id, columns=VERSION_COLUMNS)
        if version["status"] == CvVersionStatus.APPROVED.value:
            return version
        if version["status"] in {CvVersionStatus.REJECTED.value, CvVersionStatus.SUPERSEDED.value}:
            raise errors.conflict("A rejected or superseded CV version cannot be approved.")
        # Only one approved version per document: supersede the previous one.
        self._execute(
            self._table()
            .update({"status": CvVersionStatus.SUPERSEDED.value})
            .eq("user_id", self._require_user())
            .eq("document_id", version["document_id"])
            .eq("status", CvVersionStatus.APPROVED.value)
            .neq("id", version_id)
        )
        updated = self.update(
            version_id,
            {"status": CvVersionStatus.APPROVED.value, "approved_at": to_iso(utcnow())},
        )
        if not updated:
            raise errors.not_found("cv_version", version_id)
        return updated

    def require_approved(self, version_id: str) -> dict[str, Any]:
        version = self.require(version_id, columns=VERSION_COLUMNS)
        if version["status"] != CvVersionStatus.APPROVED.value:
            raise errors.conflict(
                "The CV version must be approved before this step.",
                code=errors.APPROVAL_REQUIRED,
            )
        return version
