"""Job sources: fixture normalisation, filtering, retry policy, salary parsing."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest
from helpers import install_fake_httpx, json_response, load_fixture

from app.sources.arbeitnow import ArbeitnowSource
from app.sources.base import RateLimiter, SearchQuery, SourceUnavailable
from app.sources.normalize import dedup_key, listing_to_row, parse_salary
from app.sources.remotive import RemotiveSource


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """No real waiting: rate limiter and retry sleeps are neutralised."""
    monkeypatch.setattr(RateLimiter, "acquire", lambda self: None)
    monkeypatch.setattr("time.sleep", lambda *_args, **_kwargs: None)


def arbeitnow_handler(attempts: list[int] | None = None):
    def handler(request: httpx.Request) -> httpx.Response:
        if attempts is not None:
            attempts.append(1)
        page = request.url.params.get("page")
        if page in (None, "1"):
            return json_response(load_fixture("arbeitnow_page1.json"))
        return json_response({"data": []})

    return handler


def test_arbeitnow_normalises_the_fixture(monkeypatch):
    install_fake_httpx(monkeypatch, arbeitnow_handler())

    listings = ArbeitnowSource().search(SearchQuery(keywords="designer", limit=10))

    assert len(listings) == 1, "the untitled row must be dropped, not stored"
    job = listings[0]
    assert job.source_id == "arbeitnow"
    assert job.external_id == "senior-product-designer-aurora"
    assert job.title == "Senior Product Designer"
    assert job.company == "Aurora Labs"
    assert job.location == "Berlin"
    assert job.remote is True
    assert job.url.endswith("aurora-designer")
    assert job.salary_min == 65_000
    assert job.salary_max == 80_000
    assert job.salary_currency == "EUR"
    assert job.salary_period == "year"
    assert job.posted_at == datetime.fromtimestamp(1762500000, tz=UTC)
    assert job.verified is True


def test_arbeitnow_rows_are_valid_storage_records(monkeypatch):
    install_fake_httpx(monkeypatch, arbeitnow_handler())

    job = ArbeitnowSource().search(SearchQuery(keywords="designer", limit=10))[0]
    row = listing_to_row(job)

    assert row["title"] == "Senior Product Designer"
    assert row["salary_is_estimate"] is False, "a stated salary is never an estimate"
    assert row["posted_at"].endswith("Z")
    assert len(row["dedup_key"]) == 64
    assert row["is_active"] is True


def test_arbeitnow_filters_by_keyword_location_and_limit(monkeypatch):
    install_fake_httpx(monkeypatch, arbeitnow_handler())
    source = ArbeitnowSource()

    assert len(source.search(SearchQuery(keywords="python", limit=10))) == 1
    assert len(source.search(SearchQuery(keywords="", location="Berlin", limit=10))) == 1
    assert len(source.search(SearchQuery(keywords="", location="Paris", limit=10))) == 0
    assert len(source.search(SearchQuery(keywords="", limit=1))) == 1


def test_arbeitnow_server_error_is_retried(monkeypatch):
    attempts: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(1)
        return httpx.Response(503, content=b"down")

    install_fake_httpx(monkeypatch, handler)

    with pytest.raises(SourceUnavailable) as info:
        ArbeitnowSource().search(SearchQuery(keywords="", limit=5))

    assert info.value.transient is True
    assert len(attempts) == 3


def test_source_client_error_is_not_retried(monkeypatch):
    attempts: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(1)
        return httpx.Response(403, content=b"forbidden")

    install_fake_httpx(monkeypatch, handler)

    with pytest.raises(SourceUnavailable) as info:
        ArbeitnowSource().search(SearchQuery(keywords="", limit=5))

    assert info.value.transient is False
    assert len(attempts) == 1


def test_remotive_normalises_the_fixture(monkeypatch):
    payload = load_fixture("remotive_jobs.json")
    install_fake_httpx(monkeypatch, lambda request: json_response(payload))

    listings = RemotiveSource().search(SearchQuery(keywords="designer", limit=5))

    assert len(listings) == 1
    job = listings[0]
    assert job.source_id == "remotive"
    assert job.external_id == "1901234"
    assert job.title == "Product Designer"
    assert job.company == "Helios"
    assert job.location == "Europe"
    assert job.remote is True
    assert job.posted_at == datetime(2026, 11, 10, 8, 0, tzinfo=UTC)
    assert job.salary_min == 90_000
    assert job.salary_max == 110_000
    assert job.salary_currency == "USD"


def test_remotive_respects_the_limit(monkeypatch):
    install_fake_httpx(
        monkeypatch, lambda request: json_response(load_fixture("remotive_jobs.json"))
    )
    assert len(RemotiveSource().search(SearchQuery(keywords="", limit=1))) == 1


def test_remotive_server_error_is_retried(monkeypatch):
    attempts: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(1)
        return httpx.Response(500, content=b"boom")

    install_fake_httpx(monkeypatch, handler)

    with pytest.raises(SourceUnavailable) as info:
        RemotiveSource().search(SearchQuery(keywords="", limit=1))

    assert info.value.transient is True
    assert len(attempts) == 3


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("65.000 - 80.000 EUR", (65_000, 80_000, "EUR", "year")),
        ("€45k", (45_000, None, "EUR", "year")),
        ("$120,000 per year", (120_000, None, "USD", "year")),
        ("25 EUR / hour", (25, None, "EUR", "hour")),
        ("3000 EUR per month", (3_000, None, "EUR", "month")),
        ("$3.5k–$5k/month", (3_500, 5_000, "USD", "month")),
        ("$35,3k- $52k", (35_300, 52_000, "USD", "year")),
        (None, (None, None, None, None)),
        ("", (None, None, None, None)),
    ],
)
def test_salary_parsing(text, expected):
    parsed = parse_salary(text)
    assert (
        parsed["salary_min"],
        parsed["salary_max"],
        parsed["salary_currency"],
        parsed["salary_period"],
    ) == expected


def test_dedup_key_is_stable_and_discriminating(monkeypatch):
    install_fake_httpx(monkeypatch, arbeitnow_handler())
    job = ArbeitnowSource().search(SearchQuery(keywords="designer", limit=10))[0]

    original = dedup_key(job)
    assert original == dedup_key(job), "the same listing must hash the same way"

    job.location = "Hamburg"
    assert dedup_key(job) != original, "a different location is a different opening"
