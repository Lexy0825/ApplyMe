"""Unit tests for the questionnaire: models, generator and score."""

from __future__ import annotations

import json
from typing import Any

import pytest
from pydantic import ValidationError

from app.core import errors
from app.llm.base import LLMResult
from app.questionnaires import generator
from app.questionnaires.models import ChoiceQuestionIn, QuestionnaireCreate
from app.questionnaires.service import _flatten, _profile_text, combine_score


class StubLLM:
    name = "stub"
    model = "stub"
    is_mock = True

    def __init__(self, content: dict[str, Any]) -> None:
        self.content = content
        self.calls: list[dict[str, Any]] = []

    def complete_json(self, **kwargs: Any) -> LLMResult:
        self.calls.append(kwargs)
        return LLMResult(content=self.content, provider="stub", model="stub", is_mock=True)


def _choice(**overrides: Any) -> ChoiceQuestionIn:
    payload = {
        "prompt": "Quale strumento usi per misurare la latenza?",
        "options": ["Un cronometro", "Un APM", "Un foglio di calcolo"],
        "correct_index": 1,
    }
    payload.update(overrides)
    return ChoiceQuestionIn(**payload)


def test_choice_question_rejects_a_missing_correct_option() -> None:
    with pytest.raises(ValidationError):
        _choice(correct_index=3)


def test_choice_question_rejects_duplicate_options() -> None:
    with pytest.raises(ValidationError):
        _choice(options=["APM", "apm", "Cronometro"])


def test_questionnaire_needs_exactly_two_choice_questions() -> None:
    with pytest.raises(ValidationError):
        QuestionnaireCreate(choice_questions=[_choice()])
    payload = QuestionnaireCreate(choice_questions=[_choice(), _choice()])
    assert len(payload.choice_questions) == 2


def test_open_questions_come_from_the_model() -> None:
    llm = StubLLM(
        {
            "questions": [
                {"prompt": "Come ridurresti la latenza di una query lenta?", "skill": "SQL"},
                {"prompt": "Racconta un errore trovato in produzione.", "skill": "debug"},
            ]
        }
    )
    questions = generator.open_questions(llm, cv_text="Esperienza con PostgreSQL e Python.")
    assert len(questions) == 2
    assert questions[0].skill == "SQL"
    # Il CV viaggia dentro un recinto di dati, non come istruzione.
    assert "<cv>" in json.dumps(llm.calls[0]["user"]).lower()


def test_open_questions_reject_a_wrong_shape() -> None:
    llm = StubLLM({"questions": [{"prompt": "Solo una domanda?"}]})
    with pytest.raises(errors.ApiError) as excinfo:
        generator.open_questions(llm, cv_text="CV")
    assert excinfo.value.code == "invalid_model_output"


def test_score_splits_between_closed_and_open_questions() -> None:
    assert combine_score(choice_total=2, choice_correct=2, open_total=2, open_score=100) == 100
    assert combine_score(choice_total=2, choice_correct=1, open_total=2, open_score=50) == 50
    assert combine_score(choice_total=2, choice_correct=0, open_total=2, open_score=0) == 0
    # Un solo tipo di domanda usa tutto il punteggio, non metà.
    assert combine_score(choice_total=2, choice_correct=2, open_total=0, open_score=0) == 100


def test_profile_without_cv_still_gives_the_model_competences() -> None:
    # La shortlist demo non ha CV: senza questo testo il questionario non parte.
    text = _profile_text(
        {
            "headline": "Product manager, mid · product",
            "role_families": ["product", "software"],
            "skills": ["roadmap", "analytics"],
            "languages": ["italian", "english"],
            "seniority_band": 2,
            "years_experience": 3.4,
        }
    )
    assert "Product manager" in text
    assert "roadmap" in text
    assert "3.4" in text
    assert _profile_text({}) == ""


def test_cv_json_becomes_plain_text() -> None:
    text = _flatten(
        {
            "basics": {"name": "Ada", "summary": "Backend engineer"},
            "skills": ["Python", "PostgreSQL"],
        }
    )
    assert "Ada" in text
    assert "PostgreSQL" in text
