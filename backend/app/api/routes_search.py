"""Search endpoints: run a search through the A2A2U pipeline and store searches."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, status

from app.agents.search_filters import SearchFiltersAgent
from app.api.deps import (
    execute_started_run,
    orchestrator,
    require_user,
    service_client,
    settings_dep,
    user_client,
    user_rate_limit,
)
from app.api.serializers import job_out, search_out
from app.core import errors, quota
from app.core.time import utcnow
from app.db.repositories.jobs import JobRepository, SavedJobRepository
from app.db.repositories.profiles import ProfileFactRepository, ProfileRepository
from app.db.repositories.searches import SearchRepository
from app.models.enums import RunKind
from app.models.jobs import (
    FilterImpact,
    JobSearchFilters,
    KeywordSuggestion,
    SearchCreate,
    SearchFiltersProposal,
    SearchFiltersUpdate,
    SearchOut,
    SearchResultSet,
    SourceRunReport,
)
from app.orchestration.runner import Orchestrator

router = APIRouter(prefix="/search", tags=["search"])
searches_router = APIRouter(prefix="/searches", tags=["search"])


@router.post(
    "",
    response_model=SearchResultSet,
    summary="Search job sources now (searching → ranking run)",
)
def search_now(
    payload: JobSearchFilters,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(service_client)],
    run_orchestrator: Annotated[Orchestrator, Depends(orchestrator)],
    settings: Annotated[Any, Depends(settings_dep)],
    _rate: Annotated[None, Depends(user_rate_limit("search"))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> SearchResultSet:
    intent = {"filters": payload.model_dump(mode="json", exclude_none=True)}
    quota.consume(
        client,
        user_id=str(user.user_id),
        kind="search",
        settings=settings,
        idempotency_key=idempotency_key,
    )
    run = run_orchestrator.start(
        kind=RunKind.SEARCH, intent=intent, idempotency_key=idempotency_key
    )
    final = execute_started_run(run_orchestrator, run, settings)
    if final.get("state") == "failed":
        raise errors.ApiError(
            502,
            final.get("error_code") or errors.SOURCE_FAILED,
            final.get("error_message") or "The search run failed.",
        )

    steps = run_orchestrator.store.list_steps(str(final["id"]))
    search_output = next(
        (row.get("output") or {} for row in steps if row.get("step_key") == "job_search"), {}
    )
    # The runner stores result.model_dump(), which nests the agent's own output
    # under an "output" key. Unwrap one level so both shapes work.
    agent_output = (
        search_output.get("output")
        if isinstance(search_output.get("output"), dict)
        else search_output
    )
    job_ids = [str(job_id) for job_id in (agent_output.get("job_ids") or []) if job_id]
    rows = JobRepository(client).by_ids(job_ids)
    saved = SavedJobRepository(client, str(user.user_id)).saved_ids()
    listings = [job_out(row, saved=str(row["id"]) in saved) for row in rows]

    reports = [
        SourceRunReport.model_validate(item)
        for item in (agent_output.get("sources") or [])
        if isinstance(item, dict)
    ]
    filtered_out = agent_output.get("filtered_out") or {}
    suggestion = filtered_out.get("keyword_suggestion")
    return SearchResultSet(
        query=payload.keywords,
        listings=listings,
        sources=reports,
        warnings=list(search_output.get("warnings") or agent_output.get("warnings") or []),
        filter_impact=FilterImpact(
            considered=int(agent_output.get("considered") or 0),
            dropped=int(filtered_out.get("total") or 0),
            by_filter=dict(filtered_out.get("by_filter") or {}),
            keyword_suggestion=(
                KeywordSuggestion.model_validate(suggestion)
                if isinstance(suggestion, dict)
                else None
            ),
        ),
    )


def _proposal(
    filters: JobSearchFilters,
    *,
    generated: bool,
    source: str,
    reason: str,
    generated_at: Any = None,
) -> SearchFiltersProposal:
    return SearchFiltersProposal(
        filters=filters,
        generated=generated,
        source=source,
        reason=reason,
        generated_at=generated_at,
    )


def _store_filters(
    repository: ProfileRepository,
    preferences: dict[str, Any],
    filters: JobSearchFilters,
) -> None:
    preferences["search_filters"] = filters.model_dump(mode="json", exclude_none=True)
    repository.upsert({"preferences": preferences})


def _profile_filters_proposal(
    client: Any, user_id: str, *, regenerate: bool = False
) -> SearchFiltersProposal:
    repository = ProfileRepository(client, user_id)
    profile = repository.get_for_user()
    if not profile:
        raise errors.not_found("profile")
    preferences = dict(profile.get("preferences") or {})
    stored = preferences.get("search_filters")
    if isinstance(stored, dict) and stored and not regenerate:
        try:
            return _proposal(
                JobSearchFilters.model_validate(stored),
                generated=False,
                source="saved_profile",
                reason="Filtri salvati dal profilo. Puoi modificarli e salvarli di nuovo.",
                generated_at=preferences.get("search_filters_generated_at"),
            )
        except ValueError:
            # A stale/incompatible blob must not block the user: derive again.
            pass

    facts = ProfileFactRepository(client, user_id).list(limit=200)
    filters = JobSearchFilters.model_validate(SearchFiltersAgent().suggest(profile, facts))
    generated_at = utcnow()
    preferences["search_filters_generated_at"] = generated_at.isoformat()
    _store_filters(repository, preferences, filters)
    return _proposal(
        filters,
        generated=True,
        source="cv_profile",
        reason=(
            "Proposta iniziale ricavata da CV, ruoli, competenze, località e "
            "preferenze del profilo. Puoi modificare ogni filtro."
        ),
        generated_at=generated_at,
    )


@router.get(
    "/filters",
    response_model=SearchFiltersProposal,
    summary="Editable search filters proposed from the CV profile",
)
def get_search_filters(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> SearchFiltersProposal:
    return _profile_filters_proposal(client, str(user.user_id))


@router.post(
    "/filters/regenerate",
    response_model=SearchFiltersProposal,
    summary="Regenerate the search filters from the current profile",
)
def regenerate_search_filters(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> SearchFiltersProposal:
    return _profile_filters_proposal(client, str(user.user_id), regenerate=True)


@router.put(
    "/filters",
    response_model=SearchFiltersProposal,
    summary="Save the user-edited search filters in profile preferences",
)
def save_search_filters(
    payload: SearchFiltersUpdate,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> SearchFiltersProposal:
    repository = ProfileRepository(client, str(user.user_id))
    profile = repository.get_for_user()
    preferences = dict((profile or {}).get("preferences") or {})
    _store_filters(repository, preferences, payload.filters)
    return _proposal(
        payload.filters,
        generated=False,
        source="user",
        reason="Filtri modificati e salvati da te.",
        generated_at=preferences.get("search_filters_generated_at"),
    )


@searches_router.post(
    "",
    response_model=SearchOut,
    status_code=status.HTTP_201_CREATED,
    summary="Save a search for later",
)
def create_search(
    payload: SearchCreate,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> SearchOut:
    row = SearchRepository(client, str(user.user_id)).from_filters(
        payload.filters, name=payload.name
    )
    return search_out(row)


@searches_router.get("", response_model=list[SearchOut], summary="Saved searches")
def list_searches(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    limit: int = 30,
) -> list[SearchOut]:
    rows = SearchRepository(client, str(user.user_id)).list(limit=min(limit, 100))
    return [search_out(row) for row in rows]


@searches_router.delete(
    "/{search_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a saved search"
)
def delete_search(
    search_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> None:
    if not SearchRepository(client, str(user.user_id)).delete(search_id):
        raise errors.not_found("search", search_id)
