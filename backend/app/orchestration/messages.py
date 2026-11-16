"""Typed message envelope exchanged between agents.

Every handoff is persisted in ``agent_messages`` so a run can be replayed and
audited: who passed what to whom, with which confidence and how many attempts.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from app.core.time import utcnow
from app.models.provenance import Provenance


class AgentMessage(BaseModel):
    """A single A2A message."""

    id: UUID = Field(default_factory=uuid4)
    run_id: UUID | None = None
    from_agent: str
    to_agent: str
    type: str = Field(
        description="handoff | result | error | approval_request | approval_decision"
    )
    payload: dict[str, Any] = Field(default_factory=dict)
    provenance: list[Provenance] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    attempt: int = 0
    created_at: datetime = Field(default_factory=utcnow)


class Handoff(BaseModel):
    """Explicit transfer of control between two agents."""

    run_id: UUID
    step_key: str
    from_agent: str
    to_agent: str
    reason: str
    payload: dict[str, Any] = Field(default_factory=dict)


class ApprovalRequest(BaseModel):
    """A step that needs a human decision before the run may continue."""

    run_id: UUID
    step_key: str
    kind: str = Field(description="cv_review | cover_letter | job_selection")
    summary: str
    options: list[str] = Field(default_factory=list)
    payload: dict[str, Any] = Field(default_factory=dict)
