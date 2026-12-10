"""Public authentication endpoints.

Sign-up is intentionally server-side: the CAPTCHA and cookie/marketing consents
are validated before a Supabase user is created. Login returns the normal
Supabase session so the rest of the API keeps verifying JWTs exactly as before.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.deps import auth_rate_limit, gateway, require_user, settings_dep
from app.config import Settings
from app.core import errors
from app.core.captcha import issue_captcha, verify_captcha
from app.core.token_revocation import revoke_token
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
    if not payload.terms_accepted:
        raise errors.bad_request(
            "Devi accettare i Termini e l'Informativa privacy per creare un account.",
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
    request: Request,
    settings: Annotated[Settings, Depends(settings_dep)],
    db: Annotated[SupabaseGateway, Depends(gateway)],
) -> AuthSessionOut:
    limiter = getattr(request.app.state, "login_rate_limiter", None)
    key = payload.email.lower()
    if limiter is not None:
        retry_after = limiter.hit(key)
        if retry_after is not None:
            raise errors.ApiError(
                429,
                errors.RATE_LIMITED,
                "Troppi tentativi di accesso per questa email. Attendi e riprova.",
                details={"retry_after_seconds": retry_after},
            )
    session = SupabaseAuthService(settings, db).sign_in(payload.email, payload.password)
    if limiter is not None:
        limiter.clear(key)
    return session


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke the current Supabase session",
)
def logout(
    user: Annotated[Any, Depends(require_user)],
    settings: Annotated[Settings, Depends(settings_dep)],
    db: Annotated[SupabaseGateway, Depends(gateway)],
) -> Response:
    SupabaseAuthService(settings, db).sign_out(user.token)
    revoke_token(
        user.token,
        float(user.claims.get("exp") or 0),
        client=db.service(),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
