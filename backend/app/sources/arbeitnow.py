"""Arbeitnow adapter.

Public, key-less JSON board API. No authentication, no scraping of protected
pages, and the response is used within its documented pagination limits.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import httpx

from app.sources.base import BaseSource, RawListing, SearchQuery, SourceUnavailable
from app.sources.normalize import parse_salary, plain_text

API_URL = "https://www.arbeitnow.com/api/job-board-api"


class ArbeitnowSource(BaseSource):
    id = "arbeitnow"
    display_name = "Arbeitnow"
    kind = "public_api"
    requires_auth = False
    enabled_by_default = True
    terms_url = "https://www.arbeitnow.com/"
    notes = "Public JSON job-board API, no key. Used read-only with pagination caps."

    def _fetch(self, query: SearchQuery, *, timeout: float) -> list[RawListing]:
        keywords = query.keywords.lower().strip()
        cutoff = (
            datetime.now(UTC) - timedelta(days=query.posted_within_days)
            if query.posted_within_days
            else None
        )
        collected: list[RawListing] = []
        page = 1
        while page <= 5 and len(collected) < query.limit:
            params = {"page": page}
            if query.remote is not None:
                params["remote"] = "true" if query.remote else "false"
            with httpx.Client(timeout=timeout, follow_redirects=True) as client:
                response = client.get(API_URL, params=params)
            if response.status_code >= 500:
                raise SourceUnavailable(
                    f"Arbeitnow returned {response.status_code}.", transient=True
                )
            if response.status_code >= 400:
                raise SourceUnavailable(f"Arbeitnow rejected the request ({response.status_code}).")
            payload = response.json()
            rows = payload.get("data") or []
            if not rows:
                break
            for row in rows:
                listing = self._map(row)
                if listing is None:
                    continue
                haystack = f"{listing.title} {listing.description or ''}".lower()
                if keywords and keywords not in haystack:
                    continue
                listing_location = (listing.location or "").lower()
                if query.location and query.location.lower() not in listing_location:
                    continue
                if cutoff and listing.posted_at and listing.posted_at < cutoff:
                    continue
                collected.append(listing)
                if len(collected) >= query.limit:
                    break
            page += 1
        return collected

    def _map(self, row: dict) -> RawListing | None:
        title = (row.get("title") or "").strip()
        if not title:
            return None
        created = row.get("created_at")
        posted_at = None
        if isinstance(created, (int, float)):
            posted_at = datetime.fromtimestamp(created, tz=UTC)
        elif isinstance(created, str):
            try:
                posted_at = datetime.fromtimestamp(int(created), tz=UTC)
            except ValueError:
                posted_at = None
        salary = parse_salary(row.get("salary") or None)
        slug = str(row.get("slug") or row.get("url") or title)
        return RawListing(
            source_id=self.id,
            external_id=slug,
            title=title,
            company=(row.get("company_name") or None),
            location=(row.get("location") or None),
            remote=bool(row.get("remote")),
            url=row.get("url"),
            description=plain_text(row.get("description")) or None,
            salary_min=salary["salary_min"],
            salary_max=salary["salary_max"],
            salary_currency=salary["salary_currency"],
            salary_period=salary["salary_period"],
            posted_at=posted_at,
            mode="live",
            verified=True,
            raw=row,
        )
