"""Short-lived denylist for access tokens revoked at logout.

Supabase access tokens are stateless JWTs: signing out revokes the refresh
token, but an already-issued access token remains verifiable until ``exp``.
This denylist makes the access token unusable immediately after logout.

The source of truth is the ``revoked_tokens`` table (migration 0024), reached
through the SECURITY DEFINER functions ``revoke_access_token`` and
``is_access_token_revoked``. The in-process dictionary stays as a local cache
and as the fallback for a single-process run without a database. If the shared
store is unreachable the check logs and falls back to memory: a database outage
must not turn into a total sign-in outage (documented residual window).
"""

from __future__ import annotations

import hashlib
import threading
import time
from datetime import UTC, datetime
from typing import Any

from app.logging import get_logger

logger = get_logger("auth.revocation")

_lock = threading.Lock()
_revoked: dict[str, float] = {}


def _fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _prune(now: float) -> None:
    for fingerprint, expires_at in list(_revoked.items()):
        if expires_at <= now:
            _revoked.pop(fingerprint, None)


def _shared_bool(data: Any) -> bool:
    if isinstance(data, list):
        data = data[0] if data else False
    if isinstance(data, dict):
        data = next(iter(data.values()), False)
    return bool(data)


def revoke_token(
    token: str, expires_at: float, *, client: Any | None = None
) -> None:
    """Remember a token until its own expiry, never longer."""
    if not token:
        return
    now = time.time()
    if expires_at <= now:
        return
    with _lock:
        _prune(now)
        _revoked[_fingerprint(token)] = expires_at
    if client is None:
        return
    try:
        client.rpc(
            "revoke_access_token",
            {
                "p_fingerprint": _fingerprint(token),
                "p_expires_at": datetime.fromtimestamp(expires_at, UTC).isoformat(),
            },
        ).execute()
    except Exception:  # noqa: BLE001 - local denylist already holds the token
        logger.warning("token_revocation_store_unavailable", extra={"op": "revoke"})


def is_revoked(token: str, *, client: Any | None = None) -> bool:
    if not token:
        return False
    now = time.time()
    fingerprint = _fingerprint(token)
    with _lock:
        _prune(now)
        if fingerprint in _revoked:
            return True
    if client is None:
        return False
    try:
        data = client.rpc(
            "is_access_token_revoked", {"p_fingerprint": fingerprint}
        ).execute().data
    except Exception:  # noqa: BLE001 - degrade to the local list, never 500
        logger.warning("token_revocation_store_unavailable", extra={"op": "check"})
        return False
    return _shared_bool(data)


def clear_revocations() -> None:
    """Clear state between tests; not exposed by the API."""
    with _lock:
        _revoked.clear()
