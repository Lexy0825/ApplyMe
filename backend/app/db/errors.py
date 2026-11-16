"""Translate PostgREST/Postgres failures into typed API errors.

Policy denials surface as 403 instead of leaking row contents, and unique
violations as 409 so clients can react without parsing message strings.
"""

from __future__ import annotations

from typing import Any

from app.core import errors
from app.logging import get_logger

logger = get_logger("db")

_UNIQUE_VIOLATION = "23505"
_FK_VIOLATION = "23503"
_NOT_NULL_VIOLATION = "23502"
_CHECK_VIOLATION = "23514"
_INSUFFICIENT_PRIVILEGE = "42501"


def translate(exc: Exception, *, entity: str) -> errors.ApiError:
    code = str(getattr(exc, "code", "") or "")
    message = str(getattr(exc, "message", "") or exc)
    details: dict[str, Any] = {"entity": entity}

    if code == _UNIQUE_VIOLATION:
        return errors.conflict(
            f"{entity} already exists.", code=errors.CONFLICT, details=details
        )
    if code == _FK_VIOLATION:
        return errors.ApiError(
            409,
            errors.CONFLICT,
            f"{entity} references a record that does not exist or is not visible.",
            details=details,
        )
    if code in {_NOT_NULL_VIOLATION, _CHECK_VIOLATION}:
        return errors.ApiError(
            422, errors.VALIDATION_ERROR, f"{entity} violates a data constraint.", details=details
        )
    if code == _INSUFFICIENT_PRIVILEGE or "row-level security" in message.lower():
        return errors.forbidden(f"Not allowed to access this {entity}.")
    if "does not exist" in message.lower() or code == "42P01":
        return errors.ApiError(
            503,
            errors.SUPABASE_NOT_CONFIGURED,
            f"Database schema for {entity} is missing. "
            "Apply the migrations in supabase/migrations.",
            details=details,
        )
    logger.warning("db_error", extra={"entity": entity, "code": code, "reason": message[:200]})
    return errors.ApiError(502, errors.UPSTREAM_ERROR, f"Database error while accessing {entity}.")
