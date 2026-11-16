"""Ranking results persistence."""

from __future__ import annotations

from typing import Any

from app.core.time import to_iso, utcnow
from app.db.repositories.base import Repository

MATCH_COLUMNS = "id,job_id,score,rank,explanation,breakdown,computed_at"


class MatchRepository(Repository):
    table = "matches"

    def for_jobs(self, job_ids: list[str]) -> dict[str, dict[str, Any]]:
        if not job_ids:
            return {}
        rows = self._execute(
            self._scope(self._table().select(MATCH_COLUMNS)).in_("job_id", job_ids)
        )
        return {str(row["job_id"]): row for row in rows}

    def list_ranked(self, *, limit: int = 50) -> list[dict[str, Any]]:
        return self._execute(
            self._scope(self._table().select(MATCH_COLUMNS))
            .order("score", desc=True)
            .limit(limit)
        )

    def upsert_many(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not rows:
            return []
        now = to_iso(utcnow())
        body = [
            {**row, "user_id": self._require_user(), "computed_at": now} for row in rows
        ]
        return self._execute(self._table().upsert(body, on_conflict="user_id,job_id"))
