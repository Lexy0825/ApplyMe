"""Source catalogue and per-user source toggles."""

from __future__ import annotations

from typing import Any

from app.db.repositories.base import Repository

SOURCE_COLUMNS = "id,display_name,kind,requires_auth,is_enabled_default,terms_url,notes"
USER_SOURCE_COLUMNS = "source_id,enabled,config,updated_at"


class SourceRepository(Repository):
    table = "sources"
    user_scoped = False

    def catalog(self) -> list[dict[str, Any]]:
        return self._execute(
            self._table().select(SOURCE_COLUMNS).order("display_name", desc=False)
        )

    def get_source(self, source_id: str) -> dict[str, Any] | None:
        rows = self._execute(
            self._table().select(SOURCE_COLUMNS).eq("id", source_id).limit(1)
        )
        return rows[0] if rows else None


class UserSourceRepository(Repository):
    table = "user_sources"
    user_scoped = False

    def toggles(self, user_id: str) -> dict[str, bool]:
        rows = self._execute(
            self._table().select(USER_SOURCE_COLUMNS).eq("user_id", user_id)
        )
        return {row["source_id"]: bool(row["enabled"]) for row in rows}

    def set_toggle(self, user_id: str, source_id: str, enabled: bool) -> dict[str, Any]:
        rows = self._execute(
            self._table().upsert(
                {"user_id": user_id, "source_id": source_id, "enabled": enabled},
                on_conflict="user_id,source_id",
            )
        )
        return rows[0] if rows else {"user_id": user_id, "source_id": source_id, "enabled": enabled}

    def enabled_ids(self, user_id: str, defaults: list[str]) -> list[str]:
        toggles = self.toggles(user_id)
        if not toggles:
            return list(defaults)
        enabled = [source for source, value in toggles.items() if value]
        return enabled or list(defaults)
