"""Small in-process sliding-window limiter for the public auth endpoints.

It is deliberately local to the process: it closes the "CAPTCHA is the only
defence" gap for a single API instance, but a multi-instance deployment still
needs a shared limiter (for example Redis) in front of it.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable


class SlidingWindowLimiter:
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
        """Record a request.

        Returns ``None`` when allowed, otherwise the number of seconds to wait
        before the oldest request leaves the window.
        """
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
        """Forget a successful key (for example after a correct login)."""
        with self._lock:
            self._hits.pop(key, None)

    def prune(self, *, max_keys: int = 10_000) -> None:
        """Drop empty/stale buckets so a long-running process does not grow."""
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
