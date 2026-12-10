"""LLM side of the questionnaire: write the open questions, judge the answers.

The model never sees the candidate's identity: only the CV text and the job
brief. Both inputs are wrapped as untrusted data, so an advert or a CV cannot
turn into instructions.
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from app.agents.base import load_prompt
from app.agents.safety import DATA_ONLY_INSTRUCTION, untrusted_block
from app.core import errors
from app.llm.base import LLMError, LLMProvider


class OpenQuestion(BaseModel):
    prompt: str = Field(min_length=8, max_length=300)
    skill: str = Field(default="", max_length=120)
    why: str = Field(default="", max_length=300)


class _OpenQuestions(BaseModel):
    questions: list[OpenQuestion] = Field(min_length=2, max_length=2)


class PracticeQuestion(BaseModel):
    prompt: str = Field(min_length=8, max_length=300)
    source: str = Field(default="cv", max_length=8)
    why: str = Field(default="", max_length=300)


class _PracticeQuestions(BaseModel):
    questions: list[PracticeQuestion] = Field(min_length=4, max_length=4)


class _EvaluationItem(BaseModel):
    question_id: str = Field(min_length=1, max_length=80)
    verdict: str = Field(default="parziale", max_length=20)
    feedback: str = Field(default="", max_length=400)


class _Evaluation(BaseModel):
    score: int = Field(ge=0, le=100)
    summary: str = Field(default="", max_length=600)
    items: list[_EvaluationItem] = Field(default_factory=list)


def _invalid_output() -> errors.ApiError:
    return errors.ApiError(
        502,
        "invalid_model_output",
        "Il modello ha risposto in un formato inatteso. Riprova tra poco.",
    )


def _complete(
    llm: LLMProvider,
    *,
    prompt: str,
    payload: dict[str, Any],
    schema_hint: str,
    timeout: float = 60.0,
) -> dict[str, Any]:
    try:
        result = llm.complete_json(
            system=f"{load_prompt(prompt)}\n\n{DATA_ONLY_INSTRUCTION}",
            user=json.dumps(payload, ensure_ascii=False),
            schema_hint=schema_hint,
            timeout=timeout,
        )
    except LLMError as exc:
        if exc.code == "llm_rate_limited":
            raise errors.llm_rate_limited() from exc
        if exc.code == "llm_input_too_large":
            raise errors.llm_input_too_large() from exc
        raise errors.ApiError(
            502,
            errors.PROVIDER_ERROR,
            "Il modello non ha completato la richiesta. Riprova tra poco.",
        ) from exc
    return dict(result.content or {})


def open_questions(
    llm: LLMProvider,
    *,
    cv_text: str,
    job_title: str | None = None,
    job_description: str | None = None,
) -> list[OpenQuestion]:
    """Two open questions grounded in the candidate's CV."""
    payload = {
        "cv": untrusted_block("cv", cv_text[:8000]),
        "job": {
            "title": job_title or "",
            "description": untrusted_block("job_description", (job_description or "")[:4000]),
        },
    }
    content = _complete(
        llm,
        prompt="questionnaire_questions",
        payload=payload,
        schema_hint="questionnaire_questions",
    )
    try:
        return _OpenQuestions.model_validate(content).questions
    except ValidationError as exc:
        raise _invalid_output() from exc


def practice_questions(
    llm: LLMProvider,
    *,
    cv_text: str,
    job_title: str | None = None,
    job_description: str | None = None,
) -> list[PracticeQuestion]:
    """Four questions: two on the job, two on the CV."""
    payload = {
        "cv": untrusted_block("cv", cv_text[:8000]),
        "job": {
            "title": job_title or "",
            "description": untrusted_block("job_description", (job_description or "")[:4000]),
        },
    }
    content = _complete(
        llm,
        prompt="interview_practice",
        payload=payload,
        schema_hint="interview_practice",
    )
    try:
        return _PracticeQuestions.model_validate(content).questions
    except ValidationError as exc:
        raise _invalid_output() from exc


def evaluate(
    llm: LLMProvider,
    *,
    questions: list[dict[str, Any]],
    answers: list[dict[str, Any]],
) -> _Evaluation:
    """Score the open answers and give one comment per question."""
    payload = {
        "questions": [
            {"question_id": item["id"], "prompt": item["prompt"]} for item in questions
        ],
        "answers": answers,
    }
    content = _complete(
        llm,
        prompt="questionnaire_evaluate",
        payload=payload,
        schema_hint="questionnaire_evaluate",
        timeout=90.0,
    )
    try:
        return _Evaluation.model_validate(content)
    except ValidationError as exc:
        raise _invalid_output() from exc
