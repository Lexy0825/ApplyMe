"""Compatibility surface for the existing frontend.

`frontend/src/lib/api.ts` calls `/api/profile`, `/api/jobs/search`,
`/api/jobs/{id}`, `/api/cv/versions`, `/api/cv/tailoring/{jobId}/changes`,
`/api/applications` and `/api/letters/{jobId}` and expects its own view models
(camelCase). The canonical, documented API is `/v1`; this module adapts the
existing client without duplicating business logic.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.deps import (
    execute_started_run,
    orchestrator,
    require_user,
    service_client,
    settings_dep,
    user_client,
    user_rate_limit,
)
from app.api.routes_jobs import ManualJobIn, create_manual_job_row
from app.api.routes_usage import usage_payload
from app.api.serializers import cv_version_out, job_out
from app.core.time import to_iso, utcnow
from app.db.repositories.applications import APPLICATION_COLUMNS, ApplicationRepository
from app.db.repositories.cv import VERSION_COLUMNS, CvVersionRepository
from app.db.repositories.jobs import JobRepository, SavedJobRepository
from app.db.repositories.letters import LETTER_COLUMNS
from app.db.repositories.matches import MatchRepository
from app.db.repositories.profiles import ProfileFactRepository, ProfileRepository
from app.integrations.contact import contact_for_url
from app.models.cv import CvVersionOut
from app.models.enums import ApplicationStatus, RunKind, TailoringStatus
from app.models.jobs import JobSearchFilters
from app.orchestration.runner import Orchestrator

router = APIRouter(prefix="/api", tags=["frontend-compat"])

TAILORING_COLUMNS = (
    "id,job_id,base_version_id,status,proposal,warnings,produced_version_id,run_id,"
    "created_at,decided_at"
)


class ApplicationStatusIn(BaseModel):
    """Status change recorded by the application tracker."""

    status: ApplicationStatus
    note: str | None = Field(default=None, max_length=1000)


def _application_view(
    repo: ApplicationRepository, row: dict[str, Any], job: dict[str, Any]
) -> dict[str, Any]:
    events = repo.events(row["id"])
    status = str(row.get("status") or "draft")
    next_action = {
        "draft": "Completa CV e lettera, poi invia la candidatura.",
        "ready": "CV e lettera sono pronti: invia la candidatura.",
        "submitted_manually": "Candidatura inviata: attendi il riscontro.",
        "interviewing": "Colloquio in corso: prepara i dettagli e ringrazia.",
        "offer": "Offerta ricevuta: valuta i termini prima di rispondere.",
        "rejected": "Risposta negativa: archivia e riparti da un altro annuncio.",
        "withdrawn": "Candidatura ritirata: nessuna azione richiesta.",
        "archived": "Candidatura archiviata: nessuna azione richiesta.",
    }.get(status, "Aggiorna lo stato quando ricevi una risposta.")
    if (row.get("review_status") or "") == "requested":
        next_action = "Revisione finale richiesta: attendi il riscontro prima di inviare."
    return {
        "id": row["id"],
        "jobId": row["job_id"],
        "company": job.get("company") or "Azienda non indicata",
        "role": job.get("title") or "Ruolo non indicato",
        "status": status,
        "updatedAt": row.get("updated_at"),
        "reviewStatus": row.get("review_status") or "not_requested",
        "reviewRequestedAt": row.get("review_requested_at"),
        "reviewerEmail": row.get("reviewer_email"),
        "nextAction": next_action,
        "events": [
            {
                "at": event.get("occurred_at"),
                "label": event.get("note")
                or f"{event.get('event_type')} → {event.get('to_status') or ''}".strip(),
                "actor": "user",
            }
            for event in events
        ],
    }


class TailoringAcceptIn(BaseModel):
    """Texts the user kept after reviewing the proposal.

    Empty means "accept the whole proposal"; the original CV version is never
    modified either way.
    """

    accepted: list[str] = Field(default_factory=list, max_length=500)
    note: str | None = Field(default=None, max_length=500)


def _match_payload(row: dict[str, Any] | None) -> dict[str, Any] | None:
    """A small, UI-friendly match object on top of the stored breakdown."""
    if not row:
        return None
    breakdown = row.get("breakdown") or {}
    reasons: list[str] = []
    profile_match = False
    for component in breakdown.get("components") or []:
        key = component.get("key")
        if key in {"skills", "title"} and float(component.get("score") or 0) > 0:
            profile_match = True
        if float(component.get("score") or 0) <= 0:
            continue
        detail = str(component.get("detail") or "").strip()
        if key in {"skills", "title", "location", "seniority"} and detail:
            reasons.append(detail)
    if not profile_match:
        # Even a poor match must explain itself instead of showing only a
        # location; the user can see that no profile skill/title matched.
        reasons = [
            "Nessuna competenza del profilo citata nell'annuncio",
            "Nessuna parola del profilo nel titolo",
            *reasons,
        ]
    return {
        "score": round(float(row.get("score") or 0), 1),
        "rank": row.get("rank"),
        "reasons": reasons[:3],
        "breakdown": breakdown,
    }


@router.get("/profile", summary="Profile in the frontend's view model")
def compat_profile(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> dict[str, Any]:
    uid = str(user.user_id)
    row = ProfileRepository(client, uid).get_for_user()
    facts = ProfileFactRepository(client, uid).list(limit=500)
    preferences = (row or {}).get("preferences") or {}
    links = (row or {}).get("links") or {}
    return {
        "id": str((row or {}).get("id") or ""),
        "headline": (row or {}).get("headline") or "",
        "summary": (row or {}).get("summary") or "",
        "location": (row or {}).get("location") or "",
        "seniority": (row or {}).get("seniority") or "",
        "yearsExperience": (row or {}).get("years_experience") or 0,
        "links": [
            {"label": label, "url": url, "source": "manual"} for label, url in links.items()
        ],
        "facts": [
            {
                "id": fact["id"],
                "kind": fact["kind"],
                "label": fact["label"],
                "detail": fact.get("detail"),
                "source": fact["source"],
                "confidence": fact.get("confidence"),
                "category": (fact.get("provenance") or {}).get("category"),
                "isVerified": bool(fact.get("is_verified")),
            }
            for fact in facts
        ],
        "preferences": {
            "targetRoles": preferences.get("target_roles", []),
            "locations": preferences.get("locations", []),
            "remoteOnly": bool(preferences.get("remote_only")),
            "salaryTarget": preferences.get("salary_target"),
        },
        "updatedAt": (row or {}).get("updated_at"),
    }


@router.get("/jobs/search", summary="Search jobs in the frontend's view model")
def compat_search(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(service_client)],
    run_orchestrator: Annotated[Orchestrator, Depends(orchestrator)],
    settings: Annotated[Any, Depends(settings_dep)],
    keywords: str = Query(default="developer", max_length=200),
    location: str | None = None,
    remote: bool | None = None,
    salary_min: float | None = Query(default=None, ge=0),
    salary_currency: str | None = Query(default="EUR", max_length=8),
    seniority: str | None = None,
    job_types: list[str] = Query(default_factory=list),  # noqa: B008
    posted_within_days: int | None = Query(default=None, ge=1, le=90),
    # FastAPI reads Query() defaults from the signature itself (B008 is expected here).
    sources: list[str] = Query(default_factory=list),  # noqa: B008
    company: str | None = Query(default=None, max_length=200),
    exclude_companies: list[str] = Query(default_factory=list),  # noqa: B008
    exclude_keywords: list[str] = Query(default_factory=list),  # noqa: B008
    skills: list[str] = Query(default_factory=list),  # noqa: B008
    work_modes: list[str] = Query(default_factory=list),  # noqa: B008
    limit: int = 25,
) -> dict[str, Any]:
    filters = JobSearchFilters(
        keywords=keywords,
        location=location,
        remote=remote,
        salary_min=salary_min,
        salary_currency=salary_currency,
        seniority=seniority,
        job_types=job_types,
        posted_within_days=posted_within_days,
        sources=sources,
        company=company,
        exclude_companies=exclude_companies,
        exclude_keywords=exclude_keywords,
        skills=skills,
        work_modes=work_modes,
        limit=min(limit, 100),
    )
    run = run_orchestrator.start(
        kind=RunKind.SEARCH, intent={"filters": filters.model_dump(mode="json", exclude_none=True)}
    )
    final = execute_started_run(run_orchestrator, run, settings)
    if final.get("state") == "failed":
        # Senza questo controllo un passo fallito tornava 200 con liste vuote:
        # la UI mostrava "0 annunci" invece dell'errore.
        from app.core import errors

        raise errors.ApiError(
            502,
            final.get("error_code") or errors.SOURCE_FAILED,
            final.get("error_message") or "The search run failed.",
        )
    steps = run_orchestrator.store.list_steps(str(final["id"]))
    search_output = next(
        (row.get("output") or {} for row in steps if row.get("step_key") == "job_search"), {}
    )
    agent_output = (
        search_output.get("output")
        if isinstance(search_output.get("output"), dict)
        else search_output
    )
    job_ids = [str(job) for job in (agent_output.get("job_ids") or []) if job]
    rows = JobRepository(client).by_ids(job_ids)
    matches = MatchRepository(client, str(user.user_id)).for_jobs(job_ids)
    saved = SavedJobRepository(client, str(user.user_id)).saved_ids()
    listings = []
    for row in rows:
        payload = job_out(row, saved=str(row["id"]) in saved).model_dump(mode="json")
        payload["match"] = _match_payload(matches.get(str(row["id"])))
        listings.append(payload)
    # Il ranking è il criterio principale: a parità di punteggio vince l'annuncio
    # più recente. Nessun punteggio viene inventato lato browser.
    listings.sort(
        key=lambda item: (
            float((item.get("match") or {}).get("score") or 0),
            item.get("posted_at") or "",
        ),
        reverse=True,
    )
    listings = listings[: min(limit, 100)]
    filtered_out = agent_output.get("filtered_out") or {}
    return {
        "query": keywords,
        "listings": listings,
        "sources": agent_output.get("sources") or [],
        "warnings": search_output.get("warnings") or agent_output.get("warnings") or [],
        # Perché una ricerca può tornare vuota: quanti annunci sono arrivati
        # dalle fonti e quale filtro li ha scartati.
        "filterImpact": {
            "considered": int(agent_output.get("considered") or 0),
            "dropped": int(filtered_out.get("total") or 0),
            "byFilter": filtered_out.get("by_filter") or {},
            "keywordSuggestion": filtered_out.get("keyword_suggestion"),
        },
        "run_id": str(final["id"]),
        "run_state": final.get("state"),
    }


@router.post("/jobs/manual", summary="Add a listing the user already found")
def compat_add_manual_job(
    payload: ManualJobIn,
    user: Annotated[Any, Depends(require_user)],
    service: Annotated[Any, Depends(service_client)],
    client: Annotated[Any, Depends(user_client)],
    _rate: Annotated[None, Depends(user_rate_limit("search"))],
) -> dict[str, Any]:
    from app.core import errors
    from app.integrations.manual_job import ManualJobError

    try:
        row = create_manual_job_row(service, payload)
    except ManualJobError as exc:
        raise errors.ApiError(
            422, errors.VALIDATION_ERROR, str(exc), details={"field": "url"}
        ) from exc
    saved = SavedJobRepository(client, str(user.user_id)).saved_ids()
    payload_out = job_out(row, saved=str(row["id"]) in saved).model_dump(mode="json")
    return payload_out | {"match": None}


@router.get("/jobs/{job_id}", summary="One job in the frontend's view model")
def compat_job(
    job_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> dict[str, Any]:
    row = JobRepository(client).get_job(job_id)
    if not row:
        from app.core import errors

        raise errors.not_found("job", job_id)
    saved = SavedJobRepository(client, str(user.user_id)).saved_ids()
    match = MatchRepository(client, str(user.user_id)).for_jobs([job_id]).get(job_id)
    payload = job_out(row, saved=job_id in saved).model_dump(mode="json")
    return payload | {"match": _match_payload(match)}


@router.get("/usage", summary="Usage and limits in the frontend's view model")
def compat_usage(
    user: Annotated[Any, Depends(require_user)],
    service: Annotated[Any, Depends(service_client)],
    settings: Annotated[Any, Depends(settings_dep)],
) -> dict[str, Any]:
    return usage_payload(service, str(user.user_id), settings).model_dump(mode="json")


@router.get("/jobs/{job_id}/contact", summary="Recipient email or apply link for a job")
def compat_job_contact(
    job_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    _rate: Annotated[None, Depends(user_rate_limit("search"))],
) -> dict[str, Any]:
    """Legge la pagina originale e ne estrae email o link di candidatura.

    Ogni indirizzo dice anche se appartiene al dominio dell'annuncio: la UI
    chiede conferma solo quando non lo è.
    """
    from app.integrations.email import domain_matches

    row = JobRepository(client).get_job(job_id)
    if not row:
        from app.core import errors

        raise errors.not_found("job", job_id)
    result = contact_for_url(row.get("url"))
    result["email_details"] = [
        {"email": address, "domain_matches_job": domain_matches(address, row.get("url"))}
        for address in result.get("emails") or []
    ]
    return result


@router.get("/cv/versions", summary="CV versions in the frontend's view model")
def compat_cv_versions(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> list[dict[str, Any]]:
    rows = CvVersionRepository(client, str(user.user_id)).list(
        columns=VERSION_COLUMNS, limit=100
    )
    # One lookup for every version, not one query per card: the UI needs the
    # listing a tailored version was created from.
    job_ids = sorted({str(row["job_id"]) for row in rows if row.get("job_id")})
    jobs: dict[str, dict[str, Any]] = {}
    if job_ids:
        job_rows = (
            client.table("jobs")
            .select("id,title,company")
            .in_("id", job_ids)
            .execute()
            .data
            or []
        )
        jobs = {str(job["id"]): job for job in job_rows}
    result: list[dict[str, Any]] = []
    for row in rows:
        job = jobs.get(str(row.get("job_id"))) or {}
        result.append(
            {
                "id": row["id"],
                "label": row.get("change_summary") or f"Versione {row['version_no']}",
                "versionNo": row["version_no"],
                "status": row.get("status"),
                "jobId": row.get("job_id"),
                "jobTitle": job.get("title"),
                "jobCompany": job.get("company"),
                "createdAt": row.get("created_at"),
                "approvedAt": row.get("approved_at"),
                "provenance": row.get("provenance") or {},
                "content": row.get("content") or {},
            }
        )
    return result


@router.delete(
    "/cv/versions/{version_id}",
    status_code=204,
    summary="Delete one CV version from the frontend",
)
def compat_delete_cv_version(
    version_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> None:
    from app.core import errors

    repo = CvVersionRepository(client, str(user.user_id))
    if not repo.get(version_id, columns="id"):
        raise errors.not_found("cv_version", version_id)
    if not repo.delete(version_id):
        raise errors.not_found("cv_version", version_id)


def _latest_tailoring(client: Any, user_id: str, job_id: str) -> dict[str, Any] | None:
    rows = (
        client.table("cv_tailorings")
        .select(TAILORING_COLUMNS)
        .eq("user_id", user_id)
        .eq("job_id", job_id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
        .data
        or []
    )
    return rows[0] if rows else None


def _changes_from_tailoring(row: dict[str, Any]) -> list[dict[str, Any]]:
    proposal = row.get("proposal") or {}
    changes: list[dict[str, Any]] = []
    for section in proposal.get("sections", []):
        for item in section.get("items", []):
            changes.append(
                {
                    "id": f"{row['id']}-{len(changes) + 1}",
                    "section": section.get("heading") or "Sezione",
                    "original": item.get("original") or "",
                    "adapted": item.get("text") or "",
                    "reason": item.get("reason") or "Riordino rispetto all'annuncio",
                    "status": "pending",
                }
            )
    return changes


def _base_cv_version(client: Any, user_id: str) -> dict[str, Any] | None:
    rows = CvVersionRepository(client, user_id).list(columns=VERSION_COLUMNS, limit=100)
    usable = [
        row
        for row in rows
        if row.get("status") in {"draft", "approved"} and bool(row.get("content"))
    ]
    # The original parsed CV (no job) is the right base; a tailored version is
    # only a fallback when the user has nothing else.
    return next((row for row in usable if not row.get("job_id")), usable[0] if usable else None)


@router.get("/cv/tailoring/{job_id}/changes", summary="Tailoring proposal as a diff list")
def compat_tailoring_changes(
    job_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> list[dict[str, Any]]:
    row = _latest_tailoring(client, str(user.user_id), job_id)
    return _changes_from_tailoring(row) if row else []


@router.post(
    "/cv/tailoring/{job_id}",
    summary="Generate a CV adaptation proposal for one job (explicit request)",
)
def compat_create_tailoring(
    job_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(service_client)],
    run_orchestrator: Annotated[Orchestrator, Depends(orchestrator)],
    settings: Annotated[Any, Depends(settings_dep)],
) -> list[dict[str, Any]]:
    from app.core import errors

    if not JobRepository(client).get_job(job_id):
        raise errors.not_found("job", job_id)
    existing = _latest_tailoring(client, str(user.user_id), job_id)
    if existing and existing.get("status") == TailoringStatus.PROPOSED.value:
        return _changes_from_tailoring(existing)
    base = _base_cv_version(client, str(user.user_id))
    if not base:
        raise errors.conflict("Carica e analizza un CV prima di adattarlo.")

    rows = (
        client.table("cv_tailorings")
        .insert(
            {
                "user_id": str(user.user_id),
                "job_id": job_id,
                "base_version_id": base["id"],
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
    tailoring = rows[0]
    run = run_orchestrator.start(
        kind=RunKind.TAILORING,
        intent={
            "tailoring_id": tailoring["id"],
            "job_id": job_id,
            "base_version_id": base["id"],
        },
    )
    client.table("cv_tailorings").update({"run_id": run["id"]}).eq(
        "id", tailoring["id"]
    ).execute()
    final = execute_started_run(run_orchestrator, run, settings)
    refreshed = _latest_tailoring(client, str(user.user_id), job_id) or tailoring
    if final.get("state") == "failed":
        client.table("cv_tailorings").update(
            {
                "status": TailoringStatus.FAILED.value,
                "warnings": [final.get("error_message") or "Adattamento non riuscito."],
            }
        ).eq("id", tailoring["id"]).execute()
        raise errors.ApiError(
            502,
            final.get("error_code") or "agent_failed",
            final.get("error_message") or "Adattamento non riuscito.",
        )
    return _changes_from_tailoring(refreshed)


@router.post(
    "/cv/tailoring/{job_id}/accept",
    response_model=CvVersionOut,
    summary="Accept the reviewed proposal and create a draft CV version",
)
def compat_accept_tailoring(
    job_id: str,
    payload: TailoringAcceptIn,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(service_client)],
) -> Any:
    from app.core import errors
    from app.core.time import to_iso, utcnow

    row = _latest_tailoring(client, str(user.user_id), job_id)
    if not row:
        raise errors.not_found("cv_tailoring", job_id)
    if row.get("status") != TailoringStatus.PROPOSED.value:
        raise errors.conflict("Questa proposta è già stata decisa.")

    proposal = row.get("proposal") or {}
    accepted = set(payload.accepted or [])
    sections: list[dict[str, Any]] = []
    for section in proposal.get("sections", []):
        items = [
            item
            for item in section.get("items", [])
            if not accepted or item.get("text") in accepted
        ]
        if items:
            sections.append({**section, "items": items})
    if not sections:
        raise errors.bad_request("Accetta almeno una modifica prima di approvare il CV.")

    filtered = {**proposal, "sections": sections}
    base = CvVersionRepository(client, str(user.user_id)).require(
        row["base_version_id"], columns="id,document_id,content"
    )
    content = dict(base.get("content") or {})
    content["tailored_sections"] = sections
    content["keywords_added"] = proposal.get("keywords_added", [])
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
            "job_id": job_id,
            "provenance": {
                "source": "agent:cv_tailoring",
                "tailoring_id": row["id"],
                "warnings": row.get("warnings") or [],
            },
        }
    )
    client.table("cv_tailorings").update(
        {
            "status": TailoringStatus.ACCEPTED.value,
            "proposal": filtered,
            "produced_version_id": created["id"],
            "decided_at": to_iso(utcnow()),
        }
    ).eq("id", row["id"]).execute()
    return cv_version_out(created)


@router.get("/applications", summary="Applications in the frontend's view model")
def compat_applications(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> list[dict[str, Any]]:
    repo = ApplicationRepository(client, str(user.user_id))
    jobs = JobRepository(client)
    return [
        _application_view(repo, row, jobs.get_job(str(row["job_id"])) or {})
        for row in repo.list_applications(limit=200)
    ]


@router.patch(
    "/applications/{application_id}",
    summary="Update the status of a tracked application",
)
def compat_update_application(
    application_id: str,
    payload: ApplicationStatusIn,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> dict[str, Any]:
    from app.core import errors

    repo = ApplicationRepository(client, str(user.user_id))
    current = repo.get(application_id, columns=APPLICATION_COLUMNS)
    if not current:
        raise errors.not_found("application", application_id)

    target = payload.status.value
    changes: dict[str, Any] = {}
    if target != current.get("status"):
        changes["status"] = target
        if target == "submitted_manually" and not current.get("applied_at"):
            changes["applied_at"] = to_iso(utcnow())
    if payload.note:
        changes["notes"] = payload.note
    updated = repo.update(application_id, changes) if changes else current
    if not updated:
        raise errors.not_found("application", application_id)
    if target != current.get("status"):
        repo.record_event(
            application_id,
            event_type="status_changed",
            from_status=current.get("status"),
            to_status=target,
            note=payload.note or f"Stato aggiornato a {target}",
        )
    elif payload.note:
        repo.record_event(application_id, event_type="note", note=payload.note)
    job = JobRepository(client).get_job(str(updated["job_id"])) or {}
    return _application_view(repo, updated, job)


@router.get("/letters/{job_id}", summary="Latest cover letter in the frontend's view model")
def compat_letter(
    job_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> dict[str, Any]:
    rows = (
        client.table("cover_letters")
        .select(LETTER_COLUMNS)
        .eq("user_id", str(user.user_id))
        .eq("job_id", job_id)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
        .data
        or []
    )
    if not rows:
        from app.core import errors

        raise errors.not_found("cover_letter", job_id)
    row = rows[0]
    return {
        "id": row["id"],
        "jobId": row["job_id"],
        "cvVersionId": row.get("cv_version_id"),
        "content": row.get("content") or "",
        "tone": row.get("tone") or "professionale",
        "status": row.get("status") or "draft",
        "updatedAt": row.get("created_at"),
        "isMock": bool(row.get("is_mock")),
        "warnings": row.get("warnings") or [],
    }
