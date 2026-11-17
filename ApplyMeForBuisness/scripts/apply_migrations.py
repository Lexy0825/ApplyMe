"""Applica solo le quattro migrazioni del portale business.

Uso, dalla cartella ``backend`` (così ``uv`` usa il venv con psycopg):

    uv sync --extra migrate
    uv run python ../ApplyMeForBuisness/scripts/apply_migrations.py

Legge ``DATABASE_URL`` dall'ambiente o dal ``.env`` nella root del progetto.
Ogni file viene applicato in una transazione e registrato in
``business_schema_migrations``, così un secondo avvio salta ciò che è già
stato applicato.
"""

from __future__ import annotations

import os
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
BUSINESS_DIR = SCRIPT_DIR.parent
ROOT_DIR = BUSINESS_DIR.parent
MIGRATIONS_DIR = BUSINESS_DIR / "supabase" / "migrations"
TRACKING_TABLE = "public.business_schema_migrations"


def _read_env_value(path: Path, key: str) -> str:
    if not path.is_file():
        return ""
    for line in path.read_text(encoding="utf-8").splitlines():
        name, separator, value = line.strip().partition("=")
        if separator and name.strip() == key:
            return value.strip().strip("\"'")
    return ""


def _database_url() -> str:
    return os.environ.get("DATABASE_URL", "").strip() or _read_env_value(
        ROOT_DIR / ".env", "DATABASE_URL"
    )


def main() -> int:
    dsn = _database_url()
    if not dsn:
        print("DATABASE_URL non impostata: aggiungila al .env della root o all'ambiente.")
        return 2

    try:
        import psycopg
    except ImportError:
        print('psycopg non installato: esegui "uv sync --extra migrate".')
        return 2

    files = sorted(MIGRATIONS_DIR.glob("*.sql"))
    if not files:
        print(f"Nessuna migrazione business in {MIGRATIONS_DIR}.")
        return 1

    with psycopg.connect(dsn, autocommit=True) as connection:
        connection.execute(
            f"""
            create table if not exists {TRACKING_TABLE} (
                version text primary key,
                applied_at timestamptz not null default now()
            )
            """
        )
        applied = {
            row[0]
            for row in connection.execute(f"select version from {TRACKING_TABLE}").fetchall()
        }
        for path in files:
            if path.name in applied:
                print(f"skip   {path.name}")
                continue
            print(f"apply  {path.name}")
            with connection.transaction():
                connection.execute(path.read_text(encoding="utf-8"))
                connection.execute(
                    f"insert into {TRACKING_TABLE} (version) values (%s)", (path.name,)
                )

    print("Migrazioni business applicate. Riavvia il backend sulla porta 8001.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
