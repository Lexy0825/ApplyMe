"""Small repository base over a PostgREST client.

Repositories never decide ownership: user-scoped queries always filter on the
``user_id`` that came from the verified token, and RLS enforces the same rule
again in the database.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from app.core import errors
from app.core.pagination import apply_keyset
from app.db.errors import translate


class Repository:
    table: str = ""
    user_scoped: bool = True

    def __init__(self, client: Any, user_id: str | UUID | None = None) -> None:
        self.client = client
        self.user_id = str(user_id) if user_id else None

    # --- query helpers ----------------------------------------------------
    def _table(self) -> Any:
        if not self.table:
            raise NotImplementedError("Repository.table is not set")
        return self.client.table(self.table)

    def _execute(self, query: Any) -> list[dict[str, Any]]:
        try:
            result = query.execute()
        except Exception as exc:  # noqa: BLE001 - translated below
            raise translate(exc, entity=self.table) from exc
        return list(getattr(result, "data", None) or [])

    def _require_user(self) -> str:
        if not self.user_id:
            raise errors.unauthorized("This operation requires a user context.")
        return self.user_id

    def _scope(self, query: Any) -> Any:
        if self.user_scoped:
            return query.eq("user_id", self._require_user())
        return query

    # --- CRUD -------------------------------------------------------------
    def list(
        self,
        *,
        columns: str = "*",
        limit: int = 50,
        cursor: str | None = None,
        order: str = "created_at",
        ascending: bool = False,
        keyset_column: str | None = None,
        **filters: Any,
    ) -> list[dict[str, Any]]:
        query = self._scope(self._table().select(columns))
        for column, value in filters.items():
            if value is None:
                continue
            query = query.eq(column, value)
        query = query.order(order, desc=not ascending)
        query = apply_keyset(query, cursor=cursor, column=keyset_column or order)
        return self._execute(query.limit(limit))

    def get(self, row_id: str | UUID, *, columns: str = "*") -> dict[str, Any] | None:
        query = self._scope(self._table().select(columns)).eq("id", str(row_id)).limit(1)
        rows = self._execute(query)
        return rows[0] if rows else None

    def require(self, row_id: str | UUID, *, columns: str = "*") -> dict[str, Any]:
        row = self.get(row_id, columns=columns)
        if not row:
            raise errors.not_found(self.table, row_id)
        return row

    def create(self, payload: dict[str, Any], *, columns: str = "*") -> dict[str, Any]:
        body = dict(payload)
        if self.user_scoped:
            body["user_id"] = self._require_user()
        rows = self._execute(self._table().insert(body))
        if not rows:
            raise errors.ApiError(
                502, errors.UPSTREAM_ERROR, f"Insert into {self.table} returned nothing."
            )
        return rows[0] if columns == "*" else rows[0]

    def update(self, row_id: str | UUID, payload: dict[str, Any]) -> dict[str, Any] | None:
        if not payload:
            return self.get(row_id)
        query = self._scope(self._table().update(payload)).eq("id", str(row_id))
        rows = self._execute(query)
        return rows[0] if rows else None

    def delete(self, row_id: str | UUID) -> bool:
        rows = self._execute(self._scope(self._table().delete()).eq("id", str(row_id)))
        return bool(rows)

    def count(self, **filters: Any) -> int:
        query = self._scope(self._table().select("id", count="exact"))
        for column, value in filters.items():
            if value is None:
                continue
            query = query.eq(column, value)
        try:
            result = query.execute()
        except Exception as exc:  # noqa: BLE001
            raise translate(exc, entity=self.table) from exc
        return int(getattr(result, "count", 0) or 0)
