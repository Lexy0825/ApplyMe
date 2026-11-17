"""Business service behavior without a real Supabase project."""

from __future__ import annotations

from uuid import UUID

import pytest
from helpers import build_settings

from app.business.service import BusinessService
from app.core import errors
from app.core.security import UserContext

USER_ID = "3f1a2c4e-5b6d-4e8f-9a0b-1c2d3e4f5a6b"
ADMIN_ID = "8c7d6e5f-4a3b-4c2d-9e1f-0a1b2c3d4e5f"
BUSINESS_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
JOB_ID = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
RUN_ID = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"


def user(email: str = "owner@example.com") -> UserContext:
    return UserContext(UUID(USER_ID), "token", email=email, role="authenticated")


class FakeRepository:
    def __init__(self) -> None:
        self.account = None
        self.notifications: list[dict] = []
        self.audit_rows: list[dict] = []
        self.runs: dict[str, dict] = {}
        self.results: list[dict] = []
        self.jobs: dict[str, dict] = {}

    def account_for_user(self, _user_id):
        return self.account

    def create_account(self, user_id, payload):
        self.account = {
            "id": BUSINESS_ID,
            "user_id": user_id,
            **payload,
            "status": "pending",
            "created_at": "2026-11-16T00:00:00Z",
        }
        return self.account

    def notification(self, **payload):
        row = {"id": f"notification-{len(self.notifications) + 1}", **payload}
        self.notifications.append(row)
        return row

    def mark_notification(self, notification_id, status, error_code=None):
        for row in self.notifications:
            if row["id"] == notification_id:
                row.update(status=status, error_code=error_code)

    def get_account(self, _business_id):
        return self.account

    def update_account_status(self, _business_id, status, reason=None):
        assert self.account is not None
        self.account.update(status=status, status_reason=reason, verified_at="2026-11-16T00:00:00Z")
        return self.account

    def audit(self, **payload):
        self.audit_rows.append(payload)

    def get_job(self, _business_id, job_id):
        return self.jobs.get(job_id)

    def get_run_unscoped(self, run_id):
        return self.runs.get(run_id)

    def update_run(self, run_id, payload):
        self.runs[run_id].update(payload)
        return self.runs[run_id]

    def prefilter_candidates(self, _requirements, **_kwargs):
        return [
            {
                "id": "11111111-1111-4111-8111-111111111111",
                "headline": "Backend engineer",
                "role_families": ["software"],
                "skills": ["python", "postgresql"],
                "languages": ["italian"],
                "locations": ["milano"],
                "work_modes": ["remote"],
                "seniority_band": 4,
                "years_experience": 6,
                "last_active_at": "2026-11-15T12:00:00Z",
                "is_demo": True,
            }
        ]

    def insert_results(self, rows):
        self.results.extend(rows)
        return rows

    def update_job(self, _business_id, _job_id, payload):
        self.jobs[JOB_ID].update(payload)
        return self.jobs[JOB_ID]


def test_onboarding_without_admin_email_queues_instead_of_faking_success():
    repo = FakeRepository()
    service = BusinessService(build_settings(), repo)

    result = service.onboard(
        user(),
        {
            "company_name": "Acme Srl",
            "work_email": "hr@acme.example",
            "contact_name": "Ada Rossi",
        },
    )

    assert result.account.status == "pending"
    assert result.admin_notification == "not_configured"
    assert repo.notifications[0]["status"] == "queued"
    assert repo.notifications[0]["error_code"] == "admin_email_not_configured"


def test_onboarding_with_admin_but_no_smtp_reports_queued():
    repo = FakeRepository()
    service = BusinessService(
        build_settings(business_admin_email="admin@example.com"), repo
    )

    result = service.onboard(
        user(),
        {
            "company_name": "Acme Srl",
            "work_email": "hr@acme.example",
            "contact_name": "Ada Rossi",
        },
    )

    assert result.admin_notification == "queued"
    assert repo.notifications[0]["error_code"] == "email_not_configured"


def test_pending_business_is_blocked_before_jobs():
    repo = FakeRepository()
    repo.account = {
        "id": BUSINESS_ID,
        "company_name": "Acme",
        "work_email": "hr@acme.example",
        "contact_name": "Ada",
        "status": "pending",
    }
    service = BusinessService(build_settings(), repo)

    with pytest.raises(errors.ApiError) as exc:
        service.require_verified(user())

    assert exc.value.status_code == 403
    assert exc.value.code == "business_not_verified"


def test_admin_decision_requires_allowlist_and_is_audited():
    repo = FakeRepository()
    repo.account = {
        "id": BUSINESS_ID,
        "user_id": USER_ID,
        "company_name": "Acme",
        "work_email": "hr@acme.example",
        "contact_name": "Ada",
        "status": "pending",
    }
    service = BusinessService(
        build_settings(business_admin_email="admin@example.com"), repo
    )

    with pytest.raises(errors.ApiError) as exc:
        service.decide_company(user("owner@example.com"), BUSINESS_ID, "verified", None)
    assert exc.value.status_code == 403

    result = service.decide_company(
        user("admin@example.com"), BUSINESS_ID, "verified", "P.IVA verificata"
    )

    assert result.status == "verified"
    assert repo.audit_rows[0]["action"] == "verified"
    assert repo.notifications[-1]["kind"] == "company_verified"


def test_execute_run_persists_only_ranked_results_and_stage_counts():
    repo = FakeRepository()
    requirements = {
        "role_families": ["software"],
        "must_have_skills": ["python", "postgresql"],
        "seniority_min": 3,
        "seniority_max": 5,
        "remote_ok": True,
        "query": "python backend",
    }
    repo.jobs[JOB_ID] = {
        "id": JOB_ID,
        "business_id": BUSINESS_ID,
        "title": "Backend",
        "description": "Python backend role",
        "requirements": requirements,
        "status": "analyzed",
    }
    repo.runs[RUN_ID] = {
        "id": RUN_ID,
        "business_id": BUSINESS_ID,
        "job_id": JOB_ID,
        "status": "queued",
        "requirements_hash": "hash",
    }
    service = BusinessService(build_settings(business_max_results=10), repo)

    service.execute_run(RUN_ID)

    run = repo.runs[RUN_ID]
    assert run["status"] == "completed"
    assert run["stage_counts"]["scored"] == 1
    assert run["prefilter_count"] == 1
    assert len(repo.results) == 1
    assert repo.results[0]["candidate_ref"].startswith("cand-")
    assert repo.jobs[JOB_ID]["status"] == "matched"
