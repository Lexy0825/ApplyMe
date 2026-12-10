"""FastAPI dependencies.

Authentication yields a :class:`UserContext` built from a verified token; the
identity used by every query and every orchestration write comes from there,
never from the request body.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.agents.data import SupabaseAgentData
from app.config import Settings, get_settings
from app.core import errors
from app.core.security import TokenVerifier, UserContext
from app.core.token_revocation import is_revoked
from app.db.supabase import SupabaseGateway
from app.llm.factory import build_llm
from app.orchestration.runner import Orchestrator
from app.orchestration.store import SupabaseRunStore
from app.sources.registry import build_registry

bearer_scheme = HTTPBearer(
    auto_error=False,
    description="Supabase access token (Authorization: Bearer <jwt>).",
)


def settings_dep() -> Settings:
    return get_settings()


def auth_rate_limit(
    request: Request,
    settings: Annotated[Settings, Depends(settings_dep)],
) -> None:
    """Limit every public auth route by client IP."""
    limiter = getattr(request.app.state, "auth_rate_limiter", None)
    if limiter is None:
        return
    retry_after = limiter.hit(request.client.host if request.client else "unknown")
    if retry_after is not None:
        raise errors.ApiError(
            429,
            errors.RATE_LIMITED,
            "Troppe richieste di autenticazione. Attendi e riprova.",
            details={"retry_after_seconds": retry_after},
        )


def gateway(request: Request) -> SupabaseGateway:
    return request.app.state.gateway


def verifier(request: Request) -> TokenVerifier:
    return request.app.state.verifier


def _revocation_client(db: SupabaseGateway) -> Any | None:
    """Service client for the shared denylist, or None when not configured."""
    try:
        return db.service()
    except Exception:  # noqa: BLE001 - unconfigured deployments use memory only
        return None


def require_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    token_verifier: Annotated[TokenVerifier, Depends(verifier)],
    db: Annotated[SupabaseGateway, Depends(gateway)],
) -> UserContext:
    if credentials is None or not credentials.credentials:
        raise errors.unauthorized("Missing bearer token.")
    if is_revoked(credentials.credentials, client=_revocation_client(db)):
        raise errors.unauthorized("Sessione revocata.")
    return token_verifier.verify(credentials.credentials)


def user_rate_limit(name: str):
    """Build a per-user limiter dependency for an expensive endpoint.

    The limiters live on ``app.state`` so tests and local runs share the same
    configuration; a missing limiter is a no-op rather than a startup failure.
    """

    def dependency(
        request: Request,
        user: Annotated[UserContext, Depends(require_user)],
    ) -> None:
        limiters = getattr(request.app.state, "user_rate_limiters", None) or {}
        limiter = limiters.get(name)
        if limiter is None:
            return
        retry_after = limiter.hit(str(user.user_id))
        if retry_after is not None:
            raise errors.ApiError(
                429,
                errors.RATE_LIMITED,
                "Hai raggiunto il limite per questa operazione. Attendi e riprova.",
                details={"retry_after_seconds": retry_after},
            )

    return dependency


def feedback_rate_limit(
    request: Request,
    user: Annotated[UserContext, Depends(require_user)],
) -> None:
    """10 reports per hour and 30 per day, per user.

    Feedback is free text from the user: without a cap it is both a spam and a
    cost vector. Both windows are checked, and the stricter one answers 429.
    """
    for name in ("feedback_hour_limiter", "feedback_day_limiter"):
        limiter = getattr(request.app.state, name, None)
        if limiter is None:
            continue
        retry_after = limiter.hit(str(user.user_id))
        if retry_after is not None:
            raise errors.ApiError(
                429,
                errors.RATE_LIMITED,
                "Hai inviato troppe segnalazioni. Attendi prima di inviarne altre.",
                details={"retry_after_seconds": retry_after},
            )


def user_client(
    user: Annotated[UserContext, Depends(require_user)],
    db: Annotated[SupabaseGateway, Depends(gateway)],
) -> Any:
    """PostgREST client carrying the user's JWT: RLS applies to every call."""
    return db.for_user(user.token)


def service_client(
    db: Annotated[SupabaseGateway, Depends(gateway)],
) -> Any:
    """Service-role client for orchestration and catalogue writes."""
    return db.service()


def orchestrator(
    user: Annotated[UserContext, Depends(require_user)],
    db: Annotated[SupabaseGateway, Depends(gateway)],
    settings: Annotated[Settings, Depends(settings_dep)],
) -> Orchestrator:
    client = db.service()
    return Orchestrator(
        settings=settings,
        store=SupabaseRunStore(client, str(user.user_id)),
        user_id=str(user.user_id),
        llm=build_llm(settings),
        data=SupabaseAgentData(client=client, user_id=str(user.user_id)),
        sources=build_registry(settings),
    )


def execute_started_run(
    run_orchestrator: Orchestrator, run: dict[str, Any], settings: Settings
) -> dict[str, Any]:
    """Run the plan now, or leave it for the worker when configured so."""
    run_id = str(run["id"])
    if (settings.run_execution_mode or "sync").lower() == "worker":
        return run
    run_orchestrator.execute(run_id)
    return run_orchestrator.store.get_run(run_id) or run
