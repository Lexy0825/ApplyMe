"""Estimate cache persistence.

This table never stores verified listing facts: it only holds derived or
aggregated values with provenance, confidence and an expiry.
"""

from __future__ import annotations

from typing import Any

from app.db.repositories.base import Repository

ESTIMATE_COLUMNS = (
    "id,cache_key,attribute,job_id,company,role_title,location,value_min,value_max,"
    "value_point,currency,period,provenance,source_url,confidence,method,sample_size,"
    "collected_at,expires_at,invalidated_at,invalidated_reason"
)


class EstimateRepository(Repository):
    table = "job_estimates"
    user_scoped = False

    def for_job(self, job_id: str, *, include_invalidated: bool = False) -> list[dict[str, Any]]:
        query = self._table().select(ESTIMATE_COLUMNS).eq("job_id", job_id)
        if not include_invalidated:
            query = query.is_("invalidated_at", "null")
        return self._execute(query.order("collected_at", desc=True).limit(10))

    def by_keys(self, keys: list[str]) -> dict[str, dict[str, Any]]:
        if not keys:
            return {}
        rows = self._execute(
            self._table().select(ESTIMATE_COLUMNS).in_("cache_key", keys).limit(len(keys) + 10)
        )
        return {str(row["cache_key"]): row for row in rows}

    def upsert_many(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not rows:
            return []
        return self._execute(self._table().upsert(rows, on_conflict="cache_key"))

    def invalidate(self, estimate_id: str, reason: str) -> dict[str, Any] | None:
        from app.core.time import to_iso, utcnow

        rows = self._execute(
            self._table()
            .update({"invalidated_at": to_iso(utcnow()), "invalidated_reason": reason})
            .eq("id", estimate_id)
        )
        return rows[0] if rows else None
