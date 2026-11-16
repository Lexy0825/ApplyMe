"""Orchestration runs: start, observe, cancel, resume and decide.

The run detail is the observability surface: state, steps, attempts, durations
and the full A2A message log.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, status

from app.api.deps import (
    execute_started_run,
    orchestrator,
    settings_dep,
)
from app.api.serializers import message_out, run_out, step_out
from app.core import errors
from app.models.runs import (
    RunApprovalRequest,
    RunDetail,
    RunOut,
    RunResumeRequest,
    RunStartRequest,
)
from app.orchestration.machine import allowed_next, is_terminal
from app.orchestration.runner import Orchestrator

router = APIRouter(prefix="/runs", tags=["runs"])


def _detail(run_orchestrator: Orchestrator, row: dict[str, Any]) -> RunDetail:
    run_id = str(row["id"])
    steps = run_orchestrator.store.list_steps(run_id)
    messages = run_orchestrator.store.list_messages(run_id)
    base = run_out(row)
    return RunDetail(
        **base.model_dump(),
        steps=[step_out(step) for step in steps],
        messages=[message_out(message) for message in messages],
        allowed_transitions=sorted(allowed_next(row["state"])),
        is_terminal=is_terminal(row["state"]),
    )


@router.post(
    "",
    response_model=RunDetail,
    status_code=status.HTTP_201_CREATED,
    summary="Start an A2A2U run",
)
def start_run(
    payload: RunStartRequest,
    run_orchestrator: Annotated[Orchestrator, Depends(orchestrator)],
    settings: Annotated[Any, Depends(settings_dep)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> RunDetail:
    run = run_orchestrator.start(
        kind=payload.kind, intent=payload.intent, idempotency_key=idempotency_key
    )
    final = execute_started_run(run_orchestrator, run, settings)
    return _detail(run_orchestrator, final)


@router.get("", response_model=list[RunOut], summary="Recent runs")
def list_runs(
    run_orchestrator: Annotated[Orchestrator, Depends(orchestrator)],
    state: str | None = None,
    limit: int = 30,
) -> list[RunOut]:
    rows = run_orchestrator.store.list_runs(limit=min(limit, 100), state=state)
    return [run_out(row) for row in rows]


@router.get("/{run_id}", response_model=RunDetail, summary="Run timeline and messages")
def get_run(
    run_id: str, run_orchestrator: Annotated[Orchestrator, Depends(orchestrator)]
) -> RunDetail:
    row = run_orchestrator.store.get_run(run_id)
    if not row:
        raise errors.not_found("agent_run", run_id)
    return _detail(run_orchestrator, row)


@router.post("/{run_id}/cancel", response_model=RunDetail, summary="Cancel a run")
def cancel_run(
    run_id: str, run_orchestrator: Annotated[Orchestrator, Depends(orchestrator)]
) -> RunDetail:
    return _detail(run_orchestrator, run_orchestrator.cancel(run_id))


@router.post(
    "/{run_id}/resume",
    response_model=RunDetail,
    summary="Resume a failed run",
)
def resume_run(
    run_id: str,
    payload: RunResumeRequest,
    run_orchestrator: Annotated[Orchestrator, Depends(orchestrator)],
) -> RunDetail:
    return _detail(run_orchestrator, run_orchestrator.resume(run_id))


@router.post(
    "/{run_id}/decision",
    response_model=RunDetail,
    summary="Record a human decision at an approval gate",
)
def decide_run(
    run_id: str,
    payload: RunApprovalRequest,
    run_orchestrator: Annotated[Orchestrator, Depends(orchestrator)],
) -> RunDetail:
    row = run_orchestrator.decide(run_id, decision=payload.decision, note=payload.note)
    return _detail(run_orchestrator, row)
