"""Source registry: build the enabled adapters and fan out a query."""

from __future__ import annotations

import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout

from app.config import Settings
from app.logging import get_logger
from app.models.jobs import SourceRunReport
from app.sources.adzuna import AdzunaSource
from app.sources.arbeitnow import ArbeitnowSource
from app.sources.base import BaseSource, RawListing, SearchQuery, SourceDisabled, SourceError
from app.sources.careerjet import CareerjetSource
from app.sources.indeed import IndeedSource
from app.sources.inpa import InpaSource
from app.sources.jobicy import JobicySource
from app.sources.jooble import JoobleSource
from app.sources.linkedin import LinkedInSource
from app.sources.remotive import RemotiveSource

logger = get_logger("sources.registry")


def _adapter_factories() -> dict[str, Callable[[Settings], BaseSource]]:
    """Un costruttore per sorgente: le chiavi restano nella configurazione."""

    def rate(settings: Settings) -> int:
        return settings.source_rate_limit_per_minute

    return {
        "adzuna": lambda s: AdzunaSource(
            per_minute=rate(s),
            app_id=s.adzuna_app_id,
            app_key=s.adzuna_app_key,
            country=s.adzuna_country,
        ),
        "arbeitnow": lambda s: ArbeitnowSource(per_minute=rate(s)),
        "careerjet": lambda s: CareerjetSource(
            per_minute=rate(s), affid=s.careerjet_affid, locale=s.careerjet_locale
        ),
        "indeed": lambda s: IndeedSource(per_minute=rate(s)),
        "inpa": lambda s: InpaSource(per_minute=rate(s), base_url=s.inpa_base_url),
        "jobicy": lambda s: JobicySource(per_minute=rate(s), geo=s.jobicy_geo),
        "jooble": lambda s: JoobleSource(
            per_minute=rate(s), api_key=s.jooble_api_key, host=s.jooble_host
        ),
        "linkedin": lambda s: LinkedInSource(per_minute=rate(s)),
        "remotive": lambda s: RemotiveSource(per_minute=rate(s)),
    }


LIVE_SOURCES = frozenset(
    {"adzuna", "arbeitnow", "careerjet", "inpa", "jobicy", "jooble", "remotive"}
)
FIXTURE_SOURCES = frozenset({"indeed", "linkedin"})


class SourceRegistry:
    def __init__(
        self,
        adapters: dict[str, BaseSource],
        *,
        budget_seconds: float = 20.0,
        max_workers: int = 4,
    ) -> None:
        self._adapters = adapters
        self.budget_seconds = max(0.1, float(budget_seconds))
        self.max_workers = max(1, int(max_workers))

    def ids(self) -> list[str]:
        return sorted(self._adapters)

    def get(self, source_id: str) -> BaseSource | None:
        return self._adapters.get(source_id)

    def all(self) -> list[BaseSource]:
        return [self._adapters[key] for key in sorted(self._adapters)]

    def search(
        self,
        query: SearchQuery,
        *,
        source_ids: list[str] | None = None,
        timeout: float = 15.0,
        budget_seconds: float | None = None,
    ) -> tuple[list[RawListing], list[SourceRunReport]]:
        """Query every selected source in parallel under one wall-clock budget.

        A sequential fan-out added one timeout per source: six sources at 15 s
        meant a 90 s request. With a shared deadline the whole search is bounded
        and a slow source is reported as ``source_timeout`` instead of blocking
        the others.
        """
        selected = list(source_ids or self.ids())
        listings: list[RawListing] = []
        reports: list[SourceRunReport] = []
        runnable: list[str] = []
        for source_id in selected:
            if self._adapters.get(source_id) is None:
                reports.append(
                    SourceRunReport(
                        source_id=source_id, status="unavailable", error_code="source_not_found"
                    )
                )
            else:
                runnable.append(source_id)
        if not runnable:
            return listings, reports

        budget = max(0.1, float(budget_seconds or self.budget_seconds))
        started_at = time.monotonic()
        deadline = started_at + budget

        def _fetch(source_id: str) -> tuple[list[RawListing], str, int]:
            adapter = self._adapters[source_id]
            remaining = max(0.1, deadline - time.monotonic())
            began = time.perf_counter()
            found = adapter.search(query, timeout=min(timeout, remaining))
            return found, adapter.status(), int((time.perf_counter() - began) * 1000)

        workers = max(1, min(self.max_workers, len(runnable)))
        pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="source")
        futures = {pool.submit(_fetch, source_id): source_id for source_id in runnable}
        try:
            for future, source_id in futures.items():
                try:
                    found, status, duration = future.result(
                        timeout=max(0.1, deadline - time.monotonic())
                    )
                except FutureTimeout:
                    logger.warning(
                        "source_timeout", extra={"source": source_id, "budget": budget}
                    )
                    reports.append(
                        SourceRunReport(
                            source_id=source_id,
                            status="failed",
                            error_code="source_timeout",
                            duration_ms=int(budget * 1000),
                        )
                    )
                    continue
                except SourceDisabled as exc:
                    reports.append(
                        SourceRunReport(
                            source_id=source_id, status="disabled", error_code=exc.code
                        )
                    )
                    continue
                except SourceError as exc:
                    logger.warning(
                        "source_failed",
                        extra={"source": source_id, "reason": str(exc)[:200]},
                    )
                    reports.append(
                        SourceRunReport(
                            source_id=source_id,
                            status="failed",
                            error_code=exc.code,
                            duration_ms=max(0, int((time.monotonic() - started_at) * 1000)),
                        )
                    )
                    continue
                except Exception as exc:  # noqa: BLE001 - one source must not break the fan-out
                    logger.warning(
                        "source_crashed",
                        extra={"source": source_id, "reason": exc.__class__.__name__},
                    )
                    reports.append(
                        SourceRunReport(
                            source_id=source_id, status="failed", error_code="source_failed"
                        )
                    )
                    continue
                listings.extend(found)
                reports.append(
                    SourceRunReport(
                        source_id=source_id,
                        status=status,
                        listings=len(found),
                        duration_ms=duration,
                    )
                )
        finally:
            # A Python thread cannot be killed: the deadline stops the wait, the
            # abandoned fetch ends on its own timeout.
            pool.shutdown(wait=False, cancel_futures=True)
        return listings, reports


def build_registry(settings: Settings) -> SourceRegistry:
    factories = _adapter_factories()
    adapters: dict[str, BaseSource] = {}
    requested = settings.enabled_sources or sorted(LIVE_SOURCES)
    for source_id in requested:
        factory = factories.get(source_id)
        if factory is None:
            logger.warning("unknown_source_ignored", extra={"source": source_id})
            continue
        adapters[source_id] = factory(settings)
    return SourceRegistry(
        adapters,
        budget_seconds=settings.source_fanout_budget_seconds,
        max_workers=settings.source_fanout_workers,
    )
