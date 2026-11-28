"""CV tailoring: propose, then let the user accept or reject.

The base version is never modified. Accepting a proposal creates a *new* draft
version that still needs explicit approval before a letter can be generated.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, status

from app.api.deps import (
    execute_started_run,
    orchestrator,
    require_user,
    service_client,
    settings_dep,
    user_client,
    user_rate_limit,
)
from app.api.serializers import cv_version_out, tailoring_out
from app.core import errors, quota
from app.core.idempotency import run_idempotent
from app.core.time import to_iso, utcnow
from app.db.repositories.cv import CvVersionRepository
from app.db.repositories.jobs import JobRepository
from app.models.cv import CvVersionOut, TailoringDecision, TailoringOut, TailorRequest
from app.models.enums import RunKind, TailoringStatus
from app.orchestration.machine import guard_tailoring
from app.orchestration.runner import Orchestrator

router = APIRouter(prefix="/tailorings", tags=["tailoring"])

TABLE = "cv_tailorings"
COLUMNS = (
    "id,job_id,base_version_id,status,proposal,warnings,produced_version_id,run_id,"
    "created_at,decided_at"
)


@router.post(
    "",
    response_model=TailoringOut,
    status_code=status.HTTP_201_CREATED,
    summary="Ask an agent to tailor a CV for one job (explicit user request)",
)
def create_tailoring(
    payload: TailorRequest,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    service: Annotated[Any, Depends(service_client)],
    run_orchestrator: Annotated[Orchestrator, Depends(orchestrator)],
    settings: Annotated[Any, Depends(settings_dep)],
    _rate: Annotated[None, Depends(user_rate_limit("llm"))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> TailoringOut:
    guard_tailoring(user_requested=payload.user_requested, job_id=payload.job_id)
    if not JobRepository(client).get_job(str(payload.job_id)):
        raise errors.not_found("job", payload.job_id)
    if not CvVersionRepository(client, str(user.user_id)).get(str(payload.base_version_id)):
        raise errors.not_found("cv_version", payload.base_version_id)

    def _create() -> dict[str, Any]:
        # Reserve the slot before the row and the run exist: a refused request
        # must not leave a dangling tailoring behind.
        event_id = quota.consume(
            service,
            user_id=str(user.user_id),
            kind="tailoring",
            settings=settings,
            idempotency_key=idempotency_key,
        )
        rows = (
            client.table(TABLE)
            .insert(
                {
                    "user_id": str(user.user_id),
                    "job_id": str(payload.job_id),
                    "base_version_id": str(payload.base_version_id),
                    "status": TailoringStatus.PROPOSED.value,
                    "proposal": {},
                    "warnings": [],
                }
            )
            .execute()
            .data
            or []
        )
        if not rows:
            raise errors.ApiError(502, errors.UPSTREAM_ERROR, "Tailoring row was not created.")
        row = rows[0]

        run = run_orchestrator.start(
            kind=RunKind.TAILORING,
            intent={
                "tailoring_id": row["id"],
                "job_id": str(payload.job_id),
                "base_version_id": str(payload.base_version_id),
                "instructions": payload.instructions,
            },
            idempotency_key=idempotency_key,
        )
        client.table(TABLE).update({"run_id": run["id"]}).eq("id", row["id"]).execute()
        final = execute_started_run(run_orchestrator, run, settings)
        quota.record_run_tokens(service, event_id, run_orchestrator.store, str(run["id"]))

        refreshed = (
            client.table(TABLE)
            .select(COLUMNS)
            .eq("id", row["id"])
            .limit(1)
            .execute()
            .data
            or [row]
        )
        if final.get("state") == "failed":
            client.table(TABLE).update(
                {
                    "status": TailoringStatus.FAILED.value,
                    "warnings": [final.get("error_message") or "Tailoring failed."],
                    "decided_at": to_iso(utcnow()),
                }
            ).eq("id", row["id"]).execute()
            raise errors.ApiError(
                502,
                final.get("error_code") or "agent_failed",
                final.get("error_message") or "Tailoring failed.",
            )
        return tailoring_out(refreshed[0]).model_dump(mode="json")

    body, _replayed = run_idempotent(
        client=service,
        user_id=str(user.user_id),
        key=idempotency_key,
        endpoint="POST /v1/tailorings",
        payload={
            "job_id": str(payload.job_id),
            "base_version_id": str(payload.base_version_id),
            "instructions": payload.instructions,
        },
        action=_create,
        ttl_hours=settings.idempotency_ttl_hours,
    )
    return TailoringOut.model_validate(body)


@router.get("", response_model=list[TailoringOut], summary="My tailoring proposals")
def list_tailorings(
    client: Annotated[Any, Depends(user_client)],
    job_id: str | None = None,
    limit: int = 30,
) -> list[TailoringOut]:
    query = (
        client.table(TABLE)
        .select(COLUMNS)
        .order("created_at", desc=True)
        .limit(min(limit, 100))
    )
    if job_id:
        query = query.eq("job_id", job_id)
    rows = query.execute().data or []
    return [tailoring_out(row) for row in rows]


@router.get("/{tailoring_id}", response_model=TailoringOut, summary="One proposal")
def get_tailoring(tailoring_id: str, client: Annotated[Any, Depends(user_client)]) -> TailoringOut:
    rows = client.table(TABLE).select(COLUMNS).eq("id", tailoring_id).limit(1).execute().data or []
    if not rows:
        raise errors.not_found("cv_tailoring", tailoring_id)
    return tailoring_out(rows[0])


@router.post(
    "/{tailoring_id}/accept",
    response_model=CvVersionOut,
    status_code=status.HTTP_201_CREATED,
    summary="Accept a proposal and create a new draft CV version",
)
def accept_tailoring(
    tailoring_id: str,
    payload: TailoringDecision,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    service: Annotated[Any, Depends(service_client)],
    settings: Annotated[Any, Depends(settings_dep)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> CvVersionOut:
    def _accept() -> dict[str, Any]:
        rows = (
            client.table(TABLE).select(COLUMNS).eq("id", tailoring_id).limit(1).execute().data
            or []
        )
        if not rows:
            raise errors.not_found("cv_tailoring", tailoring_id)
        row = rows[0]
        if row["status"] != TailoringStatus.PROPOSED.value:
            raise errors.conflict("Questa proposta è già stata decisa.")

        base = CvVersionRepository(client, str(user.user_id)).require(
            row["base_version_id"], columns="id,document_id,content,version_no,job_id"
        )
        content = dict(base.get("content") or {})
        content["tailored_sections"] = (row.get("proposal") or {}).get("sections", [])
        content["keywords_added"] = (row.get("proposal") or {}).get("keywords_added", [])
        content["source_version_id"] = str(base["id"])

        versions = CvVersionRepository(client, str(user.user_id))
        created = versions.create_version(
            {
                "document_id": base["document_id"],
                "parent_version_id": base["id"],
                "version_no": versions.next_version_no(base["document_id"]),
                "content": content,
                "status": "pending_review",
                "change_summary": payload.note or "CV adattato all'annuncio",
                "job_id": row["job_id"],
                "provenance": {
                    "source": "agent:cv_tailoring",
                    "tailoring_id": tailoring_id,
                    "warnings": row.get("warnings") or [],
                },
            }
        )
        client.table(TABLE).update(
            {
                "status": TailoringStatus.ACCEPTED.value,
                "produced_version_id": created["id"],
                "decided_at": to_iso(utcnow()),
            }
        ).eq("id", tailoring_id).execute()
        return cv_version_out(created).model_dump(mode="json")

    body, _replayed = run_idempotent(
        client=service,
        user_id=str(user.user_id),
        key=idempotency_key,
        endpoint="POST /v1/tailorings/{tailoring_id}/accept",
        payload={"tailoring_id": tailoring_id, "decision": payload.model_dump(mode="json")},
        action=_accept,
        ttl_hours=settings.idempotency_ttl_hours,
    )
    return CvVersionOut.model_validate(body)


@router.post(
    "/{tailoring_id}/reject",
    response_model=TailoringOut,
    summary="Reject a proposal (the base version is untouched)",
)
def reject_tailoring(
    tailoring_id: str,
    payload: TailoringDecision,
    client: Annotated[Any, Depends(user_client)],
) -> TailoringOut:
    rows = client.table(TABLE).select(COLUMNS).eq("id", tailoring_id).limit(1).execute().data or []
    if not rows:
        raise errors.not_found("cv_tailoring", tailoring_id)
    if rows[0]["status"] != TailoringStatus.PROPOSED.value:
        raise errors.conflict("Questa proposta è già stata decisa.")
    updated = (
        client.table(TABLE)
        .update(
            {
                "status": TailoringStatus.REJECTED.value,
                "decided_at": to_iso(utcnow()),
                "warnings": [
                    *(rows[0].get("warnings") or []),
                    payload.note or "Rifiutata dall'utente.",
                ]
            }
        )
        .eq("id", tailoring_id)
        .execute()
        .data
        or []
    )
    return tailoring_out(updated[0])
