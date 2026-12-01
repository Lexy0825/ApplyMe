"""Populate the demo candidate pool so the business search returns a real shortlist.

    APP_ENV=local uv run python scripts/seed_demo_candidates.py --count 500

Rows are synthetic: ``is_demo = true`` and ``user_id`` null, which the table's
own check constraint enforces. Ids are uuid5 of a fixed namespace plus the
index, and every write is an upsert, so running the script twice changes
nothing. No embedding is generated: the pre-filter and the deterministic
scoring work on the stored arrays and the trigram/tsv indexes, with no API call
and therefore no cost per row.
"""

from __future__ import annotations

import argparse
import random
import sys
import uuid
from datetime import timedelta
from pathlib import Path

# The backend package lives at <repo>/backend; this script sits under
# ApplyMeForBuisness/scripts, so the repo root is two levels up.
BACKEND_DIR = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.db.supabase import SupabaseGateway  # noqa: E402
from app.core.time import to_iso, utcnow  # noqa: E402

NAMESPACE = uuid.UUID("6f1c1e2a-3b4c-4d5e-8f90-1234567890ab")
BATCH_SIZE = 100

# role family -> (headlines, skills)
ROLES: list[tuple[str, list[str], list[str], list[str]]] = [
    ("software", ["backend", "frontend", "full stack", "platform"], ["python", "java", "typescript", "react", "node.js", "fastapi", "postgresql", "docker", "kubernetes", "git", "redis", "graphql"], ["software", "devops"]),
    ("data", ["data engineer", "data analyst", "machine learning", "analytics"], ["sql", "python", "pandas", "airflow", "dbt", "spark", "power bi", "tableau", "pytorch", "scikit-learn", "snowflake"], ["data", "software"]),
    ("devops", ["devops", "site reliability", "cloud", "security engineer"], ["terraform", "aws", "azure", "kubernetes", "docker", "linux", "ansible", "prometheus", "gitlab ci", "python"], ["devops", "software", "security"]),
    ("security", ["cybersecurity analyst", "soc analyst", "penetration tester"], ["siem", "splunk", "wireshark", "burp suite", "iso 27001", "linux", "python", "incident response"], ["security", "devops"]),
    ("design", ["product designer", "ux researcher", "ui designer"], ["figma", "sketch", "prototyping", "user research", "accessibility", "design system", "wireframing", "copywriting"], ["design", "product"]),
    ("product", ["product manager", "product owner", "technical product manager"], ["roadmap", "product management", "analytics", "stakeholder management", "jira", "a/b testing", "scrum", "user interviews"], ["product", "software"]),
    ("marketing", ["growth marketer", "content marketer", "seo specialist", "brand manager"], ["seo", "google analytics", "content marketing", "email marketing", "copywriting", "meta ads", "crm", "hubspot"], ["marketing", "sales"]),
    ("sales", ["account executive", "sales development", "key account manager"], ["salesforce", "crm", "negotiation", "lead generation", "outbound", "forecasting", "italian", "english"], ["sales", "marketing"]),
    ("support", ["customer success", "technical support", "support lead"], ["zendesk", "customer success", "crm", "troubleshooting", "sla", "italian", "english", "documentation"], ["support", "sales"]),
    ("hr", ["recruiter", "people operations", "talent acquisition"], ["recruiting", "sourcing", "payroll", "employer branding", "hr analytics", "jira", "excel", "italian"], ["hr", "operations"]),
    ("finance", ["financial analyst", "controller", "accountant"], ["financial modeling", "budgeting", "excel", "sql", "sap", "accounting", "ifrs", "consolidation"], ["finance", "operations"]),
    ("operations", ["operations manager", "supply chain", "logistics planner"], ["lean", "supply chain", "excel", "erp", "sap", "project management", "forecasting", "kpi"], ["operations", "finance"]),
    ("legal", ["legal counsel", "compliance officer", "privacy specialist"], ["gdpr", "contract law", "compliance", "data protection", "ai act", "negotiation", "italian", "english"], ["legal", "operations"]),
    ("healthcare", ["clinical data manager", "health informatics"], ["clinical trials", "statistics", "python", "r", "sql", "regulatory affairs", "italian", "english"], ["healthcare", "data"]),
    ("education", [" instructional designer", "trainer", "e-learning specialist"], ["instructional design", "lms", "storyboard", "articulate", "public speaking", "italian", "english", "assessment"], ["education", "hr"]),
    ("mechanical", ["mechanical engineer", "manufacturing engineer", "quality engineer"], ["solidworks", "catia", "lean manufacturing", "six sigma", "iso 9001", "autocad", "gd&t", "matlab"], ["mechanical", "operations"]),
    ("energy", ["energy analyst", "grid engineer", "sustainability specialist"], ["photovoltaic", "energy markets", "python", "matlab", "esg reporting", "iso 14001", "excel", "regulatory"], ["energy", "operations"]),
    ("public", ["project officer, fondi europei", "policy analyst"], ["project management", "european funds", "public procurement", "reporting", "italian", "english", "stakeholder management", "excel"], ["public", "operations"]),
]

CITIES = [
    "milano", "roma", "torino", "bologna", "firenze", "napoli", "genova",
    "padova", "verona", "bari", "palermo", "catania", "trento", "trieste",
    "parma", "modena", "brescia", "bergamo", "cagliari", "perugia",
]

MODES = ["on-site", "hybrid", "remote"]
LANGUAGE_POOLS = [
    ["italian", "english"],
    ["italian", "english", "french"],
    ["italian", "english", "german"],
    ["italian", "english", "spanish"],
    ["italian"],
]
SENIORITY_LABELS = {1: "junior", 2: "mid", 3: "mid-senior", 4: "senior", 5: "lead"}


def build_row(index: int, rng: random.Random) -> dict:
    family, titles, skills, families = ROLES[index % len(ROLES)]
    title = titles[(index // len(ROLES)) % len(titles)]
    city = CITIES[(index * 7) % len(CITIES)]

    # Distribution weighted towards mid and senior: a pool of only juniors makes
    # every shortlist look the same.
    band = rng.choices([1, 2, 3, 4, 5], weights=[10, 28, 30, 22, 10], k=1)[0]
    years = round(max(0.5, (band - 1) * 2.2 + rng.uniform(0, 1.8)), 1)

    picked = rng.sample(skills, k=min(len(skills), rng.randint(4, 7)))
    modes = rng.sample(MODES, k=rng.randint(1, len(MODES)))
    if city in {"milano", "roma", "torino"} and "hybrid" not in modes:
        modes.append("hybrid")

    last_active_days = rng.choice([1, 2, 3, 5, 8, 14, 21, 30, 45, 60])
    available = (utcnow() + timedelta(days=rng.randint(0, 60))).date().isoformat()

    return {
        "id": str(uuid.uuid5(NAMESPACE, f"demo-candidate-{index:04d}")),
        "user_id": None,
        "is_demo": True,
        "headline": f"{title.capitalize()}, {SENIORITY_LABELS[band]} · {family}",
        "role_families": families,
        "skills": picked,
        "languages": rng.choice(LANGUAGE_POOLS),
        "locations": [city, "italia"],
        "work_modes": sorted(set(modes)),
        "seniority_band": band,
        "years_experience": years,
        "available_from": available,
        "last_active_at": to_iso(utcnow() - timedelta(days=last_active_days)),
        "recruiter_visible": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=500)
    parser.add_argument("--seed", type=int, default=20261201)
    args = parser.parse_args()

    settings = get_settings()
    if not settings.service_role_configured:
        print("SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY sono obbligatorie.")
        return 2

    client = SupabaseGateway(settings).service()
    rng = random.Random(args.seed)

    written = 0
    batch: list[dict] = []
    for index in range(1, args.count + 1):
        batch.append(build_row(index, rng))
        if len(batch) == BATCH_SIZE:
            client.table("candidate_search_profiles").upsert(
                batch, on_conflict="id"
            ).execute()
            written += len(batch)
            batch.clear()
    if batch:
        client.table("candidate_search_profiles").upsert(
            batch, on_conflict="id"
        ).execute()
        written += len(batch)

    total = (
        client.table("candidate_search_profiles")
        .select("id", count="exact")
        .eq("is_demo", True)
        .eq("recruiter_visible", True)
        .execute()
    )
    print(f"Scritti {written} profili demo (upsert idempotente).")
    print(f"Profili demo visibili ai recruiter: {total.count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
