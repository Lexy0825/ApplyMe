"""Job listing, search and source models."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.provenance import SalaryFact


class JobSearchFilters(BaseModel):
    keywords: str = Field(min_length=1, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    remote: bool | None = None
    salary_min: float | None = Field(default=None, ge=0)
    salary_currency: str | None = Field(default="EUR", max_length=8)
    seniority: str | None = Field(default=None, max_length=40)
    job_types: list[str] = Field(default_factory=list)
    posted_within_days: int | None = Field(default=None, ge=1, le=90)
    sources: list[str] = Field(
        default_factory=list, description="Empty means every enabled source."
    )
    company: str | None = Field(default=None, max_length=200)
    exclude_companies: list[str] = Field(default_factory=list)
    exclude_keywords: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    work_modes: list[str] = Field(default_factory=list)
    limit: int = Field(default=25, ge=1, le=100)


class SearchFiltersProposal(BaseModel):
    """Filters proposed from the profile, then editable by the user."""

    filters: JobSearchFilters
    generated: bool = True
    source: str = "cv_profile"
    reason: str = ""
    generated_at: datetime | None = None


class SearchFiltersUpdate(BaseModel):
    filters: JobSearchFilters


class SearchCreate(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    filters: JobSearchFilters


class SearchOut(BaseModel):
    id: UUID
    name: str | None = None
    keywords: str
    location: str | None = None
    remote: bool | None = None
    filters: dict[str, Any] = Field(default_factory=dict)
    sources: list[str] = Field(default_factory=list)
    last_run_at: datetime | None = None
    created_at: datetime | None = None


class JobOut(BaseModel):
    id: UUID
    source_id: str
    title: str
    company: str | None = None
    location: str | None = None
    remote: bool | None = None
    url: str | None = None
    description: str | None = None
    salary: SalaryFact | None = None
    posted_at: datetime | None = None
    first_seen_at: datetime | None = None
    last_seen_at: datetime | None = None
    is_active: bool = True
    is_saved: bool = False


class JobSnapshotOut(BaseModel):
    id: UUID
    job_id: UUID
    content_hash: str | None = None
    fetched_at: datetime | None = None
    source_http_status: int | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class SourceOut(BaseModel):
    id: str
    display_name: str
    kind: str
    requires_auth: bool
    is_enabled_default: bool
    enabled: bool
    terms_url: str | None = None
    notes: str | None = None
    status: str | None = Field(default=None, description="live | fixture_only | disabled")


class SourceToggle(BaseModel):
    enabled: bool


class SourceRunReport(BaseModel):
    source_id: str
    status: str
    listings: int = 0
    error_code: str | None = None
    duration_ms: int = 0


class KeywordSuggestion(BaseModel):
    """Una parola più ampia da provare quando la frase non trova nulla."""

    keyword: str
    matches: int = 0


class FilterImpact(BaseModel):
    """Perché una ricerca può tornare vuota.

    ``considered`` sono gli annunci restituiti dalle fonti prima dei filtri
    post-fetch, ``dropped`` quelli scartati, ``by_filter`` il conteggio per
    criterio. ``keyword_suggestion`` c'è solo quando è la frase di ricerca a
    scartare tutto.
    """

    considered: int = 0
    dropped: int = 0
    by_filter: dict[str, int] = Field(default_factory=dict)
    keyword_suggestion: KeywordSuggestion | None = None


class SearchResultSet(BaseModel):
    query: str
    listings: list[JobOut] = Field(default_factory=list)
    sources: list[SourceRunReport] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    filter_impact: FilterImpact = Field(default_factory=FilterImpact)
