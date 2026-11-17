"""Short-lived denylist for access tokens revoked at logout.

Supabase access tokens are stateless JWTs: signing out revokes the refresh
token, but an already-issued access token remains verifiable until ``exp``.
This denylist makes the access token unusable immediately after logout.

The store is in-process, like the local rate limiter. In a multi-instance
deployment this must be replaced by a shared store (for example Redis).
"""

from __future__ import annotations

import hashlib
import threading
import time

_lock = threading.Lock()
_revoked: dict[str, float] = {}


def _fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _prune(now: float) -> None:
    for fingerprint, expires_at in list(_revoked.items()):
        if expires_at <= now:
            _revoked.pop(fingerprint, None)


def revoke_token(token: str, expires_at: float) -> None:
    """Remember a token until its own expiry, never longer."""
    if not token:
        return
    now = time.time()
    if expires_at <= now:
        return
    with _lock:
        _prune(now)
        _revoked[_fingerprint(token)] = expires_at


def is_revoked(token: str) -> bool:
    if not token:
        return False
    now = time.time()
    with _lock:
        _prune(now)
        return _fingerprint(token) in _revoked


def clear_revocations() -> None:
    """Clear state between tests; not exposed by the API."""
    with _lock:
        _revoked.clear()
