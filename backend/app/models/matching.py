"""Match/ranking models with a transparent score breakdown."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class ScoreComponent(BaseModel):
    key: str
    weight: float = Field(ge=0.0, le=1.0)
    score: float = Field(ge=0.0, le=1.0)
    detail: str | None = None


class MatchOut(BaseModel):
    id: UUID | None = None
    job_id: UUID
    score: float = Field(ge=0.0, le=100.0)
    rank: int | None = None
    explanation: str | None = None
    breakdown: dict[str, object] = Field(default_factory=dict)
    computed_at: datetime | None = None


class RankingRequest(BaseModel):
    job_ids: list[UUID] = Field(default_factory=list)
    limit: int = Field(default=25, ge=1, le=100)
