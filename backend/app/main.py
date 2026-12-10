"""FastAPI application factory."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse

from app import __version__
from app.api import (
    compat,
    routes_admin,
    routes_applications,
    routes_auth,
    routes_business_leads,
    routes_cv,
    routes_estimates,
    routes_feedback,
    routes_jobs,
    routes_letters,
    routes_matches,
    routes_privacy,
    routes_profiles,
    routes_runs,
    routes_search,
    routes_sources,
    routes_tailoring,
    routes_usage,
    routes_waitlist,
)
from app.api.handlers import register_exception_handlers
from app.business.models import BusinessHealthResponse
from app.business.routes import router as business_router
from app.questionnaires import routes as questionnaire_routes
from app.config import Settings, get_settings
from app.core.headers import apply_security_headers
from app.core.rate_limit import PostgresRateLimiter, SlidingWindowLimiter
from app.core.security import TokenVerifier
from app.db.supabase import SupabaseGateway
from app.llm.factory import describe_llm
from app.logging import configure_logging, get_logger
from app.models.common import HealthResponse
from app.sources.registry import build_registry

logger = get_logger("app")

DESCRIPTION = """
ApplyMe backend — A2A2U orchestration for job search.

* `user_id` always comes from a verified Supabase JWT, never from the payload.
* Job listings are shared reference data; user data is protected by RLS.
* Job listings expose only the salary stated by the source; cached estimates
  live behind dedicated estimate endpoints with provenance and expiry.
"""


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    if not settings.app_env:
        raise RuntimeError(
            "APP_ENV è obbligatorio (local | preview | production): senza, il "
            "servizio non sa se può mostrare /docs o usare provider demo."
        )

    # A production boot with a silent fallback is worse than a failed boot: the
    # whole list is reported at once so one deploy fixes all of it.
    if settings.is_deployed:
        problems = settings.production_problems()
        if problems:
            raise RuntimeError(
                "Configurazione di produzione incompleta: " + "; ".join(problems)
            )
        provider_name, provider_is_mock = describe_llm(settings)
        if provider_is_mock or not (
            settings.groq_configured or settings.gemini_configured
        ):
            raise RuntimeError(
                "APP_ENV=production/preview richiede un provider LLM reale: "
                f"imposta GROQ_API_KEY con una chiave valida. Provider attuale: {provider_name}."
            )

    # The interactive docs expose every schema and internal example: only a
    # local instance and an explicitly declared demo environment get them.
    docs_enabled = settings.is_local or settings.demo_mode
    app = FastAPI(
        title="ApplyMe API",
        version=__version__,
        description=DESCRIPTION,
        openapi_url="/openapi.json" if docs_enabled else None,
        docs_url="/docs" if docs_enabled else None,
        redoc_url=None,
    )
    app.state.settings = settings
    app.state.gateway = SupabaseGateway(settings)
    app.state.verifier = TokenVerifier(settings)

    def _limiter(limit: int, window_seconds: float) -> PostgresRateLimiter:
        """Every instance shares the window in Postgres (migration 0021).

        With no database configured the app is already degraded: keep the local
        window so public routes (CAPTCHA, health checks) still answer. Once the
        service role is configured the shared window is mandatory and fails
        closed.
        """
        fallback = (
            None
            if settings.service_role_configured
            else SlidingWindowLimiter(limit, window_seconds)
        )
        return PostgresRateLimiter(
            limit,
            window_seconds,
            client_factory=lambda: app.state.gateway.service(),
            fallback=fallback,
        )

    app.state.auth_rate_limiter = _limiter(
        settings.auth_rate_limit_per_minute,
        settings.auth_rate_limit_window_seconds,
    )
    app.state.login_rate_limiter = _limiter(
        settings.auth_login_rate_limit_per_window,
        settings.auth_login_window_seconds,
    )
    app.state.waitlist_ip_limiter = _limiter(settings.waitlist_rate_limit_per_hour, 3600)
    app.state.waitlist_email_limiter = _limiter(
        settings.waitlist_email_rate_limit_per_day, 24 * 3600
    )
    app.state.feedback_hour_limiter = _limiter(settings.feedback_rate_limit_per_hour, 3600)
    app.state.feedback_day_limiter = _limiter(
        settings.feedback_rate_limit_per_day, 24 * 3600
    )
    app.state.business_lead_ip_limiter = _limiter(
        settings.business_lead_rate_limit_per_hour, 3600
    )
    app.state.business_lead_email_limiter = _limiter(
        settings.business_lead_email_rate_limit_per_day, 24 * 3600
    )
    # The business router reads this attribute and silently degrades when it is
    # missing: without this line the candidate-matching rate limit disappears.
    app.state.business_rate_limiter = _limiter(
        settings.business_match_rate_limit_per_minute, 60
    )
    app.state.business_write_limiter = _limiter(
        settings.business_write_rate_limit_per_minute, 60
    )
    app.state.user_rate_limiters = {
        "search": _limiter(settings.search_rate_limit_per_minute, 60),
        "llm": _limiter(settings.llm_rate_limit_per_minute, 60),
        "upload": _limiter(settings.upload_rate_limit_per_minute, 60),
        "send": _limiter(settings.send_rate_limit_per_minute, 60),
    }

    # One process now serves both surfaces, so the allowed origins are the union
    # of the consumer and the portal lists.
    allowed_origins = sorted(set(settings.cors_origins) | set(settings.business_origins))
    if allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=allowed_origins,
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

    prefix = settings.api_prefix.rstrip("/")
    for module in (
        routes_auth,
        routes_profiles,
        routes_sources,
        routes_search,
        routes_jobs,
        routes_matches,
        routes_cv,
        routes_tailoring,
        routes_letters,
        routes_applications,
        routes_runs,
        routes_estimates,
        routes_admin,
        routes_privacy,
        routes_feedback,
        routes_usage,
        routes_waitlist,
        routes_business_leads,
    ):
        app.include_router(module.router, prefix=prefix)
    # `searches` lives in the search module but has its own prefix.
    app.include_router(routes_search.searches_router, prefix=prefix)
    # Compatibility surface for the existing frontend client.
    app.include_router(compat.router)
    # Business portal, mounted in the same process: the router already carries
    # the `/business/v1` prefix and degrades if its limiter is missing.
    app.include_router(business_router)
    # Questionari: pagina pubblica del candidato, esercitazione B2C e lato HR.
    app.include_router(questionnaire_routes.router, prefix=prefix)
    app.include_router(questionnaire_routes.interview_router, prefix=prefix)
    app.include_router(questionnaire_routes.business_router)

    if docs_enabled:

        @app.get("/business/docs", include_in_schema=False)
        def business_docs() -> HTMLResponse:
            """The portal's reference points at the same schema, tagged business."""
            return get_swagger_ui_html(
                openapi_url="/openapi.json",
                title="ApplyMe for Business API",
            )

    @app.get(
        "/business/health",
        response_model=BusinessHealthResponse,
        tags=["system"],
    )
    def business_health() -> BusinessHealthResponse:
        """The portal's own health view, alongside the consumer one."""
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

    @app.get("/health", response_model=HealthResponse, tags=["system"])
    def health() -> HealthResponse:
        provider, is_mock = describe_llm(settings)
        dependencies = {
            "supabase": settings.supabase_configured,
            "supabase_service_role": settings.service_role_configured,
            "auth": bool(settings.jwks_url or settings.supabase_jwt_secret),
            "llm": not is_mock,
            "pdf_agent": settings.pdf_agent_configured,
            "sources": bool(settings.enabled_sources),
        }
        missing = settings.missing_dependencies()
        return HealthResponse(
            status="ok" if not missing else "degraded",
            version=__version__,
            environment=settings.app_env,
            mock_mode=is_mock,
            dependencies=dependencies,
            missing=missing,
        )

    active_provider, active_is_mock = describe_llm(settings)

    @app.get("/", include_in_schema=False)
    def root() -> JSONResponse:
        return JSONResponse(
            {
                "name": "ApplyMe API",
                "version": __version__,
                "docs": "/docs",
                "business_docs": "/business/docs",
                "openapi": "/openapi.json",
                "api": prefix,
                "business_api": "/business/v1",
                "sources": build_registry(settings).ids(),
                "llm": active_provider,
            }
        )

    logger.info(
        "app_created",
        extra={
            "environment": settings.app_env,
            "api_prefix": prefix,
            "mock_mode": active_is_mock,
        },
    )
    return app


app = create_app()
