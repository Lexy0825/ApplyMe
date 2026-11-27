"""Agent data access.

``SupabaseAgentData`` runs with the service-role client because agents write
shared catalogue rows (jobs, snapshots) — it always scopes by the ``user_id``
derived from the verified token. ``NullAgentData`` keeps everything in memory so
the orchestration engine can be exercised without a database.
"""

from __future__ import annotations

import hashlib
from typing import Any

from app.core.errors import not_found
from app.db.repositories.cv import CvVersionRepository
from app.db.repositories.estimates import EstimateRepository
from app.db.repositories.jobs import JobRepository, JobSnapshotRepository
from app.db.repositories.matches import MatchRepository
from app.db.repositories.profiles import ProfileFactRepository, ProfileRepository
from app.logging import get_logger
from app.sources.normalize import listing_to_row

logger = get_logger("agents.data")


class SupabaseAgentData:
    def __init__(self, *, client: Any, user_id: str) -> None:
        self.client = client
        self.user_id = user_id

    def get_profile(self) -> dict[str, Any] | None:
        return ProfileRepository(self.client, self.user_id).get_for_user()

    def get_facts(self, *, kind: str | None = None) -> list[dict[str, Any]]:
        return ProfileFactRepository(self.client, self.user_id).list(kind=kind, limit=500)

    def save_profile_extraction(
        self,
        *,
        headline: str | None,
        summary: str | None,
        facts: list[dict[str, Any]],
        location: str | None = None,
        seniority: str | None = None,
        years_experience: float | None = None,
    ) -> None:
        profiles = ProfileRepository(self.client, self.user_id)
        payload: dict[str, Any] = {}
        if headline:
            payload["headline"] = headline[:200]
        if summary:
            payload["summary"] = summary[:4000]
        # Senza questi tre campi il ranking non ha nulla da confrontare con la
        # sede, la fascia e gli anni richiesti dall'annuncio.
        if location:
            payload["location"] = location[:200]
        if seniority:
            payload["seniority"] = seniority[:80]
        if years_experience is not None:
            payload["years_experience"] = years_experience
        if payload:
            profiles.upsert(payload)
        ProfileFactRepository(self.client, self.user_id).replace_inferred(facts)

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        return JobRepository(self.client).get_job(job_id)

    def get_jobs(self, *, limit: int = 100) -> list[dict[str, Any]]:
        return JobRepository(self.client).search(limit=limit)

    def get_salary_peers(self, *, limit: int = 1000) -> list[dict[str, Any]]:
        """Listings that declare a salary, used as the estimation sample.

        The filter runs in Python on purpose: PostgREST treats a numeric filter
        on a nullable column awkwardly, and the catalogue slice is bounded.
        """
        rows = JobRepository(self.client).salary_sample(limit=limit)
        return [
            row
            for row in rows
            if row.get("salary_min") is not None or row.get("salary_max") is not None
        ]

    def save_estimates(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not rows:
            return []
        return EstimateRepository(self.client).upsert_many(rows)

    def invalidate_estimates(self, job_id: str, reason: str) -> int:
        """Retire estimates the listing no longer needs (it states a salary)."""
        repo = EstimateRepository(self.client)
        rows = repo.for_job(job_id)
        for row in rows:
            repo.invalidate(str(row["id"]), reason)
        return len(rows)

    def save_jobs(self, listings: list[Any]) -> list[dict[str, Any]]:
        if not listings:
            return []
        jobs = JobRepository(self.client)
        rows = jobs.upsert_many([listing_to_row(listing) for listing in listings])
        snapshots = JobSnapshotRepository(self.client)
        for listing, row in zip(listings, rows, strict=False):
            try:
                snapshots.add(
                    {
                        "job_id": row["id"],
                        "content_hash": hashlib.sha256(
                            str(listing.raw).encode()
                        ).hexdigest(),
                        "payload": listing.raw or {},
                        "source_http_status": 200,
                    }
                )
            except Exception:  # noqa: BLE001 - a snapshot failure must not lose the job
                logger.warning("snapshot_write_failed", extra={"source": listing.source_id})
        return rows

    def get_cv_version(self, version_id: str) -> dict[str, Any] | None:
        return CvVersionRepository(self.client, self.user_id).get(version_id)

    def save_matches(self, rows: list[dict[str, Any]]) -> None:
        MatchRepository(self.client, self.user_id).upsert_many(rows)

    def update_tailoring(
        self,
        tailoring_id: str,
        *,
        proposal: dict[str, Any],
        warnings: list[str],
        status: str,
    ) -> None:
        from app.core.time import to_iso, utcnow

        rows = (
            self.client.table("cv_tailorings")
            .update(
                {
                    "proposal": proposal,
                    "warnings": warnings,
                    "status": status,
                    "decided_at": to_iso(utcnow()) if status != "proposed" else None,
                }
            )
            .eq("id", tailoring_id)
            .eq("user_id", self.user_id)
            .execute()
            .data
            or []
        )
        if not rows:
            raise not_found("cv_tailoring", tailoring_id)

    def update_cover_letter(
        self,
        letter_id: str,
        *,
        content: str,
        warnings: list[str],
        provider: str | None,
        is_mock: bool,
    ) -> None:
        rows = (
            self.client.table("cover_letters")
            .update(
                {
                    "content": content,
                    "warnings": warnings,
                    "provider": provider,
                    "is_mock": is_mock,
                }
            )
            .eq("id", letter_id)
            .eq("user_id", self.user_id)
            .execute()
            .data
            or []
        )
        if not rows:
            raise not_found("cover_letter", letter_id)


class NullAgentData:
    """In-memory data access used by offline demos and unit-level checks."""

    def __init__(self) -> None:
        self.profile: dict[str, Any] | None = None
        self.facts: list[dict[str, Any]] = []
        self.jobs: dict[str, dict[str, Any]] = {}
        self.cv_versions: dict[str, dict[str, Any]] = {}
        self.matches: list[dict[str, Any]] = []
        self.tailorings: dict[str, dict[str, Any]] = {}
        self.letters: dict[str, dict[str, Any]] = {}
        self.estimates: dict[str, dict[str, Any]] = {}

    def get_profile(self) -> dict[str, Any] | None:
        return self.profile

    def get_facts(self, *, kind: str | None = None) -> list[dict[str, Any]]:
        if kind is None:
            return list(self.facts)
        return [fact for fact in self.facts if fact.get("kind") == kind]

    def save_profile_extraction(
        self,
        *,
        headline: str | None,
        summary: str | None,
        facts: list[dict[str, Any]],
        location: str | None = None,
        seniority: str | None = None,
        years_experience: float | None = None,
    ) -> None:
        self.profile = {
            "headline": headline,
            "summary": summary,
            "location": location,
            "seniority": seniority,
            "years_experience": years_experience,
            "links": {},
            "preferences": {},
        }
        self.facts = facts

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        return self.jobs.get(job_id)

    def get_jobs(self, *, limit: int = 100) -> list[dict[str, Any]]:
        return list(self.jobs.values())[:limit]

    def save_jobs(self, listings: list[Any]) -> list[dict[str, Any]]:
        stored: list[dict[str, Any]] = []
        for index, listing in enumerate(listings):
            job_id = f"job-{index + 1}"
            row = {"id": job_id, **listing_to_row(listing)}
            self.jobs[job_id] = row
            stored.append(row)
        return stored

    def get_salary_peers(self, *, limit: int = 1000) -> list[dict[str, Any]]:
        return [
            row
            for row in list(self.jobs.values())[:limit]
            if row.get("salary_min") is not None or row.get("salary_max") is not None
        ]

    def save_estimates(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        for row in rows:
            self.estimates[str(row["cache_key"])] = dict(row)
        return rows

    def invalidate_estimates(self, job_id: str, reason: str) -> int:
        retired = 0
        for row in self.estimates.values():
            if row.get("job_id") == job_id and not row.get("invalidated_at"):
                row["invalidated_at"] = "2026-01-01T00:00:00Z"
                row["invalidated_reason"] = reason
                retired += 1
        return retired

    def get_cv_version(self, version_id: str) -> dict[str, Any] | None:
        return self.cv_versions.get(version_id)

    def save_matches(self, rows: list[dict[str, Any]]) -> None:
        self.matches = rows

    def update_tailoring(
        self,
        tailoring_id: str,
        *,
        proposal: dict[str, Any],
        warnings: list[str],
        status: str,
    ) -> None:
        self.tailorings[tailoring_id] = {
            "proposal": proposal,
            "warnings": warnings,
            "status": status,
        }

    def update_cover_letter(
        self,
        letter_id: str,
        *,
        content: str,
        warnings: list[str],
        provider: str | None,
        is_mock: bool,
    ) -> None:
        self.letters[letter_id] = {
            "content": content,
            "warnings": warnings,
            "provider": provider,
            "is_mock": is_mock,
        }
