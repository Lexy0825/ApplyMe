"""Consistent JSON error envelopes.

Every failure answers ``{"error": {"code", "message", "details", "request_id"}}``
so the frontend can branch on ``code`` instead of parsing prose.
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core import errors
from app.logging import get_logger

logger = get_logger("api")


def _request_id(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(errors.ApiError)
    async def _api_error(request: Request, exc: errors.ApiError) -> JSONResponse:
        if exc.status_code >= 500:
            logger.error(
                "api_error",
                extra={"code": exc.code, "path": request.url.path, "status": exc.status_code},
            )
        headers: dict[str, str] | None = None
        if exc.status_code == 429:
            retry_after = exc.details.get("retry_after_seconds")
            if retry_after is not None:
                headers = {"Retry-After": str(retry_after)}
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_envelope(_request_id(request)),
            headers=headers,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        """Framework-level failures use the same envelope as the app's own."""
        code = {
            401: errors.UNAUTHORIZED,
            403: errors.FORBIDDEN,
            404: errors.NOT_FOUND,
            405: errors.METHOD_NOT_ALLOWED,
        }.get(exc.status_code, errors.UPSTREAM_ERROR if exc.status_code >= 500 else errors.CONFLICT)
        message = {
            404: "Endpoint not found.",
            405: "Method not allowed for this endpoint.",
        }.get(exc.status_code, str(exc.detail) or "Request failed.")
        return JSONResponse(
            status_code=exc.status_code,
            content=errors.ApiError(exc.status_code, code, message).to_envelope(
                _request_id(request)
            ),
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details: dict[str, Any] = {
            "fields": [
                {
                    "loc": ".".join(str(part) for part in error.get("loc", [])),
                    "msg": error.get("msg"),
                }
                for error in exc.errors()
            ]
        }
        return JSONResponse(
            status_code=422,
            content=errors.ApiError(
                422, errors.VALIDATION_ERROR, "Request validation failed.", details=details
            ).to_envelope(_request_id(request)),
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_error", extra={"path": request.url.path})
        return JSONResponse(
            status_code=500,
            content=errors.ApiError(
                500, "internal_error", "Unexpected server error."
            ).to_envelope(_request_id(request)),
        )
