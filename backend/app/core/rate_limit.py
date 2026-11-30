"""Rate limiting.

Two implementations:

* :class:`PostgresRateLimiter` is what the API uses. The window lives in
  ``rate_limit_hits`` (migration 0021) and is updated by the SECURITY DEFINER
  function ``rate_limit_hit`` under an advisory lock, so every Vercel function
  instance shares the same counters.
* :class:`SlidingWindowLimiter` is a small in-process window kept for unit
  tests and for local scripts that run without a database.

Both expose ``hit(key) -> retry_after | None`` (``None`` means allowed).
"""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Any

from app.core import errors
from app.logging import get_logger

logger = get_logger("rate_limit")


def _first_value(data: Any) -> int:
    """Read a scalar RPC result (PostgREST may return an int or a one-row list)."""
    if isinstance(data, list):
        if not data:
            raise ValueError("empty rate_limit_hit result")
        first = data[0]
    else:
        first = data
    if isinstance(first, dict):
        return int(next(iter(first.values())))
    return int(first)


class PostgresRateLimiter:
    """Shared sliding window backed by ``rate_limit_hit``."""

    def __init__(
        self,
        limit: int,
        window_seconds: float,
        *,
        client_factory: Callable[[], Any],
        fallback: SlidingWindowLimiter | None = None,
    ) -> None:
        self.limit = max(1, int(limit))
        self.window_seconds = max(1.0, float(window_seconds))
        self._client_factory = client_factory
        # Only for a process with no database at all (local tests, /health):
        # a configured deployment always uses the shared window and fails closed.
        self._fallback = fallback

    def hit(self, key: str) -> int | None:
        if self._fallback is not None:
            return self._fallback.hit(key)
        try:
            data = (
                self._client_factory()
                .rpc(
                    "rate_limit_hit",
                    {
                        "p_key": key,
                        "p_limit": self.limit,
                        "p_window_seconds": int(self.window_seconds),
                    },
                )
                .execute()
                .data
            )
            retry_after = _first_value(data)
        except Exception as exc:  # noqa: BLE001 - fail closed, never skip a limit
            logger.error(
                "rate_limit_unavailable",
                extra={"reason": exc.__class__.__name__},
            )
            raise errors.ApiError(
                503,
                "rate_limit_unavailable",
                "Non è stato possibile verificare il limite di richieste. Riprova tra poco.",
            ) from exc
        return retry_after or None

    def clear(self, key: str) -> None:
        """No-op: a successful login does not need to clear a shared window."""
        if self._fallback is not None:
            self._fallback.clear(key)
        return None


class SlidingWindowLimiter:
    """In-process window, used by unit tests and offline scripts only."""

    def __init__(
        self,
        limit: int,
        window_seconds: float,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.limit = max(1, int(limit))
        self.window_seconds = max(1.0, float(window_seconds))
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str) -> int | None:
        if len(self._hits) > 10_000:
            self.prune()
        now = self._clock()
        with self._lock:
            bucket = self._hits.setdefault(key, deque())
            cutoff = now - self.window_seconds
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.limit:
                retry_after = max(1, int(bucket[0] + self.window_seconds - now) + 1)
                return retry_after
            bucket.append(now)
            return None

    def clear(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def prune(self, *, max_keys: int = 10_000) -> None:
        if max_keys <= 0:
            return
        now = self._clock()
        with self._lock:
            if len(self._hits) <= max_keys:
                return
            cutoff = now - self.window_seconds
            stale = [
                key
                for key, bucket in self._hits.items()
                if not bucket or bucket[-1] <= cutoff
            ]
            for key in stale:
                self._hits.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()
