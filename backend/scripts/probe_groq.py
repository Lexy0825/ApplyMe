"""One real Groq call with the configured key and model.

    uv run python scripts/probe_groq.py

Prints the provider, the model the API answered with, the latency and the token
usage. It never prints the key. Exit code 1 means the call failed and the error
code says why (provider_not_configured, llm_rate_limited, provider error, …).
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.llm.base import LLMError  # noqa: E402
from app.llm.factory import build_llm  # noqa: E402


def main() -> int:
    settings = get_settings()
    llm = build_llm(settings)
    print(f"provider={llm.name} model={getattr(llm, 'model', '?')}")
    try:
        result = llm.complete_json(
            system="Rispondi solo con JSON valido.",
            user="Restituisci {\"ok\": true} e nient'altro.",
            schema_hint='{"ok": boolean}',
            timeout=30.0,
        )
    except LLMError as exc:
        print(f"FAIL code={exc.code} transient={exc.transient} message={exc}")
        return 1
    print(
        f"OK provider={result.provider} model={result.model} "
        f"latency_ms={result.latency_ms} content={result.content} usage={result.usage}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
