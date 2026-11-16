"""Source registry: build the enabled adapters and fan out a query."""

from __future__ import annotations

import time

from app.config import Settings
from app.logging import get_logger
from app.models.jobs import SourceRunReport
from app.sources.arbeitnow import ArbeitnowSource
from app.sources.base import BaseSource, RawListing, SearchQuery, SourceDisabled, SourceError
from app.sources.indeed import IndeedSource
from app.sources.linkedin import LinkedInSource
from app.sources.remotive import RemotiveSource

logger = get_logger("sources.registry")

_ADAPTERS: dict[str, type[BaseSource]] = {
    "arbeitnow": ArbeitnowSource,
    "remotive": RemotiveSource,
    "indeed": IndeedSource,
    "linkedin": LinkedInSource,
}

LIVE_SOURCES = frozenset({"arbeitnow", "remotive"})
FIXTURE_SOURCES = frozenset({"indeed", "linkedin"})


class SourceRegistry:
    def __init__(self, adapters: dict[str, BaseSource]) -> None:
        self._adapters = adapters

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
    ) -> tuple[list[RawListing], list[SourceRunReport]]:
        selected = source_ids or self.ids()
        listings: list[RawListing] = []
        reports: list[SourceRunReport] = []
        for source_id in selected:
            adapter = self._adapters.get(source_id)
            if adapter is None:
                reports.append(
                    SourceRunReport(
                        source_id=source_id, status="unavailable", error_code="source_not_found"
                    )
                )
                continue
            started = time.perf_counter()
            try:
                found = adapter.search(query, timeout=timeout)
                listings.extend(found)
                reports.append(
                    SourceRunReport(
                        source_id=source_id,
                        status=adapter.status(),
                        listings=len(found),
                        duration_ms=int((time.perf_counter() - started) * 1000),
                    )
                )
            except SourceDisabled as exc:
                reports.append(
                    SourceRunReport(
                        source_id=source_id, status="disabled", error_code=exc.code
                    )
                )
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
                        duration_ms=int((time.perf_counter() - started) * 1000),
                    )
                )
        return listings, reports


def build_registry(settings: Settings) -> SourceRegistry:
    adapters: dict[str, BaseSource] = {}
    requested = settings.enabled_sources or list(LIVE_SOURCES)
    for source_id in requested:
        adapter_cls = _ADAPTERS.get(source_id)
        if adapter_cls is None:
            logger.warning("unknown_source_ignored", extra={"source": source_id})
            continue
        adapters[source_id] = adapter_cls(per_minute=settings.source_rate_limit_per_minute)
    return SourceRegistry(adapters)
