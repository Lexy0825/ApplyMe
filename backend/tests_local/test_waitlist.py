"""Public waitlist: consent, rate limits and the minimum data set."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from helpers import FakeSupabase

from app.config import get_settings
from app.db.supabase import SupabaseGateway
from app.main import create_app


@pytest.fixture()
def waitlist_env(monkeypatch):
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


def _payload(email: str = "candidato@example.com", **overrides):
    return {
        "email": email,
        "consent": True,
        "terms_version": "2026-11",
        **overrides,
    }


def test_a_signup_is_public_and_returns_204(waitlist_env) -> None:
    client = waitlist_env()

    response = client.post("/v1/waitlist", json=_payload())

    assert response.status_code == 204, response.text
    assert response.content == b""


def test_only_the_minimum_data_set_is_stored(waitlist_env) -> None:
    client = waitlist_env()

    client.post("/v1/waitlist", json=_payload())

    row = waitlist_env.db.tables["waitlist"][0]
    assert set(row) == {"id", "email", "consent", "terms_version", "created_at", "source"}
    assert row["email"] == "candidato@example.com"
    assert row["consent"] is True
    assert row["terms_version"] == "2026-11"


def test_consent_is_mandatory(waitlist_env) -> None:
    client = waitlist_env()

    response = client.post("/v1/waitlist", json=_payload(consent=False))

    assert response.status_code == 422
    assert waitlist_env.db.tables.get("waitlist", []) == []


def test_per_ip_rate_limit(waitlist_env) -> None:
    client = waitlist_env(WAITLIST_RATE_LIMIT_PER_HOUR="1")

    assert client.post("/v1/waitlist", json=_payload("a@example.com")).status_code == 204
    refused = client.post("/v1/waitlist", json=_payload("b@example.com"))

    assert refused.status_code == 429
    assert refused.json()["error"]["code"] == "rate_limited"


def test_per_email_rate_limit(waitlist_env) -> None:
    client = waitlist_env(WAITLIST_EMAIL_RATE_LIMIT_PER_DAY="1")

    assert client.post("/v1/waitlist", json=_payload("same@example.com")).status_code == 204
    refused = client.post("/v1/waitlist", json=_payload("same@example.com"))

    assert refused.status_code == 429


def test_an_invalid_email_is_rejected(waitlist_env) -> None:
    client = waitlist_env()

    response = client.post("/v1/waitlist", json=_payload("non-una-email"))

    assert response.status_code == 422
