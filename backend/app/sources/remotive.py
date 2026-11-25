"""Remotive adapter.

Public remote-jobs JSON API, used read-only with the documented search and
limit parameters. Attribution and a link back to the original listing are kept
on every stored job.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import httpx

from app.sources.base import BaseSource, RawListing, SearchQuery, SourceUnavailable
from app.sources.normalize import parse_salary, plain_text

API_URL = "https://remotive.com/api/remote-jobs"


class RemotiveSource(BaseSource):
    id = "remotive"
    display_name = "Remotive"
    kind = "public_api"
    requires_auth = False
    enabled_by_default = True
    terms_url = "https://remotive.com/api-documentation"
    notes = "Public remote-jobs API. Attribution and link to the original post are preserved."

    def _fetch(self, query: SearchQuery, *, timeout: float) -> list[RawListing]:
        params: dict[str, object] = {
            "search": query.keywords,
            "limit": min(query.limit * 2, 100),
        }
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            response = client.get(API_URL, params=params)
        if response.status_code >= 500:
            raise SourceUnavailable(f"Remotive returned {response.status_code}.", transient=True)
        if response.status_code >= 400:
            raise SourceUnavailable(f"Remotive rejected the request ({response.status_code}).")

        payload = response.json()
        rows = payload.get("jobs") or []
        cutoff = (
            datetime.now(UTC) - timedelta(days=query.posted_within_days)
            if query.posted_within_days
            else None
        )
        listings: list[RawListing] = []
        for row in rows:
            listing = self._map(row)
            if listing is None:
                continue
            if query.location and query.location.lower() not in (
                listing.location or ""
            ).lower():
                continue
            if cutoff and listing.posted_at and listing.posted_at < cutoff:
                continue
            listings.append(listing)
            if len(listings) >= query.limit:
                break
        return listings

    def _map(self, row: dict) -> RawListing | None:
        title = (row.get("title") or "").strip()
        if not title:
            return None
        posted_at = None
        raw_date = row.get("publication_date")
        if isinstance(raw_date, str):
            try:
                posted_at = datetime.fromisoformat(raw_date).replace(tzinfo=UTC)
            except ValueError:
                posted_at = None
        salary = parse_salary(row.get("salary") or None)
        return RawListing(
            source_id=self.id,
            external_id=str(row.get("id") or row.get("url") or title),
            title=title,
            company=(row.get("company_name") or None),
            location=(row.get("candidate_required_location") or None),
            remote=True,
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
