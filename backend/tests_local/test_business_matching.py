"""Deterministic business screening: extraction, hard gates and scoring."""

from __future__ import annotations

from app.business.matching import (
    extract_requirements,
    hash_embedding,
    passes_hard_constraints,
    rank_candidates,
)
from app.business.models import JobRequirements


def _candidate(**overrides):
    row = {
        "id": "11111111-1111-4111-8111-111111111111",
        "headline": "Backend engineer",
        "role_families": ["software"],
        "skills": ["python", "postgresql", "docker"],
        "languages": ["italian", "english"],
        "locations": ["milano"],
        "work_modes": ["remote"],
        "seniority_band": 4,
        "years_experience": 6,
        "last_active_at": "2026-11-15T12:00:00Z",
        "is_demo": True,
    }
    row.update(overrides)
    return row


def test_extraction_finds_roles_skills_seniority_and_remote():
    requirements = extract_requirements(
        "Senior Python Developer",
        "Cerchiamo Python, FastAPI e PostgreSQL. 5+ anni, lavoro remote.",
    )

    assert "software" in requirements.role_families
    assert {"python", "fastapi", "postgresql"} <= set(requirements.must_have_skills)
    assert requirements.seniority_min >= 3
    assert requirements.min_years == 5
    assert requirements.remote_ok is True


def test_explicit_requirements_are_not_overwritten():
    provided = JobRequirements(
        role_families=["data"],
        must_have_skills=["sql"],
        seniority_min=2,
        seniority_max=3,
    )

    result = extract_requirements("Sales manager", "Python and sales", provided)

    assert result.role_families == ["data"]
    assert result.must_have_skills == ["sql"]


def test_hard_constraints_reject_missing_mandatory_skill():
    requirements = JobRequirements(
        role_families=["software"], must_have_skills=["python", "postgresql"]
    )

    assert passes_hard_constraints(requirements, _candidate()) is True
    assert passes_hard_constraints(requirements, _candidate(skills=["python"])) is False


def test_ranking_scores_only_hard_filtered_candidates_and_orders_them():
    requirements = JobRequirements(
        role_families=["software"],
        must_have_skills=["python", "postgresql"],
        seniority_min=3,
        seniority_max=5,
        remote_ok=True,
    )
    strong = _candidate()
    weak = _candidate(
        id="22222222-2222-4222-8222-222222222222",
        skills=["python", "postgresql", "excel"],
        seniority_band=2,
        years_experience=2,
        last_active_at="2025-01-01T12:00:00Z",
    )
    rejected = _candidate(
        id="33333333-3333-4333-8333-333333333333",
        skills=["python"],
    )

    ranked, counts = rank_candidates(requirements, [weak, rejected, strong], limit=10)

    assert [row["candidate_id"] for row in ranked] == [strong["id"], weak["id"]]
    assert counts == {
        "prefiltered": 3,
        "hard_filtered": 2,
        "scored": 2,
        "returned": 2,
    }
    assert ranked[0]["score"] > ranked[1]["score"]
    assert ranked[0]["breakdown"]["version"] == "business-v1"


def test_embedding_is_deterministic_and_fixed_size():
    first = hash_embedding("python fastapi postgresql")
    second = hash_embedding("python fastapi postgresql")

    assert first == second
    assert len(first) == 384
    assert any(value != 0 for value in first)
