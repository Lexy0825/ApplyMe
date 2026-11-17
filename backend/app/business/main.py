"""Standalone FastAPI entrypoint for the business portal.

The consumer app stays untouched: this module is run separately with
``uvicorn app.business.main:app`` and shares only common infrastructure.
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.api.handlers import register_exception_handlers
from app.business.models import BusinessHealthResponse
from app.business.routes import router
from app.config import Settings, get_settings
from app.core.headers import apply_security_headers
from app.core.rate_limit import SlidingWindowLimiter
from app.core.security import TokenVerifier
from app.db.supabase import SupabaseGateway
from app.logging import configure_logging, get_logger

logger = get_logger("business")

DESCRIPTION = """
ApplyMe for Business — recruiting workspace.

* Company identity and verification live in the database, never in JWT metadata.
* Candidate matching reads only the consensual `candidate_search_profiles`
  projection, never private CVs.
* Matching is indexed and staged; the API exposes the stage counts.
"""


def create_business_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="ApplyMe for Business API",
        version=__version__,
        description=DESCRIPTION,
        openapi_url="/business/openapi.json",
        docs_url="/business/docs",
        redoc_url=None,
    )
    app.state.settings = settings
    app.state.gateway = SupabaseGateway(settings)
    app.state.verifier = TokenVerifier(settings)
    app.state.business_rate_limiter = SlidingWindowLimiter(
        settings.business_match_rate_limit_per_minute, 60
    )

    if settings.business_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.business_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-Id"],
        )

    @app.middleware("http")
    async def request_context(request: Request, call_next: Any):  # noqa: ANN001
        request_id = request.headers.get("X-Request-Id") or uuid.uuid4().hex
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-Id"] = request_id
        apply_security_headers(response, settings, path=request.url.path)
        return response

    register_exception_handlers(app)
    app.include_router(router)

    @app.get("/health", response_model=BusinessHealthResponse, tags=["system"])
    def health() -> BusinessHealthResponse:
        missing: list[str] = []
        if not settings.supabase_configured:
            missing.append("supabase")
        if not settings.service_role_configured:
            missing.append("supabase_service_role")
        if not settings.business_admin_addresses:
            missing.append("business_admin_email")
        if not settings.email_configured:
            missing.append("smtp")
        dependencies = {
            "supabase": settings.supabase_configured,
            "supabase_service_role": settings.service_role_configured,
            "auth": bool(settings.jwks_url or settings.supabase_jwt_secret),
            "smtp": settings.email_configured,
            "business_admin": bool(settings.business_admin_addresses),
        }
        return BusinessHealthResponse(
            status="ok" if not missing else "degraded",
            environment=settings.app_env,
            dependencies=dependencies,
            missing=missing,
        )

    @app.get("/", include_in_schema=False)
    def root() -> JSONResponse:
        return JSONResponse(
            {
                "name": "ApplyMe for Business API",
                "version": __version__,
                "docs": "/business/docs",
                "openapi": "/business/openapi.json",
                "api": "/business/v1",
            }
        )

    logger.info("business_app_created", extra={"environment": settings.app_env})
    return app


app = create_business_app()
