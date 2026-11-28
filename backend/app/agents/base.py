"""Agent contract.

Each agent has a typed input (a JSON payload validated by the runner), a
minimal scope, and an auditable result with provenance and confidence. Agents
never contact third parties on the user's behalf and never overwrite user data.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from pydantic import BaseModel, Field

from app.config import Settings
from app.llm.base import LLMError, LLMProvider
from app.logging import get_logger
from app.models.provenance import Provenance

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "llm" / "prompts"


class AgentError(Exception):
    """A failed agent step with a stable code."""

    def __init__(
        self, message: str, *, code: str = "agent_failed", transient: bool = False
    ) -> None:
        super().__init__(message)
        self.code = code
        self.transient = transient


def agent_error_from_llm(exc: LLMError) -> AgentError:
    """Translate a provider failure into a stable agent code.

    Without this the runner's catch-all would label a saturated provider as
    ``agent_crashed``, which the client cannot retry meaningfully.
    """
    if exc.code == "llm_rate_limited":
        return AgentError(
            "Il fornitore del modello è momentaneamente saturo.",
            code="llm_rate_limited",
            transient=True,
        )
    if exc.code == "llm_input_too_large":
        return AgentError(
            "Il testo inviato al modello è troppo lungo.",
            code="llm_input_too_large",
            transient=False,
        )
    return AgentError(
        "Il modello non ha completato la richiesta.",
        code=exc.code or "provider_error",
        transient=exc.transient,
    )


def load_prompt(name: str) -> str:
    path = PROMPTS_DIR / f"{name}.txt"
    return path.read_text(encoding="utf-8").strip()


class AgentResult(BaseModel):
    agent: str
    output: dict[str, Any] = Field(default_factory=dict)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    warnings: list[str] = Field(default_factory=list)
    provenance: list[Provenance] = Field(default_factory=list)
    provider: str | None = None
    model: str | None = None
    is_mock: bool = False
    duration_ms: int = 0
    # ``LLMResult.usage`` as the provider reported it (tokens in/out). Stored on
    # the step and summed into the usage event that paid for this call.
    usage: dict[str, Any] = Field(default_factory=dict)


class AgentDataAccess(Protocol):
    """The only data surface an agent may touch."""

    def get_profile(self) -> dict[str, Any] | None: ...

    def get_facts(self, *, kind: str | None = None) -> list[dict[str, Any]]: ...

    def save_profile_extraction(
        self,
        *,
        headline: str | None,
        summary: str | None,
        facts: list[dict[str, Any]],
        location: str | None = None,
        seniority: str | None = None,
        years_experience: float | None = None,
    ) -> None: ...

    def get_job(self, job_id: str) -> dict[str, Any] | None: ...

    def get_jobs(self, *, limit: int = 100) -> list[dict[str, Any]]: ...

    def save_jobs(self, listings: list[Any]) -> list[dict[str, Any]]: ...

    def get_salary_peers(self, *, limit: int = 1000) -> list[dict[str, Any]]: ...

    def save_estimates(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]: ...

    def invalidate_estimates(self, job_id: str, reason: str) -> int: ...

    def get_cv_version(self, version_id: str) -> dict[str, Any] | None: ...

    def save_matches(self, rows: list[dict[str, Any]]) -> None: ...

    def update_tailoring(
        self,
        tailoring_id: str,
        *,
        proposal: dict[str, Any],
        warnings: list[str],
        status: str,
    ) -> None: ...

    def update_cover_letter(
        self,
        letter_id: str,
        *,
        content: str,
        warnings: list[str],
        provider: str | None,
        is_mock: bool,
    ) -> None: ...


@dataclass(slots=True)
class AgentContext:
    user_id: str
    run_id: str | None
    settings: Settings
    llm: LLMProvider
    data: AgentDataAccess
    sources: Any = None
    step_key: str | None = None
    logger: logging.Logger = field(default_factory=lambda: get_logger("agents"))


class Agent(Protocol):
    name: str

    def run(self, ctx: AgentContext, payload: dict[str, Any]) -> AgentResult: ...
