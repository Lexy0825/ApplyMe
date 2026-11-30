"""Write ``docs/openapi.json`` from the current FastAPI app.

Run from ``backend/``:

    APP_ENV=local uv run python scripts/dump_openapi.py

It only needs ``APP_ENV``: no Supabase project or LLM key is required to build
the schema.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("APP_ENV", "local")

from app.main import create_app  # noqa: E402


def main() -> int:
    app = create_app()
    target = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"
    target.write_text(
        json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
