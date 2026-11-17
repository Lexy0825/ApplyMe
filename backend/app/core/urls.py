"""Strict validation for user-supplied external URLs.

Only absolute http(s) URLs without embedded credentials are accepted. The
function is intentionally conservative: profile links are rendered as anchors,
so a scheme such as ``javascript:`` must never reach the frontend.
"""

from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit

MAX_URL_LENGTH = 2048
_ALLOWED_SCHEMES = {"http", "https"}


def normalize_external_url(value: str, *, max_length: int = MAX_URL_LENGTH) -> str:
    if not isinstance(value, str):
        raise ValueError("Il link deve essere una stringa.")
    raw = value.strip()
    if not raw or len(raw) > max_length:
        raise ValueError("Il link è vuoto o troppo lungo.")
    if any(character.isspace() or ord(character) < 32 for character in raw):
        raise ValueError("Il link contiene caratteri non validi.")

    parts = urlsplit(raw)
    scheme = parts.scheme.lower()
    if scheme not in _ALLOWED_SCHEMES:
        raise ValueError("Sono ammessi solo link http o https.")
    if not parts.hostname:
        raise ValueError("Il link non contiene un dominio valido.")
    if parts.username or parts.password:
        raise ValueError("Il link non può contenere credenziali.")
    try:
        parts.port  # noqa: B018 - access validates the port
    except ValueError as exc:
        raise ValueError("Il link contiene una porta non valida.") from exc

    return urlunsplit(
        (scheme, parts.netloc, parts.path or "/", parts.query, parts.fragment)
    )
