"""Profile persistence."""

from __future__ import annotations

from typing import Any

from app.db.repositories.base import Repository
from app.models.enums import FactSource

PROFILE_COLUMNS = (
    "id,user_id,headline,summary,location,seniority,years_experience,links,preferences,"
    "consent_store_cv,consent_contact,created_at,updated_at"
)
FACT_COLUMNS = (
    "id,kind,label,detail,source,confidence,provenance,is_verified,created_at"
)


class ProfileRepository(Repository):
    table = "profiles"

    def get_for_user(self) -> dict[str, Any] | None:
        rows = self._execute(
            self._table()
            .select(PROFILE_COLUMNS)
            .eq("user_id", self._require_user())
            .limit(1)
        )
        return rows[0] if rows else None

    def upsert(self, payload: dict[str, Any]) -> dict[str, Any]:
        body = {key: value for key, value in payload.items() if value is not None}
        body["user_id"] = self._require_user()
        rows = self._execute(self._table().upsert(body, on_conflict="user_id"))
        if not rows:
            raise RuntimeError("Profile upsert returned no row")
        return rows[0]


class ProfileFactRepository(Repository):
    table = "profile_facts"

    def list(self, *, kind: str | None = None, limit: int = 200, **_: Any) -> list[dict[str, Any]]:
        query = self._scope(self._table().select(FACT_COLUMNS))
        if kind:
            query = query.eq("kind", kind)
        return self._execute(query.order("created_at", desc=False).limit(limit))

    def add(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.create(payload)

    def replace_inferred(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Replace every LLM-inferred fact with the new extraction output."""
        if not self.user_id:
            return []
        self._execute(
            self._table()
            .delete()
            .eq("user_id", self.user_id)
            .eq("source", FactSource.LLM_INFERRED.value)
        )
        if not rows:
            return []
        body = [{**row, "user_id": self.user_id} for row in rows]
        return self._execute(self._table().insert(body))
