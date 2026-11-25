"""Careerjet adapter.

Documented partner API with an Italian locale (``it_IT``). It requires an
affiliate id and the end-user IP/user agent headers, which the backend sends as
server-side placeholders: no user identifier is stored.
"""

from __future__ import annotations

from datetime import UTC, datetime

import httpx

from app.sources.base import (
    BaseSource,
    RawListing,
    SearchQuery,
    SourceDisabled,
    SourceUnavailable,
)
from app.sources.normalize import parse_date, parse_salary, plain_text

API_URL = "https://public.api.careerjet.net/search"
_LOOPBACK_IP = "127.0.0.1"
_USER_AGENT = "ApplyMe/0.1 (+https://applyme.example)"


class CareerjetSource(BaseSource):
    id = "careerjet"
    display_name = "Careerjet"
    kind = "public_api"
    requires_auth = True
    terms_url = "https://www.careerjet.it/partners/"
    notes = "Free partner account (affid). Italian locale it_IT."

    def __init__(
        self,
        *,
        per_minute: int = 12,
        affid: str = "",
        locale: str = "it_IT",
    ) -> None:
        super().__init__(per_minute=per_minute)
        self._affid = (affid or "").strip()
        self._locale = (locale or "it_IT").strip()

    @property
    def configured(self) -> bool:
        return bool(self._affid)

    def _fetch(self, query: SearchQuery, *, timeout: float) -> list[RawListing]:
        if not self.configured:
            raise SourceDisabled("Careerjet needs CAREERJET_AFFID.")

        params: dict[str, object] = {
            "affid": self._affid,
            "locale_code": self._locale,
            "keywords": query.keywords or "",
            "pagesize": min(max(query.limit, 1), 50),
            "page": 1,
            "sort": "date",
            "user_ip": _LOOPBACK_IP,
            "user_agent": _USER_AGENT,
            "url": "https://applyme.example/ricerca",
        }
        if query.location:
            params["location"] = query.location

        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            response = client.get(API_URL, params=params)
        if response.status_code >= 500:
            raise SourceUnavailable(f"Careerjet returned {response.status_code}.", transient=True)
        if response.status_code >= 400:
            raise SourceUnavailable(f"Careerjet rejected the request ({response.status_code}).")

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
        salary = parse_salary(row.get("salary") or None)
        return RawListing(
            source_id=self.id,
            external_id=str(row.get("url") or title),
            title=title,
            company=row.get("company") or None,
            location=row.get("locations") or None,
            url=row.get("url"),
            description=plain_text(row.get("description")) or None,
            salary_min=salary["salary_min"],
            salary_max=salary["salary_max"],
            salary_currency=salary["salary_currency"],
            salary_period=salary["salary_period"],
            posted_at=_parse_dmy(row.get("date")),
            mode="live",
            verified=True,
            raw=row,
        )


def _parse_dmy(value: object) -> datetime | None:
    """Careerjet data in formato italiano ``gg/mm/aaaa``."""
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value.strip(), "%d/%m/%Y").replace(tzinfo=UTC)
    except ValueError:
        return parse_date(value)
