"""Job search agent: fan out to enabled sources, normalise, deduplicate, store."""

from __future__ import annotations

import re
import time
from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any

from app.agents.base import AgentContext, AgentError, AgentResult
from app.sources.base import RawListing, SearchQuery

_SENIOR_WORDS = re.compile(r"\b(senior|sr|lead|principal|staff|head|manager|director)\b", re.I)
_JUNIOR_WORDS = re.compile(r"\b(junior|jr|intern|internship|stage|trainee)\b", re.I)
_JOB_TYPE_ALIASES = {
    "full time": "full-time",
    "fulltime": "full-time",
    "permanent": "full-time",
    "permanent employment": "full-time",
    "unbefristet": "full-time",
    "part time": "part-time",
    "parttime": "part-time",
    "working student": "part-time",
    "werkstudent": "part-time",
    "studentische hilfskraft": "part-time",
    "hilfstätigkeit / student": "part-time",
    "minijob": "part-time",
    "mini job": "part-time",
    "contract": "contract",
    "contractor": "contract",
    "freelance": "contract",
    "internship": "internship",
    "intern": "internship",
    "stage": "internship",
    "trainee": "internship",
    "ausbildung": "internship",
    "apprenticeship": "internship",
    "temporary": "temporary",
    "fixed term": "temporary",
    "befristet": "temporary",
}


def _listing_text(listing: RawListing) -> str:
    return " ".join(
        str(part or "")
        for part in (listing.title, listing.company, listing.description, listing.location)
    ).lower()


def _interleave_sources(listings: list[RawListing]) -> list[RawListing]:
    """Keep every source represented before the result limit truncates one."""
    buckets: dict[str, list[RawListing]] = {}
    for listing in listings:
        buckets.setdefault(listing.source_id, []).append(listing)
    positions = {source_id: 0 for source_id in buckets}
    mixed: list[RawListing] = []
    while True:
        added = False
        for source_id, bucket in buckets.items():
            position = positions[source_id]
            if position < len(bucket):
                mixed.append(bucket[position])
                positions[source_id] = position + 1
                added = True
        if not added:
            return mixed


def _annual_salary(listing: RawListing) -> tuple[float | None, str | None]:
    value = listing.salary_max or listing.salary_min
    if value is None:
        return None, listing.salary_currency
    period = (listing.salary_period or "year").lower()
    if period == "month":
        value *= 12
    elif period == "day":
        value *= 260
    elif period == "hour":
        value *= 2080
    return value, listing.salary_currency


def _normalise_job_type(value: Any) -> str:
    return re.sub(r"[_-]+", " ", str(value or "").strip().lower())


def _inferred_job_types(listing: RawListing) -> set[str]:
    """Contract types from structured source fields only when available.

    Scanning the whole description is unsafe: words such as "international"
    contain "intern", and boilerplate often mentions several contract terms.
    That made contract filters look applied while almost every listing passed.
    """
    raw = listing.raw if isinstance(listing.raw, dict) else {}
    values: list[str] = []
    has_type_field = False
    for key in ("job_type", "employment_type", "type", "job_types"):
        value = raw.get(key)
        if isinstance(value, str) and value.strip():
            has_type_field = True
            values.append(value)
        elif isinstance(value, list) and value:
            has_type_field = True
            values.extend(str(item) for item in value if str(item).strip())

    if not has_type_field:
        # Do not infer from prose: "final contract closing" is not a contract
        # role. Unknown contract type stays visible rather than being dropped.
        return set()
    return {
        mapped
        for value in values
        if (mapped := _JOB_TYPE_ALIASES.get(_normalise_job_type(value)))
    }


def _seniority_matches(title: str, requested: str) -> bool:
    requested = requested.lower().strip()
    if not requested:
        return True
    has_senior = bool(_SENIOR_WORDS.search(title))
    has_junior = bool(_JUNIOR_WORDS.search(title))
    if requested in {"internship", "intern"}:
        return has_junior and not has_senior
    if requested == "junior":
        return not has_senior
    if requested == "mid":
        return not re.search(r"\b(principal|staff|head|director)\b", title, re.I)
    if requested == "senior":
        return has_senior
    if requested == "lead":
        return bool(re.search(r"\b(lead|principal|staff|head|manager|director)\b", title, re.I))
    return True


def _work_mode_matches(listing: RawListing, work_modes: list[str]) -> bool:
    if not work_modes:
        return True
    if listing.remote:
        return "remote" in work_modes
    # A source that only exposes a boolean cannot distinguish on-site from
    # hybrid; both labels are accepted for a non-remote listing.
    return "on-site" in work_modes or "hybrid" in work_modes


# Perché un annuncio è stato scartato, con un id stabile. Le etichette sono
# nella UI: il backend non deve tradurre.
FILTER_KEYS = (
    "keywords",
    "work_modes",
    "remote",
    "company",
    "exclude_companies",
    "exclude_keywords",
    "skills",
    "seniority",
    "job_types",
    "salary",
    "posted",
)


def filter_failures(listing: RawListing, filters: dict[str, Any]) -> list[str]:
    """Apply filters that the public sources cannot express in their API.

    Unknown values are kept rather than hidden: a listing without a stated
    salary or contract type should not disappear just because a user set that
    filter. The UI explains which filters are approximate.

    Returns the ids of the criteria that rejected the listing, so a search with
    no results can say which filter is cutting instead of only "nessun
    annuncio".
    """
    text = _listing_text(listing)
    title = listing.title or ""
    failures: list[str] = []

    keywords = str(filters.get("keywords") or "").strip().lower()
    # Remotive's free-text API also returns loosely related jobs. Enforce the
    # stored query for every source instead of trusting the source.
    if keywords and keywords not in text:
        failures.append("keywords")
    if not _work_mode_matches(listing, [str(item) for item in filters.get("work_modes") or []]):
        failures.append("work_modes")
    if filters.get("remote") is True and not listing.remote:
        failures.append("remote")
    if filters.get("remote") is False and listing.remote:
        failures.append("remote")

    company = str(filters.get("company") or "").strip().lower()
    if company and company not in str(listing.company or "").lower():
        failures.append("company")
    if any(
        str(excluded).strip().lower() in str(listing.company or "").lower()
        for excluded in filters.get("exclude_companies") or []
    ):
        failures.append("exclude_companies")
    if any(
        str(excluded).strip().lower() in text for excluded in filters.get("exclude_keywords") or []
    ):
        failures.append("exclude_keywords")

    skills = [
        str(skill).strip().lower() for skill in filters.get("skills") or [] if str(skill).strip()
    ]
    if skills and not any(skill in text for skill in skills):
        failures.append("skills")

    seniority = str(filters.get("seniority") or "").strip().lower()
    if seniority and not _seniority_matches(title, seniority):
        failures.append("seniority")

    requested_types = {str(item).lower() for item in filters.get("job_types") or []}
    if requested_types:
        inferred = _inferred_job_types(listing)
        if inferred and not (requested_types & inferred):
            failures.append("job_types")

    minimum = filters.get("salary_min")
    target_currency = str(filters.get("salary_currency") or "EUR").upper()
    if minimum is not None:
        annual, currency = _annual_salary(listing)
        if annual is not None and (currency or target_currency).upper() == target_currency:
            if annual < float(minimum):
                failures.append("salary")

    days = filters.get("posted_within_days")
    if days and listing.posted_at:
        posted = listing.posted_at
        if posted.tzinfo is None:
            posted = posted.replace(tzinfo=UTC)
        if posted < datetime.now(UTC) - timedelta(days=int(days)):
            failures.append("posted")
    return failures


def matches_listing_filters(listing: RawListing, filters: dict[str, Any]) -> bool:
    """True quando l'annuncio supera tutti i filtri post-fetch."""
    return not filter_failures(listing, filters)


def broaden_keywords(keywords: str, listings: list[RawListing]) -> dict[str, Any] | None:
    """La parola della query che compare in più annunci.

    Serve quando la frase intera non trova nulla ("Product Designer" su fonti
    che intitolano "Designer"): invece di lasciare l'utente a indovinare si
    propone la parola con più riscontri, con il numero di annunci che la
    contengono.
    """
    words: list[str] = []
    for raw in re.split(r"[^\w]+", keywords):
        token = raw.lower()
        if len(token) >= 3 and not token.isdigit() and token not in words:
            words.append(token)
    if not words:
        return None
    # Il nome del ruolo è l'ultima parola ("Product Designer" → "designer"):
    # "product" compare in più titoli, ma porta a un altro lavoro.
    head = words[-1]
    titles = [(listing.title or "").lower() for listing in listings]
    if any(head in title for title in titles):
        return {"keyword": head, "matches": sum(1 for title in titles if head in title)}

    in_title = {token: sum(1 for title in titles if token in title) for token in words}
    titled = {token: count for token, count in in_title.items() if count > 0}
    pool = titled or {
        token: sum(1 for listing in listings if token in _listing_text(listing))
        for token in words
    }
    best = max(pool, key=lambda token: (pool[token], len(token)))
    if pool[best] == 0:
        return None
    return {"keyword": best, "matches": pool[best]}


def _source_warnings(reports: list[Any]) -> list[str]:
    """Una fonte spenta per chiave mancante non è un guasto: resta nel catalogo."""
    return [
        f"Fonte {report.source_id}: {report.error_code}."
        for report in reports
        if report.error_code and report.status in {"failed", "unavailable"}
    ]


class JobSearchAgent:
    name = "job_search"

    def run(self, ctx: AgentContext, payload: dict[str, Any]) -> AgentResult:
        started = time.perf_counter()
        if ctx.sources is None:
            raise AgentError("No job source is configured.", code="source_failed")

        filters = payload.get("filters") or {}
        keywords = str(filters.get("keywords") or "").strip()
        if not keywords:
            raise AgentError("A search needs at least one keyword.", code="invalid_input")

        limit = int(filters.get("limit") or ctx.settings.source_max_results)
        query = SearchQuery(
            keywords=keywords,
            location=filters.get("location"),
            remote=filters.get("remote"),
            # Fetch some extra rows so post-filters (salary, contract,
            # seniority, exclusions) can still return a useful page.
            limit=min(100, max(limit * 2, limit)),
            posted_within_days=filters.get("posted_within_days"),
        )
        # Una fonte proposta ma non abilitata in ``SOURCES_ENABLED`` non deve
        # far fallire il run: si usa ciò che il registry ha davvero.
        requested = [
            source for source in filters.get("sources") or [] if source in ctx.sources.ids()
        ]
        listings, reports = ctx.sources.search(
            query,
            source_ids=requested or None,
            timeout=ctx.settings.source_timeout_seconds,
        )
        # Una sola passata: si contano i motivi di scarto, così la UI può dire
        # quale filtro sta tagliando quando la ricerca torna vuota.
        considered_listings = list(listings)
        kept: list[RawListing] = []
        rejected: Counter[str] = Counter()
        for listing in considered_listings:
            failures = filter_failures(listing, filters)
            if failures:
                rejected.update(failures)
            else:
                kept.append(listing)
        considered = len(considered_listings)
        suggestion = (
            broaden_keywords(keywords, considered_listings) if rejected.get("keywords") else None
        )
        listings = _interleave_sources(kept)[:limit]

        stored = ctx.data.save_jobs(listings) if listings else []
        warnings = _source_warnings(reports)
        if any(listing.mode == "fixture" for listing in listings):
            warnings.append(
                "Alcuni annunci provengono da fonti demo (fixture): non sono annunci reali."
            )

        return AgentResult(
            agent=self.name,
            output={
                "found": len(listings),
                "stored": len(stored),
                "considered": considered,
                "filtered_out": {
                    "total": considered - len(kept),
                    "by_filter": dict(rejected),
                    "keyword_suggestion": suggestion,
                },
                "job_ids": [row.get("id") for row in stored],
                "sources": [report.model_dump(mode="json") for report in reports],
                "warnings": warnings,
            },
            confidence=1.0 if reports and all(r.status != "failed" for r in reports) else 0.6,
            warnings=warnings,
            is_mock=False,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
