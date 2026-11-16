"""Create a demo user and non-personal demo listings.

Requires a configured project (SUPABASE_URL + service role key):

    uv run python scripts/seed_demo.py

The demo account uses a random password that is printed once; it is never
written to disk. All companies and listings are fictional.
"""

from __future__ import annotations

import secrets
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.db.repositories.jobs import JobRepository  # noqa: E402
from app.db.supabase import SupabaseGateway  # noqa: E402

DEMO_EMAIL = "demo@applyme.local"

DEMO_JOBS = [
    {
        "source_id": "indeed",
        "external_id": "seed-001",
        "dedup_key": "seed-backend-python-azienda-demo-alfa-milano",
        "title": "Backend Python Engineer (demo)",
        "company": "Azienda Demo Alfa",
        "location": "Milano, Italia",
        "remote": True,
        "url": "https://example.invalid/demo/001",
        "description": "Annuncio fittizio: Python, FastAPI, PostgreSQL.",
        "salary_min": 45000,
        "salary_max": 60000,
        "salary_currency": "EUR",
        "salary_period": "year",
        "salary_is_estimate": False,
        "is_active": True,
    },
    {
        "source_id": "linkedin",
        "external_id": "seed-002",
        "dedup_key": "seed-data-engineer-impresa-demo-delta-remoto",
        "title": "Data Engineer (demo)",
        "company": "Impresa Demo Delta",
        "location": "Italia (remoto)",
        "remote": True,
        "url": "https://example.invalid/demo/002",
        "description": "Annuncio fittizio: pipeline dati, SQL, Airflow.",
        "salary_min": 40000,
        "salary_max": 52000,
        "salary_currency": "EUR",
        "salary_period": "year",
        "salary_is_estimate": False,
        "is_active": True,
    },
]

DEMO_ESTIMATE = {
    "cache_key": "salary|azienda-demo-alfa|backend-python-engineer|milano|eur|year",
    "attribute": "salary",
    "company": "Azienda Demo Alfa",
    "role_title": "Backend Python Engineer",
    "location": "Milano",
    "value_min": 47000,
    "value_max": 58000,
    "value_point": 52500,
    "currency": "EUR",
    "period": "year",
    "provenance": "aggregated_from_demo_listings",
    "confidence": 0.45,
    "method": "median_of_normalised_demo_ranges",
    "sample_size": 6,
    "expires_at": None,  # filled below
    "invalidated_at": None,
}


def main() -> int:
    settings = get_settings()
    if not settings.service_role_configured:
        print("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required.")
        return 2
    gateway = SupabaseGateway(settings)
    client = gateway.service()

    password = secrets.token_urlsafe(18)
    try:
        client.auth.admin.create_user(
            {"email": DEMO_EMAIL, "password": password, "email_confirm": True}
        )
        print(f"Created demo user {DEMO_EMAIL} with one-time password: {password}")
    except Exception as exc:  # noqa: BLE001 - already exists is fine
        print(f"Demo user not created ({exc.__class__.__name__}); continuing.")

    rows = JobRepository(client).upsert_many(DEMO_JOBS)
    print(f"Upserted {len(rows)} demo listings.")

    from datetime import timedelta

    from app.core.time import to_iso, utcnow

    estimate = dict(DEMO_ESTIMATE)
    estimate["expires_at"] = to_iso(utcnow() + timedelta(days=30))
    client.table("job_estimates").upsert(estimate, on_conflict="cache_key").execute()
    print("Upserted 1 demo estimate (explicitly marked as a cache estimate).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
