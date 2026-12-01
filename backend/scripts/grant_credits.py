"""Grant extra AI credits to one user.

There is no purchase flow: an operator runs this script with the service role
key and a negative ``usage_events`` row offsets the monthly consumption.

    uv run python scripts/grant_credits.py --user-id <uuid> --credits 10 --note "support"
    uv run python scripts/grant_credits.py --email demo@example.com --credits 10

The grant offsets this month's consumption: it gives room back inside the
plan's pool, it does not create a pool on a plan that has none (the SQL
function clamps the used counter at zero). For an account that must be able to
generate from a zero-credit plan, move the profile to the plan that includes
the credits you want to demo (``pack`` or ``pass``).

The script never prints secrets and refuses a non-positive amount.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import get_settings  # noqa: E402
from app.db.supabase import SupabaseGateway  # noqa: E402


def _user_id_for_email(client, email: str) -> str | None:
    """Cerca l'utente per email nell'elenco admin di Supabase Auth."""
    wanted = email.strip().lower()
    page = 1
    while page <= 20:
        users = client.auth.admin.list_users(page=page, per_page=200) or []
        for user in users:
            candidate = (getattr(user, "email", None) or "").strip().lower()
            if candidate == wanted:
                return str(getattr(user, "id", "") or "") or None
        if len(users) < 200:
            return None
        page += 1
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Grant AI credits to one user")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--user-id", help="Supabase auth user id")
    target.add_argument("--email", help="email dell'account")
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
    user_id = args.user_id
    if not user_id:
        user_id = _user_id_for_email(client, args.email)
        if not user_id:
            print(f"nessun utente con email {args.email}", file=sys.stderr)
            return 2

    row = {
        "user_id": user_id,
        "kind": "credit_grant",
        "credits": -abs(args.credits),
        "source": "admin_grant",
        "model": args.note or None,
    }
    inserted = client.table("usage_events").insert(row).execute().data or []
    if not inserted:
        print("grant was not stored", file=sys.stderr)
        return 1

    print(f"granted {args.credits} credits to {user_id} (event {inserted[0]['id']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
