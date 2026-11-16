"""Keyset pagination helpers.

Offset pagination degrades on large tables and duplicates rows while data is
being inserted, so every list endpoint uses a keyset cursor encoded here.
"""

from __future__ import annotations

import base64
import json
from typing import Any

from app.core import errors


def encode_cursor(sort_value: Any, row_id: Any) -> str:
    raw = json.dumps({"k": str(sort_value), "id": str(row_id)}, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[str, str]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded).decode())
        return str(data["k"]).replace("+00:00", "Z"), str(data["id"])
    except Exception as exc:  # noqa: BLE001 - any malformed cursor is a client error
        raise errors.bad_request("Invalid pagination cursor.") from exc


def apply_keyset(
    query: Any,
    *,
    cursor: str | None,
    column: str = "created_at",
    id_column: str = "id",
) -> Any:
    """Apply a ``(column, id)`` keyset filter to a PostgREST query builder."""
    if not cursor:
        return query
    sort_value, row_id = decode_cursor(cursor)
    value = f'"{sort_value}"' if column.endswith("_at") else sort_value
    return query.or_(
        f"{column}.lt.{value},and({column}.eq.{value},{id_column}.lt.{row_id})"
    )
