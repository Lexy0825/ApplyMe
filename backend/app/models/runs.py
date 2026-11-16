"""Orchestration run, step and message models."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import RunKind, RunState


class RunStartRequest(BaseModel):
    kind: RunKind
    intent: dict[str, Any] = Field(
        default_factory=dict,
        description="Extra input for the run (search filters, job id, cv version id).",
    )


class StepOut(BaseModel):
    id: UUID
    step_key: str
    agent: str
    status: str
    attempt: int = 0
    max_attempts: int = 3
    error_code: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    duration_ms: int | None = None
    output: dict[str, Any] | None = None


class AgentMessageOut(BaseModel):
    id: UUID
    from_agent: str
    to_agent: str
    type: str
    payload: dict[str, Any] = Field(default_factory=dict)
    confidence: float | None = None
    attempt: int = 0
    created_at: datetime | None = None


class RunOut(BaseModel):
    id: UUID
    kind: str
    state: str
    error_code: str | None = None
    error_message: str | None = None
    steps_total: int = 0
    steps_done: int = 0
    intent: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None


class RunDetail(RunOut):
    steps: list[StepOut] = Field(default_factory=list)
    messages: list[AgentMessageOut] = Field(default_factory=list)
    allowed_transitions: list[str] = Field(default_factory=list)
    is_terminal: bool = False


class RunApprovalRequest(BaseModel):
    decision: str = Field(description="approve | reject | select")
    job_id: UUID | None = None
    cv_version_id: UUID | None = None
    note: str | None = Field(default=None, max_length=1000)


class RunResumeRequest(BaseModel):
    retry_failed: bool = True


RUN_STATE_VALUES: tuple[str, ...] = tuple(state.value for state in RunState)
