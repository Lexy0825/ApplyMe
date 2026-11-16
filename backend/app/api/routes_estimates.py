"""Estimate cache endpoints.

Only derived or aggregated values live here. Every response is explicitly
marked ``is_estimate`` and carries provenance, confidence and expiry.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.api.deps import require_user, service_client, user_client
from app.api.serializers import estimate_out
from app.core import errors
from app.core.security import UserContext
from app.db.repositories.estimates import EstimateRepository
from app.models.provenance import EstimateValue

router = APIRouter(prefix="/estimates", tags=["estimates"])


@router.get("", response_model=list[EstimateValue], summary="Cached estimates")
def list_estimates(
    client: Annotated[Any, Depends(user_client)],
    job_id: str | None = Query(default=None),
    cache_key: str | None = Query(default=None),
    include_invalidated: bool = False,
) -> list[EstimateValue]:
    repo = EstimateRepository(client)
    if job_id:
        rows = repo.for_job(job_id, include_invalidated=include_invalidated)
    elif cache_key:
        row = repo.by_keys([cache_key]).get(cache_key)
        rows = [row] if row else []
    else:
        raise errors.bad_request("Provide job_id or cache_key.")
    return [value for value in (estimate_out(row) for row in rows) if value is not None]


@router.post(
    "/{estimate_id}/invalidate",
    response_model=EstimateValue,
    summary="Invalidate a stale cached value",
)
def invalidate_estimate(
    estimate_id: str,
    user: Annotated[UserContext, Depends(require_user)],
    client: Annotated[Any, Depends(service_client)],
    reason: str = Query(default="user_reported", max_length=200),
) -> EstimateValue:
    if not user.is_service:
        raise errors.forbidden("Only a service-role caller can invalidate shared estimates.")
    row = EstimateRepository(client).invalidate(estimate_id, reason)
    if not row:
        raise errors.not_found("job_estimate", estimate_id)
    value = estimate_out(row)
    if value is None:
        raise errors.not_found("job_estimate", estimate_id)
    return value
