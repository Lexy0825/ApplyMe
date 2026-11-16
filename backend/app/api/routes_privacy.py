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
    "profiles",
)


class PurgeRequest(BaseModel):
    confirm: bool = Field(description="Must be true; deletion cannot be undone.")
    keep_account: bool = Field(
        default=True, description="Keep the Supabase auth user, delete only app data."
    )


class PurgeResponse(BaseModel):
    deleted: dict[str, int]
    deleted_at: str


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

    documents = CvDocumentRepository(client, uid).list_documents(limit=500)
    removed_files = 0
    for document in documents:
        try:
            service.storage.from_(settings.supabase_storage_bucket).remove([document["storage_path"]])
            removed_files += 1
        except Exception:  # noqa: BLE001 - continue with metadata deletion
            pass

    deleted: dict[str, int] = {}
    for table in _PURGE_ORDER:
        try:
            rows = client.table(table).delete().eq("user_id", uid).execute().data or []
            deleted[table] = len(rows)
        except Exception as exc:  # noqa: BLE001 - report, do not abort half-way silently
            from app.logging import get_logger

            get_logger("privacy").warning(
                "purge_table_failed", extra={"table": table, "reason": str(exc)[:120]}
            )
            deleted[table] = 0
    deleted["storage_objects"] = removed_files
    return PurgeResponse(deleted=deleted, deleted_at=to_iso(utcnow()))
