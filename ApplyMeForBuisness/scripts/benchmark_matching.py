#!/usr/bin/env python3
"""Benchmark the staged business matching pipeline.

Two datasets are supported:

* default: 10,000 deterministic synthetic candidates distributed across role
  families, seniority, locations and work modes;
* ``--seed-only``: the 12 synthetic rows shipped in
  ``supabase/migrations/0004_business_demo_seed.sql`` (duplicated here so the
  benchmark is runnable without a database).

The SQL pre-filter is reproduced in memory with the same predicates; this is
not a PostgreSQL benchmark. Pass ``--explain --database-url ...`` to run a real
EXPLAIN ANALYZE when psycopg and a database are available.

Run from the repository root:

    cd backend
    uv run python ../ApplyMeForBuisness/scripts/benchmark_matching.py
    uv run python ../ApplyMeForBuisness/scripts/benchmark_matching.py --seed-only
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.business.matching import (  # noqa: E402
    passes_hard_constraints,
    rank_candidates,
)
from app.business.models import JobRequirements  # noqa: E402

ROLES = ["software", "data", "design", "product", "devops", "security", "marketing", "sales"]
SKILLS = {
    "software": ["python", "typescript", "react", "postgresql", "fastapi", "docker"],
    "data": ["python", "sql", "pandas", "machine learning", "airflow"],
    "design": ["figma", "ux", "ui", "accessibility", "copywriting"],
    "product": ["product management", "agile", "sql", "jira"],
    "devops": ["kubernetes", "terraform", "aws", "docker", "linux"],
    "security": ["security", "linux", "python", "aws"],
    "marketing": ["seo", "content marketing", "google analytics", "crm"],
    "sales": ["salesforce", "crm", "negotiation", "lead generation"],
}
CITIES = ["milano", "roma", "torino", "bologna", "firenze"]
MODES = ["on-site", "hybrid", "remote"]

# Mirrors 0004_business_demo_seed.sql. Kept compact: the benchmark only needs
# the fields used by the pipeline.
SEED_CANDIDATES = [
    (
        "11111111-1111-4111-8111-111111111111",
        ["software", "devops"],
        ["python", "fastapi", "postgresql", "docker", "kubernetes", "aws", "redis"],
        ["italian", "english"],
        ["milano", "italia"],
        ["hybrid", "remote"],
        4,
        7.5,
        "2026-11-14T12:00:00Z",
    ),
    (
        "22222222-2222-4222-8222-222222222222",
        ["software", "design"],
        ["typescript", "react", "next.js", "css", "tailwind", "accessibility", "figma"],
        ["italian", "english"],
        ["torino", "italia"],
        ["hybrid", "remote"],
        3,
        4.0,
        "2026-11-15T12:00:00Z",
    ),
    (
        "33333333-3333-4333-8333-333333333333",
        ["data", "product"],
        ["sql", "python", "pandas", "tableau", "power bi", "excel", "google analytics"],
        ["italian", "english"],
        ["roma", "italia"],
        ["on-site", "hybrid"],
        3,
        5.0,
        "2026-11-11T12:00:00Z",
    ),
    (
        "44444444-4444-4444-8444-444444444444",
        ["data", "software"],
        ["python", "pytorch", "tensorflow", "machine learning", "docker", "aws"],
        ["english", "italian"],
        ["milano", "italia"],
        ["remote"],
        4,
        6.0,
        "2026-11-13T12:00:00Z",
    ),
    (
        "55555555-5555-4555-8555-555555555555",
        ["design", "product"],
        ["figma", "sketch", "ux", "ui", "accessibility", "copywriting"],
        ["italian", "english"],
        ["bologna", "italia"],
        ["hybrid", "remote"],
        4,
        8.0,
        "2026-11-08T12:00:00Z",
    ),
    (
        "66666666-6666-4666-8666-666666666666",
        ["devops", "software"],
        ["terraform", "aws", "kubernetes", "docker", "linux", "python", "git"],
        ["italian", "english"],
        ["milano", "italia"],
        ["remote", "hybrid"],
        4,
        7.0,
        "2026-11-05T12:00:00Z",
    ),
    (
        "77777777-7777-4777-8777-777777777777",
        ["security", "devops"],
        ["linux", "python", "security", "aws", "git", "docker"],
        ["italian", "english"],
        ["roma", "italia"],
        ["on-site", "hybrid"],
        3,
        4.5,
        "2026-11-01T12:00:00Z",
    ),
    (
        "88888888-8888-4888-8888-888888888888",
        ["marketing", "sales"],
        ["seo", "google analytics", "content marketing", "email marketing", "copywriting", "crm"],
        ["italian", "english"],
        ["firenze", "italia"],
        ["hybrid", "remote"],
        3,
        5.5,
        "2026-11-12T12:00:00Z",
    ),
    (
        "99999999-9999-4999-8999-999999999999",
        ["sales", "marketing"],
        ["salesforce", "crm", "negotiation", "lead generation", "italian", "english"],
        ["italian", "english"],
        ["milano", "italia"],
        ["hybrid", "on-site"],
        4,
        6.0,
        "2026-10-27T12:00:00Z",
    ),
    (
        "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        ["hr", "operations"],
        ["recruiting", "payroll", "project management", "jira", "excel", "italian"],
        ["italian", "english"],
        ["torino", "italia"],
        ["hybrid", "remote"],
        3,
        4.0,
        "2026-11-07T12:00:00Z",
    ),
    (
        "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
        ["finance", "operations"],
        ["financial modeling", "budgeting", "excel", "sql", "sap", "accounting"],
        ["italian", "english"],
        ["milano", "italia"],
        ["hybrid", "on-site"],
        3,
        5.0,
        "2026-10-22T12:00:00Z",
    ),
    (
        "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
        ["support", "sales"],
        ["customer success", "crm", "hubspot", "italian", "english", "project management"],
        ["italian", "english"],
        ["bologna", "italia"],
        ["remote", "hybrid"],
        2,
        3.0,
        "2026-10-12T12:00:00Z",
    ),
]


def seed_candidates() -> list[dict]:
    rows: list[dict] = []
    for (
        candidate_id,
        roles,
        skills,
        languages,
        locations,
        modes,
        seniority,
        years,
        active,
    ) in SEED_CANDIDATES:
        rows.append(
            {
                "id": candidate_id,
                "role_families": roles,
                "skills": skills,
                "languages": languages,
                "locations": locations,
                "work_modes": modes,
                "seniority_band": seniority,
                "years_experience": years,
                "last_active_at": active,
                "is_demo": True,
            }
        )
    return rows


def generate(count: int, seed: int = 7) -> list[dict]:
    random.seed(seed)
    rows = []
    for index in range(count):
        role = random.choice(ROLES)
        skills = set(random.sample(SKILLS[role], k=min(4, len(SKILLS[role]))))
        if random.random() < 0.35:
            extra_role = random.choice(ROLES)
            skills.update(random.sample(SKILLS[extra_role], k=2))
        rows.append(
            {
                "id": f"00000000-0000-4000-8000-{index:012d}",
                "role_families": [role],
                "skills": sorted(skills),
                "languages": random.sample(["italian", "english", "french", "german"], k=2),
                "locations": [random.choice(CITIES)],
                "work_modes": random.sample(MODES, k=random.choice([1, 2])),
                "seniority_band": random.randint(1, 5),
                "years_experience": random.choice([0, 1, 2, 3, 4, 5, 6, 8, 10]),
                "last_active_at": (
                    f"2026-{random.randint(1, 11):02d}-{random.randint(1, 28):02d}T12:00:00Z"
                ),
                "is_demo": True,
            }
        )
    return rows


def indexed_prefilter(rows: list[dict], req: JobRequirements) -> list[dict]:
    """Mirror of the SQL predicate order, used only for this local benchmark."""
    roles = set(req.role_families)
    skills = set(req.must_have_skills)
    languages = set(req.languages)
    locations = set(req.locations)
    modes = set(req.work_modes)
    result = []
    for row in rows:
        if roles and not (roles & set(row["role_families"])):
            continue
        if skills and not (skills & set(row["skills"])):
            continue
        if languages and not (languages & set(row["languages"])):
            continue
        if modes and not (modes & set(row["work_modes"])):
            continue
        if not (req.seniority_min <= row["seniority_band"] <= req.seniority_max):
            continue
        if row["years_experience"] < req.min_years:
            continue
        if locations and not (
            locations & set(row["locations"]) or (req.remote_ok and "remote" in row["work_modes"])
        ):
            continue
        result.append(row)
    return result


def explain(database_url: str) -> None:
    try:
        import psycopg
    except ImportError:
        print(
            "EXPLAIN non eseguito: installa psycopg (`uv sync --extra migrate`) "
            "e passa --explain con DATABASE_URL."
        )
        return
    sql = """
explain (analyze, buffers)
select c.id
from public.candidate_search_profiles c
where c.recruiter_visible
  and c.role_families && array['software']
  and c.skills && array['python','postgresql']
  and c.languages && array['italian']
  and c.seniority_band between 3 and 5
  and c.years_experience >= 3
  and c.work_modes && array['hybrid','remote']
order by
  ts_rank_cd(c.search_tsv, websearch_to_tsquery('simple', 'python backend')) desc,
  c.last_active_at desc nulls last
limit 400;
"""
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql)
            for row in cursor.fetchall():
                print(row[0])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidates", type=int, default=10_000)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument(
        "--seed-only",
        action="store_true",
        help="Use the 12 synthetic rows from the demo seed instead of 10k rows.",
    )
    parser.add_argument("--explain", action="store_true")
    parser.add_argument("--database-url", default="")
    args = parser.parse_args()

    requirements = JobRequirements(
        role_families=["software"],
        must_have_skills=["python", "postgresql"],
        languages=["italian"],
        locations=["milano"],
        work_modes=["hybrid", "remote"],
        seniority_min=3,
        seniority_max=5,
        min_years=3,
        remote_ok=True,
        query="python backend postgresql",
    )
    candidates = seed_candidates() if args.seed_only else generate(args.candidates)
    dataset = "0004_business_demo_seed.sql" if args.seed_only else "synthetic-10k"

    started = time.perf_counter()
    prefiltered = indexed_prefilter(candidates, requirements)
    prefilter_ms = (time.perf_counter() - started) * 1000

    started = time.perf_counter()
    hard_filtered = [row for row in prefiltered if passes_hard_constraints(requirements, row)]
    hard_filter_ms = (time.perf_counter() - started) * 1000

    started = time.perf_counter()
    ranked, counts = rank_candidates(requirements, hard_filtered, limit=args.limit)
    scoring_ms = (time.perf_counter() - started) * 1000

    print(
        json.dumps(
            {
                "dataset": dataset,
                "candidates": len(candidates),
                "stages": {
                    "indexed_prefilter": len(prefiltered),
                    "hard_constraints": len(hard_filtered),
                    "scored": counts["scored"],
                    "returned": len(ranked),
                },
                "timings_ms": {
                    "indexed_prefilter": round(prefilter_ms, 2),
                    "hard_constraints": round(hard_filter_ms, 2),
                    "scoring_and_ranking": round(scoring_ms, 2),
                    "total_pipeline": round(prefilter_ms + hard_filter_ms + scoring_ms, 2),
                },
                "reduction_ratio": round(1 - len(prefiltered) / max(len(candidates), 1), 4),
                "top_score": ranked[0]["score"] if ranked else None,
                "note": (
                    "Benchmark Python deterministico: il prefilter riproduce i "
                    "predicati SQL. Non sostituisce EXPLAIN ANALYZE su PostgreSQL."
                ),
            },
            indent=2,
        )
    )
    if args.explain:
        if not args.database_url:
            print("EXPLAIN non eseguito: manca --database-url.")
        else:
            explain(args.database_url)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
