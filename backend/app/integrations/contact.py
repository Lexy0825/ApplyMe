"""Recapiti di candidatura estratti dalla pagina originale dell'annuncio.

Le fonti espongono solo il link all'annuncio: l'indirizzo a cui inviare la
candidatura — o il form del sistema di recruiting — sta nella pagina, quasi
sempre in un ``mailto:`` o nel testo. L'estrazione è best-effort e non deve mai
diventare una SSRF: si scarica una sola pagina pubblica http(s), si rifiutano
host privati e loopback, si seguono al massimo tre redirect ri-validati e si
limita dimensione e tempo.
"""

from __future__ import annotations

import html
import ipaddress
import re
import socket
import threading
import time
from typing import Any
from urllib.parse import unquote, urljoin, urlparse

import httpx

from app.logging import get_logger

logger = get_logger("contact")

MAX_BYTES = 1_500_000
TIMEOUT_SECONDS = 8.0
MAX_REDIRECTS = 2
# Only web ports: a job page never needs 22, 5432 or an internal admin port.
_ALLOWED_PORTS = {None, 80, 443}
_PRIVATE_SUFFIXES = (".local", ".internal", ".localhost", ".home.arpa", ".lan", ".intranet")
CACHE_TTL_SECONDS = 900
CACHE_MAX_ENTRIES = 256
_USER_AGENT = "ApplyMe/0.1 (+https://applyme.example; lettura annuncio)"

_MAILTO_RE = re.compile(r"""href\s*=\s*["']?\s*mailto:([^"'>\s]+)""", re.I)
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{1,190}\.[A-Za-z]{2,24}")
_TAGS_RE = re.compile(r"<[^>]+>")
_SCRIPT_RE = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.I | re.S)
_ANCHOR_RE = re.compile(r"""<a\b[^>]*href\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>""", re.I | re.S)
_REGION_RE = re.compile(r"<(article|main)\b[^>]*>(.*?)</\1>", re.I | re.S)
_CHROME_RE = re.compile(r"<(header|footer|nav|aside)\b[^>]*>.*?</\1>", re.I | re.S)
_OBFUSCATED_RE = re.compile(
    r"([A-Za-z0-9._%+\-]{1,64})\s*[\(\[]\s*(?:at|chiocciola)\s*[\)\]]\s*"
    r"([A-Za-z0-9\-]{1,120})\s*[\(\[]\s*(?:dot|punto)\s*[\)\]]\s*([A-Za-z]{2,24})",
    re.I,
)

# Caselle che non ricevono candidature: sono assistenza, legale o no-reply.
_BLOCKED_LOCAL_PARTS = {
    "noreply",
    "no-reply",
    "donotreply",
    "do-not-reply",
    "notifications",
    "notification",
    "support",
    "privacy",
    "abuse",
    "legal",
    "press",
    "unsubscribe",
    "postmaster",
    "webmaster",
    "dpo",
    "gdpr",
    "help",
}
# Domini che ospitano la bacheca o servizi tecnici, non l'azienda che assume.
_BLOCKED_DOMAINS = {
    "example.com",
    "example.org",
    "example.net",
    "schema.org",
    "w3.org",
    "sentry.io",
    "sentry-next.wixpress.com",
    "wixpress.com",
    "gstatic.com",
    "remotive.com",
    "jobicy.com",
    "jooble.org",
    "careerjet.net",
    "careerjet.it",
    "adzuna.com",
    "adzuna.it",
    "arbeitnow.com",
}
_ATS_HOSTS = (
    "greenhouse.io",
    "lever.co",
    "workable.com",
    "teamtailor.com",
    "smartrecruiters.com",
    "recruitee.com",
    "breezy.hr",
    "ashbyhq.com",
    "jobvite.com",
    "icims.com",
    "taleo.net",
    "successfactors.com",
    "bamboohr.com",
    "personio.de",
    "join.com",
    "homerun.co",
    "pinpoint.dev",
    "applytojob.com",
)
_APPLY_HINTS = (
    "candidat",
    "apply",
    "invia la candidatura",
    "invia candidatura",
    "send application",
    "iscriviti",
)


class ContactLookupError(Exception):
    """La pagina non è scaricabile in sicurezza (host non pubblico, URL invalido)."""


def _is_public_host(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, None)
    except (socket.gaierror, UnicodeError):
        return False
    addresses = {info[4][0] for info in infos if info[4]}
    if not addresses:
        return False
    for raw in addresses:
        try:
            address = ipaddress.ip_address(raw.split("%", 1)[0])
        except ValueError:
            return False
        if not address.is_global or address.is_multicast:
            return False
    return True


def _checked_host(url: str) -> str:
    """Validate scheme, credentials, port and host before any socket is opened."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ContactLookupError("URL non valido")
    if parsed.username or parsed.password:
        raise ContactLookupError("URL con credenziali")
    hostname = parsed.hostname.lower()
    if hostname.endswith(_PRIVATE_SUFFIXES) or hostname == "localhost":
        raise ContactLookupError("host non pubblico")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ContactLookupError("porta non valida") from exc
    if port not in _ALLOWED_PORTS:
        raise ContactLookupError("porta non consentita")
    # An IP literal is checked directly: resolving it would let a DNS answer
    # decide whether a private address is public.
    try:
        literal = ipaddress.ip_address(hostname)
    except ValueError:
        literal = None
    if literal is not None:
        if not literal.is_global or literal.is_multicast or literal.is_reserved:
            raise ContactLookupError("host non pubblico")
        return url
    if not _is_public_host(hostname):
        raise ContactLookupError("host non pubblico")
    return url


def _read_page(url: str) -> tuple[str, str]:
    """Scarica una pagina pubblica e restituisce (url finale, testo)."""
    current = url
    for _ in range(MAX_REDIRECTS + 1):
        current = _checked_host(current)
        # trust_env=False: a proxy from the environment must not route a public
        # URL to an internal host.
        with httpx.Client(
            timeout=TIMEOUT_SECONDS, follow_redirects=False, trust_env=False
        ) as client:
            with client.stream(
                "GET",
                current,
                headers={"User-Agent": _USER_AGENT, "Accept": "text/html,*/*;q=0.8"},
            ) as response:
                if response.is_redirect:
                    location = response.headers.get("location") or ""
                    if not location:
                        raise ContactLookupError("redirect senza destinazione")
                    current = urljoin(current, location)
                    continue
                if response.status_code >= 400:
                    raise ContactLookupError(f"pagina non disponibile ({response.status_code})")
                content_type = (response.headers.get("content-type") or "").lower()
                if content_type and "html" not in content_type and "text" not in content_type:
                    raise ContactLookupError("la pagina non è testo")
                chunks: list[bytes] = []
                size = 0
                for chunk in response.iter_bytes():
                    chunks.append(chunk)
                    size += len(chunk)
                    if size >= MAX_BYTES:
                        break
                body = b"".join(chunks).decode(response.encoding or "utf-8", "replace")
                return str(response.url), body
    raise ContactLookupError("troppi redirect")


def read_public_page(url: str) -> tuple[str, str]:
    """Punto d'ingresso pubblico per scaricare una pagina in sicurezza."""
    return _read_page(url)


def page_text(markup: str) -> str:
    """Testo leggibile da un frammento HTML (entità risolte, spazi compattati)."""
    return _page_text(markup)


def _content(page: str) -> str:
    """Testo utile: il corpo dell'annuncio, non header e footer del portale.

    Senza questo ritaglio l'indirizzo di assistenza del sito che ospita
    l'annuncio finisce tra i candidati, ed è quasi sempre quello sbagliato.
    """
    regions = [match.group(2) for match in _REGION_RE.finditer(page)]
    if regions:
        return max(regions, key=len)
    return _CHROME_RE.sub(" ", page)


def _page_text(page: str) -> str:
    without_scripts = _SCRIPT_RE.sub(" ", page)
    return re.sub(r"\s+", " ", html.unescape(_TAGS_RE.sub(" ", without_scripts)))


def _normalise_email(raw: str) -> str | None:
    candidate = unquote(raw).strip().strip(".,;:<>()[]'\"")
    if not candidate or candidate.count("@") != 1:
        return None
    local, _, domain = candidate.partition("@")
    local = local.strip().lower()
    domain = domain.strip().strip(".").lower()
    if not local or not domain or "." not in domain:
        return None
    if local in _BLOCKED_LOCAL_PARTS:
        return None
    if any(domain == blocked or domain.endswith(f".{blocked}") for blocked in _BLOCKED_DOMAINS):
        return None
    return f"{local}@{domain}"


def _emails_from_mailto(page: str) -> list[str]:
    found: list[str] = []
    for raw in _MAILTO_RE.findall(page):
        address_part = html.unescape(raw).split("?", 1)[0]
        for piece in re.split(r"[,;]", address_part):
            address = _normalise_email(piece)
            if address:
                found.append(address)
    return found


def _apply_links(page: str, page_url: str) -> list[str]:
    links: list[str] = []
    for href, inner in _ANCHOR_RE.findall(page):
        url = urljoin(page_url, html.unescape(href).strip())
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            continue
        host = parsed.hostname.lower()
        label = _page_text(inner).lower()
        if any(host == ats or host.endswith(f".{ats}") for ats in _ATS_HOSTS) or any(
            hint in label for hint in _APPLY_HINTS
        ):
            links.append(url)
    return links


def extract_contact_from_html(page: str, *, page_url: str) -> dict[str, Any]:
    """Estrae email e link di candidatura da una pagina già scaricata."""
    emails: list[str] = []

    def add(addresses: list[str]) -> None:
        for address in addresses:
            if address not in emails:
                emails.append(address)

    region = _content(page)
    add(_emails_from_mailto(region))
    mailto_count = len(emails)

    text = _page_text(region)
    obfuscated = [
        _normalise_email(f"{local}@{domain}.{tld}")
        for local, domain, tld in _OBFUSCATED_RE.findall(text)
    ]
    add([address for address in obfuscated if address])
    obfuscated_count = len(emails) - mailto_count

    # Il testo libero è rumoroso: gli indirizzi delle bacheche e delle caselle
    # tecniche sono già esclusi da ``_normalise_email``, e ne bastano tre.
    for match in _EMAIL_RE.findall(text):
        address = _normalise_email(match)
        if address and address not in emails:
            emails.append(address)

    base = page_url.rstrip("/")
    apply_links = [url for url in _apply_links(page, page_url) if url.rstrip("/") != base]

    if emails:
        method, source = "email", "mailto" if mailto_count else "text"
        notice = (
            "Email trovata nel link mailto dell'annuncio."
            if mailto_count
            else "Email trovata nel testo dell'annuncio."
            if obfuscated_count
            else "Email trovata nella pagina dell'annuncio."
        )
    elif apply_links:
        method, source = "form", "ats-link"
        notice = "L'annuncio non riporta un'email: la candidatura si invia dal sito."
    else:
        method, source = "unknown", "none"
        notice = "La pagina non riporta un'email di candidatura."

    return {
        "emails": emails[:3],
        "applyUrl": apply_links[0] if apply_links else None,
        "method": method,
        "source": source,
        "sourceUrl": page_url,
        "notice": notice,
    }


_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_CACHE_LOCK = threading.Lock()


def _cached(url: str) -> dict[str, Any] | None:
    with _CACHE_LOCK:
        entry = _CACHE.get(url)
    if not entry:
        return None
    saved_at, value = entry
    if time.monotonic() - saved_at > CACHE_TTL_SECONDS:
        with _CACHE_LOCK:
            _CACHE.pop(url, None)
        return None
    return value


def _store(url: str, value: dict[str, Any]) -> None:
    with _CACHE_LOCK:
        if len(_CACHE) >= CACHE_MAX_ENTRIES:
            _CACHE.pop(next(iter(_CACHE)), None)
        _CACHE[url] = (time.monotonic(), value)


def contact_for_url(url: str | None) -> dict[str, Any]:
    """Recapito per un annuncio; non solleva mai, degrada a ``unknown``."""
    if not url:
        return {
            "emails": [],
            "applyUrl": None,
            "method": "unknown",
            "source": "none",
            "sourceUrl": None,
            "notice": "Questo annuncio non ha un link alla pagina originale.",
        }
    cached = _cached(url)
    if cached is not None:
        return cached
    try:
        final_url, page = _read_page(url)
        result = extract_contact_from_html(page, page_url=final_url)
    except ContactLookupError as exc:
        logger.info("contact_lookup_skipped", extra={"reason": str(exc)[:80]})
        result = {
            "emails": [],
            "applyUrl": None,
            "method": "unknown",
            "source": "none",
            "sourceUrl": url,
            "notice": "Non è stato possibile leggere la pagina: inserisci l'email a mano.",
        }
    except (httpx.HTTPError, UnicodeError, ValueError) as exc:
        logger.warning("contact_lookup_failed", extra={"reason": exc.__class__.__name__})
        result = {
            "emails": [],
            "applyUrl": None,
            "method": "unknown",
            "source": "none",
            "sourceUrl": url,
            "notice": "Non è stato possibile leggere la pagina: inserisci l'email a mano.",
        }
    _store(url, result)
    return result
