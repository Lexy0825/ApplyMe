"""Feedback: per-user rate limit and de-duplication of identical messages."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from helpers import USER_ID, FakeSupabase, make_rs256_token

from app.config import get_settings
from app.db.supabase import SupabaseGateway
from app.main import create_app

ISSUER = "https://example.supabase.co/auth/v1"


@pytest.fixture()
def feedback_env(monkeypatch, rsa_private_pem, jwks_server):
    fake_db = FakeSupabase()
    original_init = SupabaseGateway.__init__

    def patched_init(self, settings):
        original_init(self, settings)
        self._fake = fake_db

    monkeypatch.setattr(SupabaseGateway, "__init__", patched_init)
    monkeypatch.setattr(SupabaseGateway, "service", lambda self: self._fake)
    monkeypatch.setattr(SupabaseGateway, "for_user", lambda self, token: self._fake)

    clients: list[TestClient] = []

    def _make(**env: str) -> TestClient:
        values = {
            "APP_ENV": "test",
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_ANON_KEY": "anon-key",
            "SUPABASE_SERVICE_ROLE_KEY": "service-role-key",
            "SUPABASE_JWKS_URL": f"{jwks_server}/auth/v1/.well-known/jwks.json",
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


def _headers(private_pem: bytes) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_rs256_token(private_pem, iss=ISSUER)}"}


def _post(client: TestClient, headers: dict[str, str], message: str = "Il filtro non si salva"):
    return client.post(
        "/v1/feedback",
        headers=headers,
        json={"page": "/ricerca", "message": message},
    )


def test_the_hourly_limit_answers_429(feedback_env, rsa_private_pem) -> None:
    client = feedback_env(FEEDBACK_RATE_LIMIT_PER_HOUR="1")
    headers = _headers(rsa_private_pem)

    assert _post(client, headers, "primo").status_code == 201
    refused = _post(client, headers, "secondo")

    assert refused.status_code == 429
    assert refused.json()["error"]["code"] == "rate_limited"
    assert int(refused.headers["Retry-After"]) >= 1


def test_an_identical_message_is_not_stored_twice(feedback_env, rsa_private_pem) -> None:
    client = feedback_env()
    headers = _headers(rsa_private_pem)

    first = _post(client, headers)
    second = _post(client, headers)

    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    rows = [row for row in feedback_env.db.tables["user_feedback"] if row["user_id"] == USER_ID]
    assert len(rows) == 1


def test_a_different_message_is_stored(feedback_env, rsa_private_pem) -> None:
    client = feedback_env()
    headers = _headers(rsa_private_pem)

    _post(client, headers, "primo")
    _post(client, headers, "secondo")

    assert len(feedback_env.db.tables["user_feedback"]) == 2
