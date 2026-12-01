"""Annuncio inserito dall'utente con un link già trovato altrove.

L'utente trova un annuncio su un portale (LinkedIn, il sito dell'azienda, una
bacheca) e vuole adattarci il CV. Il backend scarica una sola pagina pubblica,
ne ricava titolo, azienda, località e descrizione, e la registra come annuncio
della fonte interna ``manual``: da lì il flusso di adattamento e lettera è lo
stesso di un annuncio trovato con la ricerca.

La lettura non deve mai diventare una SSRF né un modo per riempire il catalogo:
si rifiutano host privati e loopback, si seguono al massimo tre redirect
ri-validati, si limitano dimensione e tempo, e ogni testo è tagliato. Se la
pagina non è leggibile (protezione anti-bot, login) l'utente può incollare il
testo: nessun annuncio viene inventato.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from app.integrations.contact import ContactLookupError, page_text, read_public_page
from app.logging import get_logger

logger = get_logger("manual_job")

MAX_URL_CHARS = 2000
MAX_DESCRIPTION_CHARS = 20_000
MAX_TITLE_CHARS = 200
MAX_COMPANY_CHARS = 120
MAX_LOCATION_CHARS = 120
# Sotto questa soglia la pagina è un muro di login o una pagina di errore: non
# c'è un annuncio da leggere.
MIN_TEXT_CHARS = 200

_JSON_LD_RE = re.compile(
    r"<script[^>]+type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>", re.I | re.S
)
_META_RE = re.compile(r"<meta\b[^>]*>", re.I)
_ATTR_RE = re.compile(r"([a-zA-Z:_-]+)\s*=\s*([\"'])(.*?)\2", re.S)
_TITLE_TAG_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
_H1_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.I | re.S)
_LOCALITY_RE = re.compile(
    r"\b(?:Milano|Roma|Torino|Bologna|Firenze|Napoli|Genova|Palermo|Bari|Catania|Verona|"
    r"Venezia|Padova|Trieste|Bergamo|Brescia|Parma|Modena|Pisa|Cagliari|Remoto|Remote)\b",
    re.I,
)


class ManualJobError(Exception):
    """L'annuncio non è importabile così com'è."""


def normalise_url(raw: str) -> str:
    """URL canonico: solo http(s), senza frammento, host in minuscolo."""
    candidate = (raw or "").strip()
    if not candidate:
        raise ManualJobError("Inserisci il link dell'annuncio.")
    if len(candidate) > MAX_URL_CHARS:
        raise ManualJobError("Il link è troppo lungo.")
    if not candidate.lower().startswith(("http://", "https://")):
        candidate = f"https://{candidate}"
    parts = urlsplit(candidate)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        raise ManualJobError("Il link non è un indirizzo web valido.")
    if parts.hostname.endswith(".local") or parts.hostname in {"localhost", "127.0.0.1"}:
        raise ManualJobError("Il link deve puntare a un sito pubblico.")
    netloc = parts.hostname.lower()
    if parts.port:
        netloc = f"{netloc}:{parts.port}"
    path = parts.path or "/"
    return urlunsplit((parts.scheme, netloc, path, parts.query, ""))


def dedup_key_for(*, url: str | None, title: str, company: str | None, text: str) -> str:
    seed = url or f"{title}|{company or ''}|{text[:500]}"
    return f"manual:{hashlib.sha256(seed.encode('utf-8')).hexdigest()}"


def _clean(value: str | None, limit: int) -> str:
    return re.sub(r"\s+", " ", html.unescape(value or "")).strip()[:limit]


def _meta(page: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for tag in _META_RE.findall(page):
        attrs = {name.lower(): value for name, _, value in _ATTR_RE.findall(tag)}
        key = (attrs.get("property") or attrs.get("name") or "").strip().lower()
        content = attrs.get("content")
        if key and content and key not in found:
            found[key] = content
    return found


def _json_ld(page: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for raw in _JSON_LD_RE.findall(page):
        try:
            payload = json.loads(raw.strip())
        except ValueError:
            continue
        stack = payload if isinstance(payload, list) else [payload]
        for item in stack:
            if not isinstance(item, dict):
                continue
            if isinstance(item.get("@graph"), list):
                stack.extend(part for part in item["@graph"] if isinstance(part, dict))
            entries.append(item)
    return entries


def _job_posting(entries: list[dict[str, Any]]) -> dict[str, Any] | None:
    for entry in entries:
        kind = entry.get("@type")
        kinds = kind if isinstance(kind, list) else [kind]
        if any(str(item).lower() == "jobposting" for item in kinds if item):
            return entry
    return None


def _address_location(posting: dict[str, Any]) -> str | None:
    location = posting.get("jobLocation")
    candidates = location if isinstance(location, list) else [location]
    for item in candidates:
        if not isinstance(item, dict):
            continue
        address = item.get("address")
        if not isinstance(address, dict):
            continue
        city = address.get("addressLocality")
        region = address.get("addressRegion")
        country = address.get("addressCountry")
        parts = [str(part).strip() for part in (city, region) if part]
        if parts:
            return _clean(", ".join(parts), MAX_LOCATION_CHARS)
        if country:
            return _clean(str(country), MAX_LOCATION_CHARS)
    return None


def extract_listing(page: str) -> dict[str, Any]:
    """Titolo, azienda, località e descrizione da una pagina già scaricata."""
    entries = _json_ld(page)
    posting = _job_posting(entries) or {}
    meta = _meta(page)

    title = _clean(str(posting.get("title") or ""), MAX_TITLE_CHARS)
    if not title:
        title = _clean(meta.get("og:title"), MAX_TITLE_CHARS)
    if not title:
        h1 = _H1_RE.search(page)
        if h1:
            title = _clean(page_text(h1.group(1)), MAX_TITLE_CHARS)
    if not title:
        tag = _TITLE_TAG_RE.search(page)
        if tag:
            title = _clean(page_text(tag.group(1)), MAX_TITLE_CHARS)

    organisation = posting.get("hiringOrganization")
    company = ""
    if isinstance(organisation, dict):
        company = _clean(str(organisation.get("name") or ""), MAX_COMPANY_CHARS)
    elif isinstance(organisation, str):
        company = _clean(organisation, MAX_COMPANY_CHARS)
    if not company:
        company = _clean(meta.get("og:site_name"), MAX_COMPANY_CHARS)

    location = _address_location(posting) or ""
    if not location:
        hint = meta.get("og:locality") or meta.get("place:location:locality")
        if hint:
            location = _clean(hint, MAX_LOCATION_CHARS)

    # Se il JSON-LD espone la descrizione è quella dell'annuncio: il testo della
    # pagina intera (menu, cookie banner, altri annunci) è solo il fallback.
    raw_description = str(posting.get("description") or "").strip()
    description = page_text(raw_description) if raw_description else ""
    if not description:
        description = page_text(page)
    description = _clean(description, MAX_DESCRIPTION_CHARS)

    if not location:
        match = _LOCALITY_RE.search(f"{title} {description[:2000]}")
        if match:
            location = match.group(0).capitalize()

    return {
        "title": title,
        "company": company or None,
        "location": location or None,
        "description": description,
    }


def fetch_listing(url: str) -> dict[str, Any]:
    """Scarica ``url`` in sicurezza e restituisce l'annuncio normalizzato."""
    normalised = normalise_url(url)
    try:
        final_url, page = read_public_page(normalised)
    except ContactLookupError as exc:
        raise ManualJobError(
            "Non riesco a leggere la pagina dell'annuncio. Incolla il testo dell'annuncio."
        ) from exc

    listing = extract_listing(page)
    if len(listing["description"]) < MIN_TEXT_CHARS and not listing["title"]:
        raise ManualJobError(
            "La pagina non contiene il testo dell'annuncio (probabile accesso riservato). "
            "Incolla il testo dell'annuncio."
        )
    if not listing["title"]:
        raise ManualJobError(
            "Non riesco a riconoscere il titolo dell'annuncio. Incolla il testo dell'annuncio."
        )
    listing["url"] = normalise_url(final_url)
    logger.info(
        "manual_job_read",
        extra={"chars": len(listing["description"]), "host": urlsplit(final_url).hostname},
    )
    return listing
