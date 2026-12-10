"""Gemini provider placeholder.

The protocol is already satisfied, so switching provider is a matter of filling
in the HTTP call. Until then every call fails loudly instead of silently
returning fabricated content.
"""

from __future__ import annotations

from app.llm.base import LLMError, LLMResult


class GeminiProvider:
    name = "gemini"

    def __init__(self, *, api_key: str, model: str) -> None:
        self.api_key = api_key
        self.model = model
        self.is_mock = False

    def complete_json(
        self,
        *,
        system: str,
        user: str,
        schema_hint: str,
        timeout: float = 60.0,
        max_tokens: int | None = None,
    ) -> LLMResult:
        raise LLMError(
            "The Gemini provider is not implemented yet. Set LLM_PROVIDER=groq or "
            "LLM_PROVIDER=fake, or implement app/llm/gemini.py.",
            code="provider_not_implemented",
            transient=False,
        )
