"""``GET /v1/usage``: what the user has left in the beta plan.

The counters come from ``usage_events`` (see :mod:`app.core.quota`); the limits
come from the environment, so the same numbers the API enforces are the ones the
UI shows.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import require_user, service_client, settings_dep
from app.core import quota

router = APIRouter(prefix="/usage", tags=["usage"])


class UsagePeriod(BaseModel):
    month: str
    resets_at: str


class UsageItem(BaseModel):
    kind: str
    used: int
    limit: int
    daily_used: int
    daily_limit: int


class UsageCredits(BaseModel):
    used: int
    limit: int
    resets_at: str


class UsageOut(BaseModel):
    plan: str
    period: UsagePeriod
    credits: UsageCredits
    items: list[UsageItem]


def usage_payload(client: Any, user_id: str, settings: Any) -> UsageOut:
    body = quota.summary(client, user_id=user_id, settings=settings)
    return UsageOut(
        plan=body["plan"],
        period=UsagePeriod(month=body["period"]["month"], resets_at=body["period"]["resets_at"]),
        credits=UsageCredits(**body["credits"]),
        items=[UsageItem(**item) for item in body["items"]],
    )


@router.get("", response_model=UsageOut, summary="Current usage and monthly/daily limits")
def get_usage(
    user: Annotated[Any, Depends(require_user)],
    service: Annotated[Any, Depends(service_client)],
    settings: Annotated[Any, Depends(settings_dep)],
) -> UsageOut:
    return usage_payload(service, str(user.user_id), settings)


__all__ = [
    "router",
    "usage_payload",
    "UsageOut",
    "UsageItem",
    "UsagePeriod",
    "UsageCredits",
]
