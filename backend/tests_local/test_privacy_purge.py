"""Account deletion must never half-succeed silently.

The previous handler swallowed storage and table failures, deleted the Auth user
anyway and answered 200: the account was gone with its PDFs and rows still in
place. Now every phase is checked, a failure keeps the Auth user (so the user can
retry with the same token) and answers 502 purge_incomplete with the detail.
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
def purge_env(monkeypatch, rsa_private_pem, jwks_server):
    fake_db = FakeSupabase()
    original_init = SupabaseGateway.__init__

    def patched_init(self, settings):
        original_init(self, settings)
        self._fake = fake_db

    monkeypatch.setattr(SupabaseGateway, "__init__", patched_init)
    monkeypatch.setattr(SupabaseGateway, "service", lambda self: self._fake)
    monkeypatch.setattr(SupabaseGateway, "for_user", lambda self, token: self._fake)

    auth_deleted: list[str] = []
    auth_fail = {"value": False}
    monkeypatch.setattr(
        "app.api.routes_privacy.SupabaseAuthService.delete_user",
        lambda self, uid: auth_deleted.append(str(uid)) or not auth_fail["value"],
    )

    clients: list[TestClient] = []

    def _make() -> TestClient:
        for key, value in {
            "APP_ENV": "test",
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_ANON_KEY": "anon-key",
            "SUPABASE_SERVICE_ROLE_KEY": "service-role-key",
            "SUPABASE_JWKS_URL": f"{jwks_server}/auth/v1/.well-known/jwks.json",
            "SOURCES_ENABLED": "",
        }.items():
            monkeypatch.setenv(key, value)
        get_settings.cache_clear()
        client = TestClient(create_app(), raise_server_exceptions=False)
        client.fake_db = fake_db  # type: ignore[attr-defined]
        clients.append(client)
        return client

    _make.db = fake_db  # type: ignore[attr-defined]
    _make.auth_deleted = auth_deleted  # type: ignore[attr-defined]
    _make.auth_fail = auth_fail  # type: ignore[attr-defined]
    yield _make
    for client in clients:
        client.close()
    get_settings.cache_clear()


def _headers(private_pem: bytes) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_rs256_token(private_pem, iss=ISSUER)}"}


def _purge(client: TestClient, headers: dict[str, str], *, keep_account: bool = False):
    return client.post(
        "/v1/privacy/purge",
        headers=headers,
        json={"confirm": True, "keep_account": keep_account},
    )


@pytest.fixture()
def seeded(purge_env):
    db = purge_env.db
    bucket = db.storage.from_("cv-uploads")
    bucket.objects[f"{USER_ID}/doc-1/CV.pdf"] = b"%PDF"
    bucket.objects[f"{USER_ID}/old/2019/CV-vecchio.pdf"] = b"%PDF"
    bucket.objects["other-user/CV.pdf"] = b"%PDF"
    db.tables["cv_documents"] = [
        {"id": "doc-1", "user_id": USER_ID, "storage_path": f"{USER_ID}/doc-1/CV.pdf"}
    ]
    db.tables["applications"] = [{"id": "app-1", "user_id": USER_ID}]
    return purge_env


def test_purge_removes_every_object_under_the_user_prefix(seeded, rsa_private_pem) -> None:
    client = seeded()

    response = _purge(client, _headers(rsa_private_pem))

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ok"] is True
    assert body["storage_removed"] == 2
    assert body["account_deleted"] is True
    assert seeded.auth_deleted == [USER_ID]
    remaining = seeded.db.storage.from_("cv-uploads").objects
    assert f"{USER_ID}/doc-1/CV.pdf" not in remaining
    assert f"{USER_ID}/old/2019/CV-vecchio.pdf" not in remaining
    assert "other-user/CV.pdf" in remaining


def test_a_storage_failure_keeps_the_account_and_reports_the_step(
    seeded, rsa_private_pem
) -> None:
    client = seeded()
    bucket = seeded.db.storage.from_("cv-uploads")

    def broken_list(*_args, **_kwargs):
        raise RuntimeError("storage down")

    bucket.list = broken_list  # type: ignore[method-assign]

    response = _purge(client, _headers(rsa_private_pem))

    assert response.status_code == 502, response.text
    body = response.json()
    assert body["ok"] is False
    assert body["errors"][0]["step"] == "storage"
    assert body["errors"][0]["reason"]
    assert seeded.auth_deleted == []


def test_a_table_failure_names_the_table_and_skips_the_account(
    seeded, rsa_private_pem
) -> None:
    client = seeded()
    original_table = type(seeded.db).table

    def broken_table(self, name):
        if name == "applications":
            raise RuntimeError("postgrest 500")
        return original_table(self, name)

    type(seeded.db).table = broken_table
    try:
        response = _purge(client, _headers(rsa_private_pem))
    finally:
        type(seeded.db).table = original_table

    assert response.status_code == 502
    body = response.json()
    assert any(error["step"] == "table:applications" for error in body["errors"])
    assert seeded.auth_deleted == []


def test_an_auth_failure_is_reported_and_retryable(seeded, rsa_private_pem) -> None:
    client = seeded()
    seeded.auth_fail["value"] = True

    response = _purge(client, _headers(rsa_private_pem))

    assert response.status_code == 502
    assert response.json()["errors"][0]["step"] == "auth"


def test_purge_is_idempotent(seeded, rsa_private_pem) -> None:
    client = seeded()
    headers = _headers(rsa_private_pem)

    assert _purge(client, headers).status_code == 200
    again = _purge(client, headers)

    assert again.status_code == 200
    assert again.json()["storage_removed"] == 0
