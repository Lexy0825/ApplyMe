"""Ranking agent.

Deliberately deterministic and rule-based: the user must be able to see *why*
a job scored well. No LLM is involved, so the same inputs always produce the
same score and the breakdown can be audited.
"""

from __future__ import annotations

import re
import time
from datetime import UTC, datetime
from typing import Any

from app.agents.base import AgentContext, AgentResult

# Weights sum to 1.0; they are stored in every breakdown so a later re-weighting
# is visible instead of silently changing historical scores.
WEIGHTS = {
    "skills": 0.35,
    "title": 0.25,
    "location": 0.10,
    "recency": 0.10,
    "seniority": 0.20,
}
BREAKDOWN_VERSION = "v2"

_TOKEN_RE = re.compile(r"[a-zàèéìòóù0-9+#.]{2,}")
_SENIOR_RE = re.compile(r"\b(senior|sr|lead|principal|staff|head|manager|architect)\b", re.I)
_JUNIOR_RE = re.compile(
    r"\b(junior|jr|graduate|intern|internship|entry|stage|stagista|tirocinio|apprendist\w*)\b",
    re.I,
)

_STOPWORDS = frozenset(
    {
        "and", "con", "del", "della", "delle", "dei", "degli", "di", "e", "gli",
        "il", "in", "la", "le", "lo", "per", "the", "to", "un", "una", "uno",
        "with", "for", "of", "a", "al", "alla", "alle", "agli", "da", "dal",
        "dalla", "dalle", "dai", "dagli", "su", "sul", "sulla", "tra", "fra",
    }
)

# Small, explicit synonym map. It only expands words already present in the
# profile; it never invents a skill or an experience.
ROLE_ALIASES: dict[str, set[str]] = {
    "informatico": {"software", "developer", "engineer", "it"},
    "informatica": {"software", "developer", "engineer", "it"},
    "programmazione": {"developer", "software", "engineer"},
    "sistemi": {"system", "systems"},
    "reti": {"network", "networking"},
    "data": {"data", "analyst", "analytics"},
    "science": {"science", "scientist"},
    "cybersecurity": {"security", "cybersecurity"},
    "progettazione": {"design", "designer"},
    "grafica": {"design", "designer"},
}

# Generic office skills should not outrank the technical skills of a technical
# profile just because many descriptions mention Word or Excel.
GENERIC_SKILLS = frozenset(
    {"microsoft word", "microsoft excel", "social media management", "progettazione grafica"}
)


def _tokens(value: str | None) -> set[str]:
    return set(_TOKEN_RE.findall((value or "").lower()))


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _expand_role_terms(terms: set[str]) -> set[str]:
    expanded = set(terms)
    for term in terms:
        expanded |= ROLE_ALIASES.get(term, set())
    return expanded


def _job_seniority(title: str) -> str:
    """The level an opening asks for, read from its own title."""
    if _JUNIOR_RE.search(title or ""):
        return "junior"
    if _SENIOR_RE.search(title or ""):
        return "senior"
    return "mid"


def _profile_seniority(value: str | None) -> str | None:
    text = str(value or "").strip().lower()
    if not text:
        return None
    if "junior" in text or "entry" in text:
        return "junior"
    if "mid" in text or "intermediate" in text:
        return "mid"
    if "senior" in text or "lead" in text or "principal" in text:
        return "senior"
    return None


def _location_terms(values: list[str]) -> set[str]:
    """Split stored locations into comparable terms: "Milano, Italia" → milano."""
    terms: set[str] = set()
    for value in values:
        for part in str(value or "").split(","):
            cleaned = part.strip().lower()
            if len(cleaned) >= 3:
                terms.add(cleaned)
    return terms


def _contains_phrase(text: str, tokens: set[str], phrase: str) -> bool:
    """Match multi-word skills as phrases, single tokens as whole words."""
    cleaned = (phrase or "").strip().lower()
    if not cleaned:
        return False
    if len(_tokens(cleaned)) > 1:
        return cleaned in text.lower()
    return cleaned in tokens


def score_job(
    *,
    job: dict[str, Any],
    profile_skills: set[str],
    target_roles: set[str],
    profile_terms: set[str] | None = None,
    preferred_locations: set[str],
    remote_only: bool,
    years_experience: float = 0.0,
    profile_seniority: str | None = None,
    now: datetime | None = None,
) -> tuple[float, dict[str, Any], str]:
    now = now or datetime.now(UTC)
    job_text = " ".join(
        str(part or "") for part in (job.get("title"), job.get("description"), job.get("company"))
    )
    job_tokens = _tokens(job_text)

    matched_skills = {
        skill for skill in profile_skills if _contains_phrase(job_text, job_tokens, skill)
    }
    skill_weight_total = sum(
        0.4 if skill in GENERIC_SKILLS else 1.0 for skill in profile_skills
    )
    skill_weight_matched = sum(
        0.4 if skill in GENERIC_SKILLS else 1.0 for skill in matched_skills
    )
    skills_score = _clamp(skill_weight_matched / max(skill_weight_total, 1.0) * 2.0)

    title_text = str(job.get("title") or "")
    title_tokens = _tokens(title_text)
    role_pool = target_roles or (profile_terms or set()) - _STOPWORDS
    matched_roles = {
        role for role in role_pool if _contains_phrase(title_text, title_tokens, role)
    }
    if target_roles:
        title_score = _clamp(len(matched_roles) / max(len(target_roles), 1) * 2.0)
    else:
        # Senza ruoli target salvati, il titolo vale in proporzione alle parole
        # del profilo che compaiono davvero nel titolo dell'annuncio.
        title_score = _clamp(
            len(matched_roles) / max(len(title_tokens), 1) * 1.2
        )
    # Un "mechanical engineer" non è un ruolo software solo perché contiene
    # "engineer": le parole di dominio non presenti nel profilo riducono il match.
    if any(
        term in title_tokens and term not in (profile_terms or set())
        for term in {"mechanical", "civil", "electrical", "chemical", "industrial", "structural"}
    ):
        title_score *= 0.3

    job_location = (job.get("location") or "").lower()
    if remote_only and job.get("remote"):
        location_score = 1.0
    elif preferred_locations and any(loc in job_location for loc in preferred_locations):
        location_score = 1.0
    elif not preferred_locations and not remote_only:
        # Senza una località preferita non premiamo il remoto rispetto alla sede:
        # sarebbe un vantaggio artificiale per metà del catalogo.
        location_score = 0.5
    elif not job_location:
        location_score = 0.5
    elif job.get("remote"):
        location_score = 0.7
    else:
        location_score = 0.2

    posted_raw = job.get("posted_at")
    recency_score = 0.4
    if posted_raw:
        try:
            posted = datetime.fromisoformat(str(posted_raw).replace("Z", "+00:00"))
            days = max((now - posted).days, 0)
            recency_score = 1.0 if days <= 7 else 0.6 if days <= 30 else 0.3
        except ValueError:
            recency_score = 0.4

    # La seniority si confronta fra due valori veri: la fascia del profilo e
    # quella che l'annuncio chiede nel titolo. Gli anni restano il ripiego
    # quando il profilo non dichiara una fascia.
    level = _profile_seniority(profile_seniority)
    job_level = _job_seniority(title_text)
    effective_years = years_experience
    if effective_years < 2 and level == "senior":
        effective_years = 7.0
    elif effective_years < 3 and level == "mid":
        effective_years = 4.0

    seniority_score = 1.0
    seniority_detail = "seniority compatibile con il profilo"
    if job_level == "senior" and effective_years < 2:
        # Un profilo junior non deve finire in cima solo perché l'annuncio è
        # recente: la seniority dichiarata è un requisito, non un dettaglio.
        seniority_score = 0.0
        seniority_detail = "annuncio senior per un profilo con poca esperienza"
    elif job_level == "junior" and (level == "senior" or effective_years >= 5):
        seniority_score = 0.4
        seniority_detail = "annuncio junior per un profilo già senior"

    components = [
        {
            "key": "skills",
            "weight": WEIGHTS["skills"],
            "score": round(skills_score, 4),
            "detail": (
                (
                    "1 competenza del profilo citata nell'annuncio"
                    if len(matched_skills) == 1
                    else f"{len(matched_skills)} competenze del profilo citate nell'annuncio"
                )
                + (f": {', '.join(sorted(matched_skills)[:4])}" if matched_skills else "")
            ),
        },
        {
            "key": "title",
            "weight": WEIGHTS["title"],
            "score": round(title_score, 4),
            "detail": (
                (
                    (
                        "1 ruolo target nel titolo"
                        if target_roles
                        else "1 parola del profilo nel titolo"
                    )
                    if len(matched_roles) == 1
                    else (
                        f"{len(matched_roles)} ruoli target nel titolo"
                        if target_roles
                        else f"{len(matched_roles)} parole del profilo nel titolo"
                    )
                )
                + (f": {', '.join(sorted(matched_roles)[:4])}" if matched_roles else "")
            ),
        },
        {
            "key": "location",
            "weight": WEIGHTS["location"],
            "score": round(location_score, 4),
            "detail": job.get("location") or "località non indicata",
        },
        {
            "key": "recency",
            "weight": WEIGHTS["recency"],
            "score": round(recency_score, 4),
            "detail": str(posted_raw or "data non disponibile"),
        },
        {
            "key": "seniority",
            "weight": WEIGHTS["seniority"],
            "score": round(seniority_score, 4),
            "detail": seniority_detail,
        },
    ]
    total = sum(component["weight"] * component["score"] for component in components) * 100
    breakdown = {
        "version": BREAKDOWN_VERSION,
        "weights": WEIGHTS,
        "components": components,
        "notes": [
            "Punteggio deterministico e verificabile: nessun modello linguistico.",
            "La retribuzione non incide sull'affinità: le stime non sono dati verificati.",
        ],
    }
    top = sorted(components, key=lambda item: item["score"] * item["weight"], reverse=True)[:2]
    explanation = "; ".join(f"{item['key']}={item['score']:.2f}" for item in top)
    return round(total, 2), breakdown, explanation


class RankingAgent:
    name = "ranking"

    def run(self, ctx: AgentContext, payload: dict[str, Any]) -> AgentResult:
        started = time.perf_counter()
        profile = ctx.data.get_profile() or {}
        preferences = profile.get("preferences") or {}
        # Skills come from the extracted facts (CV profiling), never invented.
        facts = ctx.data.get_facts(kind="skill")

        profile_skills = {
            str(item).lower()
            for item in (
                payload.get("skills")
                or [fact.get("label") for fact in facts]
                or preferences.get("skills", [])
            )
            if item
        }
        all_facts = ctx.data.get_facts()
        target_roles = {str(role).lower() for role in preferences.get("target_roles", [])}
        role_text = str(profile.get("headline") or "").strip()
        if not role_text:
            role_text = str(profile.get("summary") or "")
        experience_labels = [
            str(fact.get("label") or "")
            for fact in all_facts
            if fact.get("kind") == "experience"
        ]
        profile_terms = _expand_role_terms(
            _tokens(" ".join([role_text, *experience_labels])) - _STOPWORDS
        )
        # La sede del profilo è una preferenza reale: senza località scelte a
        # mano si usa quella del CV, altrimenti la location varrebbe 0.5 per
        # tutti e il campo non verrebbe mai misurato.
        raw_locations = [str(item) for item in preferences.get("locations") or [] if item]
        if not raw_locations and profile.get("location"):
            raw_locations = [str(profile["location"])]
        preferred_locations = _location_terms(raw_locations)

        job_ids = [str(job_id) for job_id in (payload.get("job_ids") or []) if job_id]
        if job_ids:
            jobs = [
                job
                for job_id in job_ids
                if (job := ctx.data.get_job(job_id)) is not None
            ]
        else:
            jobs = ctx.data.get_jobs(limit=int(payload.get("limit") or 100))

        rows: list[dict[str, Any]] = []
        for job in jobs:
            score, breakdown, explanation = score_job(
                job=job,
                profile_skills=profile_skills,
                target_roles=target_roles,
                profile_terms=profile_terms,
                preferred_locations=preferred_locations,
                remote_only=bool(preferences.get("remote_only")),
                years_experience=float(profile.get("years_experience") or 0),
                profile_seniority=profile.get("seniority"),
            )
            rows.append(
                {
                    "job_id": job["id"],
                    "score": score,
                    "breakdown": breakdown,
                    "explanation": explanation,
                }
            )
        rows.sort(key=lambda row: row["score"], reverse=True)
        for index, row in enumerate(rows, start=1):
            row["rank"] = index
        ctx.data.save_matches(rows)

        return AgentResult(
            agent=self.name,
            output={
                "ranked": len(rows),
                "top": rows[:10],
                "weights": WEIGHTS,
                "breakdown_version": BREAKDOWN_VERSION,
                "scored_with_skills": sorted(profile_skills)[:30],
            },
            confidence=1.0,
            is_mock=False,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
