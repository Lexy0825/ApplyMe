"""Business demo requests: public form, no account, strict payload.

The endpoint is unauthenticated, so it carries its own defences: a per-IP and a
per-email sliding window, a strict schema, and a table that only the service
role can read or write.
"""

from __future__ import annotations

import hashlib
import re
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field, field_validator, model_validator

from app.api.deps import service_client
from app.core import errors
from app.core.time import to_iso, utcnow

router = APIRouter(prefix="/business", tags=["business"])

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{1,190}\.[A-Za-z]{2,24}$")

OrganizationType = Literal[
    "university",
    "its",
    "school",
    "career_service",
    "nonprofit",
    "agency",
    "other",
]


class BusinessLeadIn(BaseModel):
    organization: str = Field(min_length=2, max_length=200)
    organization_type: OrganizationType
    role: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=320)
    users_count: int = Field(ge=1, le=1_000_000)
    authorization_number: str | None = Field(default=None, max_length=120)
    message: str = Field(min_length=10, max_length=2000)
    consent: bool

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        candidate = (value or "").strip().lower()
        if not _EMAIL_RE.match(candidate):
            raise ValueError("Inserisci un indirizzo email valido.")
        return candidate

    @field_validator("organization", "role", "message")
    @classmethod
    def _strip(cls, value: str) -> str:
        return (value or "").strip()

    @field_validator("consent")
    @classmethod
    def _consent(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Il consenso privacy è obbligatorio per inviare la richiesta.")
        return value

    @model_validator(mode="after")
    def _agency_authorization(self) -> BusinessLeadIn:
        if self.organization_type == "agency" and not (self.authorization_number or "").strip():
            raise ValueError(
                "Per le agenzie per il lavoro indica gli estremi dell'autorizzazione."
            )
        return self


def _limited(request: Request, name: str, key: str) -> None:
    limiter = getattr(request.app.state, name, None)
    if limiter is None:
        return
    retry_after = limiter.hit(key)
    if retry_after is not None:
        raise errors.ApiError(
            429,
            errors.RATE_LIMITED,
            "Troppe richieste da questo indirizzo. Riprova più tardi.",
            details={"retry_after_seconds": retry_after},
        )


@router.post(
    "/leads",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Ask for a business demo",
)
def create_business_lead(
    payload: BusinessLeadIn,
    request: Request,
    service: Annotated[Any, Depends(service_client)],
) -> Response:
    _limited(
        request,
        "business_lead_ip_limiter",
        request.client.host if request.client else "unknown",
    )
    _limited(
        request,
        "business_lead_email_limiter",
        hashlib.sha256(payload.email.encode("utf-8")).hexdigest(),
    )

    try:
        service.table("business_leads").insert(
            {
                "organization": payload.organization,
                "organization_type": payload.organization_type,
                "role": payload.role,
                "email": payload.email,
                "users_count": payload.users_count,
                "authorization_number": (
                    payload.authorization_number.strip()
                    if payload.authorization_number
                    else None
                ),
                "message": payload.message,
                "consent": True,
                "created_at": to_iso(utcnow()),
            }
        ).execute()
    except Exception as exc:  # noqa: BLE001 - provider message is not user text
        from app.logging import get_logger

        get_logger("business_leads").warning(
            "business_lead_insert_failed", extra={"reason": exc.__class__.__name__}
        )
        raise errors.ApiError(
            502,
            errors.UPSTREAM_ERROR,
            "Non è stato possibile inviare la richiesta. Riprova più tardi.",
        ) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
