"""Provider-agnostic LLM interface.

Agents only see this protocol, so the first Groq implementation can be swapped
for Gemini (or a local model) without touching agent logic.
"""

from __future__ import annotations

from typing import Any, Protocol

from pydantic import BaseModel, Field


class LLMError(Exception):
    """Failure while calling a language model."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "provider_error",
        transient: bool = False,
        status_code: int | None = None,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.transient = transient
        self.status_code = status_code
        # The provider's own Retry-After, so the runner can back off properly.
        self.retry_after = retry_after


class LLMResult(BaseModel):
    """A structured model response plus the metadata we must expose."""

    content: dict[str, Any] = Field(default_factory=dict)
    provider: str
    model: str | None = None
    is_mock: bool = False
    latency_ms: int = 0
    usage: dict[str, Any] = Field(default_factory=dict)
    raw_text: str | None = None


class LLMProvider(Protocol):
    name: str
    model: str | None
    is_mock: bool

    def complete_json(
        self,
        *,
        system: str,
        user: str,
        schema_hint: str,
        timeout: float = 60.0,
        max_tokens: int | None = None,
    ) -> LLMResult:
        """Return a JSON object produced by the model.

        ``max_tokens`` caps the generated tokens; the provider falls back to
        its configured default so no call can run without a ceiling.
        """
        ...
