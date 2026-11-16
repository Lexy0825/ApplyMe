"""Salary estimates derived from listings already stored in ``jobs``.

No external source and no LLM: the estimate is the median of the midpoints of
*similar* listings that do declare a salary. Similarity is tiered, from strict
to broad, and each tier carries a different confidence weight:

    role + city  → role only → company only → whole catalogue

The range is the observed spread of the peer midpoints (interquartile with at
least four peers, a single point below that). When no peer with a comparable
currency/period exists, nothing is written: a missing estimate is better than an
invented one.

Rows are keyed deterministically per job (``salary|job:<uuid>|v1``), so
re-running a search updates the same row instead of appending a duplicate.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from statistics import median, quantiles
from typing import Any

from app.core.time import to_iso

ATTRIBUTE = "salary"
ALGORITHM_VERSION = "v1"
ESTIMATE_TTL_DAYS = 30
MIN_SAMPLE = 1
MAX_CONFIDENCE = 0.75
PROVENANCE_SOURCE = "peer_listings"
SUPPORTED_PERIODS = frozenset({"year", "month", "day", "hour"})

# Words that do not identify a role: dropping them lets "Senior Data Engineer"
# and "Data Engineer" fall into the same segment instead of never matching.
_TITLE_NOISE = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "job",
        "jobs",
        "position",
        "role",
        "wanted",
        "urgent",
        "hiring",
        "junior",
        "senior",
        "lead",
        "staff",
        "principal",
        "chief",
        "head",
        "intern",
        "trainee",
        "remote",
        "hybrid",
        "onsite",
        "full",
        "part",
        "time",
        "contract",
        "freelance",
        "minijob",
        "working",
        "student",
    }
)

_TOKEN_RE = re.compile(r"[a-z0-9+#.]{3,}")


@dataclass(frozen=True, slots=True)
class Tier:
    """One similarity level, with the confidence it is worth."""

    key: str
    method: str
    weight: float


TIERS: tuple[Tier, ...] = (
    Tier("role_city", "peer_median_role_city", 1.0),
    Tier("role", "peer_median_role", 0.85),
    Tier("company", "peer_median_company", 0.8),
    Tier("market", "peer_median_market", 0.6),
)


@dataclass(slots=True)
class EstimateReport:
    """What one estimation pass produced, for logs and the run timeline."""

    rows: list[dict[str, Any]] = field(default_factory=list)
    targets: int = 0
    declared: int = 0
    skipped: int = 0
    warnings: list[str] = field(default_factory=list)
    methods: dict[str, int] = field(default_factory=dict)

    @property
    def created(self) -> int:
        return len(self.rows)


def normalize(value: str | None) -> str:
    """Lower-case, accent-free, whitespace-collapsed text."""
    if not value:
        return ""
    decomposed = unicodedata.normalize("NFKD", value)
    stripped = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", stripped).strip().lower()


def role_tokens(title: str | None) -> frozenset[str]:
    words = _TOKEN_RE.findall(normalize(title))
    tokens = {word for word in words if word not in _TITLE_NOISE and not word.isdigit()}
    return frozenset(tokens)


def role_matches(target: frozenset[str], peer: frozenset[str]) -> bool:
    """Cheap token overlap: half of the smaller title must be shared."""
    if not target or not peer:
        return False
    shared = len(target & peer)
    return shared >= 1 and shared / min(len(target), len(peer)) >= 0.5


def city_key(location: str | None) -> str:
    """First location segment, e.g. 'Berlin, Berlin; Munchen' → 'berlin'."""
    text = normalize(location)
    if not text:
        return ""
    return re.split(r"[,;/|]", text)[0].strip()


def company_key(company: str | None) -> str:
    return normalize(company)


def states_salary(row: dict[str, Any]) -> bool:
    """True when the listing itself states an amount, comparable or not."""
    return row.get("salary_min") is not None or row.get("salary_max") is not None


def declared_salary(row: dict[str, Any]) -> tuple[float, float, float, str, str] | None:
    """Return ``(min, max, midpoint, currency, period)`` when the row states one.

    Both currency and period must be known: comparing EUR/year with USD/hour by
    guessing an exchange rate would fabricate the number everyone reads.
    """
    low = row.get("salary_min")
    high = row.get("salary_max")
    if low is None and high is None:
        return None
    try:
        low_value = float(low) if low is not None else float(high)
        high_value = float(high) if high is not None else float(low)
    except (TypeError, ValueError):
        return None
    currency = (row.get("salary_currency") or "").strip().upper()
    period = (row.get("salary_period") or "").strip().lower()
    if not currency or period not in SUPPORTED_PERIODS:
        return None
    if low_value <= 0 or high_value <= 0:
        return None
    low_value, high_value = min(low_value, high_value), max(low_value, high_value)
    return low_value, high_value, (low_value + high_value) / 2, currency, period


def confidence_for(sample_size: int, weight: float) -> float:
    """Confidence grows with the sample, never above the tier's ceiling."""
    if sample_size <= 0:
        return 0.0
    base = {1: 0.2, 2: 0.3, 3: 0.4}.get(sample_size)
    if base is None:
        base = min(0.4 + 0.05 * (sample_size - 3), 0.7)
    return round(min(MAX_CONFIDENCE, max(0.1, base * weight)), 2)


def _dominant_pair(
    peers: list[tuple[float, float, float, str, str]],
) -> tuple[list[float], str, str] | None:
    """Pick the most common (currency, period) and keep only those peers."""
    if not peers:
        return None
    counts = Counter((peer[3], peer[4]) for peer in peers)
    (currency, period), _ = counts.most_common(1)[0]
    points = [peer[2] for peer in peers if (peer[3], peer[4]) == (currency, period)]
    if len(points) < MIN_SAMPLE:
        return None
    return points, currency, period


def _select_peers(
    *,
    job: dict[str, Any],
    tier: Tier,
    peers: list[dict[str, Any]],
    job_id: str,
) -> tuple[list[float], str, str] | None:
    target_role = role_tokens(job.get("title"))
    target_city = city_key(job.get("location"))
    target_company = company_key(job.get("company"))

    candidates: list[tuple[float, float, float, str, str]] = []
    for peer in peers:
        if str(peer.get("id")) == job_id:
            continue
        salary = declared_salary(peer)
        if salary is None:
            continue
        if tier.key in {"role_city", "role"}:
            if not role_matches(target_role, role_tokens(peer.get("title"))):
                continue
        if tier.key == "role_city":
            peer_city = city_key(peer.get("location"))
            if not target_city or peer_city != target_city:
                continue
        if tier.key == "company":
            if not target_company or company_key(peer.get("company")) != target_company:
                continue
        candidates.append(salary)
    return _dominant_pair(candidates)


def build_row(
    *,
    job: dict[str, Any],
    points: list[float],
    currency: str,
    period: str,
    tier: Tier,
    now: datetime,
) -> dict[str, Any]:
    job_id = str(job["id"])
    sample_size = len(points)
    point = round(median(points), 2)
    # A range only makes sense once the sample can describe a spread; with one
    # to three peers the two extremes would read as a market band, so the row
    # carries the median alone and relies on ``confidence``/``sample_size``.
    if sample_size >= 4:
        low, _, high = quantiles(points, n=4)
        low, high = round(low, 2), round(high, 2)
    else:
        low = high = point
    method = f"{tier.method}:{ALGORITHM_VERSION}"
    return {
        "cache_key": f"salary|job:{job_id}|{ALGORITHM_VERSION}",
        "attribute": ATTRIBUTE,
        "job_id": job_id,
        "company": job.get("company"),
        "role_title": job.get("title"),
        "location": job.get("location"),
        "value_min": low,
        "value_max": high,
        "value_point": point,
        "currency": currency,
        "period": period,
        "provenance": PROVENANCE_SOURCE,
        "source_url": None,
        "confidence": confidence_for(sample_size, tier.weight),
        "method": method,
        "sample_size": sample_size,
        "collected_at": to_iso(now),
        "expires_at": to_iso(now + timedelta(days=ESTIMATE_TTL_DAYS)),
    }


def estimate_salaries(
    *,
    jobs: list[dict[str, Any]],
    peers: list[dict[str, Any]],
    now: datetime,
) -> EstimateReport:
    """Estimate a salary for every ``jobs`` row that does not state one."""
    report = EstimateReport(targets=len(jobs))
    for job in jobs:
        job_id = str(job.get("id") or "")
        if not job_id:
            continue
        if states_salary(job):
            report.declared += 1
            continue
        chosen: tuple[Tier, list[float], str, str] | None = None
        for tier in TIERS:
            selected = _select_peers(job=job, tier=tier, peers=peers, job_id=job_id)
            if selected is not None:
                points, currency, period = selected
                chosen = (tier, points, currency, period)
                break
        if chosen is None:
            report.skipped += 1
            report.warnings.append(
                f"Nessuna stima per '{str(job.get('title'))[:60]}': campione insufficiente."
            )
            continue
        tier, points, currency, period = chosen
        row = build_row(
            job=job,
            points=points,
            currency=currency,
            period=period,
            tier=tier,
            now=now,
        )
        report.rows.append(row)
        report.methods[tier.method] = report.methods.get(tier.method, 0) + 1
    return report
