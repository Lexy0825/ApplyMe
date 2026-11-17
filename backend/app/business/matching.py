"""Deterministic job-to-candidate screening.

The expensive part is deliberately outside Python: the SQL prefilter narrows
thousands of rows with indexed array/scalar predicates before any profile is
loaded. This module only scores the reduced set and always returns the same
score for the same input.
"""

from __future__ import annotations

import hashlib
import math
import re
from datetime import UTC, datetime
from typing import Any

from app.business.models import JobRequirements

SCORING_VERSION = "business-v1"
WEIGHTS = {
    "skills": 0.35,
    "role": 0.25,
    "seniority": 0.15,
    "location": 0.10,
    "recency": 0.10,
    "languages": 0.05,
}

_ROLE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "software": (
        "software", "developer", "backend", "frontend", "full stack", "fullstack", "engineer"
    ),
    "data": ("data", "analytics", "analista", "scientist", "machine learning", "bi "),
    "design": ("design", "designer", "ux", "ui", "grafico", "grafica"),
    "product": ("product manager", "product owner", "prodotto"),
    "devops": ("devops", "sre", "infrastructure", "cloud", "platform"),
    "security": ("security", "sicurezza", "cyber", "soc"),
    "marketing": ("marketing", "growth", "seo", "content", "social"),
    "sales": ("sales", "vendite", "account executive", "business development"),
    "finance": ("finance", "finanza", "accounting", "contabile", "controller"),
    "hr": ("hr", "risorse umane", "recruiter", "talent"),
    "operations": ("operations", "operazioni", "logistica", "supply chain"),
    "support": ("support", "assistenza", "customer care", "help desk"),
}

_SKILLS: tuple[str, ...] = (
    "python", "javascript", "typescript", "react", "next.js", "node.js", "java", "kotlin",
    "c#", ".net", "go", "rust", "php", "ruby", "sql", "postgresql", "mysql", "mongodb",
    "redis", "docker", "kubernetes", "terraform", "aws", "azure", "gcp", "linux", "git",
    "fastapi", "django", "flask", "spring", "graphql", "rest", "api", "microservices",
    "machine learning", "deep learning", "pytorch", "tensorflow", "pandas", "numpy",
    "spark", "airflow", "dbt", "tableau", "power bi", "excel", "figma", "sketch",
    "photoshop", "illustrator", "tailwind", "css", "html", "accessibility", "seo",
    "google analytics", "salesforce", "hubspot", "sap", "jira", "agile", "scrum",
    "project management", "product management", "copywriting", "content marketing",
    "email marketing", "customer success", "recruiting", "payroll", "accounting",
    "financial modeling", "budgeting", "negotiation", "lead generation", "crm",
)

_SENIORITY_WORDS: tuple[tuple[int, tuple[str, ...]], ...] = (
    (1, ("intern", "junior", "entry level", "tirocin", "apprendist")),
    (2, ("junior", "1-2 years", "1-2 anni")),
    (3, ("mid", "middle", "intermediate", "3-5 years", "3-5 anni")),
    (4, ("senior", "sr", "lead", "5+ years", "5+ anni")),
    (5, ("principal", "staff", "head", "director", "manager", "architect")),
)

_LANGUAGES = {
    "italiano": "italian",
    "italian": "italian",
    "inglese": "english",
    "english": "english",
    "francese": "french",
    "french": "french",
    "tedesco": "german",
    "german": "german",
    "spagnolo": "spanish",
    "spanish": "spanish",
}

_TOKEN_RE = re.compile(r"[a-zàèéìòóù0-9+#.]+", re.I)


def _norm(values: list[str] | tuple[str, ...] | set[str] | None) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values or []:
        item = " ".join(str(value).lower().split())
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return result


def _contains(text: str, term: str) -> bool:
    if not term:
        return False
    pattern = r"(?<![a-z0-9])" + re.escape(term.lower()) + r"(?![a-z0-9])"
    return bool(re.search(pattern, text.lower()))


def extract_requirements(
    title: str,
    description: str,
    provided: JobRequirements | None = None,
) -> JobRequirements:
    """Extract editable requirements; explicit recruiter input always wins."""
    if provided and any(
        [
            provided.role_families,
            provided.must_have_skills,
            provided.languages,
            provided.locations,
            provided.work_modes,
            provided.query,
        ]
    ):
        merged = provided.model_copy(deep=True)
        if not merged.query:
            merged.query = f"{title} {description}"[:1000]
        return merged

    text = f"{title}\n{description}".lower()
    roles = [
        family
        for family, keywords in _ROLE_KEYWORDS.items()
        if any(keyword in text for keyword in keywords)
    ]
    skills = [skill for skill in _SKILLS if _contains(text, skill)]
    languages = sorted(
        {normalized for word, normalized in _LANGUAGES.items() if _contains(text, word)}
    )

    work_modes: list[str] = []
    if _contains(text, "remote") or _contains(text, "remoto") or _contains(text, "da remoto"):
        work_modes.append("remote")
    if _contains(text, "hybrid") or _contains(text, "ibrido"):
        work_modes.append("hybrid")
    if _contains(text, "on-site") or _contains(text, "in sede") or _contains(text, "presenza"):
        work_modes.append("on-site")

    seniority = 3
    for band, words in _SENIORITY_WORDS:
        if any(word in text for word in words):
            seniority = max(seniority, band)
    if _contains(text, "junior") or _contains(text, "tirocin"):
        seniority = 1
    min_years = 0.0
    match = re.search(r"(\d{1,2})\s*(?:\+)?\s*(?:years|anni)", text)
    if match:
        min_years = float(match.group(1))

    return JobRequirements(
        role_families=roles[:6],
        must_have_skills=skills[:12],
        nice_to_have_skills=skills[12:20],
        languages=languages,
        work_modes=[mode for mode in work_modes if mode in {"on-site", "hybrid", "remote"}],  # type: ignore[list-item]
        seniority_min=max(1, seniority - 1),
        seniority_max=min(5, seniority + 1),
        min_years=min_years,
        remote_ok="remote" in work_modes,
        query=f"{title} {description}"[:1000],
    )


def requirements_hash(requirements: JobRequirements) -> str:
    canonical = requirements.model_dump_json(exclude_none=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def hash_embedding(text: str, dimensions: int = 384) -> list[float]:
    """Cheap deterministic embedding used only when no model is configured.

    It keeps the vector path operational for lexical-token similarity without
    pretending to be a semantic model. A configured embedding worker can write
    a real vector into the same column later.
    """
    vector = [0.0] * dimensions
    for token in _TOKEN_RE.findall(text.lower()):
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        index = int.from_bytes(digest[:4], "big") % dimensions
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[index] += sign
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [round(value / norm, 6) for value in vector]


def seniority_from_years(years: float) -> int:
    if years < 1:
        return 1
    if years < 3:
        return 2
    if years < 5:
        return 3
    if years < 8:
        return 4
    return 5


def passes_hard_constraints(
    requirements: JobRequirements, candidate: dict[str, Any]
) -> bool:
    skills = set(_norm(candidate.get("skills") or []))
    required = set(_norm(requirements.must_have_skills))
    if required and not required.issubset(skills):
        return False
    languages = set(_norm(candidate.get("languages") or []))
    required_languages = set(_norm(requirements.languages))
    if required_languages and not required_languages.issubset(languages):
        return False
    years = float(candidate.get("years_experience") or 0)
    if years < float(requirements.min_years or 0):
        return False
    work_modes = set(_norm(candidate.get("work_modes") or []))
    if requirements.work_modes and not (set(requirements.work_modes) & work_modes):
        return False
    return True


def _recency_score(value: Any, now: datetime) -> tuple[float, str]:
    if not value:
        return 0.5, "attività non disponibile"
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        days = max((now - parsed).days, 0)
    except ValueError:
        return 0.5, "data non valida"
    if days <= 7:
        return 1.0, "attivo negli ultimi 7 giorni"
    if days <= 30:
        return 0.8, "attivo negli ultimi 30 giorni"
    if days <= 90:
        return 0.5, "attivo negli ultimi 90 giorni"
    return 0.2, f"ultima attività {days} giorni fa"


def score_candidate(
    requirements: JobRequirements,
    candidate: dict[str, Any],
    *,
    now: datetime | None = None,
) -> tuple[float, dict[str, Any], str]:
    now = now or datetime.now(UTC)
    candidate_skills = set(_norm(candidate.get("skills") or []))
    must = set(_norm(requirements.must_have_skills))
    nice = set(_norm(requirements.nice_to_have_skills))
    matched_must = must & candidate_skills
    matched_nice = nice & candidate_skills
    if must:
        skill_score = len(matched_must) / len(must)
        if nice:
            skill_score = skill_score * 0.8 + (len(matched_nice) / len(nice)) * 0.2
    elif nice:
        skill_score = len(matched_nice) / len(nice)
    else:
        skill_score = 0.7

    candidate_roles = set(_norm(candidate.get("role_families") or []))
    required_roles = set(_norm(requirements.role_families))
    role_score = (
        len(candidate_roles & required_roles) / len(required_roles) if required_roles else 0.7
    )
    if candidate_roles and required_roles and not (candidate_roles & required_roles):
        role_score = 0.0

    band = int(candidate.get("seniority_band") or seniority_from_years(
        float(candidate.get("years_experience") or 0)
    ))
    seniority_distance = 0
    if band < requirements.seniority_min:
        seniority_distance = requirements.seniority_min - band
    elif band > requirements.seniority_max:
        seniority_distance = band - requirements.seniority_max
    seniority_score = max(0.0, 1.0 - seniority_distance / 4)

    candidate_locations = set(_norm(candidate.get("locations") or []))
    required_locations = set(_norm(requirements.locations))
    candidate_modes = set(_norm(candidate.get("work_modes") or []))
    if not required_locations:
        location_score = 1.0 if ("remote" in candidate_modes and requirements.remote_ok) else 0.7
        location_detail = "nessun vincolo geografico"
    elif candidate_locations & required_locations:
        location_score = 1.0
        matched_locations = ", ".join(sorted(candidate_locations & required_locations))
        location_detail = f"zona compatibile: {matched_locations}"
    elif requirements.remote_ok and "remote" in candidate_modes:
        location_score = 1.0
        location_detail = "disponibile da remoto"
    else:
        location_score = 0.0
        location_detail = "zona non compatibile"

    candidate_languages = set(_norm(candidate.get("languages") or []))
    required_languages = set(_norm(requirements.languages))
    if not required_languages:
        language_score = 1.0
    else:
        language_score = len(candidate_languages & required_languages) / len(required_languages)

    recency_score, recency_detail = _recency_score(candidate.get("last_active_at"), now)

    components = [
        {
            "key": "skills",
            "weight": WEIGHTS["skills"],
            "score": round(skill_score, 4),
            "detail": (
                f"{len(matched_must)}/{len(must)} competenze obbligatorie"
                + (f", {len(matched_nice)}/{len(nice)} preferenziali" if nice else "")
                if must or nice
                else "nessuna competenza obbligatoria"
            ),
        },
        {
            "key": "role",
            "weight": WEIGHTS["role"],
            "score": round(role_score, 4),
            "detail": (
                f"famiglie in comune: {', '.join(sorted(candidate_roles & required_roles))}"
                if candidate_roles & required_roles
                else "nessuna famiglia di ruolo in comune"
            ),
        },
        {
            "key": "seniority",
            "weight": WEIGHTS["seniority"],
            "score": round(seniority_score, 4),
            "detail": (
                f"banda candidato {band}, richiesta "
                f"{requirements.seniority_min}-{requirements.seniority_max}"
            ),
        },
        {
            "key": "location",
            "weight": WEIGHTS["location"],
            "score": round(location_score, 4),
            "detail": location_detail,
        },
        {
            "key": "recency",
            "weight": WEIGHTS["recency"],
            "score": round(recency_score, 4),
            "detail": recency_detail,
        },
        {
            "key": "languages",
            "weight": WEIGHTS["languages"],
            "score": round(language_score, 4),
            "detail": (
                f"lingue in comune: {', '.join(sorted(candidate_languages & required_languages))}"
                if required_languages
                else "nessun requisito linguistico"
            ),
        },
    ]
    total = sum(item["weight"] * item["score"] for item in components) * 100
    top = sorted(components, key=lambda item: item["score"] * item["weight"], reverse=True)[:2]
    explanation = "Match solido su " + " e ".join(item["key"] for item in top)
    breakdown = {
        "version": SCORING_VERSION,
        "weights": WEIGHTS,
        "components": components,
        "matched_skills": sorted(matched_must | matched_nice),
        "missing_skills": sorted(must - candidate_skills),
        "notes": [
            "Punteggio deterministico: nessun modello linguistico nel ranking.",
            "Il contatto resta nascosto finché il candidato non esprime interesse.",
        ],
    }
    return round(total, 2), breakdown, explanation


def rank_candidates(
    requirements: JobRequirements,
    candidates: list[dict[str, Any]],
    *,
    limit: int = 100,
    now: datetime | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Apply hard constraints, score the remaining set and rank it."""
    hard_filtered = [row for row in candidates if passes_hard_constraints(requirements, row)]
    scored: list[dict[str, Any]] = []
    for candidate in hard_filtered:
        score, breakdown, explanation = score_candidate(requirements, candidate, now=now)
        scored.append(
            {
                "candidate_id": str(candidate.get("id") or ""),
                "candidate_ref": str(candidate.get("public_ref") or candidate.get("id") or "")[:12],
                "score": score,
                "rank": 0,
                "explanation": explanation,
                "breakdown": breakdown,
                "is_demo": bool(candidate.get("is_demo")),
            }
        )
    scored.sort(key=lambda row: (-row["score"], row["candidate_id"]))
    for index, row in enumerate(scored[:limit], start=1):
        row["rank"] = index
    return scored[:limit], {
        "prefiltered": len(candidates),
        "hard_filtered": len(hard_filtered),
        "scored": len(scored),
        "returned": min(len(scored), limit),
    }
