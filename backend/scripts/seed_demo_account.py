"""Create the demo account used to try every page, consumer and business.

The account is a real Supabase user (Admin API, email already confirmed), not a
fake token: a forged JWT would not pass verification and would not see data
protected by RLS. It therefore works on every page of both frontends.

    APP_ENV=local uv run python scripts/seed_demo_account.py

Credentials come from DEMO_ACCOUNT_EMAIL / DEMO_ACCOUNT_PASSWORD. There is no
default password: a credential written in the repository is a published
credential. The script refuses to run against production unless
DEMO_CONFIRM_PRODUCTION=true, because a leaked demo password lets anyone spend
the owner's LLM credits.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.db.supabase import SupabaseGateway  # noqa: E402

DEFAULT_EMAIL = "admin.example@mail.com"
MIN_PASSWORD_LENGTH = 16

PROFILE = {
    "headline": "Sviluppo web, automazione e basi di cybersecurity",
    "summary": (
        "Profilo dimostrativo compilato con i dati reali del titolare dell'account: "
        "sviluppo siti e automazioni, database, container Docker e script per i "
        "processi ripetitivi. Volontario soccorritore in Croce Rossa Italiana."
    ),
    "location": "Genova, Italia",
    "seniority": "junior",
    "years_experience": 1.0,
    "links": {"linkedin": "https://www.linkedin.com/in/leonardo-collaretta-b37596446/"},
    "preferences": {
        "roles": ["sviluppatore web", "full stack developer", "automazione"],
        "locations": ["genova", "italia"],
        "remote": True,
    },
    "consent_store_cv": True,
    "consent_contact": True,
}

COMPANY = {
    "company_name": "Azienda Demo ApplyMe",
    "legal_name": "Azienda Demo ApplyMe S.r.l. (dimostrativa)",
    "vat_number": "00000000000",
    "website": "https://example.invalid/azienda-demo",
    "contact_name": "Referente Demo",
    "status": "verified",
}

DEMO_JOB = {
    "title": "Senior Product Manager, piattaforma B2B (demo)",
    "description": (
        "Posizione dimostrativa usata per provare la ricerca candidati: guida "
        "una piattaforma B2B, lavora con design e ingegneria, misura "
        "l'adozione e possiede la roadmap. Nessuna azienda reale è coinvolta."
    ),
    "requirements": {
        "seniority": "senior",
        "role_families": ["product"],
        "skills": ["product management", "roadmap", "analytics", "stakeholder management"],
        "languages": ["italian", "english"],
        "locations": ["milano", "italia"],
        "work_modes": ["hybrid", "remote"],
        "must_have": ["product management"],
    },
    "status": "analyzed",
}


def _find_user_id(client, email: str) -> str | None:
    """Look the account up by email, paginating the admin list."""
    page = 1
    while page <= 20:
        users = client.auth.admin.list_users(page=page, per_page=100)
        if not users:
            return None
        for user in users:
            if (getattr(user, "email", "") or "").lower() == email.lower():
                return str(user.id)
        if len(users) < 100:
            return None
        page += 1
    return None


def main() -> int:
    settings = get_settings()
    email = os.environ.get("DEMO_ACCOUNT_EMAIL", DEFAULT_EMAIL).strip().lower()
    password = os.environ.get("DEMO_ACCOUNT_PASSWORD", "").strip()

    if not settings.service_role_configured:
        print("SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY sono obbligatorie.")
        return 2
    if settings.is_production and not settings.demo_confirm_production:
        print(
            "Rifiuto: DEMO_MODE/account demo in produzione richiede "
            "DEMO_CONFIRM_PRODUCTION=true."
        )
        return 3
    if len(password) < MIN_PASSWORD_LENGTH:
        print(
            "Imposta DEMO_ACCOUNT_PASSWORD con almeno "
            f"{MIN_PASSWORD_LENGTH} caratteri: la password non è più scritta nel "
            "repository né nella documentazione."
        )
        return 4

    client = SupabaseGateway(settings).service()

    user_id = _find_user_id(client, email)
    if user_id is None:
        created = client.auth.admin.create_user(
            {"email": email, "password": password, "email_confirm": True}
        )
        user_id = str(created.user.id)
        print(f"Creato utente demo {email} ({user_id}).")
    else:
        # Keep the account in sync with the password you chose in the environment.
        client.auth.admin.update_user_by_id(user_id, {"password": password})
        print(f"Utente demo già presente ({user_id}): password riallineata.")

    client.table("profiles").upsert(
        {"user_id": user_id, **PROFILE}, on_conflict="user_id"
    ).execute()

    existing = (
        client.table("business_accounts")
        .select("id")
        .eq("user_id", user_id)
        .limit(1)
        .execute()
        .data
        or []
    )
    if existing:
        business_id = existing[0]["id"]
        client.table("business_accounts").update(
            {**COMPANY, "verified_at": "now()", "status_reason": None}
        ).eq("id", business_id).execute()
        print(f"Account aziendale aggiornato ({business_id}).")
    else:
        inserted = (
            client.table("business_accounts")
            .insert(
                {
                    "user_id": user_id,
                    "work_email": email,
                    **COMPANY,
                }
            )
            .execute()
            .data
        )
        business_id = inserted[0]["id"]
        print(f"Account aziendale creato ({business_id}).")

    client.table("business_members").upsert(
        {"business_id": business_id, "user_id": user_id, "role": "owner"},
        on_conflict="business_id,user_id",
    ).execute()

    # Caps for the demo tenant: enough to try everything, not enough to burn
    # the owner's credits by accident.
    client.table("business_entitlements").upsert(
        {
            "business_id": business_id,
            "plan": "growth",
            "status": "active",
            "max_active_jobs": 20,
            "max_users": 10,
            "max_match_runs_month": 60,
            "max_contacts_month": 150,
            "max_candidates_per_run": 100,
            "max_tailorings_month": 20,
        },
        on_conflict="business_id",
    ).execute()

    drafts = (
        client.table("business_job_drafts")
        .select("id")
        .eq("business_id", business_id)
        .limit(1)
        .execute()
        .data
        or []
    )
    if not drafts:
        client.table("business_job_drafts").insert(
            {**DEMO_JOB, "business_id": business_id, "created_by": user_id}
        ).execute()
        print("Creata 1 posizione demo per la ricerca candidati.")

    print(f"\nAccount demo pronto: {email}")
    print("Apri il portale su /portal e accedi con la password scelta in DEMO_ACCOUNT_PASSWORD.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
