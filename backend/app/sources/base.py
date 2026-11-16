"""Source adapter contract, rate limiting and retry policy."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import httpx

from app.logging import get_logger

logger = get_logger("sources")


class SourceError(Exception):
    """A source refused or failed. Always scoped to one adapter."""

    code = "source_failed"
    transient = False

    def __init__(self, message: str, *, code: str | None = None, transient: bool = False) -> None:
        super().__init__(message)
        if code:
            self.code = code
        self.transient = transient


class SourceDisabled(SourceError):
    code = "source_disabled"


class SourceUnavailable(SourceError):
    code = "source_unavailable"


@dataclass(slots=True)
class SearchQuery:
    keywords: str
    location: str | None = None
    remote: bool | None = None
    limit: int = 25
    posted_within_days: int | None = None


@dataclass(slots=True)
class RawListing:
    """A listing exactly as one adapter produced it, before normalisation."""

    source_id: str
    external_id: str
    title: str
    company: str | None = None
    location: str | None = None
    remote: bool | None = None
    url: str | None = None
    description: str | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str | None = None
    salary_period: str | None = None
    posted_at: datetime | None = None
    mode: str = "live"
    verified: bool = True
    raw: dict[str, Any] = field(default_factory=dict)


class RateLimiter:
    """Simple in-process token bucket.

    Per-process only: with several API instances each process gets its own
    budget, which is documented as a limitation rather than hidden.
    """

    def __init__(self, per_minute: int) -> None:
        self.interval = 60.0 / max(per_minute, 1)
        self._next_at = 0.0
        self._lock = threading.Lock()

    def acquire(self) -> None:
        with self._lock:
            now = time.monotonic()
            wait = self._next_at - now
            self._next_at = max(now, self._next_at) + self.interval
        if wait > 0:
            time.sleep(wait)


class BaseSource:
    """Base class for a job source adapter."""

    id: str = ""
    display_name: str = ""
    kind: str = "public_api"
    requires_auth: bool = False
    enabled_by_default: bool = True
    terms_url: str | None = None
    notes: str | None = None
    max_attempts: int = 3

    def __init__(self, *, per_minute: int = 12) -> None:
        self._limiter = RateLimiter(per_minute)

    # --- to be implemented by adapters -----------------------------------
    def _fetch(self, query: SearchQuery, *, timeout: float) -> list[RawListing]:
        raise NotImplementedError

    # --- public API -------------------------------------------------------
    def search(self, query: SearchQuery, *, timeout: float = 15.0) -> list[RawListing]:
        started = time.perf_counter()
        last_error: SourceError | None = None
        for attempt in range(1, self.max_attempts + 1):
            self._limiter.acquire()
            try:
                listings = self._fetch(query, timeout=timeout)
                logger.info(
                    "source_search_ok",
                    extra={
                        "source": self.id,
                        "listings": len(listings),
                        "duration_ms": int((time.perf_counter() - started) * 1000),
                        "attempt": attempt,
                    },
                )
                return listings
            except SourceDisabled:
                raise
            except SourceUnavailable as exc:
                last_error = exc
                if not exc.transient or attempt == self.max_attempts:
                    break
                time.sleep(min(1.5 * attempt, 5.0))
            except SourceError as exc:
                last_error = exc
                break
            except httpx.HTTPError as exc:
                last_error = SourceUnavailable(
                    f"{self.display_name or self.id} unreachable: {exc.__class__.__name__}",
                    transient=True,
                )
                if attempt == self.max_attempts:
                    break
                time.sleep(min(1.5 * attempt, 5.0))
        raise last_error or SourceUnavailable(f"{self.id} failed.", transient=False)

    def status(self) -> str:
        return "live" if self.kind == "public_api" else "fixture_only"
