"""Source fan-out: parallel calls under one wall-clock budget."""

from __future__ import annotations

import time

from app.sources.base import BaseSource, RawListing, SearchQuery
from app.sources.registry import SourceRegistry


class TimedSource(BaseSource):
    def __init__(self, source_id: str, delay: float) -> None:
        super().__init__(per_minute=6000)
        self.id = source_id
        self.display_name = source_id
        self.delay = delay

    def _fetch(self, query: SearchQuery, *, timeout: float) -> list[RawListing]:
        # Deliberately ignores the timeout: the registry deadline is what must
        # stop the fan-out, exactly like a hung HTTP call.
        time.sleep(self.delay)
        return [RawListing(source_id=self.id, external_id="1", title="Role")]


def test_sources_run_in_parallel_not_one_after_another():
    adapters = {f"source-{index}": TimedSource(f"source-{index}", 0.15) for index in range(6)}
    registry = SourceRegistry(adapters, budget_seconds=3.0, max_workers=6)

    started = time.monotonic()
    listings, reports = registry.search(SearchQuery(keywords="python"))
    elapsed = time.monotonic() - started

    assert len(listings) == 6
    assert [report.status for report in reports] == ["live"] * 6
    assert elapsed < 0.8, f"six 0.15s sources took {elapsed:.2f}s, not parallel"


def test_a_slow_source_is_cut_by_the_shared_budget():
    adapters = {
        "slow": TimedSource("slow", 1.5),
        "fast": TimedSource("fast", 0.05),
    }
    registry = SourceRegistry(adapters, budget_seconds=0.3, max_workers=2)

    started = time.monotonic()
    listings, reports = registry.search(SearchQuery(keywords="python"))
    elapsed = time.monotonic() - started
    by_id = {report.source_id: report for report in reports}

    assert by_id["fast"].status == "live"
    assert by_id["slow"].status == "failed"
    assert by_id["slow"].error_code == "source_timeout"
    assert len(listings) == 1
    assert elapsed < 0.9, f"the budget was not enforced ({elapsed:.2f}s)"


def test_unknown_source_is_reported_without_starting_a_thread():
    registry = SourceRegistry({"known": TimedSource("known", 0.0)}, budget_seconds=1.0)

    listings, reports = registry.search(
        SearchQuery(keywords="python"), source_ids=["known", "missing"]
    )
    by_id = {report.source_id: report for report in reports}

    assert by_id["known"].status == "live"
    assert by_id["missing"].status == "unavailable"
    assert by_id["missing"].error_code == "source_not_found"
    assert len(listings) == 1
