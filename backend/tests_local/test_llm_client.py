"""Groq client: success, retryable and fatal HTTP errors, timeout, bad JSON."""

from __future__ import annotations

import httpx
import pytest
from helpers import install_fake_httpx, json_response

from app.llm.base import LLMError
from app.llm.groq import GroqProvider


def provider(**overrides) -> GroqProvider:
    return GroqProvider(api_key="test-key", model="test-model", **overrides)


def no_sleep(monkeypatch) -> None:
    monkeypatch.setattr(GroqProvider, "_sleep", staticmethod(lambda *args, **kwargs: None))


def test_missing_api_key_is_a_configuration_error():
    with pytest.raises(LLMError) as info:
        GroqProvider(api_key="", model="test-model")
    assert info.value.code == "provider_not_configured"


def test_payload_always_carries_a_max_tokens_ceiling(monkeypatch):
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        seen.update(json.loads(request.content))
        return json_response(
            {
                "model": "served-model",
                "choices": [{"message": {"content": "{}"}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
            }
        )

    install_fake_httpx(monkeypatch, handler)

    provider(default_max_tokens=777).complete_json(system="s", user="u", schema_hint="{}")

    assert seen["max_tokens"] == 777


def test_call_can_lower_the_ceiling_for_one_request(monkeypatch):
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        seen.update(json.loads(request.content))
        return json_response({"choices": [{"message": {"content": "{}"}}]})

    install_fake_httpx(monkeypatch, handler)

    provider(default_max_tokens=777).complete_json(
        system="s", user="u", schema_hint="{}", max_tokens=300
    )

    assert seen["max_tokens"] == 300


def test_successful_completion_parses_fenced_json(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/chat/completions")
        assert request.headers["authorization"] == "Bearer test-key"
        return json_response(
            {
                "model": "served-model",
                "choices": [{"message": {"content": '```json\n{"facts": [1, 2]}\n```'}}],
                "usage": {"total_tokens": 12},
            }
        )

    calls = install_fake_httpx(monkeypatch, handler)

    result = provider().complete_json(system="s", user="u", schema_hint="{}", timeout=7.5)

    assert result.content == {"facts": [1, 2]}
    assert result.provider == "groq"
    assert result.model == "served-model"
    assert result.is_mock is False
    assert result.usage == {"total_tokens": 12}
    assert calls[-1]["timeout"] == 7.5, "the per-call timeout must reach httpx"


def test_server_error_is_retried_then_reported(monkeypatch):
    no_sleep(monkeypatch)
    attempts: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(1)
        return json_response({"error": {"message": "boom"}}, status_code=500)

    install_fake_httpx(monkeypatch, handler)

    with pytest.raises(LLMError) as info:
        provider(max_attempts=3).complete_json(system="s", user="u", schema_hint="{}")

    assert info.value.transient is True
    assert info.value.status_code == 500
    assert len(attempts) == 3


def test_rate_limit_is_retryable(monkeypatch):
    no_sleep(monkeypatch)
    attempts: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(1)
        return json_response({}, status_code=429, headers={"retry-after": "1"})

    install_fake_httpx(monkeypatch, handler)

    with pytest.raises(LLMError) as info:
        provider(max_attempts=2).complete_json(system="s", user="u", schema_hint="{}")

    assert info.value.transient is True
    assert info.value.status_code == 429
    assert len(attempts) == 2


def test_client_error_is_not_retried(monkeypatch):
    attempts: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(1)
        return json_response({"error": {"message": "bad model"}}, status_code=400)

    install_fake_httpx(monkeypatch, handler)

    with pytest.raises(LLMError) as info:
        provider(max_attempts=3).complete_json(system="s", user="u", schema_hint="{}")

    assert info.value.transient is False
    assert info.value.status_code == 400
    assert len(attempts) == 1


def test_timeout_is_retried_and_surfaces_as_transient(monkeypatch):
    no_sleep(monkeypatch)
    attempts: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(1)
        raise httpx.TimeoutException("too slow", request=request)

    install_fake_httpx(monkeypatch, handler)

    with pytest.raises(LLMError) as info:
        provider(max_attempts=3).complete_json(system="s", user="u", schema_hint="{}")

    assert info.value.transient is True
    assert "timed out" in str(info.value)
    assert len(attempts) == 3


def test_non_json_answer_is_a_fatal_error(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return json_response({"choices": [{"message": {"content": "no json here"}}]})

    install_fake_httpx(monkeypatch, handler)

    with pytest.raises(LLMError) as info:
        provider().complete_json(system="s", user="u", schema_hint="{}")

    assert info.value.transient is False
    assert "not valid JSON" in str(info.value)


def test_json_is_recovered_from_surrounding_prose(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return json_response(
            {"choices": [{"message": {"content": 'Ecco il risultato: {"ok": true} fine.'}}]}
        )

    install_fake_httpx(monkeypatch, handler)

    assert provider().complete_json(system="s", user="u", schema_hint="{}").content == {
        "ok": True
    }
