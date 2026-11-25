"""Adzuna adapter.

Documented search API (``developer.adzuna.com``) with a free self-serve key and
an ``it`` country segment, so the same adapter also serves other countries by
configuration. Salaries are Adzuna's own annual averages: when the API flags a
value as predicted, it is stored as an estimate instead of a stated figure.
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
from app.sources.normalize import parse_date, parse_number, plain_text

API_URL = "https://api.adzuna.com/v1/api/jobs/{country}/search/{page}"


class AdzunaSource(BaseSource):
    id = "adzuna"
    display_name = "Adzuna"
    kind = "public_api"
    requires_auth = True
    terms_url = "https://developer.adzuna.com/"
    notes = "Free self-serve key. Attribution required; descriptions are snippets."

    def __init__(
        self,
        *,
        per_minute: int = 12,
        app_id: str = "",
        app_key: str = "",
        country: str = "it",
    ) -> None:
        super().__init__(per_minute=per_minute)
        self._app_id = (app_id or "").strip()
        self._app_key = (app_key or "").strip()
        self._country = (country or "it").strip().lower()

    @property
    def configured(self) -> bool:
        return bool(self._app_id and self._app_key)

    def _fetch(self, query: SearchQuery, *, timeout: float) -> list[RawListing]:
        if not self.configured:
            raise SourceDisabled("Adzuna needs ADZUNA_APP_ID and ADZUNA_APP_KEY.")

        params: dict[str, object] = {
            "app_id": self._app_id,
            "app_key": self._app_key,
            "results_per_page": min(max(query.limit, 1), 50),
            "content-type": "application/json",
        }
        if query.keywords:
            params["what"] = query.keywords
        if query.location:
            params["where"] = query.location

        url = API_URL.format(country=self._country, page=1)
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            response = client.get(url, params=params)
        if response.status_code >= 500:
            raise SourceUnavailable(f"Adzuna returned {response.status_code}.", transient=True)
        if response.status_code >= 400:
            raise SourceUnavailable(f"Adzuna rejected the request ({response.status_code}).")

        payload = response.json()
        listings: list[RawListing] = []
        for row in payload.get("results") or []:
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
        company = (row.get("company") or {}).get("display_name") if isinstance(
            row.get("company"), dict
        ) else None
        location = (row.get("location") or {}).get("display_name") if isinstance(
            row.get("location"), dict
        ) else None
        predicted = bool(row.get("salary_is_predicted") in {True, "1", "true"})
        salary_min = None if predicted else parse_number(row.get("salary_min"))
        salary_max = None if predicted else parse_number(row.get("salary_max"))
        return RawListing(
            source_id=self.id,
            external_id=str(row.get("id") or row.get("redirect_url") or title),
            title=title,
            company=company,
            location=location,
            remote="remote" in f"{title} {location or ''}".lower() or None,
            url=row.get("redirect_url"),
            description=plain_text(row.get("description")) or None,
            salary_min=salary_min,
            salary_max=salary_max,
            salary_currency="EUR" if (salary_min or salary_max) else None,
            salary_period="year" if (salary_min or salary_max) else None,
            posted_at=parse_date(row.get("created")),
            mode="live",
            verified=not predicted,
            raw=row,
        )
