"""Apply ``supabase/migrations/*.sql`` in order.

Optional convenience for environments without the Supabase CLI or psql:

    pip install "psycopg[binary]"
    DATABASE_URL="postgresql://postgres:<password>@db.<ref>.supabase.co:5432/postgres" \
        uv run python scripts/apply_migrations.py

Without this script, paste the files into the Supabase SQL Editor in order.
"""

from __future__ import annotations

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent
MIGRATIONS = ROOT_DIR / "supabase" / "migrations"


def main() -> int:
    dsn = os.environ.get("DATABASE_URL", "").strip()
    if not dsn:
        print("DATABASE_URL is not set. Use the Supabase SQL Editor instead.")
        return 2
    try:
        import psycopg
    except ImportError:
        print('psycopg is missing: pip install "psycopg[binary]"')
        return 2

    files = sorted(path for path in MIGRATIONS.glob("*.sql"))
    if not files:
        print(f"No migrations found in {MIGRATIONS}")
        return 1

    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute(
            """
            create table if not exists public.schema_migrations (
                version text primary key,
                applied_at timestamptz not null default now()
            )
            """
        )
        applied = {
            row[0]
            for row in connection.execute("select version from public.schema_migrations").fetchall()
        }
        for path in files:
            if path.name in applied:
                print(f"skip   {path.name}")
                continue
            sql = path.read_text(encoding="utf-8")
            print(f"apply  {path.name}")
            connection.execute(sql)
            connection.execute(
                "insert into public.schema_migrations (version) values (%s)", (path.name,)
            )
    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
