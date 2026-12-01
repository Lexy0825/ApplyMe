"""Job listings, snapshots and saved jobs.

Listing payloads expose only ``salary``: the value stated by the source.
Derived estimates remain available from the dedicated estimate endpoints and
are never merged into a listing.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field

from app.api.deps import require_user, service_client, user_client, user_rate_limit
from app.api.serializers import estimate_out, job_out, snapshot_out
from app.core import errors
from app.core.pagination import encode_cursor
from app.db.repositories.estimates import EstimateRepository
from app.db.repositories.jobs import JobRepository, JobSnapshotRepository, SavedJobRepository
from app.integrations.manual_job import (
    MAX_DESCRIPTION_CHARS,
    ManualJobError,
    dedup_key_for,
    fetch_listing,
)
from app.models.common import Page
from app.models.jobs import JobOut, JobSnapshotOut
from app.models.provenance import EstimateValue

router = APIRouter(prefix="/jobs", tags=["jobs"])

MANUAL_SOURCE_ID = "manual"


class SavedJobResponse(BaseModel):
    job_id: str
    saved: bool


class ManualJobIn(BaseModel):
    """Un annuncio già trovato dall'utente: link e, se serve, testo incollato."""

    url: str | None = Field(default=None, max_length=2000)
    title: str | None = Field(default=None, max_length=200)
    company: str | None = Field(default=None, max_length=120)
    location: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=MAX_DESCRIPTION_CHARS)


def create_manual_job_row(
    service: Any,
    payload: ManualJobIn,
) -> dict[str, Any]:
    """Registra un annuncio manuale e restituisce la riga salvata.

    La fonte ``manual`` è interna e non compare fra le fonti di ricerca: esiste
    solo per dare un annuncio al flusso di adattamento. Se l'utente incolla il
    testo non si scarica nulla; altrimenti si legge una pagina pubblica.
    """
    pasted = (payload.description or "").strip()
    url = (payload.url or "").strip()

    listing: dict[str, Any] = {
        "title": (payload.title or "").strip()[:200],
        "company": (payload.company or "").strip()[:120] or None,
        "location": (payload.location or "").strip()[:120] or None,
        "description": pasted or "",
        "url": url,
    }

    if not pasted:
        if not url:
            raise ManualJobError("Inserisci il link dell'annuncio o il suo testo.")
        listing = fetch_listing(url)
    elif not listing["title"]:
        raise ManualJobError("Inserisci il titolo dell'annuncio insieme al testo.")

    if not listing["description"]:
        raise ManualJobError("L'annuncio è vuoto: manca la descrizione.")

    try:
        service.table("sources").upsert(
            {
                "id": MANUAL_SOURCE_ID,
                "display_name": "Annuncio inserito da te",
                "kind": "fixture_only",
                "requires_auth": False,
                "is_enabled_default": False,
                "notes": "Annuncio aggiunto con un link trovato dall'utente.",
            },
            on_conflict="id",
            ignore_duplicates=True,
        ).execute()
    except Exception:  # noqa: BLE001 - la riga esiste già o non è scrivibile
        pass

    row = {
        "source_id": MANUAL_SOURCE_ID,
        "external_id": None,
        "dedup_key": dedup_key_for(
            url=listing["url"] or None,
            title=listing["title"],
            company=listing["company"],
            text=listing["description"],
        ),
        "title": listing["title"],
        "company": listing["company"],
        "location": listing["location"],
        "remote": None,
        "url": listing["url"] or None,
        "description": listing["description"],
        "posted_at": None,
        "is_active": True,
        "raw": {"imported_by": "user"},
    }
    saved = JobRepository(service).upsert_many([row])
    if not saved:
        raise errors.ApiError(502, errors.UPSTREAM_ERROR, "L'annuncio non è stato salvato.")
    return saved[0]


@router.post(
    "/manual",
    response_model=JobOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add a listing the user already found (link or pasted text)",
)
def add_manual_job(
    payload: ManualJobIn,
    user: Annotated[Any, Depends(require_user)],
    service: Annotated[Any, Depends(service_client)],
    client: Annotated[Any, Depends(user_client)],
    _rate: Annotated[None, Depends(user_rate_limit("search"))],
) -> JobOut:
    try:
        row = create_manual_job_row(service, payload)
    except ManualJobError as exc:
        raise errors.ApiError(
            422, errors.VALIDATION_ERROR, str(exc), details={"field": "url"}
        ) from exc
    saved = SavedJobRepository(client, str(user.user_id)).saved_ids()
    return job_out(row, saved=str(row["id"]) in saved)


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
