"""Business demo requests: consent, agency authorisation and rate limits."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from helpers import FakeSupabase

from app.config import get_settings
from app.db.supabase import SupabaseGateway
from app.main import create_app


@pytest.fixture()
def leads_env(monkeypatch):
    fake_db = FakeSupabase()
    original_init = SupabaseGateway.__init__

    def patched_init(self, settings):
        original_init(self, settings)
        self._fake = fake_db

    monkeypatch.setattr(SupabaseGateway, "__init__", patched_init)
    monkeypatch.setattr(SupabaseGateway, "service", lambda self: self._fake)

    clients: list[TestClient] = []

    def _make(**env: str) -> TestClient:
        values = {
            "APP_ENV": "test",
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_ANON_KEY": "anon-key",
            "SUPABASE_SERVICE_ROLE_KEY": "service-role-key",
            "SOURCES_ENABLED": "",
        }
        values.update(env)
        for key, value in values.items():
            monkeypatch.setenv(key, value)
        get_settings.cache_clear()
        client = TestClient(create_app(), raise_server_exceptions=False)
        client.fake_db = fake_db  # type: ignore[attr-defined]
        clients.append(client)
        return client

    _make.db = fake_db  # type: ignore[attr-defined]
    yield _make
    for client in clients:
        client.close()
    get_settings.cache_clear()


def _payload(**overrides):
    return {
        "organization": "Università di Bologna",
        "organization_type": "university",
        "role": "Career service",
        "email": "career@example.com",
        "users_count": 400,
        "message": "Vorremmo una demo per i nostri studenti.",
        "consent": True,
        **overrides,
    }


def test_a_lead_is_public_and_returns_204(leads_env) -> None:
    client = leads_env()

    response = client.post("/v1/business/leads", json=_payload())

    assert response.status_code == 204, response.text
    assert response.content == b""


def test_the_stored_row_is_the_minimum_data_set(leads_env) -> None:
    client = leads_env()

    client.post("/v1/business/leads", json=_payload())

    row = leads_env.db.tables["business_leads"][0]
    assert row["organization"] == "Università di Bologna"
    assert row["organization_type"] == "university"
    assert row["email"] == "career@example.com"
    assert row["users_count"] == 400
    assert row["consent"] is True
    assert row["authorization_number"] is None


def test_consent_is_mandatory(leads_env) -> None:
    client = leads_env()

    response = client.post("/v1/business/leads", json=_payload(consent=False))

    assert response.status_code == 422
    assert leads_env.db.tables.get("business_leads", []) == []


def test_an_agency_must_give_its_authorisation(leads_env) -> None:
    client = leads_env()

    refused = client.post("/v1/business/leads", json=_payload(organization_type="agency"))
    accepted = client.post(
        "/v1/business/leads",
        json=_payload(organization_type="agency", authorization_number="AUT-123"),
    )

    assert refused.status_code == 422
    assert accepted.status_code == 204


def test_per_ip_rate_limit(leads_env) -> None:
    client = leads_env(BUSINESS_LEAD_RATE_LIMIT_PER_HOUR="1")

    assert client.post("/v1/business/leads", json=_payload()).status_code == 204
    refused = client.post("/v1/business/leads", json=_payload(email="other@example.com"))

    assert refused.status_code == 429
    assert refused.json()["error"]["code"] == "rate_limited"


def test_per_email_rate_limit(leads_env) -> None:
    client = leads_env(BUSINESS_LEAD_EMAIL_RATE_LIMIT_PER_DAY="1")

    assert client.post("/v1/business/leads", json=_payload()).status_code == 204
    refused = client.post("/v1/business/leads", json=_payload())

    assert refused.status_code == 429


def test_an_invalid_email_is_rejected(leads_env) -> None:
    client = leads_env()

    response = client.post("/v1/business/leads", json=_payload(email="non-una-email"))

    assert response.status_code == 422
