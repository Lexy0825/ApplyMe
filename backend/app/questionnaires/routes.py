"""HTTP surface for questionnaires and interview practice.

Three groups:
- ``/questionnaires/{token}``: the candidate's page, no account, token only.
- ``/interview``: the B2C practice, authenticated and paid with one AI credit.
- ``/business/v1/questionnaires``: the HR side, verified company only.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, status

from app.api.deps import require_user, service_client, settings_dep, user_rate_limit
from app.business.repository import BusinessRepository
from app.config import Settings
from app.core import errors, quota
from app.core.security import UserContext
from app.db.supabase import SupabaseGateway
from app.questionnaires.models import (
    AnswerResult,
    AnswerSubmission,
    PracticeEvaluateRequest,
    PracticeOut,
    PracticeRequest,
    PublicQuestionnaireOut,
    QuestionnaireCreate,
    QuestionnaireOut,
)
from app.questionnaires.service import QuestionnaireService

router = APIRouter(prefix="/questionnaires", tags=["questionnaires"])
interview_router = APIRouter(prefix="/interview", tags=["interview"])
business_router = APIRouter(prefix="/business/v1/questionnaires", tags=["business"])


def questionnaire_service(
    request: Request,
    settings: Annotated[Settings, Depends(settings_dep)],
    db: Annotated[SupabaseGateway, Depends(service_client)],
) -> QuestionnaireService:
    service = QuestionnaireService(settings, db)
    service.base_url = str(request.base_url).rstrip("/")
    return service


def public_rate_limit(request: Request) -> None:
    """Cap the public page per IP: the token is the only credential."""
    limiter = getattr(request.app.state, "questionnaire_rate_limiter", None)
    if limiter is None:
        return
    retry_after = limiter.hit(request.client.host if request.client else "unknown")
    if retry_after is not None:
        raise errors.ApiError(
            429,
            errors.RATE_LIMITED,
            "Troppe richieste. Attendi e riprova.",
            details={"retry_after_seconds": retry_after},
        )


# --- candidate page ------------------------------------------------------
@router.get(
    "/{token}",
    response_model=PublicQuestionnaireOut,
    summary="Questionario aperto dal link del candidato",
)
def public_questionnaire(
    token: str,
    service: Annotated[QuestionnaireService, Depends(questionnaire_service)],
    _rate: Annotated[None, Depends(public_rate_limit)],
) -> PublicQuestionnaireOut:
    return PublicQuestionnaireOut.model_validate(service.public(token))


@router.post(
    "/{token}/submit",
    response_model=AnswerResult,
    summary="Invia le risposte del candidato",
)
def submit_questionnaire(
    token: str,
    payload: AnswerSubmission,
    service: Annotated[QuestionnaireService, Depends(questionnaire_service)],
    _rate: Annotated[None, Depends(public_rate_limit)],
) -> AnswerResult:
    return service.submit(token, payload)


# --- B2C practice --------------------------------------------------------
@interview_router.post(
    "/practice",
    response_model=PracticeOut,
    summary="Quattro domande di prova dall'annuncio e dal CV",
)
def practice(
    payload: PracticeRequest,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[QuestionnaireService, Depends(questionnaire_service)],
    settings: Annotated[Settings, Depends(settings_dep)],
    db: Annotated[SupabaseGateway, Depends(service_client)],
    _rate: Annotated[None, Depends(user_rate_limit("llm"))],
) -> PracticeOut:
    # One credit per generated interview, like a tailored CV or a letter.
    quota.consume_credits(
        db,
        user_id=str(user.user_id),
        kind="interview",
        settings=settings,
    )
    questions = service.practice(user_id=str(user.user_id), job_id=str(payload.job_id))
    return PracticeOut(questions=questions)


@interview_router.post(
    "/evaluate",
    response_model=AnswerResult,
    summary="Valuta le risposte dell'esercitazione",
)
def evaluate_practice(
    payload: PracticeEvaluateRequest,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[QuestionnaireService, Depends(questionnaire_service)],
    _rate: Annotated[None, Depends(user_rate_limit("llm"))],
) -> AnswerResult:
    return service.evaluate_practice(payload)


# --- HR side -------------------------------------------------------------
def _verified_company(user: UserContext, db: Any) -> dict[str, Any]:
    account = BusinessRepository(db).account_for_user(str(user.user_id))
    if not account:
        raise errors.not_found("business_account", user.user_id)
    if str(account.get("status")) != "verified":
        raise errors.forbidden(
            "Il questionario si crea solo con un'azienda verificata."
        )
    return account


@business_router.post(
    "",
    response_model=QuestionnaireOut,
    status_code=status.HTTP_201_CREATED,
    summary="Crea un questionario per un candidato",
)
def create_questionnaire(
    payload: QuestionnaireCreate,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[QuestionnaireService, Depends(questionnaire_service)],
    db: Annotated[SupabaseGateway, Depends(service_client)],
    _rate: Annotated[None, Depends(user_rate_limit("llm"))],
) -> QuestionnaireOut:
    account = _verified_company(user, db)
    return service.create(
        business_id=str(account["id"]),
        created_by=str(user.user_id),
        payload=payload,
    )


@business_router.get(
    "",
    response_model=list[QuestionnaireOut],
    summary="Questionari dell'azienda",
)
def list_questionnaires(
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[QuestionnaireService, Depends(questionnaire_service)],
    db: Annotated[SupabaseGateway, Depends(service_client)],
    job_id: str | None = None,
) -> list[QuestionnaireOut]:
    account = _verified_company(user, db)
    return service.list_for_business(str(account["id"]), job_id=job_id)


@business_router.get(
    "/{questionnaire_id}",
    summary="Questionario con risposte e punteggio",
)
def questionnaire_detail(
    questionnaire_id: str,
    user: Annotated[UserContext, Depends(require_user)],
    service: Annotated[QuestionnaireService, Depends(questionnaire_service)],
    db: Annotated[SupabaseGateway, Depends(service_client)],
) -> dict[str, Any]:
    account = _verified_company(user, db)
    return service.detail(str(account["id"]), questionnaire_id)
