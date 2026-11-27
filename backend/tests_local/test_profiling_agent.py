"""Profiling uses the CV document and a second, dedicated catalogue call."""

from __future__ import annotations

import json
from typing import Any

from helpers import build_settings

from app.agents.base import AgentContext
from app.agents.profiling import ProfilingAgent, _Extraction, merge_catalog, profile_fields
from app.llm.base import LLMError, LLMResult
from app.models.provenance import Provenance

EXTRACTION = {
    "headline": "Tecnico informatico",
    "summary": "Studente di informatica con esperienza di laboratorio.",
    "skills": [{"label": "Python", "confidence": 0.6}],
    "experiences": [
        {"label": "Volontario CRI", "detail": "Supporto logistico", "confidence": 0.7}
    ],
    "education": [{"label": "ITIS Italo Calvino", "detail": None, "confidence": 0.8}],
    "languages": [{"label": "Inglese B1", "detail": None, "confidence": 0.7}],
    "warnings": [],
}

CATALOG = {
    "headline": "Tecnico informatico junior",
    "summary": "Profilo ordinato dal catalogo.",
    "technical_skills": [
        {
            "name": "Python",
            "category": "Programmazione",
            "detail": "Usato in laboratorio",
            "confidence": 0.8,
        },
        {"name": "Reti", "category": "Reti", "detail": None, "confidence": 0.6},
    ],
    "soft_skills": [
        {"name": "Lavoro in squadra", "detail": "Attività di volontariato", "confidence": 0.7}
    ],
    "experiences": [
        {
            "role": "Volontario CRI",
            "company": "Croce Rossa",
            "description": "Supporto logistico durante le attività.",
            "highlights": ["Gestione materiali"],
        }
    ],
    "warnings": [],
}

CV_DOCUMENT = {
    "basics": {"name": "Leonardo Collaretta", "email": "leo@example.com"},
    "summary": "Studente dell'indirizzo informatico.",
    "work": [{"role": "Volontario CRI", "company": "Croce Rossa"}],
    "education": [{"degree": "ITIS Italo Calvino"}],
    "skills": [{"label": "Programmazione", "keywords": ["Python", "Reti"]}],
    "sections": [{"title": "Certificazioni", "content": "Cisco"}],
    "text": "Leonardo Collaretta\nTecnico informatico",
}


class StubLLM:
    name = "stub"
    model = "stub-1"
    is_mock = False

    def __init__(self, *, fail_catalog: bool = False) -> None:
        self.fail_catalog = fail_catalog
        self.calls: list[tuple[str, str]] = []

    def complete_json(
        self, *, system: str, user: str, schema_hint: str, timeout: float = 60.0
    ) -> LLMResult:
        self.calls.append((schema_hint, user))
        if schema_hint == "profile_catalog":
            if self.fail_catalog:
                raise LLMError("catalog down", transient=True)
            content = CATALOG
        else:
            content = EXTRACTION
        return LLMResult(content=content, provider="stub", model="stub-1")


class StubData:
    def __init__(self) -> None:
        self.saved: dict[str, Any] | None = None

    def save_profile_extraction(
        self,
        *,
        headline: str | None,
        summary: str | None,
        facts: list[dict[str, Any]],
        location: str | None = None,
        seniority: str | None = None,
        years_experience: float | None = None,
    ) -> None:
        self.saved = {
            "headline": headline,
            "summary": summary,
            "facts": facts,
            "location": location,
            "seniority": seniority,
            "years_experience": years_experience,
        }


def _run(llm: StubLLM) -> tuple[Any, StubData]:
    data = StubData()
    ctx = AgentContext(
        user_id="3f1a2c4e-5b6d-4e8f-9a0b-1c2d3e4f5a6b",
        run_id="run-1",
        settings=build_settings(),
        llm=llm,
        data=data,
    )
    result = ProfilingAgent().run(
        ctx, {"cv_document": CV_DOCUMENT, "cv_text": CV_DOCUMENT["text"]}
    )
    return result, data


def test_profile_reads_the_document_and_catalogues_skills() -> None:
    llm = StubLLM()

    result, data = _run(llm)

    assert [hint for hint, _ in llm.calls] == ["profile_extraction", "profile_catalog"]
    first_payload = json.loads(llm.calls[0][1])
    assert first_payload["cv"]["basics"]["name"] == "Leonardo Collaretta"
    assert first_payload["cv"]["work"][0]["company"] == "Croce Rossa"
    assert "text" in first_payload["cv"]

    assert data.saved is not None
    assert data.saved["headline"] == "Tecnico informatico junior"
    facts = data.saved["facts"]
    by_label = {fact["label"]: fact for fact in facts}
    assert by_label["Python"]["provenance"]["category"] == "technical"
    assert by_label["Python"]["detail"] == "Usato in laboratorio"
    assert by_label["Lavoro in squadra"]["provenance"]["category"] == "soft"
    experience = by_label["Volontario CRI"]
    assert "Croce Rossa" in experience["detail"]
    assert "Gestione materiali" in experience["detail"]
    assert result.output["catalogued"] is True
    assert result.output["soft_skill_count"] == 1


def test_structured_education_is_used_when_the_model_omits_it() -> None:
    _, _, facts = merge_catalog(
        _Extraction(),
        None,
        Provenance(source="test", method="profile_catalog"),
        CV_DOCUMENT,
    )

    education = [fact for fact in facts if fact["kind"] == "education"]
    assert [fact["label"] for fact in education] == ["ITIS Italo Calvino"]


def test_catalog_failure_falls_back_to_the_first_extraction() -> None:
    llm = StubLLM(fail_catalog=True)

    result, data = _run(llm)

    assert data.saved is not None
    facts = data.saved["facts"]
    assert any(fact["label"] == "Python" for fact in facts)
    assert all(
        fact["provenance"]["category"] != "soft" for fact in facts if fact["kind"] == "skill"
    )
    assert result.output["catalogued"] is False
    assert any("Catalogo competenze non disponibile" in warning for warning in result.warnings)


def test_structured_skills_are_always_kept() -> None:
    document = {
        **CV_DOCUMENT,
        "skills": [
            {"label": "Backend", "keywords": ["Python", "FastAPI", "PostgreSQL"]},
            {"label": "Cloud", "keywords": ["AWS", "Docker"]},
        ],
    }

    _, _, facts = merge_catalog(
        _Extraction(),
        None,
        Provenance(source="test", method="profile_catalog"),
        document,
    )

    labels = [fact["label"] for fact in facts if fact["kind"] == "skill"]
    assert labels == ["Python", "FastAPI", "PostgreSQL", "AWS", "Docker"]


def test_location_years_and_seniority_come_from_the_document() -> None:
    document = {
        "basics": {"location": {"city": "Milano", "countryCode": "IT"}},
        "work": [
            {"role": "Backend Engineer", "start": "2018-03"},
            {"role": "Software Engineer", "start": "2021-01"},
        ],
    }

    fields = profile_fields(_Extraction(headline="Backend Engineer"), document)

    assert fields["location"] == "Milano, IT"
    assert fields["years_experience"] >= 8
    assert fields["seniority"] == "senior"


def test_model_fields_win_over_the_document() -> None:
    fields = profile_fields(
        _Extraction(
            location="Torino, Italia",
            seniority="mid",
            years_experience=4.5,
            headline="Backend Engineer",
        ),
        {"basics": {"location": "Milano"}},
    )

    assert fields == {
        "location": "Torino, Italia",
        "seniority": "mid",
        "years_experience": 4.5,
    }
