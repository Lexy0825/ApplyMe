"""Supabase JWT verification.

The only trusted source of a user identity is a token verified here. Handlers
never accept a ``user_id`` from the request body.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import jwt

from app.config import Settings
from app.core import errors
from app.logging import get_logger

logger = get_logger("security")

AUTHENTICATED_ROLE = "authenticated"
# Supabase signs access tokens with asymmetric keys. HS256 is only accepted when
# an explicit shared secret is configured, and never for a token that chooses an
# arbitrary algorithm from its own header.
ALLOWED_ASYMMETRIC_ALGORITHMS = frozenset({"RS256", "ES256", "EdDSA"})


@dataclass(frozen=True, slots=True)
class UserContext:
    """The verified caller."""

    user_id: UUID
    token: str
    email: str | None = None
    role: str | None = None
    claims: dict[str, Any] = field(default_factory=dict)

    @property
    def is_service(self) -> bool:
        return self.role in {"service_role", "supabase_admin"}


def extract_bearer(header_value: str | None) -> str:
    if not header_value:
        return ""
    value = header_value.strip()
    if value.lower().startswith("bearer "):
        return value[7:].strip()
    return value


class TokenVerifier:
    """Verifies Supabase access tokens (JWKS with HS256 fallback)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._secret = settings.supabase_jwt_secret or ""
        self._issuer = settings.supabase_issuer or ""
        self._jwks_url = settings.jwks_url
        self._jwk_client: Any = None
        self._lock = threading.Lock()

    @property
    def _configured(self) -> bool:
        return bool(self._jwks_url or self._secret)

    def _jwk_client_or_none(self) -> Any:
        if self._jwk_client is None:
            with self._lock:
                if self._jwk_client is None:
                    from jwt import PyJWKClient

                    self._jwk_client = PyJWKClient(
                        self._jwks_url,
                        cache_keys=True,
                        lifespan=300,
                        timeout=10,
                    )
        return self._jwk_client

    def verify(self, token: str) -> UserContext:
        token = extract_bearer(token)
        if not token:
            raise errors.unauthorized("Missing bearer token.")
        if not self._configured:
            raise errors.ApiError(
                503,
                errors.PROVIDER_NOT_CONFIGURED,
                "Authentication is not configured: set SUPABASE_URL (JWKS) or SUPABASE_JWT_SECRET.",
            )

        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            logger.warning("jwt_header_invalid", extra={"reason": str(exc)})
            raise errors.unauthorized("Malformed token header.") from exc

        algorithm = str(header.get("alg") or "")
        if not algorithm:
            raise errors.unauthorized("Token has no algorithm.")
        if algorithm != "HS256" and algorithm not in ALLOWED_ASYMMETRIC_ALGORITHMS:
            logger.warning("jwt_algorithm_rejected", extra={"algorithm": algorithm})
            raise errors.unauthorized("Unsupported token algorithm.")
        if algorithm == "HS256" and not self._secret:
            raise errors.ApiError(
                503,
                errors.PROVIDER_NOT_CONFIGURED,
                "HS256 tokens require SUPABASE_JWT_SECRET.",
            )

        decode_kwargs: dict[str, Any] = {
            "algorithms": [algorithm],
            "audience": AUTHENTICATED_ROLE,
            "leeway": 10,
            "options": {"require": ["sub", "exp", "aud"]},
        }
        if self._issuer:
            decode_kwargs["issuer"] = self._issuer

        try:
            if algorithm == "HS256" and self._secret:
                claims = jwt.decode(token, self._secret, **decode_kwargs)
            else:
                if not self._jwks_url:
                    raise errors.ApiError(
                        503,
                        errors.PROVIDER_NOT_CONFIGURED,
                        "Token is signed asymmetrically but no Supabase project URL is configured.",
                    )
                signing_key = self._jwk_client_or_none().get_signing_key_from_jwt(token)
                claims = jwt.decode(token, signing_key.key, **decode_kwargs)
        except errors.ApiError:
            raise
        except jwt.ExpiredSignatureError as exc:
            raise errors.unauthorized("Token expired.") from exc
        except jwt.PyJWTError as exc:
            logger.warning("jwt_invalid", extra={"reason": str(exc)})
            raise errors.unauthorized("Invalid token.") from exc

        raw_sub = claims.get("sub")
        try:
            user_id = UUID(str(raw_sub))
        except (TypeError, ValueError) as exc:
            raise errors.unauthorized("Token subject is not a user id.") from exc

        return UserContext(
            user_id=user_id,
            token=token,
            email=claims.get("email"),
            role=claims.get("role"),
            claims=claims,
        )
