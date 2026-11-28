"""Application email: platform sender, candidate identity, server-side checks.

The platform SMTP sends on the user's behalf, so ``From`` carries the candidate
name, ``Reply-To`` is the address the user confirmed, and ``Sender`` is the
ApplyMe domain. A recipient outside the job's domain must be confirmed
explicitly; the daily/monthly budget is the same one exposed by ``/v1/usage``.
"""

from __future__ import annotations

from email.utils import formataddr

import pytest
from fastapi.testclient import TestClient
from helpers import USER_ID, FakeSupabase, build_settings, make_rs256_token

from app.config import get_settings
from app.db.supabase import SupabaseGateway
from app.integrations.email import build_message, domain_matches
from app.main import create_app

ISSUER = "https://example.supabase.co/auth/v1"
JOB_ID = "11111111-1111-1111-1111-111111111111"
LETTER_ID = "33333333-3333-3333-3333-333333333333"
VERSION_ID = "22222222-2222-2222-2222-222222222222"


@pytest.fixture()
def email_env(monkeypatch, rsa_private_pem, jwks_server):
    fake_db = FakeSupabase()
    original_init = SupabaseGateway.__init__

    def patched_init(self, settings):
        original_init(self, settings)
        self._fake = fake_db

    monkeypatch.setattr(SupabaseGateway, "__init__", patched_init)
    monkeypatch.setattr(SupabaseGateway, "service", lambda self: self._fake)
    monkeypatch.setattr(SupabaseGateway, "for_user", lambda self, token: self._fake)

    sent: list[dict] = []

    def fake_send_email(**kwargs):
        sent.append(kwargs)

    monkeypatch.setattr("app.api.routes_applications.send_email", fake_send_email)

    class FakePdf:
        def render(self, content, *, template="classic", **_kwargs):
            return b"%PDF-1.4\n% fake\n"

    monkeypatch.setattr("app.pdf_agent.get_pdf_agent_client", lambda: FakePdf())

    clients: list[TestClient] = []

    def _make(**env: str) -> TestClient:
        values = {
            "APP_ENV": "test",
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_ANON_KEY": "anon-key",
            "SUPABASE_SERVICE_ROLE_KEY": "service-role-key",
            "SUPABASE_JWKS_URL": f"{jwks_server}/auth/v1/.well-known/jwks.json",
            "SOURCES_ENABLED": "",
            "SMTP_HOST": "smtp.example.com",
            "MAIL_FROM": "candidature@applyme.it",
            "MAIL_SENDER": "no-reply@applyme.it",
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
    _make.sent = sent  # type: ignore[attr-defined]
    yield _make
    for client in clients:
        client.close()
    get_settings.cache_clear()


@pytest.fixture()
def seeded(email_env):
    db = email_env.db
    db.tables["jobs"] = [
        {
            "id": JOB_ID,
            "title": "Backend Engineer",
            "company": "Acme",
            "url": "https://jobs.acme.com/apply/123",
            "description": "Python",
        }
    ]
    db.tables["cv_versions"] = [
        {
            "id": VERSION_ID,
            "user_id": USER_ID,
            "document_id": "doc-1",
            "version_no": 1,
            "status": "approved",
            "content": {"basics": {"name": "Giulia Bianchi", "email": "giulia@example.com"}},
        }
    ]
    db.tables["cover_letters"] = [
        {
            "id": LETTER_ID,
            "user_id": USER_ID,
            "job_id": JOB_ID,
            "cv_version_id": VERSION_ID,
            "status": "approved",
            "content": "Gentile Acme, ...",
            "tone": "professionale",
        }
    ]
    return email_env


def _headers(private_pem: bytes) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_rs256_token(private_pem, iss=ISSUER)}"}


def _send(client: TestClient, headers: dict[str, str], **overrides):
    payload = {
        "job_id": JOB_ID,
        "cv_version_id": VERSION_ID,
        "cover_letter_id": LETTER_ID,
        "to_email": "hr@acme.com",
        "subject": "Candidatura Backend",
        "note": "Grazie",
        **overrides,
    }
    return client.post("/v1/applications/send", headers=headers, json=payload)


def test_the_message_carries_from_reply_to_and_sender(seeded) -> None:
    settings = build_settings(
        mail_from="candidature@applyme.it",
        mail_sender="no-reply@applyme.it",
        mail_from_name="ApplyMe",
    )

    message = build_message(
        settings=settings,
        to_email="hr@acme.com",
        subject="Candidatura",
        body="Testo",
        from_name="Giulia Bianchi",
        reply_to="giulia@example.com",
    )

    assert message["From"] == formataddr(("Giulia Bianchi", "candidature@applyme.it"))
    assert message["Reply-To"] == "giulia@example.com"
    assert message["Sender"] == "no-reply@applyme.it"


def test_domain_matching_accepts_the_job_host_and_its_parent(seeded) -> None:
    assert domain_matches("hr@acme.com", "https://jobs.acme.com/apply/123") is True
    assert domain_matches("hr@other.example", "https://jobs.acme.com/apply/123") is False
    assert domain_matches("hr@acme.com", None) is False


def test_a_recipient_outside_the_job_domain_is_refused(seeded, rsa_private_pem) -> None:
    client = seeded()

    response = _send(client, _headers(rsa_private_pem), to_email="hr@other.example")

    assert response.status_code == 422, response.text
    assert response.json()["error"]["code"] == "recipient_domain_mismatch"
    assert seeded.sent == []


def test_the_confirmation_flag_lets_the_send_through(seeded, rsa_private_pem) -> None:
    client = seeded()

    response = _send(
        client,
        _headers(rsa_private_pem),
        to_email="hr@other.example",
        confirm_recipient_mismatch=True,
    )

    assert response.status_code == 201, response.text
    assert len(seeded.sent) == 1
    event = seeded.db.tables["application_events"][-1]
    assert "candidature@applyme.it" in event["note"]
    assert "hr@other.example" in event["note"]


def test_the_send_quota_is_enforced(seeded, rsa_private_pem) -> None:
    client = seeded(QUOTA_MONTHLY_SEND="1")
    headers = _headers(rsa_private_pem)

    assert _send(client, headers).status_code == 201
    refused = _send(client, headers)

    assert refused.status_code == 429
    assert refused.json()["error"]["code"] == "quota_exceeded"
    assert refused.json()["error"]["details"]["kind"] == "send"


def test_the_subject_and_note_limits_are_the_contract_ones(seeded, rsa_private_pem) -> None:
    client = seeded()
    headers = _headers(rsa_private_pem)

    long_subject = _send(client, headers, subject="x" * 151)
    long_note = _send(client, headers, note="y" * 1001)

    assert long_subject.status_code == 422
    assert long_note.status_code == 422


def test_the_contact_endpoint_flags_the_domain_of_each_email(
    seeded, rsa_private_pem, monkeypatch
) -> None:
    monkeypatch.setattr(
        "app.api.compat.contact_for_url",
        lambda _url: {
            "emails": ["hr@acme.com", "info@other.example"],
            "applyUrl": None,
            "method": "email",
            "source": "mailto",
            "notice": "ok",
        },
    )
    client = seeded()

    response = client.get(f"/api/jobs/{JOB_ID}/contact", headers=_headers(rsa_private_pem))

    assert response.status_code == 200, response.text
    details = response.json()["email_details"]
    assert details[0] == {"email": "hr@acme.com", "domain_matches_job": True}
    assert details[1] == {"email": "info@other.example", "domain_matches_job": False}
