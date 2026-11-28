"""Profiling agent: CV document and optional links → attributed profile facts.

Two model calls:

1. ``profile_extraction`` reads the **structured CV document** (work, education,
   skill groups, sections) plus its original text and extracts the profile.
2. ``profile_catalog`` re-reads the same document and produces an ordered
   catalogue: technical skills (grouped), soft skills and experience
   descriptions. This second pass is what keeps the profile tidy instead of a
   flat list of inferred labels.

The catalogue is optional: if the second call fails or returns an unexpected
shape, the first-pass extraction is used and the run still succeeds.
"""

from __future__ import annotations

import json
import re
import time
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from app.agents.base import (
    AgentContext,
    AgentError,
    AgentResult,
    agent_error_from_llm,
    load_prompt,
)
from app.llm.base import LLMError
from app.models.provenance import Provenance

MIN_CV_CHARS = 20
_TEXT_LIMIT = 12_000


class _Fact(BaseModel):
    label: str = Field(min_length=1, max_length=200)
    detail: str | None = Field(default=None, max_length=2000)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class _Extraction(BaseModel):
    headline: str | None = None
    summary: str | None = None
    location: Any = None
    seniority: str | None = None
    years_experience: float | None = Field(default=None, ge=0, le=70)
    skills: list[_Fact] = Field(default_factory=list)
    experiences: list[_Fact] = Field(default_factory=list)
    education: list[_Fact] = Field(default_factory=list)
    languages: list[_Fact] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class _CatalogSkill(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category: str | None = Field(default=None, max_length=80)
    detail: str | None = Field(default=None, max_length=2000)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class _CatalogExperience(BaseModel):
    role: str = Field(min_length=1, max_length=200)
    company: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    highlights: list[str] = Field(default_factory=list)


class _Catalog(BaseModel):
    headline: str | None = None
    summary: str | None = None
    technical_skills: list[_CatalogSkill] = Field(default_factory=list)
    soft_skills: list[_CatalogSkill] = Field(default_factory=list)
    experiences: list[_CatalogExperience] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


_START_RE = re.compile(r"(\d{4})(?:[-/](\d{1,2}))?")
_SENIOR_WORDS = re.compile(
    r"\b(senior|sr|lead|principal|staff|head|architect)\b", re.I
)
_JUNIOR_WORDS = re.compile(
    r"\b(junior|jr|graduate|intern|internship|entry|stage|stagista|tirocinio|apprendist\w*)\b",
    re.I,
)


def _normalize_location(value: Any) -> str | None:
    """A location string from either a plain string or a structured object."""
    if isinstance(value, dict):
        parts = [
            value.get("city"),
            value.get("region"),
            value.get("countryCode") or value.get("country"),
        ]
        text = ", ".join(str(part).strip() for part in parts if part)
    else:
        text = str(value or "")
    text = " ".join(text.split()).strip(" ,-")
    return text[:200] or None


def _years_from_work(document: dict[str, Any] | None) -> float | None:
    """Years between the earliest work start and today.

    The CV dates are the source of truth: if the model omits the number, this
    still gives the ranking a real value instead of zero.
    """
    doc = document if isinstance(document, dict) else {}
    starts: list[tuple[int, int]] = []
    for item in doc.get("work") or []:
        if not isinstance(item, dict):
            continue
        match = _START_RE.search(str(item.get("start") or ""))
        if match:
            month = int(match.group(2) or 1)
            starts.append((int(match.group(1)), max(1, min(12, month))))
    if not starts:
        return None
    start_year, start_month = min(starts)
    today = datetime.now(UTC)
    months = (today.year - start_year) * 12 + (today.month - start_month)
    return round(max(months, 0) / 12, 1)


def _normalize_seniority(value: Any, years: float | None, headline: str | None) -> str | None:
    text = str(value or "").strip().lower()
    if text:
        if "junior" in text or "entry" in text:
            return "junior"
        if "senior" in text or "lead" in text:
            return "senior"
        if "mid" in text or "intermediate" in text:
            return "mid"
    role = headline or ""
    if _JUNIOR_WORDS.search(role):
        return "junior"
    if _SENIOR_WORDS.search(role):
        return "senior"
    if years is None:
        return None
    if years >= 7:
        return "senior"
    if years >= 3:
        return "mid"
    return "junior"


def profile_fields(
    extraction: _Extraction, document: dict[str, Any] | None
) -> dict[str, Any]:
    """Location, seniority and years for the profile.

    The model output wins; the structured CV is the fallback, so the ranking
    always receives real values even when the model skips a field.
    """
    basics = (document or {}).get("basics") if isinstance(document, dict) else {}
    basics = basics if isinstance(basics, dict) else {}
    headline = extraction.headline or basics.get("headline")
    location = _normalize_location(extraction.location) or _normalize_location(
        basics.get("location")
    )
    years = extraction.years_experience
    if years is None:
        years = _years_from_work(document)
    seniority = _normalize_seniority(extraction.seniority, years, headline)
    return {
        "location": location,
        "seniority": seniority,
        "years_experience": round(float(years), 1) if years is not None else None,
    }


def _cv_source(document: dict[str, Any], text: str) -> dict[str, Any]:
    """The CV as data, without provenance noise and with bounded lists."""
    doc = document if isinstance(document, dict) else {}
    return {
        "basics": doc.get("basics") or {},
        "summary": doc.get("summary"),
        "work": list(doc.get("work") or [])[:12],
        "education": list(doc.get("education") or [])[:12],
        "skills": list(doc.get("skills") or [])[:20],
        "languages": list(doc.get("languages") or [])[:12],
        "sections": list(doc.get("sections") or [])[:12],
        "text": text[:_TEXT_LIMIT],
    }


def _catalog_input(
    source: dict[str, Any], extraction: _Extraction
) -> dict[str, Any]:
    """A smaller payload for the second call: it only orders, so it needs less."""
    cv = dict(source)
    cv["text"] = str(source.get("text") or "")[:4000]
    cv["work"] = list(source.get("work") or [])[:6]
    cv["education"] = list(source.get("education") or [])[:6]
    cv["skills"] = list(source.get("skills") or [])[:12]
    return {
        "cv": cv,
        "draft": {
            "skills": [fact.label for fact in extraction.skills][:30],
            "experiences": [fact.label for fact in extraction.experiences][:8],
        },
    }


def _fact(
    kind: str,
    label: str,
    detail: str | None,
    confidence: float | None,
    provenance: Provenance,
) -> dict[str, Any]:
    return {
        "kind": kind,
        "label": label[:200],
        "detail": (detail or "").strip()[:2000] or None,
        "source": "llm_inferred",
        "confidence": confidence,
        "provenance": provenance.model_dump(mode="json"),
        "is_verified": False,
    }


def _document_facts(
    document: dict[str, Any] | None, key: str, kind: str
) -> list[_Fact]:
    """Structured CV entries, used when the model omits that section."""
    doc = document if isinstance(document, dict) else {}
    facts: list[_Fact] = []
    for item in doc.get(key) or []:
        if not isinstance(item, dict):
            continue
        if kind == "education":
            label = str(item.get("degree") or item.get("institution") or "").strip()
            extra = str(item.get("institution") or "").strip()
            dates = " – ".join(
                part for part in (item.get("start"), item.get("end")) if part
            )
            detail = " · ".join(part for part in (extra, dates) if part)
        elif kind == "language":
            label = str(item.get("language") or "").strip()
            detail = str(item.get("level") or "").strip()
        elif kind == "experience":
            label = str(item.get("role") or "").strip()
            detail = " · ".join(
                str(part).strip()
                for part in (item.get("company"), item.get("start"), item.get("end"))
                if part
            )
        else:
            label = str(item.get("label") or "").strip()
            detail = ""
        if label:
            facts.append(_Fact(label=label, detail=detail or None))
    return facts


def _document_skills(
    document: dict[str, Any] | None,
    provenance: Provenance,
    known: set[str],
) -> list[dict[str, Any]]:
    """Skill keywords taken straight from the parsed CV.

    They are facts of the document, not model guesses: keeping them makes the
    profile and the affinity score stable across runs, even when the model
    omits half of the list.
    """
    doc = document if isinstance(document, dict) else {}
    found: list[dict[str, Any]] = []
    for group in doc.get("skills") or []:
        if not isinstance(group, dict):
            continue
        category = str(group.get("label") or "").strip()
        for keyword in group.get("keywords") or []:
            name = str(keyword).strip()
            key = name.casefold()
            if not name or key in known:
                continue
            known.add(key)
            found.append(
                _fact(
                    "skill",
                    name,
                    category or None,
                    1.0,
                    provenance.model_copy(update={"category": "technical"}),
                )
            )
    return found


def merge_catalog(
    extraction: _Extraction,
    catalog: _Catalog | None,
    provenance: Provenance,
    document: dict[str, Any] | None = None,
) -> tuple[str | None, str | None, list[dict[str, Any]]]:
    """Merge the free extraction with the ordered catalogue (pure, testable)."""
    headline = (catalog.headline if catalog and catalog.headline else extraction.headline)
    summary = (catalog.summary if catalog and catalog.summary else extraction.summary)
    facts: list[dict[str, Any]] = []

    skill_pairs: list[tuple[_CatalogSkill, str]] = []
    if catalog:
        skill_pairs += [(skill, "technical") for skill in catalog.technical_skills]
        skill_pairs += [(skill, "soft") for skill in catalog.soft_skills]
    if not skill_pairs:
        skill_pairs = [
            (_CatalogSkill(name=fact.label, confidence=fact.confidence), "technical")
            for fact in extraction.skills
        ]
    for skill, category in skill_pairs:
        detail = skill.detail or ("Soft skill" if category == "soft" else skill.category)
        facts.append(
            _fact(
                "skill",
                skill.name,
                detail,
                skill.confidence,
                provenance.model_copy(update={"category": category}),
            )
        )

    # Le competenze strutturate del CV entrano sempre: il modello puo'
    # dimenticarne alcune, e il punteggio non deve cambiare da una run all'altra.
    known = {fact["label"].casefold() for fact in facts}
    facts.extend(_document_skills(document, provenance, known))

    if catalog and catalog.experiences:
        for item in catalog.experiences:
            detail = " — ".join(
                part
                for part in (
                    item.company,
                    item.description,
                    " • ".join(item.highlights[:3]),
                )
                if part
            )
            facts.append(
                _fact(
                    "experience",
                    item.role,
                    detail,
                    None,
                    provenance.model_copy(update={"category": "experience"}),
                )
            )
    else:
        for item in extraction.experiences:
            facts.append(
                _fact(
                    "experience",
                    item.label,
                    item.detail,
                    item.confidence,
                    provenance.model_copy(update={"category": "experience"}),
                )
            )

    education = extraction.education or _document_facts(
        document, "education", "education"
    )
    languages = extraction.languages or _document_facts(
        document, "languages", "language"
    )
    for fact in education:
        facts.append(
            _fact(
                "education",
                fact.label,
                fact.detail,
                fact.confidence,
                provenance.model_copy(update={"category": "education"}),
            )
        )
    for fact in languages:
        facts.append(
            _fact(
                "language",
                fact.label,
                fact.detail,
                fact.confidence,
                provenance.model_copy(update={"category": "language"}),
            )
        )
    return headline, summary, facts[:80]


class ProfilingAgent:
    name = "profiling"

    def run(self, ctx: AgentContext, payload: dict[str, Any]) -> AgentResult:
        started = time.perf_counter()
        document = payload.get("cv_document") or {}
        cv_text = str(payload.get("cv_text") or document.get("text") or "").strip()
        links = payload.get("links") or {}
        if len(cv_text) < MIN_CV_CHARS and not document:
            raise AgentError(
                "CV text is too short to profile.", code="insufficient_cv_text", transient=False
            )

        source = _cv_source(document, cv_text)
        user_prompt = json.dumps(
            {"cv": source, "links": links, "locale": payload.get("locale", "it")},
            ensure_ascii=False,
        )
        try:
            llm_result = ctx.llm.complete_json(
                system=load_prompt("profile_extraction"),
                user=user_prompt,
                schema_hint="profile_extraction",
                timeout=float(payload.get("timeout", 60)),
            )
        except LLMError as exc:
            raise agent_error_from_llm(exc) from exc
        try:
            extraction = _Extraction.model_validate(llm_result.content)
        except ValidationError as exc:
            raise AgentError(
                "The model returned a profile in an unexpected shape.",
                code="invalid_model_output",
                transient=True,
            ) from exc

        catalog: _Catalog | None = None
        catalog_result = None
        catalog_warnings: list[str] = []
        try:
            catalog_result = ctx.llm.complete_json(
                system=load_prompt("profile_catalog"),
                user=json.dumps(
                    _catalog_input(source, extraction), ensure_ascii=False
                ),
                schema_hint="profile_catalog",
                timeout=float(payload.get("catalog_timeout", 60)),
            )
            catalog = _Catalog.model_validate(catalog_result.content)
        except (LLMError, ValidationError):
            catalog_warnings.append(
                "Catalogo competenze non disponibile: il profilo usa l'estrazione base."
            )

        provenance = Provenance(
            source=f"llm:{catalog_result.provider if catalog_result else llm_result.provider}",
            method="profile_catalog" if catalog_result else "profile_extraction",
            reference="cv_document",
        )
        headline, summary, facts = merge_catalog(
            extraction, catalog, provenance, document
        )
        fields = profile_fields(extraction, document)
        ctx.data.save_profile_extraction(
            headline=headline, summary=summary, facts=facts, **fields
        )

        is_mock = llm_result.is_mock or bool(catalog_result and catalog_result.is_mock)
        warnings = list(extraction.warnings)
        if catalog:
            warnings.extend(catalog.warnings)
        warnings.extend(catalog_warnings)
        if is_mock:
            warnings.append(
                "Profilo generato dal provider demo (fake): non è output di un modello reale."
            )
        warnings = list(dict.fromkeys(warnings))

        confidences = [fact["confidence"] for fact in facts if fact.get("confidence") is not None]
        soft_skills = sum(
            1
            for fact in facts
            if fact["kind"] == "skill"
            and (fact.get("provenance") or {}).get("category") == "soft"
        )
        return AgentResult(
            agent=self.name,
            output={
                "headline": headline,
                "summary": summary,
                **fields,
                "facts": facts[:80],
                "fact_count": len(facts),
                "soft_skill_count": soft_skills,
                "catalogued": catalog is not None,
                "warnings": warnings,
            },
            confidence=sum(confidences) / len(confidences) if confidences else None,
            warnings=warnings,
            provenance=[provenance],
            provider=llm_result.provider,
            model=llm_result.model,
            is_mock=is_mock,
            duration_ms=int((time.perf_counter() - started) * 1000),
            usage=llm_result.usage,
        )
