"""Groq client using the OpenAI-compatible HTTP API.

No vendor SDK: one POST keeps the dependency surface small and makes the
Gemini swap trivial.
"""

from __future__ import annotations

import json
import time
from typing import Any

import httpx

from app.llm.base import LLMError, LLMResult
from app.logging import get_logger

logger = get_logger("llm.groq")

_RETRYABLE_STATUS = {408, 409, 429, 500, 502, 503, 504}


def _extract_json(text: str) -> dict[str, Any]:
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise LLMError("Model response was not valid JSON.", transient=False) from None
        try:
            parsed = json.loads(text[start : end + 1])
        except json.JSONDecodeError as exc:
            raise LLMError("Model response was not valid JSON.", transient=False) from exc
    if not isinstance(parsed, dict):
        raise LLMError("Model response must be a JSON object.", transient=False)
    return parsed


class GroqProvider:
    name = "groq"

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        base_url: str = "https://api.groq.com/openai/v1",
        max_attempts: int = 3,
    ) -> None:
        if not api_key:
            raise LLMError("GROQ_API_KEY is not configured.", code="provider_not_configured")
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.max_attempts = max_attempts
        self.is_mock = False

    def complete_json(
        self,
        *,
        system: str,
        user: str,
        schema_hint: str,
        timeout: float = 60.0,
    ) -> LLMResult:
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": f"{user}\n\nExpected JSON schema: {schema_hint}"},
            ],
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        started = time.perf_counter()
        last_error: LLMError | None = None
        for attempt in range(1, self.max_attempts + 1):
            try:
                with httpx.Client(timeout=timeout) as client:
                    response = client.post(
                        f"{self.base_url}/chat/completions", json=payload, headers=headers
                    )
                if response.status_code in _RETRYABLE_STATUS:
                    last_error = LLMError(
                        f"Groq returned {response.status_code}.",
                        transient=True,
                        status_code=response.status_code,
                    )
                    self._sleep(attempt, response.headers.get("retry-after"))
                    continue
                if response.status_code >= 400:
                    raise LLMError(
                        f"Groq rejected the request ({response.status_code}).",
                        transient=False,
                        status_code=response.status_code,
                    )
                body = response.json()
                text = (body.get("choices") or [{}])[0].get("message", {}).get("content", "")
                content = _extract_json(text)
                return LLMResult(
                    content=content,
                    provider=self.name,
                    model=body.get("model") or self.model,
                    is_mock=False,
                    latency_ms=int((time.perf_counter() - started) * 1000),
                    usage=body.get("usage") or {},
                    raw_text=text,
                )
            except httpx.TimeoutException as exc:
                last_error = LLMError("Groq request timed out.", transient=True)
                logger.warning("groq_timeout", extra={"attempt": attempt})
                self._sleep(attempt, None)
                if attempt == self.max_attempts:
                    raise last_error from exc
            except httpx.HTTPError as exc:
                raise LLMError("Could not reach Groq.", transient=True) from exc
        raise last_error or LLMError("Groq call failed.", transient=True)

    @staticmethod
    def _sleep(attempt: int, retry_after: str | None) -> None:
        delay = min(2.0 * attempt, 8.0)
        if retry_after:
            try:
                delay = min(float(retry_after), 8.0)
            except ValueError:
                pass
        time.sleep(delay)
