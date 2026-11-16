"""Shared enumerations.

Values are lower-case strings so they can be used directly in Postgres check
constraints and in JSON payloads.
"""

from __future__ import annotations

from enum import StrEnum


class RunKind(StrEnum):
    PROFILE = "profile"
    SEARCH = "search"
    RANKING = "ranking"
    TAILORING = "tailoring"
    LETTER = "letter"
    FULL = "full"


class RunState(StrEnum):
    CREATED = "created"
    PROFILING = "profiling"
    SEARCHING = "searching"
    RANKING = "ranking"
    AWAITING_SELECTION = "awaiting_selection"
    TAILORING = "tailoring"
    AWAITING_REVIEW = "awaiting_review"
    LETTER = "letter"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StepStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    SKIPPED = "skipped"


class AgentName(StrEnum):
    PROFILING = "profiling"
    JOB_SEARCH = "job_search"
    SALARY_ESTIMATES = "salary_estimates"
    RANKING = "ranking"
    CV_TAILORING = "cv_tailoring"
    COVER_LETTER = "cover_letter"


class FactKind(StrEnum):
    SKILL = "skill"
    EXPERIENCE = "experience"
    EDUCATION = "education"
    LANGUAGE = "language"
    CERTIFICATION = "certification"
    LINK = "link"


class FactSource(StrEnum):
    CV = "cv"
    LINK = "link"
    MANUAL = "manual"
    LLM_INFERRED = "llm_inferred"


class CvVersionStatus(StrEnum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


class TailoringStatus(StrEnum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    FAILED = "failed"


class LetterStatus(StrEnum):
    DRAFT = "draft"
    APPROVED = "approved"
    DISCARDED = "discarded"


class ApplicationStatus(StrEnum):
    DRAFT = "draft"
    READY = "ready"
    SUBMITTED_MANUALLY = "submitted_manually"
    INTERVIEWING = "interviewing"
    REJECTED = "rejected"
    OFFER = "offer"
    WITHDRAWN = "withdrawn"
    ARCHIVED = "archived"


class SourceKind(StrEnum):
    PUBLIC_API = "public_api"
    FIXTURE_ONLY = "fixture_only"


class EstimateAttribute(StrEnum):
    SALARY = "salary"
    BENEFITS = "benefits"
    COMPANY_SIZE = "company_size"
    REMOTE_POLICY = "remote_policy"


class Actor(StrEnum):
    USER = "user"
    SYSTEM = "system"
    AGENT = "agent"
