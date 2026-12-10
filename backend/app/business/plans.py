"""Plan catalogue for ApplyMe for Business.

The published listino and this module say the same thing: a plan is a set of
caps, never "unlimited". The database row (``business_entitlements``) is what
the service enforces; this module is what an admin uses to create or change
that row, so a typo in one cap cannot silently raise someone's limits.

Legacy ids (``pilot``, ``growth``, ``agency``, ``campus``) stay valid because
existing accounts and demo seeds still use them.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class PlanCaps:
    """Caps for one plan. ``max_candidates_per_run`` is capped at 500 by SQL."""

    plan: str
    max_active_jobs: int
    max_users: int
    max_match_runs_month: int
    max_contacts_month: int
    max_candidates_per_run: int
    max_tailorings_month: int = 0
    overage_contact_cents: int = 0


PLANS: dict[str, PlanCaps] = {
    # Trial: one open position and a handful of runs, enough to evaluate.
    "pilot": PlanCaps("pilot", 1, 1, 5, 3, 100),
    # Published listino.
    "starter": PlanCaps("starter", 3, 2, 20, 40, 50),
    "professional": PlanCaps("professional", 10, 5, 60, 150, 100),
    "business": PlanCaps("business", 25, 15, 120, 400, 250),
    "enterprise": PlanCaps("enterprise", 100, 50, 1000, 2000, 500),
    # Legacy ids kept for rows written before the current listino.
    "growth": PlanCaps("growth", 20, 10, 60, 150, 100, 20),
    "agency": PlanCaps("agency", 40, 25, 200, 600, 250, 40),
    "campus": PlanCaps("campus", 10, 10, 40, 100, 100, 10),
}

DEFAULT_PLAN = "pilot"
MAX_CANDIDATES_PER_RUN = 500


def caps_for(plan: str) -> PlanCaps:
    """Return the caps for ``plan``; unknown ids are a client error, not a default."""
    key = (plan or "").strip().lower()
    caps = PLANS.get(key)
    if caps is None:
        raise ValueError(f"unknown_plan:{plan}")
    return caps


def entitlement_values(plan: str, *, status: str = "active") -> dict[str, Any]:
    """Column values for ``business_entitlements`` for one plan."""
    caps = caps_for(plan)
    values = asdict(caps)
    values["max_candidates_per_run"] = max(
        1, min(int(values["max_candidates_per_run"]), MAX_CANDIDATES_PER_RUN)
    )
    values["status"] = status
    return values


def plan_names() -> list[str]:
    return sorted(PLANS)
