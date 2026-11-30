"""Data export and deletion.

Personal data belongs to the user: both operations are available without
support intervention. Deletion removes rows through the user-scoped client, so
RLS proves ownership on every statement.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.api.deps import require_user, service_client, settings_dep, user_client
from app.api.serializers import (
    application_out,
    cv_document_out,
    cv_version_out,
    job_out,
    letter_out,
    profile_out,
    run_out,
    tailoring_out,
)
from app.core import errors
from app.core.time import to_iso, utcnow
from app.db.repositories.applications import ApplicationRepository
from app.db.repositories.cv import VERSION_COLUMNS, CvDocumentRepository, CvVersionRepository
from app.db.repositories.jobs import JobRepository, SavedJobRepository
from app.db.repositories.letters import LETTER_COLUMNS
from app.db.repositories.matches import MatchRepository
from app.db.repositories.profiles import ProfileFactRepository, ProfileRepository
from app.db.repositories.runs import RUN_COLUMNS
from app.integrations.supabase_auth import SupabaseAuthService
from app.logging import get_logger

router = APIRouter(prefix="/privacy", tags=["privacy"])

# Deletion order respects foreign keys.
_PURGE_ORDER = (
    "application_events",
    "applications",
    "cover_letters",
    "cv_tailorings",
    "cv_versions",
    "cv_documents",
    "agent_messages",
    "agent_steps",
    "agent_runs",
    "matches",
    "saved_jobs",
    "profile_facts",
    "user_sources",
    "searches",
    "idempotency_keys",
    "audit_log",
    "user_feedback",
    "usage_events",
    "profiles",
)


class PurgeRequest(BaseModel):
    confirm: bool = Field(description="Must be true; deletion cannot be undone.")
    keep_account: bool = Field(
        default=True, description="Keep the Supabase auth user, delete only app data."
    )


class PurgeFailure(BaseModel):
    """One phase that did not complete; retrying the purge is safe."""

    step: str
    reason: str


class PurgeResponse(BaseModel):
    ok: bool = True
    deleted: dict[str, int] = Field(default_factory=dict)
    storage_removed: int = 0
    account_deleted: bool = False
    deleted_at: str
    errors: list[PurgeFailure] = Field(default_factory=list)


def _failure_reason(exc: BaseException) -> str:
    """A short code, never the provider's message (it can echo user data)."""
    return (exc.__class__.__name__ or "error")[:60]


def _storage_paths(storage: Any, prefix: str) -> list[str]:
    """Every object under ``prefix``, folders included (Storage lists one level)."""
    paths: list[str] = []
    pending = [prefix]
    while pending:
        current = pending.pop()
        offset = 0
        while True:
            entries = storage.list(current, {"limit": 100, "offset": offset}) or []
            for entry in entries:
                name = str(entry.get("name") or "")
                if not name:
                    continue
                full = f"{current.rstrip('/')}/{name}"
                if entry.get("id") is None:
                    pending.append(full)
                else:
                    paths.append(full)
            if len(entries) < 100:
                break
            offset += 100
    return paths


@router.get("/export", summary="Export every stored record for the current user")
def export_my_data(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> dict[str, Any]:
    uid = str(user.user_id)
    facts = ProfileFactRepository(client, uid).list(limit=1000)
    saved = SavedJobRepository(client, uid).saved_ids()
    jobs = JobRepository(client).by_ids(list(saved)) if saved else []
    versions = CvVersionRepository(client, uid).list(columns=VERSION_COLUMNS, limit=500)
    cv_documents = CvDocumentRepository(client, uid).list_documents()
    letter_rows = (
        client.table("cover_letters").select(LETTER_COLUMNS).eq("user_id", uid).execute().data
    )
    run_rows = (
        client.table("agent_runs").select(RUN_COLUMNS).eq("user_id", uid).execute().data
    )
    cv_documents = CvDocumentRepository(client, uid).list_documents()
    letter_rows = (
        client.table("cover_letters").select(LETTER_COLUMNS).eq("user_id", uid).execute().data
    )
    run_rows = (
        client.table("agent_runs").select(RUN_COLUMNS).eq("user_id", uid).execute().data
    )
    cv_documents = CvDocumentRepository(client, uid).list_documents()
    letter_rows = (
        client.table("cover_letters").select(LETTER_COLUMNS).eq("user_id", uid).execute().data
    )
    run_rows = (
        client.table("agent_runs").select(RUN_COLUMNS).eq("user_id", uid).execute().data
    )

    return {
        "exported_at": to_iso(utcnow()),
        "user_id": uid,
        "profile": profile_out(ProfileRepository(client, uid).get_for_user()),
        "profile_facts": facts,
        "saved_jobs": [job_out(row, saved=True) for row in jobs],
        "matches": [row for row in MatchRepository(client, uid).list_ranked(limit=500)],
        "cv_documents": [cv_document_out(row) for row in cv_documents],
        "cv_versions": [cv_version_out(row) for row in versions],
        "tailorings": [
            tailoring_out(row)
            for row in client.table("cv_tailorings").select("*").eq("user_id", uid).execute().data
        ],
        "cover_letters": [letter_out(row) for row in letter_rows],
        "applications": [
            application_out(row, ApplicationRepository(client, uid).events(row["id"]))
            for row in ApplicationRepository(client, uid).list_applications(limit=500)
        ],
        "runs": [run_out(row) for row in run_rows],
        "feedback": [
            {
                "id": row.get("id"),
                "page": row.get("page"),
                "job_id": row.get("job_id"),
                "message": row.get("message"),
                "created_at": row.get("created_at"),
            }
            for row in (
                client.table("user_feedback")
                .select("id,page,job_id,message,created_at")
                .eq("user_id", uid)
                .execute()
                .data
                or []
            )
        ],
        "note": (
            "Le conversationi e i payload degli agenti contengono dati personali: "
            "trattali come tali."
        ),
    }


@router.post(
    "/purge",
    response_model=PurgeResponse,
    summary="Delete all application data for the current user",
)
def purge_my_data(
    payload: PurgeRequest,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    service: Annotated[Any, Depends(service_client)],
    settings: Annotated[Any, Depends(settings_dep)],
) -> PurgeResponse:
    if not payload.confirm:
        raise errors.bad_request("Imposta confirm=true per cancellare i dati.")
    uid = str(user.user_id)
    logger = get_logger("privacy")
    failures: list[PurgeFailure] = []
    deleted: dict[str, int] = {}
    removed = 0

    def incomplete() -> Any:
        from fastapi.responses import JSONResponse

        logger.error(
            "purge_incomplete",
            extra={"steps": [failure.step for failure in failures], "reason": "see details"},
        )
        return JSONResponse(
            status_code=502,
            content={
                "ok": False,
                "errors": [failure.model_dump(mode="json") for failure in failures],
                "deleted": deleted,
                "storage_removed": removed,
                "account_deleted": False,
            },
        )

    # 1. Storage: every object under "{user_id}/", not just the paths the DB
    #    remembers. A failed listing stops the purge before the account dies.
    storage = service.storage.from_(settings.supabase_storage_bucket)
    prefix = f"{uid}/"
    try:
        paths = _storage_paths(storage, prefix)
    except Exception as exc:  # noqa: BLE001 - reported, not swallowed
        failures.append(PurgeFailure(step="storage", reason=_failure_reason(exc)))
        paths = []
    for start in range(0, len(paths), 100):
        chunk = paths[start : start + 100]
        try:
            storage.remove(chunk)
            removed += len(chunk)
        except Exception as exc:  # noqa: BLE001
            failures.append(PurgeFailure(step="storage", reason=_failure_reason(exc)))
            break
    if not failures:
        try:
            if _storage_paths(storage, prefix):
                failures.append(PurgeFailure(step="storage", reason="objects_remaining"))
        except Exception as exc:  # noqa: BLE001
            failures.append(PurgeFailure(step="storage", reason=_failure_reason(exc)))

    # 2. Tables: each one either reports its row count or names itself.
    for table in _PURGE_ORDER:
        try:
            rows = client.table(table).delete().eq("user_id", uid).execute().data or []
            deleted[table] = len(rows)
        except Exception as exc:  # noqa: BLE001 - reported in the response
            failures.append(
                PurgeFailure(step=f"table:{table}", reason=_failure_reason(exc))
            )
            deleted[table] = 0

    # 3. Auth last: while a phase failed the user must keep the token that lets
    #    them retry the same, already idempotent, purge.
    if failures:
        return incomplete()

    account_deleted = False
    if not payload.keep_account:
        try:
            account_deleted = bool(SupabaseAuthService(settings, None).delete_user(uid))
        except Exception as exc:  # noqa: BLE001
            failures.append(PurgeFailure(step="auth", reason=_failure_reason(exc)))
            return incomplete()
        if not account_deleted:
            failures.append(PurgeFailure(step="auth", reason="not_deleted"))
            return incomplete()

    return PurgeResponse(
        deleted=deleted,
        deleted_at=to_iso(utcnow()),
        account_deleted=account_deleted,
        storage_removed=removed,
    )
