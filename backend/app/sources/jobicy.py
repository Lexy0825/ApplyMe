"""Jobicy adapter.

Public remote-jobs JSON API, no key. ``geo`` filters by country name, so the
Italian configuration keeps only listings open to candidates in Italy (or fully
remote roles, which Jobicy reports with a region-wide geo).
"""

from __future__ import annotations

import httpx

from app.sources.base import BaseSource, RawListing, SearchQuery, SourceUnavailable
from app.sources.normalize import parse_date, parse_number, plain_text

API_URL = "https://jobicy.com/api/v2/remote-jobs"


class JobicySource(BaseSource):
    id = "jobicy"
    display_name = "Jobicy"
    kind = "public_api"
    requires_auth = False
    terms_url = "https://jobicy.com/jobs-rss-feed"
    notes = "Public remote-jobs API, no key. Country filter via the geo parameter."

    def __init__(self, *, per_minute: int = 12, geo: str = "italy") -> None:
        super().__init__(per_minute=per_minute)
        self._geo = (geo or "").strip().lower()

    def _fetch(self, query: SearchQuery, *, timeout: float) -> list[RawListing]:
        params: dict[str, object] = {"count": min(max(query.limit, 1), 100)}
        if self._geo:
            params["geo"] = self._geo
        if query.keywords:
            params["tag"] = query.keywords

        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            response = client.get(API_URL, params=params)
        if response.status_code >= 500:
            raise SourceUnavailable(f"Jobicy returned {response.status_code}.", transient=True)
        if response.status_code >= 400:
            raise SourceUnavailable(f"Jobicy rejected the request ({response.status_code}).")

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
        title = plain_text(row.get("jobTitle"))
        if not title:
            return None
        currency = (row.get("salaryCurrency") or "").strip().upper() or None
        salary_min = parse_number(row.get("annualSalaryMin"))
        salary_max = parse_number(row.get("annualSalaryMax"))
        return RawListing(
            source_id=self.id,
            external_id=str(row.get("id") or row.get("url") or title),
            title=title,
            company=row.get("companyName") or None,
            location=row.get("jobGeo") or None,
            remote=True,
            url=row.get("url"),
            # `jobExcerpt` è un teaser di ~380 caratteri: va usato solo se il
            # testo completo manca, altrimenti l'annuncio arriva senza le
            # tecnologie richieste e il punteggio di affinità non ha nulla da
            # confrontare. Entrambi i campi possono contenere HTML ed entità.
            description=plain_text(row.get("jobDescription") or row.get("jobExcerpt")) or None,
            salary_min=salary_min,
            salary_max=salary_max,
            salary_currency=currency if (salary_min or salary_max) else None,
            salary_period="year" if (salary_min or salary_max) else None,
            posted_at=parse_date(row.get("pubDate")),
            mode="live",
            verified=True,
            raw=row,
        )
