"""Fonti italiane: mapping degli adapter e catalogo attivo per default."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx
import pytest
from helpers import install_fake_httpx, json_response

from app.agents.job_search import _source_warnings
from app.config import Settings
from app.models.jobs import SourceRunReport
from app.sources.adzuna import AdzunaSource
from app.sources.base import RateLimiter, SearchQuery
from app.sources.careerjet import CareerjetSource
from app.sources.inpa import InpaSource
from app.sources.jobicy import JobicySource
from app.sources.jooble import JoobleSource
from app.sources.registry import build_registry

ADZUNA_PAYLOAD = {
    "results": [
        {
            "id": "5123456",
            "title": "Product Designer",
            "company": {"display_name": "Satispay"},
            "location": {"display_name": "Milano, Lombardia"},
            "created": "2026-11-12T09:30:00Z",
            "redirect_url": "https://www.adzuna.it/details/5123456",
            "description": "Design di prodotto per i pagamenti.",
            "salary_min": 45000,
            "salary_max": 60000,
            "salary_is_predicted": "0",
        },
        {"id": "999", "title": "  ", "redirect_url": "https://www.adzuna.it/details/999"},
        {
            "id": "777",
            "title": "UX Researcher",
            "company": {"display_name": "Casavo"},
            "location": {"display_name": "Milano, Lombardia"},
            "created": "2026-11-11T08:00:00Z",
            "redirect_url": "https://www.adzuna.it/details/777",
            "salary_min": 38000,
            "salary_max": 42000,
            "salary_is_predicted": "1",
        },
    ]
}

JOOBLE_PAYLOAD = {
    "jobs": [
        {
            "id": 42,
            "title": "UX Designer",
            "company": "Bending Spoons",
            "location": "Milano",
            "link": "https://it.jooble.org/desc/42",
            "snippet": "Design di prodotto in un team internazionale.",
            "updated": "2026-11-10T08:00:00Z",
        },
        {"id": 43, "title": "", "link": "https://it.jooble.org/desc/43"},
    ]
}

CAREERJET_PAYLOAD = {
    "type": "JOBS",
    "jobs": [
        {
            "title": "Product Designer",
            "company": "Casavo",
            "locations": "Milano, Italia",
            "url": "https://www.careerjet.it/jobad/it123",
            "description": "Design system e prototipi.",
            "date": "12/11/2026",
        }
    ],
}

JOBICY_PAYLOAD = {
    "jobs": [
        {
            "id": 77,
            "url": "https://jobicy.com/jobs/77",
            "jobTitle": "Senior Product Designer",
            "companyName": "Doist",
            "jobGeo": "Italy",
            "jobExcerpt": "Prodotto remoto per team distribuiti&hellip; <b>full-time</b>.",
            "pubDate": "2026-11-13 08:00:00",
            "annualSalaryMin": "70000",
            "annualSalaryMax": "90000",
            "salaryCurrency": "EUR",
        }
    ]
}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """Nessuna attesa reale e nessuna rete: ogni adapter passa da httpx finto."""
    monkeypatch.setattr(RateLimiter, "acquire", lambda self: None)
    monkeypatch.setattr("time.sleep", lambda *_args, **_kwargs: None)


def test_adzuna_queries_the_italian_store(monkeypatch):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return json_response(ADZUNA_PAYLOAD)

    install_fake_httpx(monkeypatch, handler)
    source = AdzunaSource(app_id="id", app_key="key")

    listings = source.search(SearchQuery(keywords="product designer", location="Milano", limit=10))

    assert seen[0].url.path == "/v1/api/jobs/it/search/1"
    assert seen[0].url.params["what"] == "product designer"
    assert seen[0].url.params["where"] == "Milano"
    assert [job.title for job in listings] == ["Product Designer", "UX Researcher"]

    stated, predicted = listings
    assert stated.company == "Satispay"
    assert stated.location == "Milano, Lombardia"
    assert stated.salary_currency == "EUR"
    assert stated.salary_period == "year"
    assert stated.verified is True
    assert stated.posted_at == datetime(2026, 11, 12, 9, 30, tzinfo=UTC)
    # Un valore previsto non è uno stipendio dichiarato.
    assert predicted.salary_min is None
    assert predicted.verified is False


def test_adzuna_without_keys_is_disabled(monkeypatch):
    install_fake_httpx(monkeypatch, lambda request: json_response(ADZUNA_PAYLOAD))

    with pytest.raises(Exception) as excinfo:
        AdzunaSource().search(SearchQuery(keywords="designer"))

    assert getattr(excinfo.value, "code", None) == "source_disabled"


def test_jooble_uses_the_italian_portal(monkeypatch):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return json_response(JOOBLE_PAYLOAD)

    install_fake_httpx(monkeypatch, handler)

    listings = JoobleSource(api_key="key").search(
        SearchQuery(keywords="ux designer", location="Milano", limit=5)
    )

    assert seen[0].method == "POST"
    assert seen[0].url.host == "it.jooble.org"
    assert seen[0].url.path == "/api/key"
    assert listings[0].title == "UX Designer"
    assert listings[0].company == "Bending Spoons"
    assert listings[0].url == "https://it.jooble.org/desc/42"
    assert len(listings) == 1, "la riga senza titolo viene scartata"


def test_careerjet_reads_the_italian_locale(monkeypatch):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return json_response(CAREERJET_PAYLOAD)

    install_fake_httpx(monkeypatch, handler)

    listings = CareerjetSource(affid="aff").search(SearchQuery(keywords="designer", limit=5))

    assert seen[0].url.host == "public.api.careerjet.net"
    assert seen[0].url.params["locale_code"] == "it_IT"
    assert seen[0].url.params["affid"] == "aff"
    assert listings[0].location == "Milano, Italia"
    assert listings[0].posted_at == datetime(2026, 11, 12, tzinfo=UTC)


def test_jobicy_filters_on_italy_without_a_key(monkeypatch):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return json_response(JOBICY_PAYLOAD)

    install_fake_httpx(monkeypatch, handler)

    listings = JobicySource().search(SearchQuery(keywords="product designer", limit=5))

    assert seen[0].url.params["geo"] == "italy"
    assert listings[0].remote is True
    assert listings[0].company == "Doist"
    assert listings[0].salary_min == 70000
    assert listings[0].salary_period == "year"
    # Entità e tag non devono arrivare all'annuncio così come sono.
    assert listings[0].description == "Prodotto remoto per team distribuiti… full-time."


INPA_PAYLOAD = [
    {
        "id": 634,
        "date": "2026-11-20T09:23:56",
        "link": "https://www.inpa.gov.it/concorso-assistenti-informatici/",
        "title": {"rendered": "Concorso per 20 assistenti informatici"},
        "excerpt": {
            "rendered": "<p>Selezione pubblica per &hellip; profilo tecnico.</p>\n"
        },
    }
]

def test_inpa_reads_the_public_wordpress_feed(monkeypatch):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return json_response(INPA_PAYLOAD)

    install_fake_httpx(monkeypatch, handler)
    listings = InpaSource().search(SearchQuery(keywords="informatico", limit=5))

    assert seen[0].url.params["search"] == "informatico"
    assert seen[0].url.params["orderby"] == "date"
    assert listings[0].title == "Concorso per 20 assistenti informatici"
    assert listings[0].url == "https://www.inpa.gov.it/concorso-assistenti-informatici/"
    assert listings[0].description == "Selezione pubblica per … profilo tecnico."
    assert listings[0].posted_at is not None


def test_default_catalog_is_italian():
    settings = Settings(_env_file=None)
    registry = build_registry(settings)

    assert "arbeitnow" not in registry.ids(), "il portale tedesco resta spento"
    assert {"remotive", "adzuna", "jooble", "careerjet", "jobicy"} <= set(registry.ids())
    assert "inpa" in registry.ids()


def test_sources_without_keys_are_reported_as_disabled():
    registry = build_registry(Settings(_env_file=None))

    _, reports = registry.search(
        SearchQuery(keywords="designer", limit=5),
        source_ids=["adzuna", "jooble", "careerjet"],
    )

    assert {report.status for report in reports} == {"disabled"}
    assert {report.error_code for report in reports} == {"source_disabled"}


def test_disabled_sources_are_not_search_warnings():
    reports = [
        SourceRunReport(source_id="adzuna", status="disabled", error_code="source_disabled"),
        SourceRunReport(source_id="jobicy", status="live", listings=3),
        SourceRunReport(
            source_id="remotive", status="failed", error_code="source_unavailable"
        ),
    ]

    assert _source_warnings(reports) == ["Fonte remotive: source_unavailable."]


def test_jobicy_prefers_the_full_description_over_the_teaser(monkeypatch):
    payload = {
        "jobs": [
            {
                "id": 91,
                "url": "https://jobicy.com/jobs/91",
                "jobTitle": "Backend Software Engineer",
                "companyName": "Northflank",
                "jobGeo": "Europe",
                # Il teaser è ciò che il sito mostra nelle card: non contiene le
                # tecnologie, quindi da solo rende impossibile il match.
                "jobExcerpt": "Northflank is a cutting-edge cloud platform&hellip;",
                "jobDescription": "<p>You will use Python, PostgreSQL, Redis and Docker.</p>",
                "pubDate": "2026-11-20 08:00:00",
            }
        ]
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return json_response(payload)

    install_fake_httpx(monkeypatch, handler)

    listings = JobicySource().search(SearchQuery(keywords="backend", limit=1))

    assert "Python, PostgreSQL, Redis and Docker" in listings[0].description
    assert "cutting-edge" not in listings[0].description


def test_inpa_prefers_the_full_bando_over_the_excerpt(monkeypatch):
    payload = [
        {
            "id": 700,
            "date": "2026-11-21T10:00:00",
            "link": "https://www.inpa.gov.it/concorso-backend/",
            "title": {"rendered": "Concorso per specialisti backend"},
            "excerpt": {"rendered": "<p>Selezione pubblica &hellip;</p>"},
            "content": {
                "rendered": "<p>Requisiti: Python, SQL e gestione documentale.</p>"
            },
        }
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        return json_response(payload)

    install_fake_httpx(monkeypatch, handler)
    listings = InpaSource().search(SearchQuery(keywords="backend", limit=1))

    assert "Requisiti: Python, SQL" in listings[0].description
