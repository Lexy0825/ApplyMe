"""inPA adapter — concorsi e selezioni della Pubblica Amministrazione.

Il portale del reclutamento pubblica i bandi con la REST API di WordPress
(``/wp-json/wp/v2/posts``): nessuna chiave, nessun browser, nessun CAPTCHA, e
il ``robots.txt`` consente tutti i percorsi tranne l'area di amministrazione.
"""

from __future__ import annotations

import httpx

from app.sources.base import BaseSource, RawListing, SearchQuery, SourceUnavailable
from app.sources.normalize import parse_date, plain_text

DEFAULT_URL = "https://www.inpa.gov.it/wp-json/wp/v2/posts"
# `excerpt` è solo l'anticipazione: il bando completo sta in `content.rendered`.
_FIELDS = "id,date,link,title,excerpt,content"
_USER_AGENT = "ApplyMe/0.1 (+https://applyme.example)"


class InpaSource(BaseSource):
    """Bandi della PA: utile per concorsi, non per annunci aziendali."""

    id = "inpa"
    display_name = "inPA"
    kind = "public_api"
    requires_auth = False
    terms_url = "https://www.inpa.gov.it/"
    notes = "Concorsi della PA: REST API pubblica di WordPress, nessuna chiave."

    def __init__(self, *, per_minute: int = 12, base_url: str = DEFAULT_URL) -> None:
        super().__init__(per_minute=per_minute)
        self._url = (base_url or DEFAULT_URL).strip()

    def _fetch(self, query: SearchQuery, *, timeout: float) -> list[RawListing]:
        params: dict[str, object] = {
            "per_page": min(max(query.limit, 1), 50),
            "orderby": "date",
            "order": "desc",
            "_fields": _FIELDS,
        }
        if query.keywords:
            params["search"] = query.keywords

        with httpx.Client(
            timeout=timeout,
            follow_redirects=True,
            headers={"User-Agent": _USER_AGENT, "Accept": "application/json"},
        ) as client:
            response = client.get(self._url, params=params)
        if response.status_code >= 500:
            raise SourceUnavailable(f"inPA returned {response.status_code}.", transient=True)
        if response.status_code >= 400:
            raise SourceUnavailable(f"inPA rejected the request ({response.status_code}).")

        payload = response.json()
        if not isinstance(payload, list):
            raise SourceUnavailable("inPA answered an unexpected payload.")

        listings: list[RawListing] = []
        for row in payload:
            if not isinstance(row, dict):
                continue
            title = plain_text((row.get("title") or {}).get("rendered"))
            if not title:
                continue
            listings.append(
                RawListing(
                    source_id=self.id,
                    external_id=str(row.get("id") or row.get("link") or title),
                    title=title,
                    url=row.get("link"),
                    description=plain_text(
                        (row.get("content") or {}).get("rendered")
                        or (row.get("excerpt") or {}).get("rendered")
                    )
                    or None,
                    posted_at=parse_date(row.get("date")),
                    mode="live",
                    verified=True,
                    raw=row,
                )
            )
            if len(listings) >= query.limit:
                break
        return listings
