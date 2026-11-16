"""CV document, version and tailoring models."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class CvUploadRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=200)
    mime_type: str = "application/pdf"
    byte_size: int = Field(ge=1)


class CvUploadTicket(BaseModel):
    document_id: UUID
    bucket: str
    path: str
    token: str | None = None
    signed_url: str | None = None
    expires_in: int = 300


class CvDocumentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    storage_path: str = Field(min_length=1, max_length=500)
    mime_type: str = Field(default="application/pdf", max_length=100)
    byte_size: int = Field(ge=1)
    sha256: str = Field(min_length=32, max_length=64)
    original_filename: str = Field(min_length=1, max_length=200)


class CvDocumentOut(BaseModel):
    id: UUID
    title: str
    mime_type: str
    byte_size: int
    sha256: str
    original_filename: str
    status: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
    download_url: str | None = None
    versions_count: int = 0


class CvVersionCreate(BaseModel):
    content: dict[str, Any] = Field(
        description="Normalised CV structure produced by the PDF Agent or edited by the user."
    )
    change_summary: str | None = Field(default=None, max_length=500)
    job_id: UUID | None = None
    status: str = "draft"


class CvVersionOut(BaseModel):
    id: UUID
    document_id: UUID
    parent_version_id: UUID | None = None
    version_no: int
    content: dict[str, Any] = Field(default_factory=dict)
    storage_path: str | None = None
    status: str
    change_summary: str | None = None
    job_id: UUID | None = None
    provenance: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None = None
    approved_at: datetime | None = None


class TailorRequest(BaseModel):
    job_id: UUID
    base_version_id: UUID
    instructions: str | None = Field(default=None, max_length=2000)
    # Explicit marker that the user asked for this expensive step right now.
    user_requested: bool = Field(default=True)


class TailoringOut(BaseModel):
    id: UUID
    job_id: UUID
    base_version_id: UUID
    status: str
    proposal: dict[str, Any] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    produced_version_id: UUID | None = None
    run_id: UUID | None = None
    created_at: datetime | None = None
    decided_at: datetime | None = None


class TailoringDecision(BaseModel):
    accept: bool
    note: str | None = Field(default=None, max_length=500)
