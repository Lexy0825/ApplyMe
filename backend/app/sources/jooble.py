"""Jooble adapter.

Documented REST API, one key per country domain: the default host is the Italian
portal (``it.jooble.org``) because each regional key only returns that country's
vacancies. The free plan allows 100 requests per day per key.
"""

from __future__ import annotations

import httpx

from app.sources.base import (
    BaseSource,
    RawListing,
    SearchQuery,
    SourceDisabled,
    SourceUnavailable,
)
from app.sources.normalize import parse_date, plain_text

API_URL = "https://{host}/api/{key}"


class JoobleSource(BaseSource):
    id = "jooble"
    display_name = "Jooble"
    kind = "public_api"
    requires_auth = True
    terms_url = "https://help.jooble.org/en/support/solutions/articles/60001448238"
    notes = "Regional key (it.jooble.org for Italy). Free plan: 100 requests/day."

    def __init__(
        self,
        *,
        per_minute: int = 12,
        api_key: str = "",
        host: str = "it.jooble.org",
    ) -> None:
        super().__init__(per_minute=per_minute)
        self._api_key = (api_key or "").strip()
        self._host = (host or "it.jooble.org").strip().strip("/")

    @property
    def configured(self) -> bool:
        return bool(self._api_key)

    def _fetch(self, query: SearchQuery, *, timeout: float) -> list[RawListing]:
        if not self.configured:
            raise SourceDisabled("Jooble needs JOOBLE_API_KEY.")

        body: dict[str, object] = {"keywords": query.keywords or "", "page": "1"}
        if query.location:
            body["location"] = query.location

        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            response = client.post(
                API_URL.format(host=self._host, key=self._api_key),
                json=body,
                headers={"Content-Type": "application/json"},
            )
        if response.status_code >= 500:
            raise SourceUnavailable(f"Jooble returned {response.status_code}.", transient=True)
        if response.status_code >= 400:
            raise SourceUnavailable(f"Jooble rejected the request ({response.status_code}).")

        payload = response.json()
        listings: list[RawListing] = []
        for row in payload.get("jobs") or []:
            listing = self._map(row)
            if listing is not None:
                listings.append(listing)
            if len(listings) >= query.limit:
                break
        return listings

    def _map(self, row: dict) -> RawListing | None:
        title = (row.get("title") or "").strip()
        if not title:
            return None
        return RawListing(
            source_id=self.id,
            external_id=str(row.get("id") or row.get("link") or title),
            title=title,
            company=row.get("company") or None,
            location=row.get("location") or None,
            remote="remote" in f"{title} {row.get('location') or ''}".lower() or None,
            url=row.get("link"),
            description=plain_text(row.get("snippet")) or None,
            posted_at=parse_date(row.get("updated")),
            mode="live",
            verified=True,
            raw=row,
        )
