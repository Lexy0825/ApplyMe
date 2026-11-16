"""Ranking endpoints.

The score breakdown is returned verbatim: the user can see the weights, each
component score and the notes explaining the method.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header

from app.api.deps import (
    execute_started_run,
    orchestrator,
    require_user,
    settings_dep,
    user_client,
)
from app.api.serializers import match_out
from app.db.repositories.jobs import JobRepository
from app.db.repositories.matches import MatchRepository
from app.models.enums import RunKind
from app.models.matching import MatchOut, RankingRequest
from app.orchestration.runner import Orchestrator

router = APIRouter(prefix="/matches", tags=["matches"])


@router.post(
    "/recompute",
    response_model=list[MatchOut],
    summary="Recompute transparent scores (ranking run)",
)
def recompute(
    payload: RankingRequest,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    run_orchestrator: Annotated[Orchestrator, Depends(orchestrator)],
    settings: Annotated[Any, Depends(settings_dep)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> list[MatchOut]:
    run = run_orchestrator.start(
        kind=RunKind.RANKING,
        intent={
            "job_ids": [str(job_id) for job_id in payload.job_ids],
            "limit": payload.limit,
        },
        idempotency_key=idempotency_key,
    )
    final = execute_started_run(run_orchestrator, run, settings)
    if final.get("state") == "failed":
        from app.core import errors

        raise errors.ApiError(
            502,
            final.get("error_code") or "agent_failed",
            final.get("error_message") or "Ranking failed.",
        )

    rows = MatchRepository(client, str(user.user_id)).list_ranked(limit=payload.limit)
    return [match_out(row) for row in rows]


@router.get("", response_model=list[MatchOut], summary="Current ranking")
def list_matches(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    limit: int = 50,
) -> list[MatchOut]:
    rows = MatchRepository(client, str(user.user_id)).list_ranked(limit=min(limit, 100))
    return [match_out(row) for row in rows]


@router.get("/{job_id}", response_model=MatchOut | None, summary="Score for one listing")
def get_match(
    job_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> MatchOut | None:
    if not JobRepository(client).get_job(job_id):
        return None
    row = MatchRepository(client, str(user.user_id)).for_jobs([job_id]).get(job_id)
    return match_out(row) if row else None
