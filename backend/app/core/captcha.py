"""Small, stateless CAPTCHA used by the public sign-up endpoint.

This is a local arithmetic challenge, not a replacement for a production
bot-defense provider. The challenge is signed with a server-side secret so the
client cannot forge an arbitrary answer; the answer itself is intentionally
simple because the goal here is a usable local sign-up flow.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from datetime import UTC, datetime
from typing import Any

from app.config import Settings
from app.core import errors

CAPTCHA_TTL_SECONDS = 10 * 60


class CaptchaError(ValueError):
    """The challenge is malformed, expired or has the wrong answer."""


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _answer_digest(secret: bytes, nonce: str, answer: int) -> str:
    return hmac.new(secret, f"{nonce}:{answer}".encode(), hashlib.sha256).hexdigest()


def _secret(settings: Settings) -> bytes:
    value = (settings.captcha_secret or settings.supabase_service_role_key or "").strip()
    if not value:
        raise errors.ApiError(
            503,
            errors.PROVIDER_NOT_CONFIGURED,
            "CAPTCHA is not configured. Set CAPTCHA_SECRET or SUPABASE_SERVICE_ROLE_KEY.",
        )
    return value.encode("utf-8")


def issue_captcha(settings: Settings, *, ttl_seconds: int | None = None) -> dict[str, Any]:
    """Return a signed challenge and its visible arithmetic question."""
    left = secrets.randbelow(8) + 2
    right = secrets.randbelow(8) + 2
    expires_at = int(time.time()) + (ttl_seconds or settings.captcha_ttl_seconds)
    nonce = secrets.token_urlsafe(16)
    secret = _secret(settings)
    payload = json.dumps(
        {
            "nonce": nonce,
            "answer_hash": _answer_digest(secret, nonce, left + right),
            "exp": expires_at,
        },
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    signature = hmac.new(secret, payload, hashlib.sha256).digest()
    return {
        "token": f"{_b64encode(payload)}.{_b64encode(signature)}",
        "question": f"Quanto fa {left} + {right}?",
        "expires_at": datetime.fromtimestamp(expires_at, tz=UTC),
    }


def verify_captcha(settings: Settings, token: str, answer: str) -> None:
    """Validate the signed token and the user's answer.

    Raises ``errors.ApiError`` with the stable ``captcha_invalid`` code on a
    malformed, expired or incorrect challenge.
    """
    invalid = errors.ApiError(
        400,
        errors.CAPTCHA_INVALID,
        "Il CAPTCHA non è valido o è scaduto. Riprova.",
    )
    try:
        encoded_payload, encoded_signature = (token or "").split(".", 1)
        payload = _b64decode(encoded_payload)
        signature = _b64decode(encoded_signature)
        expected = hmac.new(_secret(settings), payload, hashlib.sha256).digest()
        if not hmac.compare_digest(signature, expected):
            raise CaptchaError("signature")
        data = json.loads(payload)
        expires_at = int(data["exp"])
        nonce = str(data["nonce"])
        expected_hash = str(data["answer_hash"])
        if int(time.time()) >= expires_at:
            raise CaptchaError("expired")
        try:
            candidate = int(str(answer).strip())
        except ValueError as exc:
            raise CaptchaError("answer") from exc
        candidate_hash = _answer_digest(_secret(settings), nonce, candidate)
        if not hmac.compare_digest(candidate_hash, expected_hash):
            raise CaptchaError("answer")
    except errors.ApiError:
        raise
    except (CaptchaError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise invalid from exc
