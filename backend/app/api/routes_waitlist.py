"""Public waitlist: one email, explicit consent, no account.

The endpoint is unauthenticated, so it carries its own defences: a per-IP and a
per-email sliding window, a strict payload, and a table that stores nothing
beyond the email, the consent, the accepted terms version and the timestamp.
"""

from __future__ import annotations

import hashlib
import re
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field, field_validator

from app.api.deps import service_client, settings_dep
from app.core import errors
from app.core.time import to_iso, utcnow

router = APIRouter(prefix="/waitlist", tags=["waitlist"])

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{1,190}\.[A-Za-z]{2,24}$")


class WaitlistIn(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    consent: bool
    terms_version: str = Field(min_length=1, max_length=40)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        candidate = (value or "").strip().lower()
        if not _EMAIL_RE.match(candidate):
            raise ValueError("Inserisci un indirizzo email valido.")
        return candidate

    @field_validator("consent")
    @classmethod
    def _consent(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Il consenso è obbligatorio per iscriversi alla lista.")
        return value


def _limited(request: Request, name: str, key: str) -> None:
    limiter = getattr(request.app.state, name, None)
    if limiter is None:
        return
    retry_after = limiter.hit(key)
    if retry_after is not None:
        raise errors.ApiError(
            429,
            errors.RATE_LIMITED,
            "Troppe iscrizioni da questo indirizzo. Riprova più tardi.",
            details={"retry_after_seconds": retry_after},
        )


@router.post(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Join the beta waitlist",
)
def join_waitlist(
    payload: WaitlistIn,
    request: Request,
    service: Annotated[Any, Depends(service_client)],
    settings: Annotated[Any, Depends(settings_dep)],
) -> Response:
    _limited(request, "waitlist_ip_limiter", request.client.host if request.client else "unknown")
    # The email itself is not a good limiter key (it ends up in memory dumps):
    # a digest is enough to count attempts per address.
    _limited(
        request,
        "waitlist_email_limiter",
        hashlib.sha256(payload.email.encode("utf-8")).hexdigest(),
    )

    existing = (
        service.table("waitlist")
        .select("id")
        .eq("email", payload.email)
        .limit(1)
        .execute()
        .data
        or []
    )
    if existing:
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    try:
        service.table("waitlist").insert(
            {
                "email": payload.email,
                "consent": True,
                "terms_version": payload.terms_version,
                "source": "waitlist",
                "created_at": to_iso(utcnow()),
            }
        ).execute()
    except Exception as exc:  # noqa: BLE001 - provider message is not user text
        from app.logging import get_logger

        get_logger("waitlist").warning(
            "waitlist_insert_failed", extra={"reason": exc.__class__.__name__}
        )
        raise errors.ApiError(
            502,
            errors.UPSTREAM_ERROR,
            "Non è stato possibile completare l'iscrizione. Riprova più tardi.",
        ) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
