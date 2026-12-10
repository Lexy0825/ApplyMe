"""Choose the active LLM provider from configuration."""

from __future__ import annotations

from app.config import Settings
from app.llm.base import LLMProvider
from app.llm.fake import FakeProvider
from app.llm.gemini import GeminiProvider
from app.llm.groq import GroqProvider
from app.logging import get_logger

logger = get_logger("llm")


def build_llm(settings: Settings) -> LLMProvider:
    choice = (settings.llm_provider or "auto").lower()

    if choice == "fake":
        return FakeProvider()
    if choice == "gemini":
        return GeminiProvider(api_key=settings.gemini_api_key, model=settings.gemini_model)
    if choice == "groq":
        if not settings.groq_configured:
            logger.warning("groq_key_missing_fallback_fake")
            return FakeProvider()
        return GroqProvider(
            api_key=settings.groq_api_key,
            model=settings.groq_model,
            base_url=settings.groq_base_url,
            default_max_tokens=settings.llm_max_output_tokens,
        )

    # auto
    if settings.groq_configured:
        return GroqProvider(
            api_key=settings.groq_api_key,
            model=settings.groq_model,
            base_url=settings.groq_base_url,
            default_max_tokens=settings.llm_max_output_tokens,
        )
    if settings.gemini_configured:
        return GeminiProvider(api_key=settings.gemini_api_key, model=settings.gemini_model)
    logger.warning("no_llm_key_fallback_fake")
    return FakeProvider()


def describe_llm(settings: Settings) -> tuple[str, bool]:
    provider = build_llm(settings)
    return provider.name, provider.is_mock
