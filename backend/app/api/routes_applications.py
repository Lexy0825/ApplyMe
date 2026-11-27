"""Application tracking. Nothing here contacts a third party."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, status
from pydantic import BaseModel, Field

from app.api.deps import require_user, settings_dep, user_client, user_rate_limit
from app.api.serializers import application_out
from app.core import errors
from app.core.time import to_iso, utcnow
from app.db.repositories.applications import APPLICATION_COLUMNS, ApplicationRepository
from app.db.repositories.cv import CvVersionRepository
from app.db.repositories.jobs import JobRepository
from app.db.repositories.letters import CoverLetterRepository
from app.integrations.email import Attachment, normalize_address, send_email
from app.models.applications import ApplicationCreate, ApplicationOut, ApplicationUpdate

router = APIRouter(prefix="/applications", tags=["applications"])


class ApplicationSendRequest(BaseModel):
    """An application email the user explicitly asked to send."""

    job_id: str = Field(min_length=1, max_length=64)
    cv_version_id: str = Field(min_length=1, max_length=64)
    cover_letter_id: str = Field(min_length=1, max_length=64)
    to_email: str = Field(min_length=3, max_length=320)
    subject: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=2000)
    # Layout of the CV attached to the email. ``modern`` adds the accent colour
    # and the profile photo; ``classic`` is the monochrome fallback.
    template: str = Field(default="modern", max_length=20)


@router.post(
    "/send",
    response_model=ApplicationOut,
    status_code=status.HTTP_201_CREATED,
    summary="Send the application email with the approved CV and cover letter",
)
def send_application(
    payload: ApplicationSendRequest,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    settings: Annotated[Any, Depends(settings_dep)],
    _rate: Annotated[None, Depends(user_rate_limit("send"))],
) -> ApplicationOut:
    from app.pdf_agent import PdfAgentError, get_pdf_agent_client, to_api_error

    job = JobRepository(client).get_job(payload.job_id)
    if not job:
        raise errors.not_found("job", payload.job_id)
    version = CvVersionRepository(client, str(user.user_id)).require_approved(
        payload.cv_version_id
    )
    letter = CoverLetterRepository(client, str(user.user_id)).get(
        payload.cover_letter_id
    )
    if not letter:
        raise errors.not_found("cover_letter", payload.cover_letter_id)
    if str(letter.get("job_id")) != str(payload.job_id):
        raise errors.bad_request("La lettera non appartiene a questo annuncio.")
    if letter.get("status") != "approved":
        raise errors.conflict(
            "Approva la lettera prima di inviare la candidatura.",
            code=errors.APPROVAL_REQUIRED,
        )

    recipient = normalize_address(payload.to_email)
    name = ((version.get("content") or {}).get("basics") or {}).get("name") or "Candidato"
    title = str(job.get("title") or "Annuncio")
    company = str(job.get("company") or "")
    subject = payload.subject or f"Candidatura: {title}{f' — {company}' if company else ''}"
    body = str(letter.get("content") or "")
    if payload.note:
        body = f"{body}\n\n{payload.note}"

    pdf_client = get_pdf_agent_client()
    try:
        cv_pdf = pdf_client.render(version.get("content") or {}, template=payload.template)
        letter_pdf = pdf_client.render(
            {
                "kind": "cover_letter",
                "text": letter.get("content") or "",
                "job_id": str(payload.job_id),
                "tone": letter.get("tone"),
                "basics": (version.get("content") or {}).get("basics") or {},
            },
            template="classic",
        )
    except PdfAgentError as exc:
        raise to_api_error(exc) from exc

    safe_name = "".join(ch for ch in str(name) if ch.isalnum() or ch in " ._-").strip()
    safe_name = safe_name or "Candidato"
    try:
        send_email(
            settings=settings,
            to_email=recipient,
            subject=subject,
            body=body,
            attachments=[
                Attachment(filename=f"CV_{safe_name}.pdf", content=cv_pdf),
                Attachment(filename=f"Lettera_{safe_name}.pdf", content=letter_pdf),
            ],
        )
    except errors.ApiError:
        raise

    repo = ApplicationRepository(client, str(user.user_id))
    existing = repo.by_job(payload.job_id)
    now = to_iso(utcnow())
    record = {
        "job_id": payload.job_id,
        "status": "submitted_manually",
        "cv_version_id": payload.cv_version_id,
        "cover_letter_id": payload.cover_letter_id,
        "notes": payload.note or f"Candidatura inviata via email a {recipient}",
        "applied_at": now,
    }
    if existing:
        row = repo.update(existing["id"], record) or existing
    else:
        row = repo.create(record)
    repo.record_event(
        row["id"],
        event_type="email_sent",
        to_status="submitted_manually",
        note=f"Email inviata a {recipient} con CV e lettera approvati",
    )
    return application_out(row, repo.events(row["id"]))


@router.post(
    "",
    response_model=ApplicationOut,
    status_code=status.HTTP_201_CREATED,
    summary="Track an application (created manually by the user)",
)
def create_application(
    payload: ApplicationCreate,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> ApplicationOut:
    if not JobRepository(client).get_job(str(payload.job_id)):
        raise errors.not_found("job", payload.job_id)
    if payload.cv_version_id and not CvVersionRepository(client, str(user.user_id)).get(
        str(payload.cv_version_id)
    ):
        raise errors.not_found("cv_version", payload.cv_version_id)
    if payload.cover_letter_id and not CoverLetterRepository(
        client, str(user.user_id)
    ).get(str(payload.cover_letter_id)):
        raise errors.not_found("cover_letter", payload.cover_letter_id)

    repo = ApplicationRepository(client, str(user.user_id))
    existing = repo.by_job(str(payload.job_id))
    if existing:
        raise errors.conflict("Esiste già una candidatura tracciata per questo annuncio.")

    row = repo.create(
        {
            "job_id": str(payload.job_id),
            "status": payload.status.value,
            "cv_version_id": str(payload.cv_version_id) if payload.cv_version_id else None,
            "cover_letter_id": str(payload.cover_letter_id) if payload.cover_letter_id else None,
            "notes": payload.notes,
            "applied_at": to_iso(payload.applied_at) if payload.applied_at else None,
        }
    )
    repo.record_event(
        row["id"],
        event_type="created",
        to_status=payload.status.value,
        note="Candidatura creata dall'utente",
    )
    return application_out(row, repo.events(row["id"]))


@router.get("", response_model=list[ApplicationOut], summary="My applications")
def list_applications(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    status_filter: str | None = None,
    limit: int = 50,
) -> list[ApplicationOut]:
    repo = ApplicationRepository(client, str(user.user_id))
    rows = repo.list_applications(status=status_filter, limit=min(limit, 100))
    return [application_out(row, repo.events(row["id"])) for row in rows]


@router.get("/{application_id}", response_model=ApplicationOut, summary="One application")
def get_application(
    application_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> ApplicationOut:
    repo = ApplicationRepository(client, str(user.user_id))
    row = repo.get(application_id, columns=APPLICATION_COLUMNS)
    if not row:
        raise errors.not_found("application", application_id)
    return application_out(row, repo.events(application_id))


@router.patch("/{application_id}", response_model=ApplicationOut, summary="Update the status")
def update_application(
    application_id: str,
    payload: ApplicationUpdate,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> ApplicationOut:
    repo = ApplicationRepository(client, str(user.user_id))
    current = repo.get(application_id, columns=APPLICATION_COLUMNS)
    if not current:
        raise errors.not_found("application", application_id)

    changes: dict[str, Any] = {}
    if payload.notes is not None:
        changes["notes"] = payload.notes
    if payload.status is not None:
        changes["status"] = payload.status.value
        if payload.status.value == "submitted_manually" and not current.get("applied_at"):
            changes["applied_at"] = to_iso(utcnow())
    updated = repo.update(application_id, changes)
    if not updated:
        raise errors.not_found("application", application_id)

    if payload.status is not None and payload.status.value != current.get("status"):
        repo.record_event(
            application_id,
            event_type="status_changed",
            from_status=current.get("status"),
            to_status=payload.status.value,
            note=payload.note,
        )
    elif payload.note:
        repo.record_event(application_id, event_type="note", note=payload.note)
    return application_out(updated, repo.events(application_id))


@router.delete(
    "/{application_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an application and its history",
)
def delete_application(
    application_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> None:
    repo = ApplicationRepository(client, str(user.user_id))
    if not repo.delete(application_id):
        raise errors.not_found("application", application_id)
