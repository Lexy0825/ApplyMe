"""Cover letter models."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class CoverLetterCreate(BaseModel):
    job_id: UUID
    cv_version_id: UUID = Field(description="Must be an approved CV version.")
    tone: str = Field(default="professionale", max_length=60)
    extra_notes: str | None = Field(default=None, max_length=2000)


class CoverLetterOut(BaseModel):
    id: UUID
    job_id: UUID
    cv_version_id: UUID
    content: str
    tone: str
    status: str
    provider: str | None = None
    is_mock: bool = False
    warnings: list[str] = Field(default_factory=list)
    provenance: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None = None
    approved_at: datetime | None = None


class CoverLetterUpdate(BaseModel):
    content: str = Field(min_length=1, max_length=20_000)
