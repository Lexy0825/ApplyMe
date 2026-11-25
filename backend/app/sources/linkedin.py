"""LinkedIn adapter — fixture only, disabled by default.

Why no live scraping: ``joeyism/linkedin_scraper`` ships a GPL-3.0 LICENSE while
its pyproject declares Apache-2.0, and it needs a real browser plus a logged-in
LinkedIn session. Adopting it would add copyleft obligations and require
credentials we must not automate, so it is not a dependency here.

This adapter never performs network I/O; every listing is ``mode="fixture"``.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from app.sources.base import BaseSource, RawListing, SearchQuery, SourceUnavailable
from app.sources.normalize import parse_salary, plain_text

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "linkedin_sample.json"


class LinkedInSource(BaseSource):
    id = "linkedin"
    display_name = "LinkedIn (demo)"
    kind = "fixture_only"
    requires_auth = True
    enabled_by_default = False
    terms_url = "https://www.linkedin.com/legal/user-agreement"
    notes = (
        "Fixture adapter: no live scraping and no session automation. "
        "The linkedin_scraper repo has conflicting licence metadata (GPL-3.0 vs Apache-2.0)."
    )

    def _fetch(self, query: SearchQuery, *, timeout: float) -> list[RawListing]:
        if not FIXTURE.exists():
            raise SourceUnavailable("LinkedIn fixture file is missing.")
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
