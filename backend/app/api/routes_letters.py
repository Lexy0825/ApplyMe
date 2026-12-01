"""Cover letters: generated only after the CV version is approved."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Response, status

from app.api.deps import (
    execute_started_run,
    orchestrator,
    require_user,
    service_client,
    settings_dep,
    user_client,
    user_rate_limit,
)
from app.api.serializers import letter_out
from app.core import errors, quota
from app.core.idempotency import run_idempotent
from app.db.repositories.cv import CvVersionRepository
from app.db.repositories.jobs import JobRepository
from app.db.repositories.letters import LETTER_COLUMNS, CoverLetterRepository
from app.models.enums import RunKind
from app.models.letters import CoverLetterCreate, CoverLetterOut, CoverLetterUpdate
from app.orchestration.machine import guard_letter
from app.orchestration.runner import Orchestrator

router = APIRouter(prefix="/letters", tags=["letters"])


@router.post(
    "",
    response_model=CoverLetterOut,
    status_code=status.HTTP_201_CREATED,
    summary="Generate a cover letter draft for an approved CV",
)
def create_letter(
    payload: CoverLetterCreate,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    service: Annotated[Any, Depends(service_client)],
    run_orchestrator: Annotated[Orchestrator, Depends(orchestrator)],
    settings: Annotated[Any, Depends(settings_dep)],
    _rate: Annotated[None, Depends(user_rate_limit("llm"))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> CoverLetterOut:
    version = CvVersionRepository(client, str(user.user_id)).require(
        str(payload.cv_version_id), columns="id,status,document_id"
    )
    guard_letter(cv_version_status=version.get("status"))
    if not JobRepository(client).get_job(str(payload.job_id)):
        raise errors.not_found("job", payload.job_id)

    def _create() -> dict[str, Any]:
        event_id = quota.consume_credits(
            service,
            user_id=str(user.user_id),
            kind="letter",
            settings=settings,
            idempotency_key=idempotency_key,
        )
        rows = (
            client.table("cover_letters")
            .insert(
                {
                    "user_id": str(user.user_id),
                    "job_id": str(payload.job_id),
                    "cv_version_id": str(payload.cv_version_id),
                    "content": "",
                    "tone": payload.tone,
                    "status": "draft",
                    "warnings": [],
                }
            )
            .execute()
            .data
            or []
        )
        if not rows:
            raise errors.ApiError(502, errors.UPSTREAM_ERROR, "Cover letter row was not created.")
        letter = rows[0]

        run = run_orchestrator.start(
            kind=RunKind.LETTER,
            intent={
                "letter_id": letter["id"],
                "job_id": str(payload.job_id),
                "cv_version_id": str(payload.cv_version_id),
                "tone": payload.tone,
                "extra_notes": payload.extra_notes,
            },
            idempotency_key=idempotency_key,
        )
        final = execute_started_run(run_orchestrator, run, settings)
        quota.record_run_tokens(service, event_id, run_orchestrator.store, str(run["id"]))

        refreshed = (
            client.table("cover_letters")
            .select(LETTER_COLUMNS)
            .eq("id", letter["id"])
            .limit(1)
            .execute()
            .data
            or [letter]
        )
        if final.get("state") == "failed":
            client.table("cover_letters").update({"status": "discarded"}).eq(
                "id", letter["id"]
            ).execute()
            raise errors.agent_failure(final)
        return letter_out(refreshed[0]).model_dump(mode="json")

    body, _replayed = run_idempotent(
        client=service,
        user_id=str(user.user_id),
        key=idempotency_key,
        endpoint="POST /v1/letters",
        payload={
            "job_id": str(payload.job_id),
            "cv_version_id": str(payload.cv_version_id),
            "tone": payload.tone,
            "extra_notes": payload.extra_notes,
        },
        action=_create,
        ttl_hours=settings.idempotency_ttl_hours,
    )
    return CoverLetterOut.model_validate(body)


@router.get("", response_model=list[CoverLetterOut], summary="My cover letters")
def list_letters(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    job_id: str | None = None,
    limit: int = 30,
) -> list[CoverLetterOut]:
    server = CoverLetterRepository(client, str(user.user_id))
    if job_id:
        rows = (
            client.table("cover_letters")
            .select(LETTER_COLUMNS)
            .eq("job_id", job_id)
            .order("created_at", desc=True)
            .limit(min(limit, 100))
            .execute()
            .data
            or []
        )
    else:
        rows = server.list_letters(limit=min(limit, 100))
    return [letter_out(row) for row in rows]


@router.get("/{letter_id}", response_model=CoverLetterOut, summary="One cover letter")
def get_letter(
    letter_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> CoverLetterOut:
    row = CoverLetterRepository(client, str(user.user_id)).get(letter_id, columns=LETTER_COLUMNS)
    if not row:
        raise errors.not_found("cover_letter", letter_id)
    return letter_out(row)


@router.patch("/{letter_id}", response_model=CoverLetterOut, summary="Edit the draft text")
def update_letter(
    letter_id: str,
    payload: CoverLetterUpdate,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> CoverLetterOut:
    repo = CoverLetterRepository(client, str(user.user_id))
    row = repo.update(letter_id, {"content": payload.content})
    if not row:
        raise errors.not_found("cover_letter", letter_id)
    return letter_out(row)


@router.post("/{letter_id}/approve", response_model=CoverLetterOut, summary="Approve the letter")
def approve_letter(
    letter_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> CoverLetterOut:
    return letter_out(CoverLetterRepository(client, str(user.user_id)).approve(letter_id))


@router.post(
    "/{letter_id}/render",
    summary="Render the letter to PDF through the PDF Agent",
    responses={200: {"content": {"application/pdf": {}}}},
)
def render_letter(
    letter_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    settings: Annotated[Any, Depends(settings_dep)],
) -> Response:
    from app.pdf_agent import PdfAgentError, to_api_error
    from app.pdf_local import LocalRenderError, render_pdf_with_fallback
    from app.pdf_local import to_api_error as render_error

    row = CoverLetterRepository(client, str(user.user_id)).get(letter_id, columns=LETTER_COLUMNS)
    if not row:
        raise errors.not_found("cover_letter", letter_id)
    if not row.get("content"):
        raise errors.conflict("La lettera è ancora vuota.")

    version = CvVersionRepository(client, str(user.user_id)).get(
        str(row["cv_version_id"])
    ) or {}
    try:
        pdf_bytes, _reader = render_pdf_with_fallback(
            {
                "kind": "cover_letter",
                "text": row["content"],
                "job_id": str(row["job_id"]),
                "tone": row.get("tone"),
                "basics": (version.get("content") or {}).get("basics") or {},
            }
        )
    except PdfAgentError as exc:
        raise to_api_error(exc) from exc
    except LocalRenderError as exc:
        raise render_error(exc) from exc
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"X-ApplyMe-Pdf-Source": _reader},
    )
