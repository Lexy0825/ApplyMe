"""Authentication request and session models."""

from __future__ import annotations

import re
import time
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalize_email(value: str) -> str:
    email = (value or "").strip().lower()
    if not _EMAIL_RE.match(email):
        raise ValueError("Inserisci un indirizzo email valido.")
    return email


class CaptchaChallenge(BaseModel):
    token: str
    question: str
    expires_at: datetime


class SignupRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=120)
    marketing_consent: bool = False
    cookie_consent: bool
    # Acceptance of Terms + Privacy is mandatory; the version identifies which
    # published documents the user agreed to.
    terms_accepted: bool = False
    terms_version: str = Field(default="", max_length=40)
    captcha_token: str = Field(min_length=8, max_length=8192)
    captcha_answer: str = Field(min_length=1, max_length=16)

    @model_validator(mode="after")
    def validate_terms(self) -> SignupRequest:
        if not self.terms_accepted:
            raise ValueError("Devi accettare i Termini e l'Informativa privacy.")
        self.terms_version = self.terms_version.strip()
        if not self.terms_version:
            raise ValueError("Versione dei documenti mancante.")
        return self

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        name = " ".join(value.split())
        if len(name) < 2:
            raise ValueError("Inserisci il tuo nome.")
        return name


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_email(value)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=8192)


class SignupPendingOut(BaseModel):
    status: Literal["pending_confirmation"] = "pending_confirmation"
    email: str
    pending_token: str
    confirmation_required: bool = True
    email_sent: bool = True
    message: str


class ConfirmRequest(BaseModel):
    """Consume either a Supabase redirect hash or a token_hash query value."""

    pending_token: str | None = Field(default=None, max_length=16384)
    token_hash: str | None = Field(default=None, max_length=8192)
    type: Literal["signup", "email"] = "signup"
    access_token: str | None = Field(default=None, max_length=8192)
    refresh_token: str | None = Field(default=None, max_length=8192)
    expires_at: int | None = None
    expires_in: int | None = None

    @model_validator(mode="after")
    def validate_credentials(self) -> ConfirmRequest:
        if self.token_hash:
            return self
        if self.access_token and self.refresh_token:
            return self
        raise ValueError("Serve un token di conferma Supabase valido.")


class ResendConfirmationRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    pending_token: str | None = Field(default=None, max_length=16384)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_email(value)


class ResendConfirmationOut(BaseModel):
    sent: bool
    message: str


class AuthUserOut(BaseModel):
    id: str
    email: str | None = None
    full_name: str | None = None
    marketing_consent: bool = False


class AuthSessionOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    expires_at: int
    user: AuthUserOut


def session_from_supabase(payload: dict[str, Any]) -> AuthSessionOut:
    user = payload.get("user") or {}
    metadata = user.get("user_metadata") or {}
    access_token = str(payload.get("access_token") or "")
    refresh_token = str(payload.get("refresh_token") or "")
    if not access_token or not refresh_token:
        raise ValueError("Supabase returned an incomplete session")
    expires_in = int(payload.get("expires_in") or 3600)
    expires_at = int(payload.get("expires_at") or (time.time() + expires_in))
    return AuthSessionOut(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
        expires_at=expires_at,
        user=AuthUserOut(
            id=str(user.get("id") or ""),
            email=user.get("email"),
            full_name=metadata.get("full_name"),
            marketing_consent=bool(metadata.get("marketing_consent")),
        ),
    )
