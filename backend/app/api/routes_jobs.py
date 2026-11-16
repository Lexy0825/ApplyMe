"""Job listings, snapshots and saved jobs.

Listing payloads expose only ``salary``: the value stated by the source.
Derived estimates remain available from the dedicated estimate endpoints and
are never merged into a listing.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel

from app.api.deps import require_user, user_client
from app.api.serializers import estimate_out, job_out, snapshot_out
from app.core import errors
from app.core.pagination import encode_cursor
from app.db.repositories.estimates import EstimateRepository
from app.db.repositories.jobs import JobRepository, JobSnapshotRepository, SavedJobRepository
from app.models.common import Page
from app.models.jobs import JobOut, JobSnapshotOut
from app.models.provenance import EstimateValue

router = APIRouter(prefix="/jobs", tags=["jobs"])


class SavedJobResponse(BaseModel):
    job_id: str
    saved: bool


JOB_LIST_COLUMNS = (
    "id,source_id,title,company,location,remote,url,description,salary_min,salary_max,"
    "salary_currency,salary_period,salary_is_estimate,posted_at,first_seen_at,last_seen_at,is_active"
)


def _hydrate(rows: list[dict[str, Any]], *, saved: set[str]) -> list[JobOut]:
    return [job_out(row, saved=str(row["id"]) in saved) for row in rows]


@router.get("/saved", response_model=Page[JobOut], summary="Jobs saved by the user")
def list_saved_jobs(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    limit: int = Query(default=25, ge=1, le=100),
) -> Page[JobOut]:
    saved_repo = SavedJobRepository(client, str(user.user_id))
    saved = saved_repo.saved_ids()
    if not saved:
        return Page(items=[])
    rows = JobRepository(client).by_ids(list(saved))
    items = _hydrate(rows[:limit], saved=saved)
    return Page(items=items, has_more=len(rows) > limit)


@router.get("", response_model=Page[JobOut], summary="Browse stored job listings")
def list_jobs(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    keywords: str | None = Query(default=None, max_length=200),
    location: str | None = Query(default=None, max_length=200),
    remote: bool | None = None,
    source_id: str | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    cursor: str | None = None,
) -> Page[JobOut]:
    rows = JobRepository(client).search(
        text=keywords,
        location=location,
        remote=remote,
        source_id=source_id,
        limit=limit + 1,
        cursor=cursor,
    )
    has_more = len(rows) > limit
    rows = rows[:limit]
    saved = SavedJobRepository(client, str(user.user_id)).saved_ids()
    items = _hydrate(rows, saved=saved)
    next_cursor = None
    if has_more and rows:
        last = rows[-1]
        # The keyset column is `posted_at`; a listing without that date cannot
        # produce a comparable cursor, so it closes the page instead of
        # returning a cursor that would silently skip rows.
        sort_value = last.get("posted_at")
        if sort_value:
            next_cursor = encode_cursor(sort_value, last["id"])
    return Page(items=items, next_cursor=next_cursor, has_more=has_more)


@router.get("/{job_id}", response_model=JobOut, summary="One listing with its stated salary")
def get_job(
    job_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> JobOut:
    row = JobRepository(client).get_job(job_id)
    if not row:
        raise errors.not_found("job", job_id)
    saved = SavedJobRepository(client, str(user.user_id)).saved_ids()
    return job_out(row, saved=job_id in saved)


@router.get(
    "/{job_id}/snapshots",
    response_model=list[JobSnapshotOut],
    summary="Immutable fetch history for a listing",
)
def list_snapshots(
    job_id: str, client: Annotated[Any, Depends(user_client)], limit: int = 20
) -> list[JobSnapshotOut]:
    rows = JobSnapshotRepository(client).list_for_job(job_id, limit=min(limit, 50))
    return [snapshot_out(row) for row in rows]


@router.get(
    "/{job_id}/estimate",
    response_model=list[EstimateValue],
    summary="Cached estimates for this listing (never verified facts)",
)
def list_job_estimates(
    job_id: str, client: Annotated[Any, Depends(user_client)]
) -> list[EstimateValue]:
    rows = EstimateRepository(client).for_job(job_id)
    return [value for value in (estimate_out(row) for row in rows) if value is not None]


@router.post(
    "/{job_id}/save",
    response_model=SavedJobResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save a listing",
)
def save_job(
    job_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> SavedJobResponse:
    if not JobRepository(client).get_job(job_id):
        raise errors.not_found("job", job_id)
    SavedJobRepository(client, str(user.user_id)).save(str(user.user_id), job_id)
    return SavedJobResponse(job_id=job_id, saved=True)


@router.delete("/{job_id}/save", response_model=SavedJobResponse, summary="Remove from saved")
def unsave_job(
    job_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> SavedJobResponse:
    SavedJobRepository(client, str(user.user_id)).unsave(job_id)
    return SavedJobResponse(job_id=job_id, saved=False)
