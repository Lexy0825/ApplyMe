"""Normalisation: dedup keys and salary parsing.

The dedup key is stable across sources so the same opening found on two boards
is stored once, while each fetch still produces its own immutable snapshot.
"""

from __future__ import annotations

import hashlib
import html
import re
import unicodedata
from datetime import UTC, datetime
from typing import Any

from app.core.time import to_iso
from app.sources.base import RawListing

_AMOUNT = re.compile(r"(\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d+)?)\s*([kK])?")
_TAGS = re.compile(r"<[^>]+>")
_CURRENCY_SYMBOLS = {"€": "EUR", "$": "USD", "£": "GBP"}


def normalize_text(value: str | None) -> str:
    if not value:
        return ""
    decomposed = unicodedata.normalize("NFKD", value)
    stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", stripped).strip().lower()


def plain_text(value: object) -> str:
    """Testo leggibile da un campo che arriva con HTML o entità (`&hellip;`).

    Le fonti JSON non sono coerenti: alcune mandano testo semplice, altre
    un frammento HTML, altre ancora entità non decodificate che finirebbero
    stampate così come sono nell'annuncio.
    """
    if not isinstance(value, str):
        return ""
    text = re.sub(r"\s+", " ", _TAGS.sub(" ", html.unescape(value))).strip()
    return re.sub(r"\s+([.,;:!?])", r"\1", text)


def dedup_key(listing: RawListing) -> str:
    basis = "|".join(
        [
            normalize_text(listing.title),
            normalize_text(listing.company),
            normalize_text(listing.location),
        ]
    )
    return hashlib.sha256(basis.encode()).hexdigest()


def _to_number(raw: str, thousand: str | None) -> float:
    cleaned = raw.replace(" ", "")
    # A single separator followed by 1-2 digits is a decimal point, whatever the
    # suffix: "3.5k" is 3500 and not 35000.
    if cleaned.count(",") == 1 and len(cleaned.split(",")[-1]) <= 2:
        cleaned = cleaned.replace(",", ".")
    elif cleaned.count(".") == 1 and len(cleaned.split(".")[-1]) <= 2:
        pass
    elif thousand:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    else:
        cleaned = cleaned.replace(".", "").replace(",", "")
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def parse_date(value: object) -> datetime | None:
    """Data ISO di una fonte, sempre in UTC; ``None`` se non è una data.

    Le fonti alternano ``Z``, offset espliciti e stringhe senza fuso: una data
    senza fuso viene letta come UTC, mai come ora locale del server.
    """
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def parse_number(value: object) -> float | None:
    """Numero da un campo JSON che può arrivare stringa, vuoto o assente."""
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


def parse_salary(text: str | None) -> dict[str, Any]:
    """Parse a free-text salary into a range, or return empty fields."""
    result: dict[str, Any] = {
        "salary_min": None,
        "salary_max": None,
        "salary_currency": None,
        "salary_period": None,
    }
    if not text:
        return result

    currency = None
    for symbol, code in _CURRENCY_SYMBOLS.items():
        if symbol in text:
            currency = code
            break
    if currency is None:
        for code in ("EUR", "USD", "GBP", "CHF"):
            if re.search(rf"\b{code}\b", text, re.IGNORECASE):
                currency = code
                break
    result["salary_currency"] = currency

    lowered = text.lower()
    per_hour = any(token in lowered for token in ("/h", "hour", "ora", "hourly"))
    per_month = any(token in lowered for token in ("month", "mese", "mensile"))
    result["salary_period"] = "hour" if per_hour else "month" if per_month else "year"

    amounts: list[float] = []
    for match in _AMOUNT.finditer(text):
        value = _to_number(match.group(1), match.group(2))
        if value <= 0:
            continue
        if match.group(2):
            value *= 1000
        amounts.append(value)
    if not amounts:
        return result

    amounts = sorted(amounts)
    result["salary_min"] = amounts[0]
    result["salary_max"] = amounts[-1] if len(amounts) > 1 else None
    return result


def listing_to_row(listing: RawListing) -> dict[str, Any]:
    """Map a raw listing to the ``jobs`` table shape."""
    return {
        "source_id": listing.source_id,
        "external_id": listing.external_id,
        "dedup_key": dedup_key(listing),
        "title": listing.title[:400],
        "company": (listing.company or None),
        "location": (listing.location or None),
        "remote": listing.remote,
        "url": listing.url,
        "description": listing.description,
        "salary_min": listing.salary_min,
        "salary_max": listing.salary_max,
        "salary_currency": listing.salary_currency,
        "salary_period": listing.salary_period,
        # Never mix cached estimates with the listing's own stated values.
        "salary_is_estimate": False,
        "posted_at": to_iso(listing.posted_at) if listing.posted_at else None,
        "is_active": True,
    }
