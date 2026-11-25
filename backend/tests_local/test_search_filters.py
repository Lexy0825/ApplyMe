"""Search filters derived from the profile and applied after source fetching."""

from datetime import UTC, datetime

from app.agents.job_search import (
    _inferred_job_types,
    _interleave_sources,
    broaden_keywords,
    filter_failures,
    matches_listing_filters,
)
from app.agents.search_filters import propose_search_filters
from app.sources.base import RawListing


def test_proposal_uses_cv_roles_skills_location_and_seniority():
    profile = {
        "headline": "Senior Product Designer",
        "location": "Milano",
        "seniority": "Senior",
        "years_experience": 8,
        "preferences": {
            "target_roles": ["Senior Product Designer", "Design System Lead"],
            "locations": ["Milano"],
            "remote_only": False,
            "salary_target": 52000,
            "salary_currency": "EUR",
        },
    }
    facts = [
        {"kind": "experience", "label": "Senior Product Designer"},
        {"kind": "skill", "label": "Design system", "category": "technical"},
        {"kind": "skill", "label": "Ricerca utente", "category": "technical"},
        {"kind": "skill", "label": "Mentoring", "category": "soft"},
    ]

    result = propose_search_filters(profile, facts)

    assert result["keywords"] == "Senior Product Designer"
    assert result["location"] == "Milano"
    assert result["seniority"] == "senior"
    assert result["salary_min"] == 52000
    assert result["skills"] == ["Design system", "Ricerca utente"]
    assert result["job_types"] == ["full-time"]
    assert result["work_modes"] == ["remote", "hybrid", "on-site"]


def test_student_headline_uses_role_segment_and_junior_seniority():
    result = propose_search_filters(
        {
            "headline": "Tecnico informatico e studente di data science",
            "preferences": {},
        },
        [
            {
                "kind": "experience",
                "label": "Stage informatico",
                "detail": "Università degli Studi di Genova",
            },
            {"kind": "skill", "label": "Python", "category": "technical"},
        ],
    )
    assert result["keywords"] == "Tecnico informatico"
    assert result["seniority"] == "junior"
    assert result["job_types"] == ["full-time", "internship", "part-time"]


def test_student_headline_uses_field_of_study_and_drops_hobby_skills():
    result = propose_search_filters(
        {
            "headline": "Studente di informatica, appassionato di tecnologia, droni e AI",
            "preferences": {},
        },
        [
            {"kind": "experience", "label": "Progetti di tecnologia"},
            {"kind": "skill", "label": "Droni FPV", "category": "technical"},
            {"kind": "skill", "label": "Stampa 3D", "category": "technical"},
            {"kind": "skill", "label": "Programmazione", "category": "technical"},
            {"kind": "skill", "label": "Helpdesk IT", "category": "technical"},
            {"kind": "skill", "label": "Microsoft Excel", "category": "technical"},
        ],
    )
    assert result["keywords"] == "Informatica"
    assert result["seniority"] == "junior"
    assert result["skills"] == ["Programmazione", "Helpdesk IT"]


def test_proposal_marks_remote_only_and_has_safe_defaults_without_profile():
    remote = propose_search_filters(
        {
            "headline": "Backend Developer",
            "years_experience": 3,
            "preferences": {"locations": ["Remoto"], "remote_only": True},
        },
        [],
    )
    assert remote.get("location") is None
    assert remote["remote"] is True
    assert remote["work_modes"] == ["remote"]

    empty = propose_search_filters({}, [])
    assert empty["keywords"] == "developer"
    assert empty["posted_within_days"] == 30
    assert empty["sources"] == [
        "adzuna",
        "careerjet",
        "inpa",
        "jobicy",
        "jooble",
        "remotive",
    ]


def _listing(**overrides) -> RawListing:
    values = {
        "source_id": "arbeitnow",
        "external_id": "job-1",
        "title": "Senior Product Designer",
        "company": "Aurora Labs",
        "location": "Milano",
        "remote": False,
        "description": "Design system, Figma e ricerca utente. Full-time.",
        "salary_min": 48000,
        "salary_max": 56000,
        "salary_currency": "EUR",
        "salary_period": "year",
        "posted_at": datetime.now(UTC),
        "raw": {"tags": ["full-time"]},
    }
    values.update(overrides)
    return RawListing(**values)


def test_result_limit_keeps_both_sources_represented():
    a1 = _listing(source_id="a", external_id="a-1", title="A1")
    a2 = _listing(source_id="a", external_id="a-2", title="A2")
    b1 = _listing(source_id="b", external_id="b-1", title="B1")
    mixed = _interleave_sources([a1, a2, b1])
    assert [item.title for item in mixed] == ["A1", "B1", "A2"]


def test_keyword_filter_is_enforced_after_the_source_response():
    listing = _listing(title="Backend Developer", description="Python APIs")
    assert matches_listing_filters(listing, {"keywords": "developer"}) is True
    assert matches_listing_filters(listing, {"keywords": "designer"}) is False


def test_post_filters_keep_matching_listing():
    filters = {
        "salary_min": 45000,
        "salary_currency": "EUR",
        "seniority": "senior",
        "job_types": ["full-time"],
        "skills": ["figma"],
        "company": "aurora",
        "work_modes": ["hybrid", "on-site"],
        "posted_within_days": 30,
    }
    assert matches_listing_filters(_listing(), filters) is True


def test_post_filters_reject_salary_company_keyword_seniority_and_mode():
    assert matches_listing_filters(_listing(), {"salary_min": 60000}) is False
    assert matches_listing_filters(_listing(), {"company": "Northwind"}) is False
    assert matches_listing_filters(
        _listing(), {"exclude_companies": ["Aurora"]}
    ) is False
    assert matches_listing_filters(
        _listing(), {"exclude_keywords": ["figma"]}
    ) is False
    assert matches_listing_filters(_listing(), {"seniority": "junior"}) is False
    assert matches_listing_filters(
        _listing(remote=True), {"work_modes": ["on-site", "hybrid"]}
    ) is False


def test_filter_failures_name_every_cutting_criterion():
    filters = {
        "keywords": "designer",
        "skills": ["figma"],
        "seniority": "senior",
        "job_types": ["part-time"],
        "salary_min": 60000,
        "salary_currency": "EUR",
        "posted_within_days": 7,
    }
    listing = _listing(
        title="Backend Developer",
        description="Python APIs",
        salary_min=30000,
        salary_max=32000,
        posted_at=datetime(2020, 1, 1, tzinfo=UTC),
        raw={"job_types": ["Full Time"]},
    )

    assert set(filter_failures(listing, filters)) == {
        "keywords",
        "skills",
        "seniority",
        "job_types",
        "salary",
        "posted",
    }


def test_broader_keyword_is_the_one_with_more_listings():
    listings = [
        _listing(title="Product Designer", company="Aurora Labs"),
        _listing(title="Senior Designer", company="Northwind"),
        _listing(title="Design Ops", company="Studio Kite"),
    ]

    assert broaden_keywords("Product Designer", listings) == {"keyword": "designer", "matches": 2}


def test_broader_keyword_prefers_the_role_word_over_a_more_common_modifier():
    listings = [
        _listing(title="Product Manager"),
        _listing(title="Product Owner"),
        _listing(title="Senior Designer"),
    ]

    # "product" compare in due titoli su tre, ma il ruolo è "designer".
    assert broaden_keywords("Product Designer", listings) == {
        "keyword": "designer",
        "matches": 1,
    }


def test_broader_keyword_ignores_short_tokens_and_missing_words():
    listings = [_listing(title="Backend Developer")]

    assert broaden_keywords("Go Lang", listings) is None
    assert broaden_keywords("Product Designer", listings) is None


def test_filter_failures_is_empty_for_a_matching_listing():
    filters = {"keywords": "designer", "skills": ["figma"], "seniority": "senior"}

    assert filter_failures(_listing(), filters) == []
    assert matches_listing_filters(_listing(), filters) is True


def test_contract_types_use_structured_fields_without_substring_false_positives():
    remotive = _listing(
        title="Platform Engineer",
        description="Join our international team. Great internal culture.",
        raw={"job_type": "full_time"},
    )
    assert _inferred_job_types(remotive) == {"full-time"}
    assert matches_listing_filters(remotive, {"job_types": ["full-time"]}) is True
    assert matches_listing_filters(remotive, {"job_types": ["part-time"]}) is False

    arbeitnow = _listing(
        title="Working Student Data",
        description="Support the team.",
        raw={"job_types": ["Part Time", "Werkstudent"]},
    )
    assert _inferred_job_types(arbeitnow) == {"part-time"}
    assert matches_listing_filters(arbeitnow, {"job_types": ["part-time"]}) is True
    assert matches_listing_filters(arbeitnow, {"job_types": ["full-time"]}) is False


def test_unknown_salary_and_contract_do_not_hide_listing():
    listing = _listing(
        salary_min=None,
        salary_max=None,
        description="Design system, Figma e ricerca utente e final contract closing.",
        raw={},
    )
    assert matches_listing_filters(listing, {"salary_min": 90000}) is True
    assert matches_listing_filters(listing, {"job_types": ["contract"]}) is True
    assert _inferred_job_types(listing) == set()
