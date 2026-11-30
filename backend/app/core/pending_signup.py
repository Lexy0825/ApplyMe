"""Signed, stateless carrier for consents expressed before email confirmation.

The account must not receive consent metadata at sign-up time: Supabase creates
it unconfirmed, and only the confirmation callback may persist the preferences.
Until then the signed token below carries the user's expressed intent through
the confirmation email and back to the backend.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from typing import Any

from app.config import Settings
from app.core import errors

PENDING_PURPOSE = "applyme_signup_consents"


class PendingSignupError(ValueError):
    """The pending-consent token is malformed, expired or has a bad signature."""


@dataclass(frozen=True, slots=True)
class PendingSignup:
    email: str
    full_name: str
    cookie_consent: bool
    marketing_consent: bool
    terms_version: str
    issued_at: int
    expires_at: int


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _secret(settings: Settings) -> bytes:
    value = (
        settings.auth_pending_secret
        or settings.captcha_secret
        or settings.supabase_service_role_key
        or ""
    ).strip()
    if not value:
        raise errors.ApiError(
            503,
            errors.PROVIDER_NOT_CONFIGURED,
            "La conferma email non è configurata. Imposta AUTH_PENDING_SECRET.",
        )
    return value.encode("utf-8")


def issue_pending_signup(
    settings: Settings,
    *,
    email: str,
    full_name: str,
    cookie_consent: bool,
    marketing_consent: bool,
    terms_version: str = "",
    ttl_seconds: int | None = None,
) -> str:
    now = int(time.time())
    payload = json.dumps(
        {
            "purpose": PENDING_PURPOSE,
            "email": email.strip().lower(),
            "full_name": full_name,
            "cookie_consent": bool(cookie_consent),
            "marketing_consent": bool(marketing_consent),
            "terms_version": (terms_version or "").strip(),
            "iat": now,
            "exp": now + (ttl_seconds or settings.auth_pending_ttl_seconds),
        },
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    signature = hmac.new(_secret(settings), payload, hashlib.sha256).digest()
    return f"{_b64encode(payload)}.{_b64encode(signature)}"


def read_pending_signup(settings: Settings, token: str) -> PendingSignup:
    try:
        encoded_payload, encoded_signature = (token or "").split(".", 1)
        payload = _b64decode(encoded_payload)
        signature = _b64decode(encoded_signature)
        expected = hmac.new(_secret(settings), payload, hashlib.sha256).digest()
        if not hmac.compare_digest(signature, expected):
            raise PendingSignupError("signature")
        data: dict[str, Any] = json.loads(payload)
        if data.get("purpose") != PENDING_PURPOSE:
            raise PendingSignupError("purpose")
        expires_at = int(data["exp"])
        if int(time.time()) >= expires_at:
            raise PendingSignupError("expired")
        email = str(data["email"]).strip().lower()
        full_name = str(data["full_name"]).strip()
        if not email or not full_name:
            raise PendingSignupError("missing_fields")
        return PendingSignup(
            email=email,
            full_name=full_name,
            cookie_consent=bool(data["cookie_consent"]),
            marketing_consent=bool(data["marketing_consent"]),
            terms_version=str(data.get("terms_version") or ""),
            issued_at=int(data["iat"]),
            expires_at=expires_at,
        )
    except errors.ApiError:
        raise
    except (PendingSignupError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise PendingSignupError("invalid") from exc
