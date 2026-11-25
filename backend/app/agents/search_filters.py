"""Search-filter agent.

The profile is already the CV-derived source of truth (headline, experience
facts, skills, preferences). This agent turns it into a concrete, editable
search proposal the first time the user opens the search page. It is
deliberately deterministic: the user can inspect why a filter exists and edit
it, without an extra LLM call whose output would be harder to audit.
"""

from __future__ import annotations

import re
from typing import Any

# Labels that describe hobbies, certifications or office tools rather than a
# searchable professional skill. Keeping them would make the OR-skill filter
# reject most relevant listings.
_SKILL_NOISE = re.compile(
    r"\b(droni?|drone|stampa 3d|microsoft (word|excel|powerpoint)|powerpoint|"
    r"phantom|mavic|betaflight|patentino|soccorritore|opem|pc)\b",
    re.I,
)

_SENIORITY_ALIASES = {
    "intern": "internship",
    "internship": "internship",
    "stage": "internship",
    "junior": "junior",
    "jr": "junior",
    "mid": "mid",
    "middle": "mid",
    "senior": "senior",
    "sr": "senior",
    "lead": "lead",
    "principal": "lead",
    "staff": "lead",
    "head": "lead",
    "manager": "lead",
    "director": "lead",
}


def _clean(value: Any, limit: int = 200) -> str:
    return str(value or "").strip(" .;:,-")[:limit]


def _unique(values: list[str], limit: int = 20) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        item = _clean(value)
        key = item.lower()
        if not item or key in seen:
            continue
        seen.add(key)
        result.append(item)
        if len(result) >= limit:
            break
    return result


def _seniority(profile: dict[str, Any], facts: list[dict[str, Any]]) -> str | None:
    explicit = _clean(
        (profile.get("preferences") or {}).get("seniority")
        or profile.get("seniority")
    )
    if explicit:
        words = set(explicit.lower().split())
        aliased = next(
            (value for word, value in _SENIORITY_ALIASES.items() if word in words),
            None,
        )
        if aliased:
            return aliased
    years = float(profile.get("years_experience") or 0)
    if years >= 5:
        return "senior"
    if years >= 2:
        return "mid"
    # The CV may not expose a numeric years field but still says "stage" /
    # "intern" in an experience. Prefer junior so regular roles are not hidden.
    experience = " ".join(
        f"{fact.get('label') or ''} {fact.get('detail') or ''}".lower()
        for fact in facts
        if fact.get("kind") == "experience"
    )
    if re.search(r"\b(stage|intern|internship|tirocinio|trainee)\b", experience):
        return "junior"
    return "junior" if years > 0 or facts else None


def _keyword(profile: dict[str, Any], facts: list[dict[str, Any]]) -> str:
    preferences = profile.get("preferences") or {}
    roles = _unique([str(role) for role in (preferences.get("target_roles") or [])], limit=3)
    if roles:
        return roles[0]
    headline = _clean(profile.get("headline"))
    if headline:
        # "Tecnico informatico e studente di ..." is a profile headline, not a
        # useful job query. Keep the role-like first segment; for a student,
        # search the field of study instead of the literal word "studente".
        role = re.split(r"\s+(?:e|and)\s+|[,;|]", headline, maxsplit=1)[0].strip()
        if re.match(r"^(studente|studentessa|student|laureando)\b", role, re.I):
            field = re.search(
                r"\b(?:di|in)\s+([^,;|]+)", headline, re.I
            )
            if field:
                value = _clean(field.group(1))
                return value[:1].upper() + value[1:]
            return "Informatica"
        return role

    experiences = [
        _clean(fact.get("label"))
        for fact in facts
        if fact.get("kind") == "experience"
    ]
    if experiences:
        return experiences[0]
    # A last-resort broad query is still editable, and unlike an empty query it
    # lets the public APIs return something useful for a profile with no text.
    return "developer"


def _skills(facts: list[dict[str, Any]]) -> list[str]:
    values = [
        _clean(fact.get("label"))
        for fact in facts
        if fact.get("kind") == "skill"
        and (fact.get("category") or (fact.get("provenance") or {}).get("category"))
        != "soft"
        and not _SKILL_NOISE.search(_clean(fact.get("label")))
    ]
    return _unique(values, limit=6)


def propose_search_filters(
    profile: dict[str, Any], facts: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    """Return a ``JobSearchFilters``-compatible proposal.

    Empty/optional filters are intentional: a user can start broad and then
    tighten salary, company, contract and exclusion filters without losing the
    CV-derived baseline.
    """
    facts = facts or []
    preferences = profile.get("preferences") or {}
    keyword = _keyword(profile, facts)
    locations = _unique([str(item) for item in (preferences.get("locations") or [])], limit=4)
    profile_location = _clean(profile.get("location"))
    location = locations[0] if locations else profile_location or None
    if location and location.lower() in {"remote", "remoto", "da remoto"}:
        location = None
    remote_only = bool(preferences.get("remote_only")) or (
        bool(locations) and locations[0].lower() in {"remote", "remoto", "da remoto"}
    )
    salary = preferences.get("salary_target")
    salary_min = float(salary) if isinstance(salary, (int, float)) and salary > 0 else None

    seniority = _seniority(profile, facts)
    proposal: dict[str, Any] = {
        "keywords": keyword,
        "location": location,
        "remote": True if remote_only else None,
        "salary_min": salary_min,
        "salary_currency": preferences.get("salary_currency") or "EUR",
        "seniority": seniority,
        "job_types": (
            ["full-time", "internship", "part-time"]
            if seniority in {"junior", "internship"}
            else ["full-time"]
        ),
        "posted_within_days": 30,
        # Catalogo italiano: le fonti con chiave partono appena configurate,
        # altrimenti risultano "disabled" senza bloccare la ricerca.
        "sources": ["adzuna", "careerjet", "inpa", "jobicy", "jooble", "remotive"],
        "company": None,
        "exclude_companies": [],
        "exclude_keywords": [],
        "skills": _skills(facts),
        "work_modes": ["remote"] if remote_only else ["remote", "hybrid", "on-site"],
        "limit": 25,
    }
    return {key: value for key, value in proposal.items() if value not in (None, [], "")}


class SearchFiltersAgent:
    """Agent facade for the first-time, CV-derived search proposal."""

    name = "search_filters"

    def suggest(
        self, profile: dict[str, Any], facts: list[dict[str, Any]] | None = None
    ) -> dict[str, Any]:
        return propose_search_filters(profile, facts)
