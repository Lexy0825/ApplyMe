"""Cover letter persistence."""

from __future__ import annotations

from typing import Any

from app.core.time import to_iso, utcnow
from app.db.repositories.base import Repository

LETTER_COLUMNS = (
    "id,job_id,cv_version_id,content,tone,status,provider,is_mock,warnings,provenance,"
    "created_at,approved_at"
)


class CoverLetterRepository(Repository):
    table = "cover_letters"

    def list_letters(self, *, limit: int = 50) -> list[dict[str, Any]]:
        return self._execute(
            self._scope(self._table().select(LETTER_COLUMNS))
            .order("created_at", desc=True)
            .limit(limit)
        )

    def approve(self, letter_id: str) -> dict[str, Any]:
        updated = self.update(
            letter_id, {"status": "approved", "approved_at": to_iso(utcnow())}
        )
        if not updated:
            from app.core import errors

            raise errors.not_found("cover_letter", letter_id)
        return updated
