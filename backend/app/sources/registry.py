"""Source registry: build the enabled adapters and fan out a query."""

from __future__ import annotations

import time
from collections.abc import Callable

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
    factories = _adapter_factories()
    adapters: dict[str, BaseSource] = {}
    requested = settings.enabled_sources or sorted(LIVE_SOURCES)
    for source_id in requested:
        factory = factories.get(source_id)
        if factory is None:
            logger.warning("unknown_source_ignored", extra={"source": source_id})
            continue
        adapters[source_id] = factory(settings)
    return SourceRegistry(adapters)
