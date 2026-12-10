"""HTTP-level CV document registration.

Re-uploading the same file must be a clear 409 (never a 502), and the bytes the
browser already pushed for the rejected attempt must not stay in Storage.
"""

from __future__ import annotations

import pytest
from helpers import USER_ID, FakeSupabase, make_rs256_token

from app.config import get_settings
from app.db.supabase import SupabaseGateway
from app.main import create_app

DOCUMENT_ID = "11111111-1111-1111-1111-111111111111"
SHA256 = "a" * 64
BUCKET = "cv-uploads"


@pytest.fixture()
def cv_client(monkeypatch, rsa_private_pem, jwks_server):
    env = {
        "SUPABASE_URL": "https://example.supabase.co",
        "SUPABASE_ANON_KEY": "anon-key",
        "SUPABASE_SERVICE_ROLE_KEY": "service-role-key",
        "SUPABASE_JWKS_URL": f"{jwks_server}/auth/v1/.well-known/jwks.json",
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()

    fake_db = FakeSupabase()
    original_init = SupabaseGateway.__init__

    def patched_init(self, settings):
        original_init(self, settings)
        self._fake = fake_db

    monkeypatch.setattr(SupabaseGateway, "__init__", patched_init)
    monkeypatch.setattr(SupabaseGateway, "service", lambda self: self._fake)
    monkeypatch.setattr(SupabaseGateway, "for_user", lambda self, token: self._fake)

    from fastapi.testclient import TestClient

    client = TestClient(create_app(), raise_server_exceptions=False)
    client.fake_db = fake_db  # type: ignore[attr-defined]
    yield client
    client.close()
    get_settings.cache_clear()


def _headers(private_pem: bytes) -> dict[str, str]:
    token = make_rs256_token(private_pem, iss="https://example.supabase.co/auth/v1")
    return {"Authorization": f"Bearer {token}"}


def _seed_document(fake_db: FakeSupabase) -> str:
    existing_path = f"{USER_ID}/{DOCUMENT_ID}/CV.pdf"
    fake_db.tables["cv_documents"] = [
        {
            "id": DOCUMENT_ID,
            "user_id": USER_ID,
            "title": "CV",
            "mime_type": "application/pdf",
            "byte_size": 1024,
            "sha256": SHA256,
            "original_filename": "CV.pdf",
            "status": "active",
            "storage_path": existing_path,
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
        }
    ]
    fake_db.storage.from_(BUCKET).objects[existing_path] = b"%PDF-1.4 old"
    return existing_path


def test_duplicate_cv_is_a_clear_conflict_and_leaves_no_orphan(cv_client, rsa_private_pem):
    fake_db: FakeSupabase = cv_client.fake_db
    existing_path = _seed_document(fake_db)
    new_path = f"{USER_ID}/22222222-2222-2222-2222-222222222222/CV.pdf"
    bucket = fake_db.storage.from_(BUCKET)
    bucket.objects[new_path] = b"%PDF-1.4 same bytes"

    response = cv_client.post(
        "/v1/cv/documents",
        headers=_headers(rsa_private_pem),
        json={
            "title": "CV",
            "storage_path": new_path,
            "mime_type": "application/pdf",
            "byte_size": 1024,
            "sha256": SHA256,
            "original_filename": "CV.pdf",
        },
    )

    assert response.status_code == 409, response.text
    error = response.json()["error"]
    assert error["code"] == "cv_duplicate"
    assert "già stato caricato" in error["message"]
    assert error["details"]["document_id"] == DOCUMENT_ID
    # The rejected upload is gone; the registered object is untouched.
    assert new_path not in bucket.objects
    assert existing_path in bucket.objects
    assert len(fake_db.tables["cv_documents"]) == 1


def test_manual_version_creation_replays_with_the_same_idempotency_key(
    cv_client, rsa_private_pem
):
    fake_db: FakeSupabase = cv_client.fake_db
    _seed_document(fake_db)
    headers = {**_headers(rsa_private_pem), "Idempotency-Key": "manual-version-1"}
    body = {"content": {"basics": {"name": "Giulia"}}, "status": "draft"}

    first = cv_client.post(
        f"/v1/cv/documents/{DOCUMENT_ID}/versions", headers=headers, json=body
    )
    second = cv_client.post(
        f"/v1/cv/documents/{DOCUMENT_ID}/versions", headers=headers, json=body
    )

    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text
    assert first.json()["id"] == second.json()["id"]
    assert len(fake_db.tables["cv_versions"]) == 1


def test_parse_reads_the_cv_locally_when_the_pdf_service_is_down(
    cv_client, rsa_private_pem, monkeypatch
):
    from pathlib import Path

    fake_db: FakeSupabase = cv_client.fake_db
    path = _seed_document(fake_db)
    demo_pdf = Path(__file__).resolve().parents[2] / "docs" / "demo" / "00-cv-di-partenza.pdf"
    fake_db.storage.from_(BUCKET).objects[path] = demo_pdf.read_bytes()

    from app.pdf_agent import PdfAgentUnavailable

    class Down:
        def extract(self, *_args, **_kwargs):
            raise PdfAgentUnavailable("The PDF Agent timed out.", transient=True)

    monkeypatch.setattr("app.pdf_agent.get_pdf_agent_client", lambda: Down())

    response = cv_client.post(
        f"/v1/cv/documents/{DOCUMENT_ID}/parse",
        headers=_headers(rsa_private_pem),
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["content"]["basics"]["name"] == "Giulia Ferrari"
    version = fake_db.tables["cv_versions"][0]
    assert version["provenance"]["source"] == "pdf_local"
    assert any("lettore interno" in warning for warning in version["provenance"]["warnings"])


def _seed_active_documents(
    fake_db: FakeSupabase, count: int, *, byte_size: int = 1024
) -> None:
    fake_db.tables["cv_documents"] = [
        {
            "id": f"{index + 1:08d}-1111-4111-8111-111111111111",
            "user_id": USER_ID,
            "title": f"CV {index}",
            "mime_type": "application/pdf",
            "byte_size": byte_size,
            "sha256": f"{index + 1:064x}",
            "original_filename": "CV.pdf",
            "status": "active",
            "storage_path": f"{USER_ID}/{index}/CV.pdf",
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
        }
        for index in range(count)
    ]


def test_upload_ticket_stops_at_the_document_quota(cv_client, rsa_private_pem):
    fake_db: FakeSupabase = cv_client.fake_db
    _seed_active_documents(fake_db, 5)

    response = cv_client.post(
        "/v1/cv/upload-url",
        headers=_headers(rsa_private_pem),
        json={"filename": "CV.pdf", "mime_type": "application/pdf", "byte_size": 1024},
    )

    assert response.status_code == 409, response.text
    error = response.json()["error"]
    assert error["code"] == "cv_quota_reached"
    assert error["details"]["max_documents"] == 5
    assert error["details"]["documents"] == 5


def test_upload_ticket_stops_at_the_byte_quota(cv_client, rsa_private_pem):
    fake_db: FakeSupabase = cv_client.fake_db
    _seed_active_documents(fake_db, 1, byte_size=25 * 1024 * 1024)

    response = cv_client.post(
        "/v1/cv/upload-url",
        headers=_headers(rsa_private_pem),
        json={"filename": "CV.pdf", "mime_type": "application/pdf", "byte_size": 1024},
    )

    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "cv_quota_reached"


def test_document_registration_rejects_the_quota_and_removes_the_upload(
    cv_client, rsa_private_pem
):
    fake_db: FakeSupabase = cv_client.fake_db
    _seed_active_documents(fake_db, 5)
    path = f"{USER_ID}/99999999-9999-4999-8999-999999999999/CV.pdf"
    fake_db.storage.from_(BUCKET).objects[path] = b"%PDF-1.4 extra"

    response = cv_client.post(
        "/v1/cv/documents",
        headers=_headers(rsa_private_pem),
        json={
            "title": "CV",
            "storage_path": path,
            "mime_type": "application/pdf",
            "byte_size": 1024,
            "sha256": "c" * 64,
            "original_filename": "CV.pdf",
        },
    )

    assert response.status_code == 409, response.text
    assert response.json()["error"]["code"] == "cv_quota_reached"
    assert path not in fake_db.storage.from_(BUCKET).objects
    assert len(fake_db.tables["cv_documents"]) == 5


def test_new_cv_is_registered(cv_client, rsa_private_pem):
    fake_db: FakeSupabase = cv_client.fake_db
    path = f"{USER_ID}/33333333-3333-3333-3333-333333333333/CV.pdf"

    response = cv_client.post(
        "/v1/cv/documents",
        headers=_headers(rsa_private_pem),
        json={
            "title": "CV",
            "storage_path": path,
            "mime_type": "application/pdf",
            "byte_size": 2048,
            "sha256": "b" * 64,
            "original_filename": "CV.pdf",
        },
    )

    assert response.status_code == 201, response.text
    assert response.json()["sha256"] == "b" * 64
    assert len(fake_db.tables["cv_documents"]) == 1
