"""Unit tests for the peer-median salary estimator.

They check the honesty rules as much as the arithmetic: no peer sample means no
row, the range is the observed spread, and the cache key is stable so a re-run
updates instead of duplicating.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.agents.base import AgentContext
from app.agents.data import NullAgentData
from app.agents.estimates import SalaryEstimatesAgent
from app.orchestration import machine
from app.orchestration.estimates import (
    ESTIMATE_TTL_DAYS,
    city_key,
    confidence_for,
    declared_salary,
    estimate_salaries,
    role_matches,
    role_tokens,
)

NOW = datetime(2026, 11, 14, 12, 0, tzinfo=UTC)


def _job(job_id: str, **overrides) -> dict:
    row = {
        "id": job_id,
        "title": "Senior Data Engineer",
        "company": "Acme",
        "location": "Berlin, Germany",
        "salary_min": None,
        "salary_max": None,
        "salary_currency": None,
        "salary_period": None,
        "is_active": True,
    }
    row.update(overrides)
    return row


def _paid(job_id: str, low: float, high: float | None, **overrides) -> dict:
    return _job(
        job_id,
        salary_min=low,
        salary_max=high,
        salary_currency="EUR",
        salary_period="year",
        **overrides,
    )


def test_role_tokens_drop_seniority_and_legal_noise():
    assert role_tokens("Senior Data Engineer (m/w/d)") == {"data", "engineer"}
    assert role_tokens("Data Engineer") == {"data", "engineer"}
    assert role_matches(role_tokens("Senior Data Engineer"), role_tokens("Data Engineer"))
    assert not role_matches(role_tokens("Data Engineer"), role_tokens("Nurse Practitioner"))


def test_city_key_uses_the_first_segment():
    assert city_key("Berlin, Berlin; München, Bavaria") == "berlin"
    assert city_key("Remote") == "remote"
    assert city_key(None) == ""


def test_salary_needs_both_currency_and_period():
    assert declared_salary(_paid("p", 50_000, 60_000)) == (
        50_000.0,
        60_000.0,
        55_000.0,
        "EUR",
        "year",
    )
    assert declared_salary(_job("p", salary_min=50_000)) is None
    assert declared_salary(
        _job("p", salary_min=50_000, salary_currency="EUR", salary_period="fortnight")
    ) is None


def test_estimate_uses_peer_medians_and_observed_spread():
    target = _job("t1")
    peers = [
        _paid("p1", 50_000, 60_000),
        _paid("p2", 60_000, 70_000),
        _paid("p3", 70_000, 90_000),
    ]
    report = estimate_salaries(jobs=[target], peers=peers, now=NOW)
    assert report.created == 1
    row = report.rows[0]
    assert row["method"] == "peer_median_role_city:v1"
    assert row["sample_size"] == 3
    assert row["value_point"] == 65_000.0
    # Three peers cannot describe a band: the row carries the median only.
    assert (row["value_min"], row["value_max"]) == (65_000.0, 65_000.0)
    assert row["currency"] == "EUR" and row["period"] == "year"
    assert row["confidence"] == 0.4
    assert row["provenance"] == "peer_listings"
    expires = datetime.fromisoformat(row["expires_at"])
    assert expires == NOW + timedelta(days=ESTIMATE_TTL_DAYS)
    assert row["cache_key"] == "salary|job:t1|v1"


def test_four_or_more_peers_publish_the_interquartile_range():
    peers = [
        _paid("p1", 40_000, 50_000),
        _paid("p2", 50_000, 60_000),
        _paid("p3", 60_000, 70_000),
        _paid("p4", 90_000, 110_000),
    ]
    report = estimate_salaries(jobs=[_job("t1")], peers=peers, now=NOW)
    row = report.rows[0]
    assert row["sample_size"] == 4
    assert row["value_min"] == 47_500.0
    assert row["value_max"] == 91_250.0
    assert row["value_point"] == 60_000.0


def test_a_stated_amount_is_never_overwritten_by_an_estimate():
    # "70K-80K" has a stated amount but no currency, so it is not a comparable
    # peer; the row must still not receive an estimate.
    target = _job("t1", salary_min=70_000, salary_max=80_000, title="Data Engineer")
    report = estimate_salaries(jobs=[target], peers=[_paid("p1", 50_000, 60_000)], now=NOW)
    assert report.created == 0
    assert report.declared == 1


def test_no_peer_means_no_row_instead_of_a_made_up_number():
    report = estimate_salaries(jobs=[_job("t1")], peers=[], now=NOW)
    assert report.created == 0
    assert report.skipped == 1
    assert report.warnings
    assert report.methods == {}


def test_uncomparable_currency_is_not_converted_by_guess():
    peers = [
        _job(
            "p1",
            title="Dog Groomer",
            company="Elsewhere Ltd",
            location="Lagos, Nigeria",
            salary_min=40,
            salary_currency="USD",
            salary_period="hour",
        )
    ]
    report = estimate_salaries(jobs=[_job("t1")], peers=peers, now=NOW)
    # A salary IS declared by the peer, so the market tier finds it; the estimate
    # is expressed in the peer's own currency/period rather than an invented EUR.
    assert report.rows[0]["currency"] == "USD"
    assert report.rows[0]["period"] == "hour"
    assert report.rows[0]["method"] == "peer_median_market:v1"
    assert report.rows[0]["sample_size"] == 1
    assert report.rows[0]["confidence"] == 0.12


def test_tiers_expand_from_role_city_to_company_to_market():
    target = _job("t1", title="Data Engineer", company="Acme", location="Berlin, Germany")
    other_city = _paid("p1", 50_000, 60_000, location="Lisbon, Portugal")
    same_company = _paid("p2", 80_000, 90_000, title="Office Manager", company="Acme")
    stranger = _paid("p3", 120_000, 140_000, title="Veterinarian", company="Elsewhere")

    company_report = estimate_salaries(jobs=[target], peers=[same_company], now=NOW)
    assert company_report.rows[0]["method"] == "peer_median_company:v1"

    role_report = estimate_salaries(jobs=[target], peers=[other_city], now=NOW)
    assert role_report.rows[0]["method"] == "peer_median_role:v1"
    assert role_report.rows[0]["sample_size"] == 1

    market_report = estimate_salaries(jobs=[target], peers=[stranger], now=NOW)
    assert market_report.rows[0]["method"] == "peer_median_market:v1"
    assert market_report.rows[0]["confidence"] == 0.12


def test_jobs_that_declare_a_salary_are_left_alone():
    target = _paid("t1", 55_000, 65_000)
    report = estimate_salaries(jobs=[target], peers=[_paid("p1", 50_000, 60_000)], now=NOW)
    assert report.created == 0
    assert report.declared == 1
    assert report.skipped == 0


def test_cache_key_is_stable_so_a_rerun_updates_the_same_row():
    target = _job("t1")
    peers = [_paid("p1", 50_000, 60_000)]
    first = estimate_salaries(jobs=[target], peers=peers, now=NOW)
    later = estimate_salaries(jobs=[target], peers=peers, now=NOW + timedelta(days=1))
    assert first.rows[0]["cache_key"] == later.rows[0]["cache_key"]
    assert first.rows[0]["collected_at"] != later.rows[0]["collected_at"]


def test_confidence_is_capped_and_grows_with_the_sample():
    assert confidence_for(1, 1.0) == 0.2
    assert confidence_for(4, 1.0) == 0.45
    assert confidence_for(50, 1.0) == 0.7
    assert confidence_for(50, 0.6) == 0.42


def test_plan_runs_estimates_between_search_and_ranking():
    steps = [step.key for step in machine.plan_for("search")]
    assert steps == ["job_search", "salary_estimates", "ranking"]
    full = [step.key for step in machine.plan_for("full")]
    assert full[-2:] == ["salary_estimates", "ranking"]


def test_agent_persists_only_estimable_jobs():
    data = NullAgentData()
    data.jobs["job-1"] = _job("job-1", title="Data Engineer", location=None)
    data.jobs["job-2"] = _paid("job-2", 50_000, 70_000, title="Data Engineer", location=None)

    agent = SalaryEstimatesAgent()
    ctx = AgentContext(user_id="u1", run_id=None, settings=None, llm=None, data=data)
    result = agent.run(ctx, {"job_ids": ["job-1", "job-2"]})

    assert result.output["created"] == 1
    assert result.output["declared"] == 1
    assert result.output["methods"] == {"peer_median_role": 1}
    assert list(data.estimates) == ["salary|job:job-1|v1"]


def test_agent_retires_an_estimate_over_a_newly_stated_salary():
    data = NullAgentData()
    data.jobs["job-1"] = _job("job-1", title="Data Engineer")
    data.jobs["job-2"] = _paid("job-2", 50_000, 70_000, title="Data Engineer", location=None)
    data.estimates["salary|job:job-2|v1"] = {"cache_key": "salary|job:job-2|v1", "job_id": "job-2"}

    agent = SalaryEstimatesAgent()
    ctx = AgentContext(user_id="u1", run_id=None, settings=None, llm=None, data=data)
    result = agent.run(ctx, {"job_ids": ["job-1", "job-2"]})

    assert result.output["retired"] == 1
    row = data.estimates["salary|job:job-2|v1"]
    assert row["invalidated_at"]
    assert row["invalidated_reason"] == "listing_declared_salary"
