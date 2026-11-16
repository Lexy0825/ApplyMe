"""Application tracking models."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import ApplicationStatus


class ApplicationCreate(BaseModel):
    job_id: UUID
    cv_version_id: UUID | None = None
    cover_letter_id: UUID | None = None
    status: ApplicationStatus = ApplicationStatus.DRAFT
    notes: str | None = Field(default=None, max_length=4000)
    applied_at: datetime | None = None


class ApplicationUpdate(BaseModel):
    status: ApplicationStatus | None = None
    notes: str | None = Field(default=None, max_length=4000)
    note: str | None = Field(
        default=None, max_length=1000, description="Optional note recorded as an event."
    )


class ApplicationEventOut(BaseModel):
    id: UUID
    event_type: str
    from_status: str | None = None
    to_status: str | None = None
    note: str | None = None
    occurred_at: datetime | None = None


class ApplicationOut(BaseModel):
    id: UUID
    job_id: UUID
    status: str
    cv_version_id: UUID | None = None
    cover_letter_id: UUID | None = None
    notes: str | None = None
    applied_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    events: list[ApplicationEventOut] = Field(default_factory=list)
