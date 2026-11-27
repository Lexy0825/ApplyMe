"""Application tracking persistence with an append-only event history."""

from __future__ import annotations

from typing import Any

from app.core.time import to_iso, utcnow
from app.db.repositories.base import Repository

APPLICATION_COLUMNS = (
    "id,job_id,status,cv_version_id,cover_letter_id,notes,applied_at,"
    "review_status,review_requested_at,reviewer_email,created_at,updated_at"
)
EVENT_COLUMNS = "id,event_type,from_status,to_status,note,occurred_at"


class ApplicationRepository(Repository):
    table = "applications"

    def list_applications(
        self, *, status: str | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        query = self._scope(self._table().select(APPLICATION_COLUMNS))
        if status:
            query = query.eq("status", status)
        return self._execute(query.order("created_at", desc=True).limit(limit))

    def by_job(self, job_id: str) -> dict[str, Any] | None:
        rows = self._execute(
            self._scope(self._table().select(APPLICATION_COLUMNS))
            .eq("job_id", job_id)
            .limit(1)
        )
        return rows[0] if rows else None

    def events(self, application_id: str) -> list[dict[str, Any]]:
        return self._execute(
            self.client.table("application_events")
            .select(EVENT_COLUMNS)
            .eq("application_id", application_id)
            .eq("user_id", self._require_user())
            .order("occurred_at", desc=False)
            .limit(200)
        )

    def request_review(
        self, application_id: str, *, reviewer_email: str, requested_at: str
    ) -> dict[str, Any] | None:
        """Mark the application as waiting for a final review."""
        rows = self._execute(
            self._scope(
                self._table()
                .update(
                    {
                        "review_status": "requested",
                        "review_requested_at": requested_at,
                        "reviewer_email": reviewer_email,
                        "updated_at": requested_at,
                    }
                )
                .eq("id", application_id)
            )
        )
        return rows[0] if rows else None

    def record_event(
        self,
        application_id: str,
        *,
        event_type: str,
        from_status: str | None = None,
        to_status: str | None = None,
        note: str | None = None,
    ) -> dict[str, Any]:
        rows = self._execute(
            self.client.table("application_events").insert(
                {
                    "user_id": self._require_user(),
                    "application_id": application_id,
                    "event_type": event_type,
                    "from_status": from_status,
                    "to_status": to_status,
                    "note": note,
                    "occurred_at": to_iso(utcnow()),
                }
            )
        )
        return rows[0] if rows else {}
