"""Provider failures become stable API codes, never ``agent_crashed``.

Groq answers 429 when the account is saturated and 400 when the prompt is over
the context window. Both used to leave the runner's generic exception handler,
so the client saw a 502 with ``agent_crashed`` and could not decide whether to
retry. The provider's own message (which can contain organisation ids and key
fragments) must never reach the response.
"""

from __future__ import annotations

import httpx
import pytest
from helpers import build_settings, install_fake_httpx

from app.agents.base import AgentContext, AgentError
from app.agents.cv_tailoring import CvTailoringAgent
from app.core import errors
from app.llm.base import LLMError
from app.llm.groq import GroqProvider


class _Data:
    def get_job(self, job_id: str) -> dict:
        return {"id": job_id, "title": "Backend", "description": "Python"}

    def get_cv_version(self, version_id: str) -> dict:
        return {"id": version_id, "content": {"basics": {"name": "Giulia"}}}

    def update_tailoring(self, *_args, **_kwargs) -> None:
        return None


def _provider(**kwargs) -> GroqProvider:
    return GroqProvider(
        api_key="test-key",
        model="openai/gpt-oss-120b",
        base_url="https://groq.test/v1",
        **kwargs,
    )


def test_a_429_is_rate_limited_and_keeps_retry_after(monkeypatch) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            429,
            json={"error": {"message": "Rate limit reached for org_01HXYZ on requests"}},
            headers={"retry-after": "7"},
        )

    install_fake_httpx(monkeypatch, handler)

    with pytest.raises(LLMError) as info:
        _provider(max_attempts=1).complete_json(system="s", user="u", schema_hint="{}")

    error = info.value
    assert error.code == "llm_rate_limited"
    assert error.transient is True
    assert error.status_code == 429
    assert error.retry_after == 7
    assert "org_01HXYZ" not in str(error)


def test_a_context_overflow_is_llm_input_too_large_and_not_retried(monkeypatch) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            400,
            json={
                "error": {
                    "code": "context_length_exceeded",
                    "message": "This model's maximum context length is 8192 tokens.",
                }
            },
        )

    install_fake_httpx(monkeypatch, handler)

    with pytest.raises(LLMError) as info:
        _provider(max_attempts=3).complete_json(system="s", user="u", schema_hint="{}")

    assert info.value.code == "llm_input_too_large"
    assert info.value.transient is False


def test_other_4xx_is_a_provider_error_without_the_provider_text(monkeypatch) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403,
            json={"error": {"message": "Organization disabled; key gsk_live_secret123"}},
        )

    install_fake_httpx(monkeypatch, handler)

    with pytest.raises(LLMError) as info:
        _provider(max_attempts=1).complete_json(system="s", user="u", schema_hint="{}")

    assert info.value.code == "provider_error"
    assert "gsk_live_secret123" not in str(info.value)
    assert "Organization disabled" not in str(info.value)


def test_a_429_is_retried_with_the_provider_retry_after(monkeypatch) -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if len(calls) == 1:
            return httpx.Response(429, json={}, headers={"retry-after": "0"})
        return httpx.Response(
            200,
            json={
                "model": "openai/gpt-oss-120b",
                "choices": [{"message": {"content": '{"sections": []}'}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            },
        )

    install_fake_httpx(monkeypatch, handler)
    sleeps: list[float] = []
    monkeypatch.setattr("app.llm.groq.time.sleep", lambda seconds: sleeps.append(seconds))

    result = _provider(max_attempts=2).complete_json(system="s", user="u", schema_hint="{}")

    assert len(calls) == 2
    assert sleeps == [0.0]
    assert result.usage["prompt_tokens"] == 10


def test_the_agent_turns_the_llm_failure_into_a_stable_agent_error() -> None:
    class RateLimited:
        name = "groq"
        model = "openai/gpt-oss-120b"
        is_mock = False

        def complete_json(self, **_kwargs):
            raise LLMError(
                "Groq returned 429.",
                code="llm_rate_limited",
                transient=True,
                status_code=429,
            )

    context = AgentContext(
        user_id="u",
        run_id="r",
        settings=build_settings(),
        llm=RateLimited(),
        data=_Data(),
    )

    with pytest.raises(AgentError) as info:
        CvTailoringAgent().run(
            context,
            {"tailoring_id": "t", "job_id": "j", "base_version_id": "v"},
        )

    assert info.value.code == "llm_rate_limited"
    assert info.value.transient is True


def test_the_api_maps_the_run_failure_to_429_and_422() -> None:
    limited = errors.agent_failure({"error_code": "llm_rate_limited", "error_message": "x"})
    too_large = errors.agent_failure({"error_code": "llm_input_too_large"})

    assert limited.status_code == 429
    assert limited.code == "llm_rate_limited"
    assert limited.details.get("retry_after_seconds")
    assert too_large.status_code == 422
    assert too_large.code == "llm_input_too_large"
