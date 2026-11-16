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
