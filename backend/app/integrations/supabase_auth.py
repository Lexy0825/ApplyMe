"""Server-side Supabase Auth calls for the ApplyMe sign-up and login flow.

The public sign-up endpoint creates an *unconfirmed* Supabase user. Consents are
carried in a short-lived signed token attached to the confirmation redirect and
are written to the account only after Supabase has verified the email. Passwords
and tokens never reach logs.
"""

from __future__ import annotations

import time
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx

from app.config import Settings
from app.core import errors
from app.core.pending_signup import (
    PendingSignup,
    PendingSignupError,
    issue_pending_signup,
    read_pending_signup,
)
from app.core.time import to_iso, utcnow
from app.logging import get_logger
from app.models.auth import (
    AuthSessionOut,
    ConfirmRequest,
    ResendConfirmationOut,
    SignupPendingOut,
    SignupRequest,
    session_from_supabase,
)

logger = get_logger("auth")


def _response_detail(response: httpx.Response) -> str:
    try:
        data = response.json()
    except ValueError:
        return ""
    if not isinstance(data, dict):
        return ""
    return str(
        data.get("msg")
        or data.get("message")
        or data.get("error_description")
        or data.get("error_code")
        or ""
    )


def _response_code(response: httpx.Response) -> str:
    try:
        data = response.json()
    except ValueError:
        return ""
    if not isinstance(data, dict):
        return ""
    return str(data.get("error_code") or data.get("code") or "")


class SupabaseAuthService:
    def __init__(self, settings: Settings, gateway: Any) -> None:
        self._settings = settings
        self._gateway = gateway

    @property
    def _base_url(self) -> str:
        return (self._settings.supabase_url or "").rstrip("/")

    def _headers(self, key: str) -> dict[str, str]:
        return {
            "apikey": key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _service_headers(self) -> dict[str, str]:
        return {
            **self._headers(self._settings.supabase_service_role_key),
            "Authorization": f"Bearer {self._settings.supabase_service_role_key}",
        }

    def _confirmation_invalid(self) -> errors.ApiError:
        return errors.ApiError(
            400,
            errors.CONFIRMATION_INVALID,
            "Il link di conferma non è valido o è già stato usato. "
            "Richiedi un nuovo invio.",
        )

    def _email_not_confirmed(self) -> errors.ApiError:
        return errors.ApiError(
            403,
            errors.EMAIL_NOT_CONFIRMED,
            "Devi confermare il tuo indirizzo email prima di accedere. "
            "Controlla la posta o richiedi un nuovo link.",
            details={"can_resend": True},
        )

    def _redirect_url(self, pending_token: str, email: str) -> str:
        base = self._settings.auth_confirm_redirect_url or (
            "http://127.0.0.1:5173/auth/conferma"
        )
        parts = urlsplit(base)
        query = [
            (key, value)
            for key, value in parse_qsl(parts.query)
            if key not in {"pending", "email"}
        ]
        query.extend([("pending", pending_token), ("email", email)])
        return urlunsplit(
            (parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)
        )

    def _token_request(self, body: dict[str, str], *, grant_type: str) -> AuthSessionOut:
        if not self._settings.supabase_configured:
            raise errors.supabase_not_configured()
        try:
            response = httpx.post(
                f"{self._base_url}/auth/v1/token",
                params={"grant_type": grant_type},
                headers=self._headers(self._settings.supabase_anon_key),
                json=body,
                timeout=20.0,
            )
        except httpx.HTTPError as exc:
            logger.warning("auth_provider_unreachable")
            raise errors.ApiError(
                502,
                errors.UPSTREAM_ERROR,
                "Il servizio di autenticazione non è raggiungibile.",
            ) from exc

        if response.status_code >= 400:
            code = _response_code(response)
            if code == "email_not_confirmed":
                raise self._email_not_confirmed()
            logger.info("auth_token_rejected", extra={"status": response.status_code})
            message = (
                "Email o password non corretti."
                if grant_type == "password"
                else "Sessione scaduta. Accedi di nuovo."
            )
            raise errors.ApiError(401, errors.INVALID_CREDENTIALS, message)

        try:
            payload = response.json()
            user = payload.get("user") or {}
            if not user.get("email_confirmed_at"):
                raise self._email_not_confirmed()
            return session_from_supabase(payload)
        except errors.ApiError:
            raise
        except (ValueError, TypeError, AttributeError) as exc:
            logger.warning("auth_token_malformed")
            raise errors.ApiError(
                502,
                errors.UPSTREAM_ERROR,
                "Il servizio di autenticazione ha restituito una risposta non valida.",
            ) from exc

    def sign_in(self, email: str, password: str) -> AuthSessionOut:
        return self._token_request(
            {"email": email, "password": password}, grant_type="password"
        )

    def refresh(self, refresh_token: str) -> AuthSessionOut:
        return self._token_request(
            {"refresh_token": refresh_token}, grant_type="refresh_token"
        )

    def sign_out(self, access_token: str) -> None:
        """Best-effort Supabase session revocation.

        The local session is cleared by the client regardless; a provider outage
        must not turn a logout into a stuck screen. The refresh token is revoked
        server-side when Supabase is reachable.
        """
        if not access_token or not self._settings.supabase_configured:
            return
        try:
            response = httpx.post(
                f"{self._base_url}/auth/v1/logout",
                headers={
                    **self._headers(self._settings.supabase_anon_key),
                    "Authorization": f"Bearer {access_token}",
                },
                timeout=10.0,
            )
            if response.status_code >= 400:
                logger.info(
                    "auth_logout_rejected", extra={"status": response.status_code}
                )
        except httpx.HTTPError:
            logger.warning("auth_logout_unreachable")

    def sign_up(self, payload: SignupRequest) -> SignupPendingOut:
        if not self._settings.supabase_configured:
            raise errors.supabase_not_configured()
        if not self._settings.service_role_configured:
            raise errors.service_role_required()

        pending_token = issue_pending_signup(
            self._settings,
            email=payload.email,
            full_name=payload.full_name,
            cookie_consent=payload.cookie_consent,
            marketing_consent=payload.marketing_consent,
            terms_version=payload.terms_version,
        )
        redirect_url = self._redirect_url(pending_token, payload.email)
        try:
            response = httpx.post(
                f"{self._base_url}/auth/v1/signup",
                params={"redirect_to": redirect_url},
                headers=self._headers(self._settings.supabase_anon_key),
                json={
                    "email": payload.email,
                    "password": payload.password,
                    "data": {"full_name": payload.full_name},
                },
                timeout=20.0,
            )
        except httpx.HTTPError as exc:
            logger.warning("auth_provider_unreachable")
            raise errors.ApiError(
                502,
                errors.UPSTREAM_ERROR,
                "Il servizio di autenticazione non è raggiungibile.",
            ) from exc

        if response.status_code == 429:
            logger.info("auth_signup_email_rate_limited", extra={"status": response.status_code})
            if self._settings.auth_signup_admin_fallback:
                return self._create_unconfirmed_without_email(payload, pending_token)
            raise errors.ApiError(
                429,
                errors.RATE_LIMITED,
                "Troppe email di conferma inviate. Attendi qualche minuto e riprova.",
                details={"retry_after_seconds": 60},
            )
        if response.status_code >= 400:
            detail = _response_detail(response).lower()
            if "already" in detail or "registered" in detail or "exists" in detail:
                raise errors.conflict(
                    "Esiste già un account con questa email.",
                    code=errors.EMAIL_ALREADY_REGISTERED,
                )
            logger.info("auth_signup_rejected", extra={"status": response.status_code})
            raise errors.bad_request(
                "Registrazione non riuscita. Controlla i dati e riprova."
            )

        try:
            data = response.json()
            user = data.get("user") or data
            user_id = str(user.get("id") or "")
        except (ValueError, TypeError, AttributeError) as exc:
            logger.warning("auth_signup_malformed")
            raise errors.ApiError(
                502,
                errors.UPSTREAM_ERROR,
                "Il servizio di autenticazione ha restituito una risposta non valida.",
            ) from exc

        if not user_id:
            logger.warning("auth_signup_malformed")
            raise errors.ApiError(
                502,
                errors.UPSTREAM_ERROR,
                "Il servizio di autenticazione ha restituito una risposta non valida.",
            )
        if data.get("access_token") or user.get("email_confirmed_at"):
            logger.error("auth_signup_autoconfirmed")
            raise errors.ApiError(
                502,
                errors.PROVIDER_ERROR,
                "La conferma email non è attiva su Supabase: configura 'Confirm email'.",
            )
        if not user.get("identities"):
            raise errors.conflict(
                "Esiste già un account con questa email.",
                code=errors.EMAIL_ALREADY_REGISTERED,
            )

        return SignupPendingOut(
            email=payload.email,
            pending_token=pending_token,
            message=(
                "Ti abbiamo inviato un link di conferma. "
                "L'account sarà attivo solo dopo il clic sull'indirizzo email."
            ),
        )

    def _create_unconfirmed_without_email(
        self, payload: SignupRequest, pending_token: str
    ) -> SignupPendingOut:
        """Local-only fallback when Supabase's mailer is rate-limited.

        The user is created with ``email_confirm: false``; it is still unusable
        until a confirmation link is generated or delivered. This path never
        writes consents to the account.
        """
        try:
            response = httpx.post(
                f"{self._base_url}/auth/v1/admin/users",
                headers=self._service_headers(),
                json={
                    "email": payload.email,
                    "password": payload.password,
                    "email_confirm": False,
                    "user_metadata": {"full_name": payload.full_name},
                },
                timeout=20.0,
            )
        except httpx.HTTPError as exc:
            logger.warning("auth_provider_unreachable")
            raise errors.ApiError(
                502,
                errors.UPSTREAM_ERROR,
                "Il servizio di autenticazione non è raggiungibile.",
            ) from exc
        if response.status_code >= 400:
            detail = _response_detail(response).lower()
            if "already" in detail or "registered" in detail or "exists" in detail:
                raise errors.conflict(
                    "Esiste già un account con questa email.",
                    code=errors.EMAIL_ALREADY_REGISTERED,
                )
            logger.warning(
                "auth_signup_fallback_rejected", extra={"status": response.status_code}
            )
            raise errors.bad_request(
                "Registrazione non riuscita. Controlla i dati e riprova."
            )
        logger.warning("auth_signup_admin_fallback_used")
        return SignupPendingOut(
            email=payload.email,
            pending_token=pending_token,
            email_sent=False,
            message=(
                "Account creato in attesa di conferma. Supabase non ha potuto inviare "
                "l'email in questo momento: richiedi un nuovo link dalla pagina di attesa."
            ),
        )

    def _read_pending(self, token: str | None) -> PendingSignup | None:
        if not token:
            return None
        try:
            return read_pending_signup(self._settings, token)
        except PendingSignupError:
            logger.warning("auth_pending_consent_invalid")
            return None

    def _confirmed_session(
        self, payload: ConfirmRequest
    ) -> tuple[AuthSessionOut, dict[str, Any]]:
        if payload.token_hash:
            try:
                response = httpx.post(
                    f"{self._base_url}/auth/v1/verify",
                    headers=self._headers(self._settings.supabase_anon_key),
                    json={"token_hash": payload.token_hash, "type": payload.type},
                    timeout=20.0,
                )
            except httpx.HTTPError as exc:
                logger.warning("auth_provider_unreachable")
                raise errors.ApiError(
                    502,
                    errors.UPSTREAM_ERROR,
                    "Il servizio di autenticazione non è raggiungibile.",
                ) from exc
            if response.status_code >= 400:
                logger.info(
                    "auth_confirmation_rejected",
                    extra={"status": response.status_code},
                )
                raise self._confirmation_invalid()
            try:
                data = response.json()
                user = data.get("user") or {}
                if not user.get("email_confirmed_at"):
                    raise self._email_not_confirmed()
                return session_from_supabase(data), user
            except errors.ApiError:
                raise
            except (ValueError, TypeError, AttributeError) as exc:
                logger.warning("auth_confirmation_malformed")
                raise errors.ApiError(
                    502,
                    errors.UPSTREAM_ERROR,
                    "Il servizio di autenticazione ha restituito una risposta non valida.",
                ) from exc

        access_token = payload.access_token or ""
        refresh_token = payload.refresh_token or ""
        try:
            response = httpx.get(
                f"{self._base_url}/auth/v1/user",
                headers={
                    **self._headers(self._settings.supabase_anon_key),
                    "Authorization": f"Bearer {access_token}",
                },
                timeout=20.0,
            )
        except httpx.HTTPError as exc:
            logger.warning("auth_provider_unreachable")
            raise errors.ApiError(
                502,
                errors.UPSTREAM_ERROR,
                "Il servizio di autenticazione non è raggiungibile.",
            ) from exc
        if response.status_code >= 400:
            logger.info(
                "auth_confirmation_rejected", extra={"status": response.status_code}
            )
            raise self._confirmation_invalid()
        try:
            user = response.json()
            if not user.get("email_confirmed_at"):
                raise self._email_not_confirmed()
            data = {
                "access_token": access_token,
                "refresh_token": refresh_token,
                "expires_at": payload.expires_at or int(time.time()) + 3600,
                "expires_in": payload.expires_in or 3600,
                "user": user,
            }
            return session_from_supabase(data), user
        except errors.ApiError:
            raise
        except (ValueError, TypeError, AttributeError) as exc:
            logger.warning("auth_confirmation_malformed")
            raise errors.ApiError(
                502,
                errors.UPSTREAM_ERROR,
                "Il servizio di autenticazione ha restituito una risposta non valida.",
            ) from exc

    def confirm(self, payload: ConfirmRequest) -> AuthSessionOut:
        session, user = self._confirmed_session(payload)
        pending = self._read_pending(payload.pending_token)
        if pending and pending.email == str(user.get("email") or "").strip().lower():
            self._apply_consents(str(user.get("id")), user, pending)
            session = session.model_copy(
                update={
                    "user": session.user.model_copy(
                        update={
                            "full_name": pending.full_name,
                            "marketing_consent": pending.marketing_consent,
                        }
                    )
                }
            )
        elif pending:
            logger.warning("auth_pending_consent_email_mismatch")
        return session

    def _apply_consents(
        self, user_id: str, user: dict[str, Any], pending: PendingSignup
    ) -> None:
        """Write consents only after Supabase has confirmed the email address."""
        if not user_id:
            logger.warning("auth_consent_missing_user")
            return
        now = to_iso(utcnow())
        metadata = dict(user.get("user_metadata") or {})
        metadata.update(
            {
                "full_name": pending.full_name,
                "marketing_consent": pending.marketing_consent,
                "marketing_consent_at": now if pending.marketing_consent else None,
                "cookie_consent_at": now,
                "terms_version": pending.terms_version,
                "terms_accepted_at": now,
            }
        )
        try:
            response = httpx.put(
                f"{self._base_url}/auth/v1/admin/users/{user_id}",
                headers=self._service_headers(),
                json={"user_metadata": metadata},
                timeout=20.0,
            )
            if response.status_code >= 400:
                logger.warning(
                    "auth_consent_metadata_failed",
                    extra={"status": response.status_code},
                )
        except httpx.HTTPError:
            logger.warning("auth_consent_metadata_unreachable")

        try:
            service = self._gateway.service()
            rows = (
                service.table("profiles")
                .select("preferences")
                .eq("user_id", user_id)
                .limit(1)
                .execute()
                .data
                or []
            )
            preferences = dict(rows[0].get("preferences") or {}) if rows else {}
            preferences.update(
                {
                    "display_name": pending.full_name,
                    "marketing_consent": pending.marketing_consent,
                    "marketing_consent_at": now if pending.marketing_consent else None,
                    "cookie_consent_at": now,
                    "terms_version": pending.terms_version,
                    "terms_accepted_at": now,
                }
            )
            service.table("profiles").upsert(
                {
                    "user_id": user_id,
                    "preferences": preferences,
                    "terms_version": pending.terms_version or None,
                    "terms_accepted_at": now,
                },
                on_conflict="user_id",
            ).execute()
        except Exception as exc:  # noqa: BLE001 - auth metadata still carries consent
            logger.warning(
                "auth_consent_profile_not_stored",
                extra={"reason": exc.__class__.__name__},
            )

    def delete_user(self, user_id: str) -> bool:
        """Delete the Supabase Auth user through the admin API.

        Used by the privacy purge when the user asks to remove the account and
        not only the application data. Callers delete application rows first:
        after this call the user's JWT is useless.
        """
        if not self._settings.service_role_configured:
            raise errors.service_role_required()
        if not user_id:
            raise errors.bad_request("Account non identificato.")
        try:
            response = httpx.delete(
                f"{self._base_url}/auth/v1/admin/users/{user_id}",
                headers=self._service_headers(),
                timeout=20.0,
            )
        except httpx.HTTPError as exc:
            logger.warning("auth_admin_delete_unreachable")
            raise errors.ApiError(
                502,
                errors.UPSTREAM_ERROR,
                "Autenticazione non raggiungibile: l'account non è stato eliminato.",
            ) from exc
        if response.status_code >= 400:
            logger.warning(
                "auth_admin_delete_failed", extra={"status": response.status_code}
            )
            raise errors.ApiError(
                502,
                errors.UPSTREAM_ERROR,
                "I dati sono stati cancellati, ma l'account di accesso no. "
                "Riprova o scrivi all'assistenza.",
            )
        return True

    def resend(self, email: str, pending_token: str | None) -> ResendConfirmationOut:
        pending = self._read_pending(pending_token)
        if pending and pending.email != email:
            raise errors.bad_request(
                "Il link appartiene a un'altra email. Torna alla registrazione.",
                code=errors.CONFIRMATION_INVALID,
            )
        redirect_url = (
            self._redirect_url(pending_token, email)
            if pending and pending_token
            else None
        )
        try:
            response = httpx.post(
                f"{self._base_url}/auth/v1/resend",
                params={"redirect_to": redirect_url} if redirect_url else None,
                headers=self._headers(self._settings.supabase_anon_key),
                json={"type": "signup", "email": email},
                timeout=20.0,
            )
        except httpx.HTTPError as exc:
            logger.warning("auth_provider_unreachable")
            raise errors.ApiError(
                502,
                errors.UPSTREAM_ERROR,
                "Il servizio di autenticazione non è raggiungibile.",
            ) from exc
        if response.status_code == 429:
            raise errors.ApiError(
                429,
                errors.RATE_LIMITED,
                "Hai richiesto troppi invii. Attendi qualche minuto e riprova.",
                details={"retry_after_seconds": 60},
            )
        if response.status_code >= 400:
            detail = _response_detail(response).lower()
            if "already" in detail and "confirm" in detail:
                raise errors.bad_request(
                    "Questo indirizzo email è già confermato. Puoi accedere.",
                    code=errors.EMAIL_ALREADY_REGISTERED,
                )
            logger.info("auth_resend_rejected", extra={"status": response.status_code})
            raise errors.bad_request(
                "Non è stato possibile inviare un nuovo link. Riprova più tardi."
            )
        return ResendConfirmationOut(
            sent=True,
            message="Se l'account è in attesa, riceverai un nuovo link di conferma.",
        )
