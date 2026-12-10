"""Request and response models for the business portal."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

CompanyStatus = Literal["pending", "verified", "rejected", "suspended"]
JobStatus = Literal["draft", "analyzed", "matching", "matched", "archived"]
RunStatus = Literal["queued", "running", "completed", "failed"]
WorkMode = Literal["on-site", "hybrid", "remote"]
ContactStatus = Literal["pending", "candidate_interested", "declined", "contact_shared"]


def _normalize_email(value: str) -> str:
    email = (value or "").strip().lower()
    if not _EMAIL_RE.match(email):
        raise ValueError("Inserisci un indirizzo email valido.")
    return email


def _clean_list(values: list[str], *, limit: int = 40) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for value in values:
        item = " ".join(str(value).split()).strip().lower()
        if item and item not in seen:
            seen.add(item)
            cleaned.append(item)
        if len(cleaned) >= limit:
            break
    return cleaned


class CompanyAccountOut(BaseModel):
    id: UUID
    company_name: str
    legal_name: str | None = None
    vat_number: str | None = None
    website: str | None = None
    work_email: str
    contact_name: str
    status: CompanyStatus
    status_reason: str | None = None
    created_at: datetime | None = None
    verified_at: datetime | None = None
    role: str = "owner"


class OnboardingRequest(BaseModel):
    company_name: str = Field(min_length=2, max_length=160)
    legal_name: str | None = Field(default=None, max_length=200)
    vat_number: str | None = Field(default=None, min_length=5, max_length=32)
    website: str | None = Field(default=None, max_length=300)
    work_email: str = Field(min_length=3, max_length=320)
    contact_name: str = Field(min_length=2, max_length=120)

    @field_validator("work_email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        return _normalize_email(value)

    @field_validator("company_name", "contact_name")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("Il valore è troppo corto.")
        return cleaned

    @field_validator("website")
    @classmethod
    def normalize_website(cls, value: str | None) -> str | None:
        if not value:
            return None
        website = value.strip()
        if website and not website.startswith(("http://", "https://")):
            website = f"https://{website}"
        return website[:300]


class OnboardingOut(BaseModel):
    account: CompanyAccountOut
    admin_notification: Literal["sent", "queued", "failed", "not_configured"]
    message: str


class JobRequirements(BaseModel):
    role_families: list[str] = Field(default_factory=list, max_length=12)
    must_have_skills: list[str] = Field(default_factory=list, max_length=30)
    nice_to_have_skills: list[str] = Field(default_factory=list, max_length=30)
    languages: list[str] = Field(default_factory=list, max_length=12)
    locations: list[str] = Field(default_factory=list, max_length=12)
    work_modes: list[WorkMode] = Field(default_factory=list, max_length=3)
    seniority_min: int = Field(default=1, ge=1, le=5)
    seniority_max: int = Field(default=5, ge=1, le=5)
    min_years: float = Field(default=0, ge=0, le=60)
    remote_ok: bool = True
    query: str = Field(default="", max_length=1000)

    @field_validator(
        "role_families", "must_have_skills", "nice_to_have_skills", "languages", "locations"
    )
    @classmethod
    def normalize_lists(cls, value: list[str]) -> list[str]:
        return _clean_list(value)

    @model_validator(mode="after")
    def validate_seniority(self) -> JobRequirements:
        if self.seniority_min > self.seniority_max:
            raise ValueError("seniority_min non può superare seniority_max.")
        return self


class JobDraftCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=20, max_length=20000)
    requirements: JobRequirements | None = None

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        return " ".join(value.split())


class JobDraftUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = Field(default=None, min_length=20, max_length=20000)
    requirements: JobRequirements | None = None


class JobDraftOut(BaseModel):
    id: UUID
    title: str
    description: str
    status: JobStatus
    requirements: JobRequirements
    analysis: dict[str, object] = Field(default_factory=dict)
    created_at: datetime | None = None
    updated_at: datetime | None = None


class MatchRunCreate(BaseModel):
    refresh: bool = False


class MatchRunOut(BaseModel):
    id: UUID
    job_id: UUID
    status: RunStatus
    stage_counts: dict[str, int] = Field(default_factory=dict)
    prefilter_count: int = 0
    scored_count: int = 0
    error: str | None = None
    requirements_hash: str
    created_at: datetime | None = None
    completed_at: datetime | None = None


class MatchCandidateOut(BaseModel):
    id: UUID
    run_id: UUID
    candidate_ref: str
    score: float = Field(ge=0, le=100)
    rank: int
    explanation: str
    breakdown: dict[str, object] = Field(default_factory=dict)
    is_demo: bool = False


class ContactRequestCreate(BaseModel):
    message: str = Field(min_length=20, max_length=4000)


class ContactRequestOut(BaseModel):
    id: UUID
    match_candidate_id: UUID
    status: ContactStatus
    message: str
    created_at: datetime | None = None


class CandidateVisibilityRequest(BaseModel):
    visible: bool
    headline: str | None = Field(default=None, max_length=200)
    role_families: list[str] = Field(default_factory=list, max_length=12)
    skills: list[str] = Field(default_factory=list, max_length=50)
    languages: list[str] = Field(default_factory=list, max_length=12)
    locations: list[str] = Field(default_factory=list, max_length=12)
    work_modes: list[WorkMode] = Field(default_factory=list, max_length=3)
    seniority_band: int = Field(default=3, ge=1, le=5)
    years_experience: float = Field(default=0, ge=0, le=60)
    available_from: str | None = Field(default=None, max_length=40)

    @field_validator("role_families", "skills", "languages", "locations")
    @classmethod
    def normalize_lists(cls, value: list[str]) -> list[str]:
        return _clean_list(value)

    @model_validator(mode="after")
    def require_discovery_fields(self) -> CandidateVisibilityRequest:
        if self.visible and not (self.headline and self.role_families and self.skills):
            raise ValueError(
                "Per essere visibile servono headline, almeno una famiglia di ruolo "
                "e una competenza."
            )
        return self


class CandidateVisibilityOut(BaseModel):
    visible: bool
    updated_at: datetime | None = None
    message: str


class EntitlementOut(BaseModel):
    """The caps the service actually enforces for one company."""

    plan: str
    status: str
    max_active_jobs: int
    max_users: int
    max_match_runs_month: int
    max_contacts_month: int
    max_candidates_per_run: int
    max_tailorings_month: int = 0
    runs_used: int = 0
    contacts_used: int = 0
    tailorings_used: int = 0


class EntitlementUpdateRequest(BaseModel):
    plan: str = Field(min_length=2, max_length=32)
    status: Literal["active", "past_due", "suspended"] = "active"
    # Enterprise is contractual: the admin can override single caps, never
    # invent a plan that does not exist in the catalogue.
    max_active_jobs: int | None = Field(default=None, ge=0)
    max_users: int | None = Field(default=None, ge=0)
    max_match_runs_month: int | None = Field(default=None, ge=0)
    max_contacts_month: int | None = Field(default=None, ge=0)
    max_candidates_per_run: int | None = Field(default=None, ge=1, le=500)


class AdminCompanyOut(CompanyAccountOut):
    owner_user_id: UUID
    jobs_count: int = 0


class AdminDecisionRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)


class BusinessHealthResponse(BaseModel):
    status: str
    service: str = "applyme-business"
    environment: str
    dependencies: dict[str, bool]
    missing: list[str] = Field(default_factory=list)
