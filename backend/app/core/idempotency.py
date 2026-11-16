"""Request idempotency for state-creating POST endpoints.

A client may retry a create call with the same ``Idempotency-Key`` header. The
stored response is replayed instead of creating a second run, CV version or
application. This includes failures: replaying an error is what guarantees that
a retry cannot create a duplicate row. To retry the *work* deliberately, use
``POST /v1/runs/{id}/resume`` or send a new key.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import timedelta
from typing import Any

from app.core import errors
from app.core.time import to_iso, utcnow
from app.logging import get_logger

logger = get_logger("idempotency")

TABLE = "idempotency_keys"


def fingerprint(payload: Any) -> str:
    encoded = json.dumps(payload, sort_keys=True, default=str, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def _replay(row: dict[str, Any], status_code: int, body: dict[str, Any]) -> dict[str, Any]:
    """Return a stored success body, or re-raise the stored failure."""
    if status_code and status_code >= 400:
        error = (body or {}).get("error") or {}
        raise errors.ApiError(
            status_code,
            error.get("code") or errors.UPSTREAM_ERROR,
            error.get("message") or "This request previously failed.",
            details=error.get("details") or {},
        )
    return body


def run_idempotent(
    *,
    client: Any,
    user_id: str,
    key: str | None,
    endpoint: str,
    payload: Any,
    action: Callable[[], dict[str, Any]],
    ttl_hours: int = 24,
) -> tuple[dict[str, Any], bool]:
    """Execute ``action`` at most once per (user, key).

    Returns ``(body, replayed)``. When ``key`` is empty the action always runs.
    """
    if not key:
        return action(), False

    request_hash = fingerprint(payload)
    existing = (
        client.table(TABLE)
        .select("request_hash,status_code,response")
        .eq("user_id", user_id)
        .eq("key", key)
        .limit(1)
        .execute()
        .data
        or []
    )

    if existing:
        row = existing[0]
        if row["request_hash"] != request_hash:
            raise errors.conflict(
                "This Idempotency-Key was already used with a different request body.",
                code=errors.IDEMPOTENCY_KEY_REUSED,
            )
        if not row.get("response"):
            raise errors.conflict(
                "A request with this Idempotency-Key is still in progress.",
                code=errors.IDEMPOTENCY_IN_PROGRESS,
            )
        return _replay(row, int(row.get("status_code") or 0), row["response"]), True

    try:
        client.table(TABLE).insert(
            {
                "user_id": user_id,
                "key": key,
                "endpoint": endpoint,
                "request_hash": request_hash,
                "status_code": 0,
                "response": None,
                "expires_at": to_iso(utcnow() + timedelta(hours=ttl_hours)),
            }
        ).execute()
    except Exception as exc:  # noqa: BLE001 - unique violation means a concurrent retry
        logger.info("idempotency_insert_race", extra={"endpoint": endpoint, "reason": str(exc)})
        raise errors.conflict(
            "A request with this Idempotency-Key is still in progress.",
            code=errors.IDEMPOTENCY_IN_PROGRESS,
        ) from exc

    def _store(status_code: int, body: dict[str, Any]) -> None:
        try:
            client.table(TABLE).update({"status_code": status_code, "response": body}).eq(
                "user_id", user_id
            ).eq("key", key).execute()
        except Exception:  # noqa: BLE001 - never mask the original outcome
            logger.warning("idempotency_store_failed", extra={"endpoint": endpoint})

    try:
        result = action()
    except errors.ApiError as exc:
        _store(exc.status_code, exc.to_envelope())
        raise
    except Exception:
        _store(
            500,
            errors.ApiError(500, "internal_error", "Unexpected server error.").to_envelope(),
        )
        raise

    _store(200, result)
    return result, False
