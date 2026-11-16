"""Write the OpenAPI contract to ``docs/openapi.json``.

Used as a static check: importing the app and serialising its schema validates
every route signature and every response model.

    uv run python scripts/export_openapi.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.main import create_app  # noqa: E402
from app.schemas import __all__ as CONTRACT_EXPORTS  # noqa: E402

_ROW = re.compile(r"^\|\s*([A-Z/]+)\s*\|\s*`([^`]+)`")
_PARAM = re.compile(r"\{[^}]+\}")


def _normalise(path: str) -> str:
    return _PARAM.sub("{}", path)


def _documented_operations() -> set[tuple[str, str]]:
    """Methods and paths listed in the human-readable API table."""
    operations: set[tuple[str, str]] = set()
    for line in (ROOT_DIR / "docs" / "api.md").read_text(encoding="utf-8").splitlines():
        match = _ROW.match(line)
        if not match:
            continue
        methods, path = match.groups()
        if path.startswith("/api") or path == "/health":
            full_path = path
        else:
            full_path = "/v1" + path
        for method in methods.split("/"):
            operations.add((method.lower(), _normalise(full_path)))
    return operations


def main() -> int:
    app = create_app()
    schema = app.openapi()
    # Importing the contract surface proves every exported model is importable.
    print(f"Contract exports: {len(CONTRACT_EXPORTS)}")
    target = ROOT_DIR / "docs" / "openapi.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(schema, indent=2, ensure_ascii=False), encoding="utf-8")

    paths = schema.get("paths", {})
    operations = sum(
        1
        for path in paths.values()
        for method in path
        if method in {"get", "post", "put", "patch", "delete"}
    )
    actual = {
        (method, _normalise(path))
        for path, methods in paths.items()
        for method in methods
        if method in {"get", "post", "put", "patch", "delete"}
    }
    documented = _documented_operations()
    missing = sorted(actual - documented)
    stale = sorted(documented - actual)
    if missing or stale:
        for method, path in missing:
            print(f"Missing from docs/api.md: {method.upper()} {path}")
        for method, path in stale:
            print(f"Stale in docs/api.md: {method.upper()} {path}")
        return 1

    print(f"Wrote {target} — {len(paths)} paths, {operations} operations")
    print(f"docs/api.md matches the app: {len(actual)} operations")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
