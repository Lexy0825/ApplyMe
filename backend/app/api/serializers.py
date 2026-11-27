"""Convert database rows into API models.

Kept in one place so the distinction between verified listing values and
cached estimates is applied consistently.
"""

from __future__ import annotations

from typing import Any

from app.models.applications import ApplicationEventOut, ApplicationOut
from app.models.cv import CvDocumentOut, CvVersionOut, TailoringOut
from app.models.jobs import JobOut, JobSnapshotOut, SearchOut, SourceOut
from app.models.letters import CoverLetterOut
from app.models.matching import MatchOut
from app.models.profiles import ProfileOut, ProfilePreferences
from app.models.provenance import EstimateValue, Provenance, SalaryFact
from app.models.runs import AgentMessageOut, RunOut, StepOut


def estimate_out(row: dict[str, Any] | None, *, now: Any = None) -> EstimateValue | None:
    if not row:
        return None
    from app.core.time import from_db, utcnow

    now = now or utcnow()
    expires_at = from_db(row.get("expires_at"))
    return EstimateValue(
        attribute=row.get("attribute") or "salary",
        value_min=row.get("value_min"),
        value_max=row.get("value_max"),
        value_point=row.get("value_point"),
        currency=row.get("currency"),
        period=row.get("period"),
        provenance=Provenance(
            source=row.get("provenance") or "cache",
            method=row.get("method"),
            url=row.get("source_url"),
            collected_at=from_db(row.get("collected_at")),
            confidence=row.get("confidence"),
        ),
        confidence=float(row.get("confidence") or 0.0),
        method=row.get("method") or "unknown",
        sample_size=int(row.get("sample_size") or 0),
        collected_at=from_db(row["collected_at"]) if row.get("collected_at") else now,
        expires_at=expires_at or now,
        is_estimate=True,
        is_expired=bool(expires_at and expires_at < now),
        is_invalidated=bool(row.get("invalidated_at")),
    )


def salary_fact(row: dict[str, Any]) -> SalaryFact | None:
    if row.get("salary_min") is None and row.get("salary_max") is None:
        return None
    return SalaryFact(
        min=row.get("salary_min"),
        max=row.get("salary_max"),
        currency=row.get("salary_currency"),
        period=row.get("salary_period"),
        is_estimate=bool(row.get("salary_is_estimate")),
    )


def job_out(row: dict[str, Any], *, saved: bool = False) -> JobOut:
    return JobOut(
        id=row["id"],
        source_id=row.get("source_id") or "unknown",
        title=row.get("title") or "",
        company=row.get("company"),
        location=row.get("location"),
        remote=row.get("remote"),
        url=row.get("url"),
        description=row.get("description"),
        salary=salary_fact(row),
        posted_at=row.get("posted_at"),
        first_seen_at=row.get("first_seen_at"),
        last_seen_at=row.get("last_seen_at"),
        is_active=bool(row.get("is_active", True)),
        is_saved=saved,
    )


def snapshot_out(row: dict[str, Any]) -> JobSnapshotOut:
    return JobSnapshotOut(
        id=row["id"],
        job_id=row["job_id"],
        content_hash=row.get("content_hash"),
        fetched_at=row.get("fetched_at"),
        source_http_status=row.get("source_http_status"),
        payload=row.get("payload") or {},
    )


def profile_out(row: dict[str, Any] | None) -> ProfileOut | None:
    if not row:
        return None
    preferences = row.get("preferences") or {}
    try:
        parsed = ProfilePreferences.model_validate(preferences)
    except Exception:  # noqa: BLE001 - tolerate legacy shapes
        parsed = ProfilePreferences()
    return ProfileOut(
        id=row["id"],
        headline=row.get("headline"),
        summary=row.get("summary"),
        location=row.get("location"),
        seniority=row.get("seniority"),
        years_experience=row.get("years_experience"),
        links=row.get("links") or {},
        preferences=parsed,
        consent_store_cv=bool(row.get("consent_store_cv")),
        consent_contact=bool(row.get("consent_contact")),
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
    )


def source_out(
    row: dict[str, Any], *, enabled: bool, status: str | None
) -> SourceOut:
    return SourceOut(
        id=row["id"],
        display_name=row.get("display_name") or row["id"],
        kind=row.get("kind") or "public_api",
        requires_auth=bool(row.get("requires_auth")),
        is_enabled_default=bool(row.get("is_enabled_default")),
        enabled=enabled,
        terms_url=row.get("terms_url"),
        notes=row.get("notes"),
        status=status,
    )


def search_out(row: dict[str, Any]) -> SearchOut:
    return SearchOut(
        id=row["id"],
        name=row.get("name"),
        keywords=row.get("keywords") or "",
        location=row.get("location"),
        remote=row.get("remote"),
        filters=row.get("filters") or {},
        sources=row.get("sources") or [],
        last_run_at=row.get("last_run_at"),
        created_at=row.get("created_at"),
    )


def cv_document_out(
    row: dict[str, Any], *, url: str | None = None, versions: int = 0
) -> CvDocumentOut:
    return CvDocumentOut(
        id=row["id"],
        title=row.get("title") or "",
        mime_type=row.get("mime_type") or "application/pdf",
        byte_size=int(row.get("byte_size") or 0),
        sha256=row.get("sha256") or "",
        original_filename=row.get("original_filename") or "",
        status=row.get("status") or "active",
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
        download_url=url,
        versions_count=versions,
    )


def cv_version_out(row: dict[str, Any]) -> CvVersionOut:
    return CvVersionOut(
        id=row["id"],
        document_id=row["document_id"],
        parent_version_id=row.get("parent_version_id"),
        version_no=int(row.get("version_no") or 1),
        content=row.get("content") or {},
        storage_path=row.get("storage_path"),
        status=row.get("status") or "draft",
        change_summary=row.get("change_summary"),
        job_id=row.get("job_id"),
        provenance=row.get("provenance") or {},
        created_at=row.get("created_at"),
        approved_at=row.get("approved_at"),
    )


def tailoring_out(row: dict[str, Any]) -> TailoringOut:
    return TailoringOut(
        id=row["id"],
        job_id=row["job_id"],
        base_version_id=row["base_version_id"],
        status=row.get("status") or "proposed",
        proposal=row.get("proposal") or {},
        warnings=row.get("warnings") or [],
        produced_version_id=row.get("produced_version_id"),
        run_id=row.get("run_id"),
        created_at=row.get("created_at"),
        decided_at=row.get("decided_at"),
    )


def letter_out(row: dict[str, Any]) -> CoverLetterOut:
    return CoverLetterOut(
        id=row["id"],
        job_id=row["job_id"],
        cv_version_id=row["cv_version_id"],
        content=row.get("content") or "",
        tone=row.get("tone") or "professionale",
        status=row.get("status") or "draft",
        provider=row.get("provider"),
        is_mock=bool(row.get("is_mock")),
        warnings=row.get("warnings") or [],
        provenance=row.get("provenance") or {},
        created_at=row.get("created_at"),
        approved_at=row.get("approved_at"),
    )


def application_out(
    row: dict[str, Any], events: list[dict[str, Any]] | None = None
) -> ApplicationOut:
    return ApplicationOut(
        id=row["id"],
        job_id=row["job_id"],
        status=row.get("status") or "draft",
        cv_version_id=row.get("cv_version_id"),
        cover_letter_id=row.get("cover_letter_id"),
        notes=row.get("notes"),
        applied_at=row.get("applied_at"),
        review_status=row.get("review_status") or "not_requested",
        review_requested_at=row.get("review_requested_at"),
        reviewer_email=row.get("reviewer_email"),
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
        events=[
            ApplicationEventOut(
                id=event["id"],
                event_type=event.get("event_type") or "update",
                from_status=event.get("from_status"),
                to_status=event.get("to_status"),
                note=event.get("note"),
                occurred_at=event.get("occurred_at"),
            )
            for event in (events or [])
        ],
    )


def match_out(row: dict[str, Any]) -> MatchOut:
    return MatchOut(
        id=row.get("id"),
        job_id=row["job_id"],
        score=float(row.get("score") or 0.0),
        rank=row.get("rank"),
        explanation=row.get("explanation"),
        breakdown=row.get("breakdown") or {},
        computed_at=row.get("computed_at"),
    )


def run_out(row: dict[str, Any]) -> RunOut:
    return RunOut(
        id=row["id"],
        kind=row.get("kind") or "full",
        state=row.get("state") or "created",
        error_code=row.get("error_code"),
        error_message=row.get("error_message"),
        steps_total=int(row.get("steps_total") or 0),
        steps_done=int(row.get("steps_done") or 0),
        intent=row.get("intent") or {},
        created_at=row.get("created_at"),
        started_at=row.get("started_at"),
        finished_at=row.get("finished_at"),
    )


def step_out(row: dict[str, Any]) -> StepOut:
    return StepOut(
        id=row["id"],
        step_key=row.get("step_key") or "",
        agent=row.get("agent") or "",
        status=row.get("status") or "pending",
        attempt=int(row.get("attempt") or 0),
        max_attempts=int(row.get("max_attempts") or 3),
        error_code=row.get("error_code"),
        error_message=row.get("error_message"),
        started_at=row.get("started_at"),
        finished_at=row.get("finished_at"),
        duration_ms=row.get("duration_ms"),
        output=row.get("output"),
    )


def message_out(row: dict[str, Any]) -> AgentMessageOut:
    return AgentMessageOut(
        id=row["id"],
        from_agent=row.get("from_agent") or "",
        to_agent=row.get("to_agent") or "",
        type=row.get("type") or "result",
        payload=row.get("payload") or {},
        confidence=row.get("confidence"),
        attempt=int(row.get("attempt") or 0),
        created_at=row.get("created_at"),
    )
