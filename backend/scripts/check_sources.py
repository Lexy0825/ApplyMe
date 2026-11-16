"""Probe the configured job sources.

Prints, per source, how many listings came back and whether it is live or
fixture-only. Network calls are limited by the adapter rate limiter.

    uv run python scripts/check_sources.py "python" 5
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.sources.base import SearchQuery  # noqa: E402
from app.sources.registry import build_registry  # noqa: E402


def main(argv: list[str]) -> int:
    keywords = argv[1] if len(argv) > 1 else "python"
    limit = int(argv[2]) if len(argv) > 2 else 5
    settings = get_settings()
    registry = build_registry(settings)
    if not registry.ids():
        print("No sources enabled. Set SOURCES_ENABLED=arbeitnow,remotive")
        return 1

    listings, reports = registry.search(
        SearchQuery(keywords=keywords, limit=limit),
        timeout=settings.source_timeout_seconds,
    )
    for report in reports:
        print(
            f"{report.source_id:12} status={report.status:12} "
            f"listings={report.listings:3} error={report.error_code or '-'}"
        )
    print(f"\nTotal listings: {len(listings)}")
    for listing in listings[:5]:
        mode = "fixture" if listing.mode == "fixture" else "live"
        print(f"  - [{mode}] {listing.title} @ {listing.company or '?'}")
    return 0 if listings else 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
