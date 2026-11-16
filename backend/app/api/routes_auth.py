"""Public authentication endpoints.

Sign-up is intentionally server-side: the CAPTCHA and cookie/marketing consents
are validated before a Supabase user is created. Login returns the normal
Supabase session so the rest of the API keeps verifying JWTs exactly as before.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.deps import auth_rate_limit, gateway, settings_dep
from app.config import Settings
from app.core import errors
from app.core.captcha import issue_captcha, verify_captcha
from app.db.supabase import SupabaseGateway
from app.integrations.supabase_auth import SupabaseAuthService
from app.models.auth import (
    AuthSessionOut,
    CaptchaChallenge,
    ConfirmRequest,
    LoginRequest,
    RefreshRequest,
    ResendConfirmationOut,
    ResendConfirmationRequest,
    SignupPendingOut,
    SignupRequest,
)

router = APIRouter(
    prefix="/auth",
    tags=["auth"],
    dependencies=[Depends(auth_rate_limit)],
)


@router.get(
    "/captcha",
    response_model=CaptchaChallenge,
    summary="Issue a signed CAPTCHA challenge for sign-up",
)
def get_captcha(settings: Annotated[Settings, Depends(settings_dep)]) -> CaptchaChallenge:
    return CaptchaChallenge.model_validate(issue_captcha(settings))


@router.post(
    "/signup",
    response_model=SignupPendingOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create an unconfirmed account and send the confirmation email",
)
def signup(
    payload: SignupRequest,
    settings: Annotated[Settings, Depends(settings_dep)],
    db: Annotated[SupabaseGateway, Depends(gateway)],
) -> SignupPendingOut:
    if not payload.cookie_consent:
        raise errors.bad_request(
            "Devi accettare i cookie necessari per creare un account.",
            code=errors.VALIDATION_ERROR,
        )
    verify_captcha(settings, payload.captcha_token, payload.captcha_answer)
    return SupabaseAuthService(settings, db).sign_up(payload)


@router.post(
    "/confirm",
    response_model=AuthSessionOut,
    summary="Consume the Supabase email confirmation and persist consents",
)
def confirm(
    payload: ConfirmRequest,
    settings: Annotated[Settings, Depends(settings_dep)],
    db: Annotated[SupabaseGateway, Depends(gateway)],
) -> AuthSessionOut:
    return SupabaseAuthService(settings, db).confirm(payload)


@router.post(
    "/resend",
    response_model=ResendConfirmationOut,
    summary="Resend the confirmation email",
)
def resend_confirmation(
    payload: ResendConfirmationRequest,
    settings: Annotated[Settings, Depends(settings_dep)],
    db: Annotated[SupabaseGateway, Depends(gateway)],
) -> ResendConfirmationOut:
    return SupabaseAuthService(settings, db).resend(
        payload.email, payload.pending_token
    )


@router.post(
    "/login",
    response_model=AuthSessionOut,
    summary="Sign in with email and password",
)
def login(
    payload: LoginRequest,
    settings: Annotated[Settings, Depends(settings_dep)],
    db: Annotated[SupabaseGateway, Depends(gateway)],
) -> AuthSessionOut:
    return SupabaseAuthService(settings, db).sign_in(payload.email, payload.password)


@router.post(
    "/refresh",
    response_model=AuthSessionOut,
    summary="Refresh a Supabase session",
)
def refresh(
    payload: RefreshRequest,
    settings: Annotated[Settings, Depends(settings_dep)],
    db: Annotated[SupabaseGateway, Depends(gateway)],
) -> AuthSessionOut:
    return SupabaseAuthService(settings, db).refresh(payload.refresh_token)
