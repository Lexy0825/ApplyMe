"""Application tracking. Nothing here contacts a third party."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, status
from pydantic import BaseModel, Field

from app.api.deps import (
    require_user,
    service_client,
    settings_dep,
    user_client,
    user_rate_limit,
)
from app.api.serializers import application_out
from app.core import errors, quota
from app.core.time import to_iso, utcnow
from app.db.repositories.applications import APPLICATION_COLUMNS, ApplicationRepository
from app.db.repositories.cv import CvVersionRepository
from app.db.repositories.jobs import JobRepository
from app.db.repositories.letters import CoverLetterRepository
from app.integrations.email import Attachment, domain_matches, normalize_address, send_email
from app.models.applications import (
    ApplicationCreate,
    ApplicationOut,
    ApplicationReviewOut,
    ApplicationReviewRequest,
    ApplicationUpdate,
)

router = APIRouter(prefix="/applications", tags=["applications"])


class ApplicationSendRequest(BaseModel):
    """An application email the user explicitly asked to send."""

    job_id: str = Field(min_length=1, max_length=64)
    cv_version_id: str = Field(min_length=1, max_length=64)
    cover_letter_id: str = Field(min_length=1, max_length=64)
    to_email: str = Field(min_length=3, max_length=320)
    subject: str | None = Field(default=None, max_length=150)
    note: str | None = Field(default=None, max_length=1000)
    # The UI asks before writing to an address outside the listing's domain;
    # the server refuses anyway until the user confirms.
    confirm_recipient_mismatch: bool = False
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
    service: Annotated[Any, Depends(service_client)],
    settings: Annotated[Any, Depends(settings_dep)],
    _rate: Annotated[None, Depends(user_rate_limit("send"))],
) -> ApplicationOut:
    from app.pdf_agent import PdfAgentError, to_api_error
    from app.pdf_local import LocalRenderError, render_pdf_with_fallback
    from app.pdf_local import to_api_error as render_error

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
    if not domain_matches(recipient, job.get("url")) and not payload.confirm_recipient_mismatch:
        raise errors.ApiError(
            422,
            errors.RECIPIENT_DOMAIN_MISMATCH,
            "L'indirizzo non appartiene al dominio dell'annuncio. Conferma esplicitamente.",
            details={"recipient_domain": recipient.rpartition("@")[2]},
        )
    name = ((version.get("content") or {}).get("basics") or {}).get("name") or "Candidato"
    title = str(job.get("title") or "Annuncio")
    company = str(job.get("company") or "")
    subject = payload.subject or f"Candidatura: {title}{f' — {company}' if company else ''}"
    body = str(letter.get("content") or "")
    if payload.note:
        body = f"{body}\n\n{payload.note}"
    # The reply address is the confirmed one from the token, never a body field.
    reply_to = (getattr(user, "email", None) or "").strip() or None

    # Sending is the most expensive step (two PDF renders plus an email): the
    # quota is checked here, on the server, before either render starts.
    quota.consume(service, user_id=str(user.user_id), kind="send", settings=settings)

    try:
        cv_pdf, _reader = render_pdf_with_fallback(
            version.get("content") or {}, template=payload.template
        )
        letter_pdf, _letter_reader = render_pdf_with_fallback(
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
    except LocalRenderError as exc:
        raise render_error(exc) from exc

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
            from_name=str(name),
            reply_to=reply_to,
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
    sender = settings.mail_from or settings.smtp_username
    repo.record_event(
        row["id"],
        event_type="email_sent",
        to_status="submitted_manually",
        note=f"Email inviata da {sender} a {recipient} con CV e lettera approvati",
    )
    return application_out(row, repo.events(row["id"]))


@router.post(
    "/{application_id}/request-review",
    response_model=ApplicationReviewOut,
    summary="Ask for a final review of an application before sending it",
)
def request_review(
    application_id: str,
    payload: ApplicationReviewRequest,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    settings: Annotated[Any, Depends(settings_dep)],
    _rate: Annotated[None, Depends(user_rate_limit("send"))],
) -> ApplicationReviewOut:
    """Notifica (email se SMTP c'e', sempre in-app) la richiesta di revisione.

    Ripetere la richiesta non duplica l'evento e non rimanda la mail: la
    seconda chiamata risponde ``already_requested`` con lo stato corrente.
    """
    repo = ApplicationRepository(client, str(user.user_id))
    row = repo.get(application_id, columns=APPLICATION_COLUMNS)
    if not row:
        raise errors.not_found("application", application_id)

    events = repo.events(application_id)
    if (row.get("review_status") or "not_requested") == "requested":
        return ApplicationReviewOut(
            application=application_out(row, events),
            email_sent=False,
            email_code="already_requested",
        )

    reviewer = (
        payload.reviewer_email or row.get("reviewer_email") or settings.mail_from or ""
    ).strip()
    if not reviewer:
        raise errors.bad_request(
            "Indica l'indirizzo a cui inviare la richiesta di revisione."
        )
    reviewer = normalize_address(reviewer)

    now = to_iso(utcnow())
    updated = (
        repo.request_review(application_id, reviewer_email=reviewer, requested_at=now) or row
    )
    job = JobRepository(client).get_job(str(row["job_id"])) or {}
    title = str(job.get("title") or "la posizione")
    company = str(job.get("company") or "")
    subject = f"Revisione finale: candidatura per {title}"
    if company:
        subject += f" - {company}"
    body = (
        "Ciao,\n\n"
        f"ti chiedo una revisione finale della candidatura per {title}"
        + (f" presso {company}" if company else "")
        + ".\n\nIl CV adattato e la lettera sono pronti: controlla tono, riferimenti "
        "all'azienda e dati di contatto prima dell'invio.\n"
    )
    if payload.note:
        body += f"\nNota: {payload.note}\n"

    email_sent = False
    email_code = "email_not_configured"
    try:
        send_email(settings=settings, to_email=reviewer, subject=subject, body=body)
        email_sent = True
        email_code = "sent"
    except errors.ApiError as exc:
        if exc.code != "email_not_configured":
            raise

    repo.record_event(
        application_id,
        event_type="review_requested",
        to_status=str(updated.get("status") or row.get("status") or "draft"),
        note=f"Revisione finale richiesta a {reviewer}",
    )
    refreshed = repo.get(application_id, columns=APPLICATION_COLUMNS) or updated
    return ApplicationReviewOut(
        application=application_out(refreshed, repo.events(application_id)),
        email_sent=email_sent,
        email_code=email_code,
    )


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
