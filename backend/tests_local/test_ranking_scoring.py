"""Deterministic ranking tests: profile terms, skills and seniority."""

from __future__ import annotations

from app.agents.ranking import score_job
from app.api.compat import _match_payload


def _score(title: str, description: str, *, terms: set[str] | None = None) -> float:
    score, _breakdown, _explanation = score_job(
        job={"title": title, "description": description, "location": "Berlin", "remote": False},
        profile_skills={"python", "html", "microsoft word"},
        target_roles=set(),
        profile_terms=terms or {"software", "engineer", "developer", "data"},
        preferred_locations=[],
        remote_only=False,
        years_experience=0,
    )
    return score


def test_multiple_profile_words_in_title_outrank_an_unrelated_title():
    relevant = _score("Software Engineer, Data", "Python and data pipelines")
    unrelated = _score("Remote Office Assistant", "Microsoft Word, Excel and customer support")

    assert relevant > unrelated


def test_multi_word_skill_is_matched_as_a_phrase():
    score, breakdown, _ = score_job(
        job={"title": "Technical Assistant", "description": "Use Microsoft Word daily"},
        profile_skills={"microsoft word"},
        target_roles=set(),
        profile_terms={"technical"},
        preferred_locations=[],
        remote_only=False,
        years_experience=0,
    )

    skills = next(item for item in breakdown["components"] if item["key"] == "skills")
    assert score > 0
    assert skills["score"] > 0


def test_senior_role_is_penalized_for_a_junior_profile():
    senior = _score("Senior Software Engineer", "Python")
    junior = _score("Software Engineer", "Python")

    assert junior > senior


def test_poor_match_still_explains_why_no_profile_signal_matched():
    payload = _match_payload(
        {
            "score": 31,
            "rank": 24,
            "breakdown": {
                "components": [
                    {"key": "skills", "score": 0, "detail": "0 competenze"},
                    {"key": "title", "score": 0, "detail": "0 parole"},
                    {"key": "location", "score": 0.5, "detail": "Worldwide"},
                ]
            },
        }
    )

    assert payload is not None
    assert payload["score"] == 31
    assert payload["reasons"][0] == "Nessuna competenza del profilo citata nell'annuncio"
    assert payload["reasons"][1] == "Nessuna parola del profilo nel titolo"


def test_profile_location_is_used_when_no_preference_is_set():
    job = {
        "title": "Software Engineer",
        "description": "Python",
        "location": "Milano",
        "remote": False,
    }
    base = dict(
        job=job,
        profile_skills={"python"},
        target_roles=set(),
        profile_terms={"software", "engineer"},
        remote_only=False,
        years_experience=7,
    )

    with_location, _breakdown, _ = score_job(preferred_locations={"milano"}, **base)
    without_location, _breakdown2, _ = score_job(preferred_locations=set(), **base)

    assert with_location > without_location


def test_senior_profile_is_not_penalized_on_a_senior_title():
    _score_value, breakdown, _ = score_job(
        job={"title": "Senior Software Engineer", "description": "Python", "location": "Milano"},
        profile_skills={"python"},
        target_roles=set(),
        profile_terms={"software", "engineer"},
        preferred_locations={"milano"},
        remote_only=False,
        years_experience=0,
        profile_seniority="senior",
    )

    seniority = next(item for item in breakdown["components"] if item["key"] == "seniority")
    assert seniority["score"] == 1.0


def test_junior_opening_is_penalized_for_a_senior_profile():
    _score_value, breakdown, _ = score_job(
        job={"title": "Junior Software Engineer", "description": "Python", "location": "Milano"},
        profile_skills={"python"},
        target_roles=set(),
        profile_terms={"software", "engineer"},
        preferred_locations={"milano"},
        remote_only=False,
        years_experience=7,
        profile_seniority="senior",
    )

    seniority = next(item for item in breakdown["components"] if item["key"] == "seniority")
    assert seniority["score"] == 0.4
