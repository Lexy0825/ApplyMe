"""HTTP surface for ApplyMe for Business."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query, Request, status

from app.api.deps import gateway, require_user, settings_dep
from app.business.models import (
    AdminCompanyOut,
    AdminDecisionRequest,
    CandidateVisibilityOut,
    CandidateVisibilityRequest,
    CompanyAccountOut,
    ContactRequestCreate,
    ContactRequestOut,
    JobDraftCreate,
    JobDraftOut,
    JobDraftUpdate,
    JobRequirements,
    MatchCandidateOut,
    MatchRunCreate,
    MatchRunOut,
    OnboardingOut,
    OnboardingRequest,
)
from app.business.repository import BusinessRepository
from app.business.service import BusinessService, account_out
from app.config import Settings
from app.core import errors
from app.core.security import UserContext
from app.db.supabase import SupabaseGateway

router = APIRouter(prefix="/business/v1", tags=["business"])


def business_service(
    settings: Annotated[Settings, Depends(settings_dep)],
    db: Annotated[SupabaseGateway, Depends(gateway)],
) -> BusinessService:
    return BusinessService(settings, BusinessRepository(db.service()))


@router.get("/me", response_model=CompanyAccountOut, summary="Current company account")
def me(
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[BusinessService, Depends(business_service)],
) -> CompanyAccountOut:
    return account_out(service.account_for(user))


@router.post(
    "/onboarding",
    response_model=OnboardingOut,
    status_code=status.HTTP_201_CREATED,
    summary="Request a company account; notifies the ApplyMe admin",
)
def onboarding(
    payload: OnboardingRequest,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[BusinessService, Depends(business_service)],
) -> OnboardingOut:
    return service.onboard(user, payload.model_dump())


@router.get(
    "/job-drafts",
    response_model=list[JobDraftOut],
    summary="List this company's job drafts",
)
def list_job_drafts(
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[BusinessService, Depends(business_service)],
) -> list[JobDraftOut]:
    return service.list_jobs(user)


@router.post(
    "/job-drafts",
    response_model=JobDraftOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a job draft",
)
def create_job_draft(
    payload: JobDraftCreate,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[BusinessService, Depends(business_service)],
) -> JobDraftOut:
    return service.create_job(
        user, payload.title, payload.description, payload.requirements
    )


@router.get(
    "/job-drafts/{job_id}",
    response_model=JobDraftOut,
    summary="Read one job draft",
)
def get_job_draft(
    job_id: str,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[BusinessService, Depends(business_service)],
) -> JobDraftOut:
    return service.get_job(user, job_id)


@router.patch(
    "/job-drafts/{job_id}",
    response_model=JobDraftOut,
    summary="Edit a job draft or its requirements",
)
def update_job_draft(
    job_id: str,
    payload: JobDraftUpdate,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[BusinessService, Depends(business_service)],
) -> JobDraftOut:
    return service.update_job(
        user,
        job_id,
        title=payload.title,
        description=payload.description,
        provided=payload.requirements,
    )


@router.post(
    "/job-drafts/{job_id}/analyze",
    response_model=JobDraftOut,
    summary="Extract deterministic, editable requirements from the draft",
)
def analyze_job_draft(
    job_id: str,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[BusinessService, Depends(business_service)],
    payload: JobRequirements | None = None,
) -> JobDraftOut:
    return service.analyze_job(user, job_id, payload)


@router.post(
    "/job-drafts/{job_id}/match-runs",
    response_model=MatchRunOut,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Start (or replay) an indexed candidate match",
)
def start_match_run(
    job_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[BusinessService, Depends(business_service)],
    settings: Annotated[Settings, Depends(settings_dep)],
    payload: MatchRunCreate | None = None,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> MatchRunOut:
    limiter = getattr(request.app.state, "business_rate_limiter", None)
    if limiter is not None:
        retry_after = limiter.hit(str(user.user_id))
        if retry_after is not None:
            raise errors.ApiError(
                429,
                errors.RATE_LIMITED,
                "Hai avviato troppi matching. Attendi prima di riprovare.",
                details={"retry_after_seconds": retry_after},
            )
    run, replayed = service.start_run(user, job_id, idempotency_key or "")
    if not replayed:
        if (settings.business_match_execution_mode or "background").lower() == "sync":
            service.execute_run(str(run.id))
            run = service.get_run(user, str(run.id))
        else:
            background_tasks.add_task(service.execute_run, str(run.id))
    return run


@router.get(
    "/match-runs/{run_id}",
    response_model=MatchRunOut,
    summary="Poll a match run, including stage counts",
)
def get_match_run(
    run_id: str,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[BusinessService, Depends(business_service)],
) -> MatchRunOut:
    return service.get_run(user, run_id)


@router.get(
    "/match-runs/{run_id}/candidates",
    response_model=list[MatchCandidateOut],
    summary="Ranked candidates for a completed run",
)
def list_match_candidates(
    run_id: str,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[BusinessService, Depends(business_service)],
    limit: int = Query(default=50, ge=1, le=100),
) -> list[MatchCandidateOut]:
    return service.candidates(user, run_id, limit=limit)


@router.post(
    "/match-results/{result_id}/contact-request",
    response_model=ContactRequestOut,
    status_code=status.HTTP_201_CREATED,
    summary="Ask a candidate to share contact details",
)
def contact_request(
    result_id: str,
    payload: ContactRequestCreate,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[BusinessService, Depends(business_service)],
) -> ContactRequestOut:
    return service.request_contact(user, result_id, payload.message)


@router.put(
    "/candidate-visibility",
    response_model=CandidateVisibilityOut,
    summary="Candidate opt-in/out of recruiter discovery",
)
def candidate_visibility(
    payload: CandidateVisibilityRequest,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[BusinessService, Depends(business_service)],
) -> CandidateVisibilityOut:
    return service.set_candidate_visibility(user, payload.model_dump())


@router.get(
    "/admin/companies",
    response_model=list[AdminCompanyOut],
    summary="Admin queue of company verification requests",
)
def admin_companies(
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[BusinessService, Depends(business_service)],
    company_status: str | None = Query(default=None, alias="status"),
) -> list[AdminCompanyOut]:
    return service.admin_companies(user, company_status)


@router.post(
    "/admin/companies/{business_id}/approve",
    response_model=CompanyAccountOut,
    summary="Approve a company account",
)
def approve_company(
    business_id: str,
    payload: AdminDecisionRequest | None,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[BusinessService, Depends(business_service)],
) -> CompanyAccountOut:
    return service.decide_company(
        user, business_id, "verified", payload.reason if payload else None
    )


@router.post(
    "/admin/companies/{business_id}/reject",
    response_model=CompanyAccountOut,
    summary="Reject a company account",
)
def reject_company(
    business_id: str,
    payload: AdminDecisionRequest | None,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[BusinessService, Depends(business_service)],
) -> CompanyAccountOut:
    return service.decide_company(
        user, business_id, "rejected", payload.reason if payload else None
    )


@router.post(
    "/admin/companies/{business_id}/suspend",
    response_model=CompanyAccountOut,
    summary="Suspend an already verified company",
)
def suspend_company(
    business_id: str,
    payload: AdminDecisionRequest | None,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[BusinessService, Depends(business_service)],
) -> CompanyAccountOut:
    return service.decide_company(
        user, business_id, "suspended", payload.reason if payload else None
    )
