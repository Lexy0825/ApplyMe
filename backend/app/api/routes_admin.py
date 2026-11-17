"""Non-secret configuration and dependency status."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.api.deps import gateway, require_user, settings_dep
from app.db.supabase import SupabaseGateway
from app.llm.factory import describe_llm
from app.models.common import ConfigResponse
from app.sources.registry import build_registry

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get(
    "/config",
    response_model=ConfigResponse,
    summary="Public, non-secret configuration for the frontend",
)
def get_config(settings: Annotated[Any, Depends(settings_dep)]) -> ConfigResponse:
    provider, is_mock = describe_llm(settings)
    return ConfigResponse(
        environment=settings.app_env,
        api_prefix=settings.api_prefix,
        supabase_configured=settings.supabase_configured,
        llm_provider=provider,
        llm_is_mock=is_mock,
        pdf_agent_configured=settings.pdf_agent_configured,
        enabled_sources=build_registry(settings).ids(),
        max_cv_bytes=settings.max_cv_bytes,
    )


@router.get(
    "/dependencies",
    response_model=dict[str, bool],
    summary="Which integrations are configured (booleans only)",
)
def dependencies(
    settings: Annotated[Any, Depends(settings_dep)],
    db: Annotated[SupabaseGateway, Depends(gateway)],
    _user: Annotated[Any, Depends(require_user)],
) -> dict[str, bool]:
    provider, _ = describe_llm(settings)
    return {
        "supabase": db.configured,
        "supabase_service_role": db.service_configured,
        "auth": bool(settings.jwks_url or settings.supabase_jwt_secret),
        "llm": not provider == "fake",
        "pdf_agent": settings.pdf_agent_configured,
        "sources": bool(settings.enabled_sources),
    }
