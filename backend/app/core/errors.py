"""Typed API errors with stable machine-readable codes."""

from __future__ import annotations

from typing import Any

# Stable codes. Clients branch on these, never on the message text.
UNAUTHORIZED = "unauthorized"
INVALID_CREDENTIALS = "invalid_credentials"
EMAIL_ALREADY_REGISTERED = "email_already_registered"
EMAIL_NOT_CONFIRMED = "email_not_confirmed"
CONFIRMATION_INVALID = "confirmation_invalid"
CAPTCHA_INVALID = "captcha_invalid"
FORBIDDEN = "forbidden"
NOT_FOUND = "not_found"
CONFLICT = "conflict"
VALIDATION_ERROR = "validation_error"
METHOD_NOT_ALLOWED = "method_not_allowed"
SUPABASE_NOT_CONFIGURED = "supabase_not_configured"
SERVICE_ROLE_REQUIRED = "service_role_not_configured"
PROVIDER_NOT_CONFIGURED = "provider_not_configured"
PROVIDER_NOT_IMPLEMENTED = "provider_not_implemented"
PROVIDER_ERROR = "provider_error"
PDF_AGENT_NOT_CONFIGURED = "pdf_agent_not_configured"
PDF_AGENT_UNAVAILABLE = "pdf_agent_unavailable"
SOURCE_DISABLED = "source_disabled"
SOURCE_FAILED = "source_failed"
IDEMPOTENCY_KEY_REUSED = "idempotency_key_reused"
IDEMPOTENCY_IN_PROGRESS = "idempotency_in_progress"
TRANSITION_NOT_ALLOWED = "transition_not_allowed"
APPROVAL_REQUIRED = "approval_required"
RATE_LIMITED = "rate_limited"
UPSTREAM_ERROR = "upstream_error"
QUOTA_EXCEEDED = "quota_exceeded"
QUOTA_UNAVAILABLE = "quota_unavailable"
LLM_RATE_LIMITED = "llm_rate_limited"
LLM_INPUT_TOO_LARGE = "llm_input_too_large"
RECIPIENT_DOMAIN_MISMATCH = "recipient_domain_mismatch"
PURGE_INCOMPLETE = "purge_incomplete"
PLAN_LIMIT_REACHED = "plan_limit_reached"


class ApiError(Exception):
    """An error that maps to a JSON error envelope."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}

    def to_envelope(self, request_id: str | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {
            "error": {
                "code": self.code,
                "message": self.message,
                "details": self.details,
            }
        }
        if request_id:
            body["error"]["request_id"] = request_id
        return body


def unauthorized(message: str = "Missing or invalid bearer token.") -> ApiError:
    return ApiError(401, UNAUTHORIZED, message)


def forbidden(message: str = "Not allowed.") -> ApiError:
    return ApiError(403, FORBIDDEN, message)


def not_found(entity: str, identifier: Any = None) -> ApiError:
    details = {"entity": entity}
    if identifier is not None:
        details["id"] = str(identifier)
    return ApiError(404, NOT_FOUND, f"{entity} not found.", details=details)


def conflict(
    message: str, *, code: str = CONFLICT, details: dict[str, Any] | None = None
) -> ApiError:
    return ApiError(409, code, message, details=details)


def bad_request(message: str, *, code: str = VALIDATION_ERROR) -> ApiError:
    return ApiError(400, code, message)


def quota_exceeded(
    *,
    kind: str,
    limit: int,
    used: int,
    daily_limit: int,
    daily_used: int,
    resets_at: Any = None,
) -> ApiError:
    """The plan for this kind is exhausted: the caller must wait for the reset."""
    reached_daily = daily_limit > 0 and daily_used >= daily_limit
    message = (
        f"Limite giornaliero raggiunto per {kind}: riprova domani."
        if reached_daily
        else f"Limite mensile raggiunto per {kind}: si azzera il primo del mese."
    )
    return ApiError(
        429,
        QUOTA_EXCEEDED,
        message,
        details={
            "kind": kind,
            "limit": daily_limit if reached_daily else limit,
            "used": daily_used if reached_daily else used,
            "resets_at": resets_at.isoformat() if hasattr(resets_at, "isoformat") else resets_at,
        },
    )


def llm_rate_limited(code: str = LLM_RATE_LIMITED) -> ApiError:
    return ApiError(
        429,
        code,
        "Il fornitore del modello è momentaneamente saturo. Riprova tra poco.",
    )


def agent_failure(final: dict[str, Any]) -> ApiError:
    """Map a failed run to an API error, keeping the LLM codes meaningful."""
    code = str(final.get("error_code") or "agent_failed")
    if code == LLM_RATE_LIMITED:
        error = llm_rate_limited()
        error.details["retry_after_seconds"] = 60
        return error
    if code == LLM_INPUT_TOO_LARGE:
        return llm_input_too_large()
    return ApiError(
        502,
        code,
        str(final.get("error_message") or "L'elaborazione non è andata a buon fine."),
    )


def llm_input_too_large() -> ApiError:
    return ApiError(
        422,
        LLM_INPUT_TOO_LARGE,
        "Il testo inviato al modello è troppo lungo. Riduci il CV o l'annuncio.",
    )


def supabase_not_configured() -> ApiError:
    return ApiError(
        503,
        SUPABASE_NOT_CONFIGURED,
        "Supabase is not configured. Set SUPABASE_URL and SUPABASE_ANON_KEY.",
    )


def service_role_required() -> ApiError:
    return ApiError(
        503,
        SERVICE_ROLE_REQUIRED,
        "This operation needs the server-side service role key (SUPABASE_SERVICE_ROLE_KEY).",
    )
