"""Grant extra AI credits to one user.

There is no purchase flow: an operator runs this script with the service role
key and a negative ``usage_events`` row offsets the monthly consumption.

    uv run python scripts/grant_credits.py --user-id <uuid> --credits 10 --note "support"

The script never prints secrets and refuses a non-positive amount.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings  # noqa: E402
from app.db.supabase import SupabaseGateway  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Grant AI credits to one user")
    parser.add_argument("--user-id", required=True, help="Supabase auth user id")
    parser.add_argument("--credits", required=True, type=int, help="credits to add")
    parser.add_argument("--note", default="", help="why the credits were granted")
    args = parser.parse_args(argv)

    if args.credits <= 0:
        parser.error("--credits must be a positive number")

    settings = get_settings()
    if not settings.service_role_configured:
        print("SUPABASE_SERVICE_ROLE_KEY is not configured", file=sys.stderr)
        return 2

    client = SupabaseGateway(settings).service()
    row = {
        "user_id": args.user_id,
        "kind": "credit_grant",
        "credits": -abs(args.credits),
        "source": "admin_grant",
        "model": args.note or None,
    }
    inserted = client.table("usage_events").insert(row).execute().data or []
    if not inserted:
        print("grant was not stored", file=sys.stderr)
        return 1

    print(f"granted {args.credits} credits to {args.user_id} (event {inserted[0]['id']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
