"""Profile and profile-fact models."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.core.urls import normalize_external_url
from app.models.enums import FactKind, FactSource
from app.models.provenance import Provenance


class ProfilePreferences(BaseModel):
    target_roles: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    remote_only: bool = False
    salary_target: float | None = Field(default=None, ge=0)
    salary_currency: str | None = None
    seniority: str | None = None
    notes: str | None = None
    # Persisted proposal from the CV; the user can edit it in the search page.
    search_filters: dict[str, Any] | None = None
    search_filters_generated_at: datetime | None = None


def _normalize_links(value: dict[str, str]) -> dict[str, str]:
    cleaned: dict[str, str] = {}
    for label, url in (value or {}).items():
        key = str(label).strip()[:80]
        if not key:
            raise ValueError("Ogni link deve avere un'etichetta.")
        cleaned[key] = normalize_external_url(url)
    return cleaned


class ProfileUpsert(BaseModel):
    headline: str | None = Field(default=None, max_length=200)
    summary: str | None = Field(default=None, max_length=4000)
    location: str | None = Field(default=None, max_length=200)
    seniority: str | None = Field(default=None, max_length=80)
    years_experience: float | None = Field(default=None, ge=0, le=70)
    links: dict[str, str] = Field(
        default_factory=dict, description="portfolio/linkedin/github URLs, user supplied."
    )
    preferences: ProfilePreferences = Field(default_factory=ProfilePreferences)
    consent_store_cv: bool | None = None
    consent_contact: bool | None = None

    @field_validator("links")
    @classmethod
    def validate_links(cls, value: dict[str, str]) -> dict[str, str]:
        return _normalize_links(value)


class ProfileOut(BaseModel):
    id: UUID
    headline: str | None = None
    summary: str | None = None
    location: str | None = None
    seniority: str | None = None
    years_experience: float | None = None
    links: dict[str, Any] = Field(default_factory=dict)
    preferences: ProfilePreferences = Field(default_factory=ProfilePreferences)
    consent_store_cv: bool = False
    consent_contact: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ProfileFactCreate(BaseModel):
    kind: FactKind
    label: str = Field(min_length=1, max_length=200)
    detail: str | None = Field(default=None, max_length=2000)
    source: FactSource = FactSource.MANUAL
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    provenance: Provenance | None = None
    is_verified: bool = False


class ProfileFactOut(BaseModel):
    id: UUID
    kind: str
    label: str
    detail: str | None = None
    source: str
    confidence: float | None = None
    provenance: dict[str, Any] = Field(default_factory=dict)
    is_verified: bool = False
    created_at: datetime | None = None


class ProfileExtractionRequest(BaseModel):
    cv_text: str = Field(min_length=20, max_length=200_000)
    links: dict[str, str] = Field(default_factory=dict)
    locale: str = "it"

    @field_validator("links")
    @classmethod
    def validate_links(cls, value: dict[str, str]) -> dict[str, str]:
        return _normalize_links(value)


class ProfileExtractionResult(BaseModel):
    headline: str | None = None
    summary: str | None = None
    skills: list[ProfileFactOut] = Field(default_factory=list)
    experiences: list[ProfileFactOut] = Field(default_factory=list)
    education: list[ProfileFactOut] = Field(default_factory=list)
    languages: list[ProfileFactOut] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
