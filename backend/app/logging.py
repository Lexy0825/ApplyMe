"""Structured logging with personal-data redaction.

CV text, e-mail addresses, tokens and raw job descriptions must never be
written to logs. Everything passed through ``extra`` is redacted by key name
before serialisation.
"""

from __future__ import annotations

import json
import logging
import sys
from typing import Any

_REDACTED = "[redacted]"

# Key fragments that always indicate personal data or a credential.
SENSITIVE_KEY_PARTS = (
    "authorization",
    "token",
    "secret",
    "password",
    "api_key",
    "apikey",
    "email",
    "phone",
    "cv_text",
    "resume",
    "cover_letter",
    "content",
    "description",
    "payload",
    "raw",
)

_LOGGER_NAME = "applyme"


def _is_sensitive(key: str) -> bool:
    lowered = key.lower()
    return any(part in lowered for part in SENSITIVE_KEY_PARTS)


def redact(value: Any, *, depth: int = 0) -> Any:
    """Return a log-safe copy of ``value``."""
    if depth > 6:
        return "[depth-limit]"
    if isinstance(value, dict):
        return {
            key: (_REDACTED if _is_sensitive(str(key)) else redact(item, depth=depth + 1))
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(item, depth=depth + 1) for item in value]
    if isinstance(value, str) and len(value) > 300:
        return value[:300] + "…"
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key, value in record.__dict__.items():
            if key in logging.LogRecord.__dict__ or key in {
                "message",
                "asctime",
                "args",
                "exc_info",
                "exc_text",
                "stack_info",
                "msg",
                "levelname",
                "levelno",
                "name",
                "pathname",
                "filename",
                "module",
                "lineno",
                "funcName",
                "created",
                "msecs",
                "relativeCreated",
                "thread",
                "threadName",
                "processName",
                "process",
                "taskName",
            }:
                continue
            payload[key] = _REDACTED if _is_sensitive(key) else redact(value)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(_coerce_level(level))
    # Access logs stay off: uvicorn would log full query strings.
    logging.getLogger("uvicorn.access").disabled = True


def _coerce_level(level: str) -> int:
    return getattr(logging, (level or "INFO").upper(), logging.INFO)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"{_LOGGER_NAME}.{name}")
