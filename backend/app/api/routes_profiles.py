"""Profile and profile-fact endpoints."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, Response, status
from pydantic import BaseModel, Field

from app.api.deps import (
    execute_started_run,
    orchestrator,
    require_user,
    service_client,
    settings_dep,
    user_client,
    user_rate_limit,
)
from app.api.serializers import profile_out, run_out
from app.core import errors, quota
from app.db.repositories.profiles import ProfileFactRepository, ProfileRepository
from app.models.enums import RunKind
from app.models.profiles import (
    ProfileExtractionRequest,
    ProfileFactCreate,
    ProfileFactOut,
    ProfileOut,
    ProfileUpsert,
)
from app.models.runs import RunDetail
from app.orchestration.runner import Orchestrator

router = APIRouter(prefix="/profiles", tags=["profiles"])


class ProfileExtractionResponse(BaseModel):
    run: RunDetail
    headline: str | None = None
    summary: str | None = None
    facts: list[ProfileFactOut] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    is_mock: bool = False


def _fact_out(row: dict[str, Any]) -> ProfileFactOut:
    return ProfileFactOut(
        id=row["id"],
        kind=row["kind"],
        label=row["label"],
        detail=row.get("detail"),
        source=row["source"],
        confidence=row.get("confidence"),
        provenance=row.get("provenance") or {},
        is_verified=bool(row.get("is_verified")),
        created_at=row.get("created_at"),
    )


def extraction_response(
    run_orchestrator: Orchestrator, client: Any, user_id: str, final: dict[str, Any]
) -> ProfileExtractionResponse:
    """Turn a finished profiling run into the payload shared by both callers."""
    if final.get("state") == "failed":
        raise errors.ApiError(
            502,
            final.get("error_code") or "agent_failed",
            final.get("error_message") or "Profile extraction failed.",
        )

    facts = ProfileFactRepository(client, user_id).list(limit=100)
    steps = run_orchestrator.store.list_steps(str(final["id"]))
    step = next((row for row in steps if row.get("step_key") == "profile_extract"), None)
    output = (step or {}).get("output") or {}
    # Unwrap one level: runner stores result.model_dump(), which nests the
    # agent's own output under an "output" key.
    agent_output = output.get("output") if isinstance(output.get("output"), dict) else output

    return ProfileExtractionResponse(
        run=RunDetail(**run_out(final).model_dump(), steps=[], messages=[]),
        headline=agent_output.get("headline"),
        summary=agent_output.get("summary"),
        facts=[_fact_out(row) for row in facts],
        warnings=output.get("warnings") or agent_output.get("warnings") or [],
        is_mock=bool(
            output.get("is_mock") if "is_mock" in output else agent_output.get("is_mock", False)
        ),
    )


@router.get("/me", response_model=ProfileOut, summary="Current user profile")
def get_my_profile(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> ProfileOut:
    row = ProfileRepository(client, str(user.user_id)).get_for_user()
    profile = profile_out(row)
    if profile is None:
        raise errors.not_found("profile")
    return profile


@router.put("/me", response_model=ProfileOut, summary="Create or update the profile")
def upsert_my_profile(
    payload: ProfileUpsert,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> ProfileOut:
    body = payload.model_dump(mode="json", exclude_none=True)
    # Saving only links must not erase preferences (including the CV-derived
    # search filters): include preferences only when the client sent them.
    if "preferences" in payload.model_fields_set:
        body["preferences"] = payload.preferences.model_dump(mode="json", exclude_none=True)
    else:
        body.pop("preferences", None)
    row = ProfileRepository(client, str(user.user_id)).upsert(body)
    return profile_out(row) or ProfileOut(id=row["id"])


@router.get("/me/facts", response_model=list[ProfileFactOut], summary="Profile facts")
def list_facts(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    kind: str | None = None,
) -> list[ProfileFactOut]:
    rows = ProfileFactRepository(client, str(user.user_id)).list(kind=kind)
    return [_fact_out(row) for row in rows]


@router.post(
    "/me/facts",
    response_model=ProfileFactOut,
    status_code=status.HTTP_201_CREATED,
    summary="Add a fact manually",
)
def add_fact(
    payload: ProfileFactCreate,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> ProfileFactOut:
    body = payload.model_dump(mode="json", exclude_none=True)
    if payload.provenance is not None:
        body["provenance"] = payload.provenance.model_dump(mode="json")
    row = ProfileFactRepository(client, str(user.user_id)).add(body)
    return _fact_out(row)


@router.delete(
    "/me/facts/{fact_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a fact",
)
def delete_fact(
    fact_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> Response:
    deleted = ProfileFactRepository(client, str(user.user_id)).delete(fact_id)
    if not deleted:
        raise errors.not_found("profile_fact", fact_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/me/extract",
    response_model=ProfileExtractionResponse,
    summary="Extract a structured profile from CV text (A2A2U run)",
)
def extract_profile(
    payload: ProfileExtractionRequest,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(service_client)],
    run_orchestrator: Annotated[Orchestrator, Depends(orchestrator)],
    settings: Annotated[Any, Depends(settings_dep)],
    _rate: Annotated[None, Depends(user_rate_limit("llm"))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> ProfileExtractionResponse:
    # One extraction per CV is the expensive step: the quota is checked before
    # the run is created, and a retry with the same key does not consume twice.
    event_id = quota.consume(
        client,
        user_id=str(user.user_id),
        kind="profile",
        settings=settings,
        idempotency_key=idempotency_key,
    )
    run = run_orchestrator.start(
        kind=RunKind.PROFILE,
        intent={
            "cv_text": payload.cv_text,
            "links": payload.links,
            "locale": payload.locale,
        },
        idempotency_key=idempotency_key,
    )
    final = execute_started_run(run_orchestrator, run, settings)
    quota.record_run_tokens(client, event_id, run_orchestrator.store, str(run["id"]))
    return extraction_response(run_orchestrator, client, str(user.user_id), final)
