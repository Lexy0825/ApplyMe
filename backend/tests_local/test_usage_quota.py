"""Server-side quotas for the expensive steps.

The UI can hide a button, but only the server can refuse the work. Each test
drives the HTTP surface the frontend will use: ``/v1/usage`` for the counters
and the 429 envelope for a refused request.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from helpers import USER_ID, FakeSupabase, make_rs256_token

from app.config import get_settings
from app.db.supabase import SupabaseGateway
from app.main import create_app

ISSUER = "https://example.supabase.co/auth/v1"


@pytest.fixture()
def quota_env(monkeypatch, rsa_private_pem, jwks_server):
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


@pytest.fixture()
def seeded(quota_env):
    fake_db = quota_env.db
    fake_db.tables["jobs"] = [
        {
            "id": "11111111-1111-1111-1111-111111111111",
            "title": "Backend Engineer",
            "company": "Acme",
            "location": "Milano",
            "url": "https://example.com/job",
            "description": "Python e FastAPI",
        }
    ]
    fake_db.tables["cv_versions"] = [
        {
            "id": "22222222-2222-2222-2222-222222222222",
            "user_id": USER_ID,
            "document_id": "doc-1",
            "version_no": 1,
            "status": "approved",
            "content": {"basics": {"name": "Giulia Bianchi"}},
        }
    ]
    return quota_env


def _headers(private_pem: bytes, **claims) -> dict[str, str]:
    token = make_rs256_token(private_pem, iss=ISSUER, **claims)
    return {"Authorization": f"Bearer {token}"}


def _tailor(client: TestClient, headers: dict[str, str], key: str | None = None):
    extra = {"Idempotency-Key": key} if key else {}
    return client.post(
        "/v1/tailorings",
        headers={**headers, **extra},
        json={
            "job_id": "11111111-1111-1111-1111-111111111111",
            "base_version_id": "22222222-2222-2222-2222-222222222222",
            "user_requested": True,
            "instructions": "Enfasi sul backend",
        },
    )


def test_usage_lists_every_kind_with_the_beta_limits(seeded, rsa_private_pem) -> None:
    client = seeded()
    headers = _headers(rsa_private_pem)

    response = client.get("/v1/usage", headers=headers)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["plan"] == "free"
    assert body["period"]["month"]
    assert body["period"]["resets_at"]
    assert body["credits"] == {
        "used": 0,
        "limit": 0,
        "resets_at": body["credits"]["resets_at"],
    }
    items = {item["kind"]: item for item in body["items"]}
    assert set(items) == {"profile", "search", "tailoring", "letter", "send"}
    assert items["tailoring"]["used"] == 0
    # Tailoring and letter are gated by credits, not by a monthly quota.
    assert items["tailoring"]["limit"] == 0
    assert items["tailoring"]["daily_limit"] == 0
    assert items["profile"]["limit"] == 5
    # Search and send are free: no monthly ceiling, only a daily anti-abuse cap.
    assert items["search"]["limit"] == 0
    assert items["search"]["daily_limit"] == 200
    assert items["send"]["limit"] == 0
    assert items["send"]["daily_limit"] == 10


def test_a_tailoring_consumes_one_use(quota_env, rsa_private_pem) -> None:
    # Il piano Gratis non include crediti: qui il pool è 3 per misurare l'uso.
    client = quota_env(AI_CREDITS_FREE="3")
    client.fake_db.tables["jobs"] = [
        {"id": "11111111-1111-1111-1111-111111111111", "title": "Backend", "company": "Acme"}
    ]
    client.fake_db.tables["cv_versions"] = [
        {
            "id": "22222222-2222-2222-2222-222222222222",
            "user_id": USER_ID,
            "document_id": "doc-1",
            "version_no": 1,
            "status": "approved",
            "content": {"basics": {"name": "Giulia"}},
        }
    ]
    headers = _headers(rsa_private_pem)

    assert _tailor(client, headers).status_code == 201
    usage = client.get("/v1/usage", headers=headers).json()
    tailoring = next(item for item in usage["items"] if item["kind"] == "tailoring")

    assert tailoring["used"] == 1
    assert tailoring["daily_used"] == 1
    usage = client.get("/v1/usage", headers=headers).json()
    assert usage["credits"]["used"] == 1
    assert usage["credits"]["limit"] == 3


def test_the_credit_pool_is_enforced_by_the_server(quota_env, rsa_private_pem) -> None:
    client = quota_env(AI_CREDITS_FREE="1")
    quota_env.db.tables["jobs"] = [
        {"id": "11111111-1111-1111-1111-111111111111", "title": "Backend", "company": "Acme"}
    ]
    quota_env.db.tables["cv_versions"] = [
        {
            "id": "22222222-2222-2222-2222-222222222222",
            "user_id": USER_ID,
            "document_id": "doc-1",
            "version_no": 1,
            "status": "approved",
            "content": {"basics": {"name": "Giulia"}},
        }
    ]
    headers = _headers(rsa_private_pem)

    assert _tailor(client, headers).status_code == 201
    refused = _tailor(client, headers)

    assert refused.status_code == 429, refused.text
    error = refused.json()["error"]
    assert error["code"] == "quota_exceeded"
    assert error["details"]["kind"] == "tailoring"
    assert error["details"]["limit"] == 1
    assert error["details"]["used"] == 1
    assert error["details"]["resets_at"]


def test_tailoring_and_letter_share_one_credit_pool() -> None:
    from app.config import Settings
    from app.core import errors, quota

    settings = Settings(app_env="test", ai_credits_free=1)
    db = FakeSupabase()

    quota.consume_credits(db, user_id=USER_ID, kind="tailoring", settings=settings)

    with pytest.raises(errors.ApiError) as refused:
        quota.consume_credits(db, user_id=USER_ID, kind="letter", settings=settings)

    assert refused.value.status_code == 429
    assert refused.value.details["kind"] == "letter"
    assert refused.value.details["limit"] == 1


def test_the_profile_plan_sets_the_credit_pool() -> None:
    from app.config import Settings
    from app.core import quota

    db = FakeSupabase()
    db.tables["profiles"] = [{"id": USER_ID, "plan": "pass"}]
    snapshot = quota.credits_snapshot(
        db,
        user_id=USER_ID,
        settings=Settings(app_env="test"),
    )

    assert snapshot["plan"] == "pass"
    assert snapshot["limit"] == 40


def test_an_idempotent_retry_does_not_consume_twice(quota_env, rsa_private_pem) -> None:
    client = quota_env(AI_CREDITS_FREE="3")
    client.fake_db.tables["jobs"] = [
        {"id": "11111111-1111-1111-1111-111111111111", "title": "Backend", "company": "Acme"}
    ]
    client.fake_db.tables["cv_versions"] = [
        {
            "id": "22222222-2222-2222-2222-222222222222",
            "user_id": USER_ID,
            "document_id": "doc-1",
            "version_no": 1,
            "status": "approved",
            "content": {"basics": {"name": "Giulia"}},
        }
    ]
    headers = _headers(rsa_private_pem)

    first = _tailor(client, headers, key="retry-1")
    second = _tailor(client, headers, key="retry-1")

    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert first.json()["id"] == second.json()["id"]
    events = client.fake_db.tables["usage_events"]
    assert len(events) == 1
    usage = client.get("/v1/usage", headers=headers).json()
    assert next(i for i in usage["items"] if i["kind"] == "tailoring")["used"] == 1


def test_the_compat_usage_alias_answers_the_same_shape(seeded, rsa_private_pem) -> None:
    client = seeded()

    response = client.get("/api/usage", headers=_headers(rsa_private_pem))

    assert response.status_code == 200, response.text
    assert response.json()["plan"] == "free"
    assert response.json()["credits"]["limit"] == 0
    assert len(response.json()["items"]) == 5


def test_usage_requires_authentication(seeded) -> None:
    client = seeded()

    assert client.get("/v1/usage").status_code == 401


def test_a_zero_monthly_limit_means_no_monthly_cap() -> None:
    from app.config import Settings
    from app.core import errors, quota

    db = FakeSupabase()
    settings = Settings(
        app_env="test",
        quota_monthly_search=0,
        quota_daily_search=2,
    )

    quota.consume(db, user_id=USER_ID, kind="search", settings=settings)
    quota.consume(db, user_id=USER_ID, kind="search", settings=settings)

    with pytest.raises(errors.ApiError) as refused:
        quota.consume(db, user_id=USER_ID, kind="search", settings=settings)

    assert refused.value.status_code == 429
    assert refused.value.code == "quota_exceeded"
    assert refused.value.details["kind"] == "search"
    assert refused.value.details["limit"] == 2
    assert refused.value.details["used"] == 2
