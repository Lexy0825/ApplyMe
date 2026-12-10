"""Aggregate usage and prune operational tables (migration 0024).

Dry run by default; ``--apply`` performs the deletions. Schedule it daily from
the same place you run other operational jobs (Vercel Cron or a local task):

    uv run python scripts/maintenance_retention.py            # report only
    uv run python scripts/maintenance_retention.py --apply    # deletes

The windows are the function defaults: snapshots 60 days, runs 120 days, usage
400 days, idempotency keys 7 days, rate-limit hits 24 hours.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.db.supabase import SupabaseGateway  # noqa: E402

WINDOWS = {
    "p_snapshot_days": 60,
    "p_run_days": 120,
    "p_usage_days": 400,
    "p_idempotency_days": 7,
    "p_rate_limit_hours": 24,
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Retention report/prune for ApplyMe")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="perform the deletions (without it the script only reports)",
    )
    args = parser.parse_args()

    settings = get_settings()
    if not settings.service_role_configured:
        print("SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY sono obbligatorie.")
        return 2

    client = SupabaseGateway(settings).service()
    function = "retention_prune" if args.apply else "retention_report"
    response = client.rpc(function, WINDOWS).execute()
    data = response.data
    if isinstance(data, list):
        data = data[0] if data else {}
    print(json.dumps(data, indent=2, sort_keys=True))
    print("pruned" if args.apply else "dry-run (use --apply to delete)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
