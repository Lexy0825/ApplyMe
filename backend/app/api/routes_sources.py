"""Source catalogue and per-user toggles."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.api.deps import require_user, settings_dep, user_client
from app.api.serializers import source_out
from app.core import errors
from app.db.repositories.sources import SourceRepository, UserSourceRepository
from app.models.jobs import SourceOut, SourceToggle
from app.sources.registry import build_registry

router = APIRouter(prefix="/sources", tags=["sources"])


@router.get("", response_model=list[SourceOut], summary="Available job sources")
def list_sources(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    settings: Annotated[Any, Depends(settings_dep)],
) -> list[SourceOut]:
    catalog = SourceRepository(client).catalog()
    toggles = UserSourceRepository(client).toggles(str(user.user_id))
    registry = build_registry(settings)
    result: list[SourceOut] = []
    for row in catalog:
        adapter = registry.get(row["id"])
        enabled = toggles.get(row["id"], bool(row.get("is_enabled_default")))
        if adapter is None:
            state = "disabled"
        elif row.get("kind") == "fixture_only":
            state = "fixture_only"
        else:
            state = "live"
        result.append(source_out(row, enabled=enabled, status=state))
    return result


@router.put("/{source_id}", response_model=SourceOut, summary="Enable or disable a source")
def toggle_source(
    source_id: str,
    payload: SourceToggle,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> SourceOut:
    source = SourceRepository(client).get_source(source_id)
    if not source:
        raise errors.not_found("source", source_id)
    UserSourceRepository(client).set_toggle(str(user.user_id), source_id, payload.enabled)
    state = "fixture_only" if source.get("kind") == "fixture_only" else "live"
    return source_out(
        source, enabled=payload.enabled, status=state if payload.enabled else "disabled"
    )


@router.get(
    "/status",
    response_model=list[SourceOut],
    summary="Configured adapters and whether they are live or fixture-only",
)
def source_status(
    client: Annotated[Any, Depends(user_client)],
    settings: Annotated[Any, Depends(settings_dep)],
) -> list[SourceOut]:
    registry = build_registry(settings)
    catalog = {row["id"]: row for row in SourceRepository(client).catalog()}
    result: list[SourceOut] = []
    for adapter in registry.all():
        row = catalog.get(adapter.id) or {
            "id": adapter.id,
            "display_name": adapter.display_name,
            "kind": adapter.kind,
            "requires_auth": adapter.requires_auth,
            "is_enabled_default": adapter.enabled_by_default,
            "terms_url": adapter.terms_url,
            "notes": adapter.notes,
        }
        result.append(source_out(row, enabled=True, status=adapter.status()))
    return result
