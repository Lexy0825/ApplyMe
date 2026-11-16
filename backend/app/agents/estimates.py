"""Salary estimate agent.

Runs right after ``job_search``: every listing stored by that step that does not
state a salary gets a cached estimate derived from comparable listings already
in the catalogue. Nothing is invented when there is no peer to compare with —
the step reports it in ``warnings`` instead.
"""

from __future__ import annotations

import time
from typing import Any

from app.agents.base import AgentContext, AgentResult
from app.core.time import utcnow
from app.orchestration.estimates import estimate_salaries, states_salary


class SalaryEstimatesAgent:
    name = "salary_estimates"

    def run(self, ctx: AgentContext, payload: dict[str, Any]) -> AgentResult:
        started = time.perf_counter()
        job_ids = [str(job_id) for job_id in (payload.get("job_ids") or []) if job_id]

        jobs = []
        for job_id in job_ids:
            row = ctx.data.get_job(job_id)
            if row:
                jobs.append(row)

        report = estimate_salaries(jobs=jobs, peers=ctx.data.get_salary_peers(), now=utcnow())
        stored = ctx.data.save_estimates(report.rows) if report.rows else []
        retired = 0
        for job in jobs:
            if states_salary(job):
                # A listing that now states a salary must not keep a stale
                # estimate next to it.
                retired += ctx.data.invalidate_estimates(str(job["id"]), "listing_declared_salary")
        covered = report.created + report.declared
        confidence = 1.0 if report.targets and covered == report.targets else 0.6

        return AgentResult(
            agent=self.name,
            output={
                "requested": len(job_ids),
                "targets": report.targets,
                "created": len(stored),
                "skipped": report.skipped,
                "declared": report.declared,
                "retired": retired,
                "methods": report.methods,
                "warnings": report.warnings,
            },
            confidence=confidence,
            warnings=report.warnings,
            provider=None,
            model=None,
            is_mock=False,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
