"""Indeed adapter — fixture only, disabled by default.

Why no live scraping: Indeed forbids automated collection in its terms, and the
repo listed in ``ext_tools.txt`` (omkarcloud/indeed-scraper) is a client for a
third-party hosted API rather than a local scraper. Neither is adopted.

This adapter therefore never performs network I/O. It exists so the interface is
complete and so the UI can be developed against realistic data, and every
listing is flagged ``mode="fixture"`` / ``verified=False``.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from app.sources.base import BaseSource, RawListing, SearchQuery, SourceUnavailable
from app.sources.normalize import parse_salary, plain_text

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "indeed_sample.json"


class IndeedSource(BaseSource):
    id = "indeed"
    display_name = "Indeed (demo)"
    kind = "fixture_only"
    requires_auth = False
    enabled_by_default = False
    terms_url = "https://www.indeed.com/legal"
    notes = (
        "Fixture adapter: no live scraping. Indeed's terms forbid automated collection and "
        "the third-party hosted API is not free-guaranteed."
    )

    def _fetch(self, query: SearchQuery, *, timeout: float) -> list[RawListing]:
        if not FIXTURE.exists():
            raise SourceUnavailable("Indeed fixture file is missing.")
        payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
        keywords = query.keywords.lower()
        listings: list[RawListing] = []
        for row in payload.get("jobs", []):
            haystack = f"{row.get('title','')} {row.get('description','')}".lower()
            if keywords and keywords not in haystack:
                continue
            salary = parse_salary(row.get("salary"))
            listings.append(
                RawListing(
                    source_id=self.id,
                    external_id=str(row["id"]),
                    title=row["title"],
                    company=row.get("company"),
                    location=row.get("location"),
                    remote=row.get("remote"),
                    url=None,
                    description=plain_text(row.get("description")) or None,
                    salary_min=salary["salary_min"],
                    salary_max=salary["salary_max"],
                    salary_currency=salary["salary_currency"],
                    salary_period=salary["salary_period"],
                    posted_at=_parse_date(row.get("posted_at")),
                    mode="fixture",
                    verified=False,
                    raw=row,
                )
            )
            if len(listings) >= query.limit:
                break
        return listings


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value).replace(tzinfo=UTC)
    except ValueError:
        return None
