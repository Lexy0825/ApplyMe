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

_RETRYABLE_STATUS = {408, 409, 500, 502, 503, 504}
_CONTEXT_CODES = {"context_length_exceeded", "input_too_large", "request_too_large"}
_CONTEXT_HINTS = ("context length", "context window", "maximum context", "too many tokens")


def _retry_after(response: httpx.Response) -> float | None:
    raw = response.headers.get("retry-after")
    if not raw:
        return None
    try:
        return max(0.0, float(raw))
    except ValueError:
        return None


def _is_context_overflow(response: httpx.Response) -> bool:
    """Recognise the provider's 'prompt too long' answer without exposing it."""
    try:
        body = response.json()
    except ValueError:
        return False
    error = body.get("error") if isinstance(body, dict) else None
    if not isinstance(error, dict):
        return False
    if str(error.get("code") or "") in _CONTEXT_CODES:
        return True
    message = str(error.get("message") or "").lower()
    return any(hint in message for hint in _CONTEXT_HINTS)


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
        max_attempts: int = 1,
        default_max_tokens: int = 1200,
    ) -> None:
        if not api_key:
            raise LLMError("GROQ_API_KEY is not configured.", code="provider_not_configured")
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        # One attempt per call: the runner owns the retry budget, otherwise a
        # transient error multiplied to 3 provider calls x 3 step attempts = 9.
        self.max_attempts = max(1, int(max_attempts))
        self.default_max_tokens = max(1, int(default_max_tokens))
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
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "max_tokens": max(1, int(max_tokens or self.default_max_tokens)),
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
                if response.status_code == 429:
                    # Saturation of the account: retryable, and the client must
                    # see a stable code instead of a generic crash.
                    last_error = LLMError(
                        "The model provider is rate limiting this account.",
                        code="llm_rate_limited",
                        transient=True,
                        status_code=429,
                        retry_after=_retry_after(response),
                    )
                    logger.warning("groq_rate_limited", extra={"attempt": attempt})
                    self._sleep(attempt, response.headers.get("retry-after"))
                    if attempt == self.max_attempts:
                        raise last_error
                    continue
                if response.status_code in _RETRYABLE_STATUS:
                    last_error = LLMError(
                        f"Groq returned {response.status_code}.",
                        transient=True,
                        status_code=response.status_code,
                    )
                    self._sleep(attempt, response.headers.get("retry-after"))
                    if attempt == self.max_attempts:
                        raise last_error
                    continue
                if response.status_code >= 400:
                    if _is_context_overflow(response):
                        raise LLMError(
                            "The prompt exceeds the model's context window.",
                            code="llm_input_too_large",
                            transient=False,
                            status_code=response.status_code,
                        )
                    # The provider text can echo the organisation, the key or
                    # internal quotas: only the status is ever kept.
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
