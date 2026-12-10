"""Request and response models for questionnaires and interview practice."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

QuestionKind = Literal["choice", "open"]


def _clean(value: str) -> str:
    return " ".join(str(value).split()).strip()


class ChoiceQuestionIn(BaseModel):
    """Una domanda a risposta multipla scritta dall'HR."""

    prompt: str = Field(min_length=8, max_length=300)
    options: list[str] = Field(min_length=3, max_length=4)
    correct_index: int = Field(ge=0, le=3)

    @field_validator("prompt")
    @classmethod
    def normalize_prompt(cls, value: str) -> str:
        cleaned = _clean(value)
        if len(cleaned) < 8:
            raise ValueError("La domanda è troppo corta.")
        return cleaned

    @field_validator("options")
    @classmethod
    def normalize_options(cls, value: list[str]) -> list[str]:
        cleaned = [_clean(item) for item in value]
        if any(len(item) < 1 for item in cleaned):
            raise ValueError("Ogni opzione deve avere un testo.")
        if len({item.lower() for item in cleaned}) != len(cleaned):
            raise ValueError("Le opzioni devono essere diverse tra loro.")
        return cleaned

    @model_validator(mode="after")
    def check_correct_index(self) -> ChoiceQuestionIn:
        if self.correct_index >= len(self.options):
            raise ValueError("La risposta corretta non esiste tra le opzioni.")
        return self


class QuestionnaireCreate(BaseModel):
    job_id: UUID | None = None
    # Candidato scelto dalla shortlist: da qui arriva il CV per le domande aperte.
    match_candidate_id: UUID | None = None
    choice_questions: list[ChoiceQuestionIn] = Field(min_length=2, max_length=2)
    expires_in_days: int = Field(default=14, ge=1, le=60)


class QuestionOut(BaseModel):
    id: str
    kind: QuestionKind
    prompt: str
    options: list[str] | None = None
    skill: str | None = None


class QuestionnaireOut(BaseModel):
    id: UUID
    token: str
    status: str
    job_title: str | None = None
    candidate_ref: str | None = None
    questions: list[QuestionOut] = Field(default_factory=list)
    created_at: datetime | None = None
    expires_at: datetime | None = None
    submitted_at: datetime | None = None
    score: int | None = None
    link: str = ""


class PublicQuestionnaireOut(BaseModel):
    status: str
    company_name: str
    job_title: str | None = None
    expires_at: datetime | None = None
    questions: list[QuestionOut] = Field(default_factory=list)


class AnswerIn(BaseModel):
    question_id: str = Field(min_length=1, max_length=80)
    # Indice per le domande a scelta multipla, testo per le aperte.
    value: str | int


class AnswerSubmission(BaseModel):
    answers: list[AnswerIn] = Field(min_length=1, max_length=10)


class AnswerFeedback(BaseModel):
    question_id: str
    verdict: str | None = None
    feedback: str | None = None
    correct: bool | None = None


class AnswerResult(BaseModel):
    score: int = Field(ge=0, le=100)
    summary: str = ""
    items: list[AnswerFeedback] = Field(default_factory=list)


class PracticeRequest(BaseModel):
    job_id: UUID


class PracticeOut(BaseModel):
    questions: list[QuestionOut] = Field(default_factory=list)


class PracticeEvaluateRequest(BaseModel):
    questions: list[QuestionOut] = Field(min_length=1, max_length=6)
    answers: list[AnswerIn] = Field(min_length=1, max_length=10)
