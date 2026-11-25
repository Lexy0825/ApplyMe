"""HTTP-level end-to-end search flow with fixture sources, no real Supabase.

Exercises POST /v1/search (and the compat GET /api/jobs/search) with a valid
JWT and a fully in-memory Supabase stand-in, proving that the HTTP layer
returns fixture jobs from enabled adapters without any service-role secret.
"""

from __future__ import annotations

import pytest
from helpers import FakeSupabase, make_rs256_token

from app.config import get_settings
from app.db.supabase import SupabaseGateway
from app.main import create_app


@pytest.fixture()
def search_client(monkeypatch, rsa_private_pem, jwks_server):
    # Configure Supabase as "configured" so the gateway does not short-circuit.
    env = {
        "SUPABASE_URL": "https://example.supabase.co",
        "SUPABASE_ANON_KEY": "anon-key",
        "SUPABASE_SERVICE_ROLE_KEY": "service-role-key",
        "SOURCES_ENABLED": "linkedin,indeed",
        "SUPABASE_JWKS_URL": f"{jwks_server}/auth/v1/.well-known/jwks.json",
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()

    fake_db = FakeSupabase()

    # Patch the gateway so both service() and for_user() return the in-memory db.
    original_init = SupabaseGateway.__init__

    def patched_init(self, settings):
        original_init(self, settings)
        self._fake = fake_db

    def patched_service(self):
        return self._fake

    def patched_for_user(self, access_token):
        return self._fake

    monkeypatch.setattr(SupabaseGateway, "__init__", patched_init)
    monkeypatch.setattr(SupabaseGateway, "service", patched_service)
    monkeypatch.setattr(SupabaseGateway, "for_user", patched_for_user)

    # Serve the JWKS from the loopback server (already configured via env).
    app = create_app()
    from fastapi.testclient import TestClient

    client = TestClient(app, raise_server_exceptions=False)
    client.fake_db = fake_db  # type: ignore[attr-defined]
    yield client
    client.close()
    get_settings.cache_clear()


def test_search_returns_fixture_jobs(search_client, rsa_private_pem):
    token = make_rs256_token(rsa_private_pem, iss="https://example.supabase.co/auth/v1")
    response = search_client.post(
        "/v1/search",
        headers={"Authorization": f"Bearer {token}"},
        json={"keywords": "python", "limit": 5},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert "listings" in body
    # Fixture sources return demo jobs.
    assert len(body["listings"]) >= 1
    assert any("fixture" in (w or "").lower() or "demo" in (w or "").lower()
               for w in (body.get("warnings") or [])) or len(body["listings"]) > 0
    sources = {r["source_id"]: r for r in body.get("sources", [])}
    assert "linkedin" in sources or "indeed" in sources
    # /v1/search espone lo stesso impatto dei filtri della superficie compat.
    impact = body["filter_impact"]
    assert impact["considered"] >= len(body["listings"])
    assert isinstance(impact["by_filter"], dict)
    assert "keyword_suggestion" in impact


def test_compat_search_returns_fixture_jobs(search_client, rsa_private_pem):
    token = make_rs256_token(rsa_private_pem, iss="https://example.supabase.co/auth/v1")
    response = search_client.get(
        "/api/jobs/search",
        headers={"Authorization": f"Bearer {token}"},
        params={"keywords": "python", "limit": 5},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert "listings" in body
    assert len(body["listings"]) >= 1

# --- /api/jobs/{id}/contact ------------------------------------------------

def _seed_job(client, *, url: str) -> str:
    """Inserisce un annuncio nel finto database e restituisce il suo id."""
    from uuid import uuid4

    job_id = str(uuid4())
    stamp = "2026-11-20T09:00:00+00:00"
    client.fake_db.table("jobs").rows.append(
        {
            "id": job_id,
            "source_id": "remotive",
            "external_id": job_id,
            "dedup_key": job_id,
            "title": "Product Designer",
            "company": "Acme",
            "location": "Milano",
            "remote": True,
            "url": url,
            "description": "Design system e ricerca utente.",
            "salary_min": None,
            "salary_max": None,
            "salary_currency": None,
            "salary_period": None,
            "salary_is_estimate": False,
            "posted_at": stamp,
            "first_seen_at": stamp,
            "last_seen_at": stamp,
            "is_active": True,
            "raw": {},
            "created_at": stamp,
            "updated_at": stamp,
        }
    )
    return job_id


def test_contact_endpoint_returns_the_mailto_from_the_listing(
    search_client, rsa_private_pem, monkeypatch
):
    from app.integrations import contact as contact_module

    job_id = _seed_job(search_client, url="https://acme.example/jobs/1")
    page = '<main><a href="mailto:jobs%40acme.it?subject=Candidatura">Scrivici</a></main>'

    def fake_read(url: str) -> tuple[str, str]:
        return url, page

    monkeypatch.setattr(contact_module, "_read_page", fake_read)

    token = make_rs256_token(rsa_private_pem, iss="https://example.supabase.co/auth/v1")
    response = search_client.get(
        f"/api/jobs/{job_id}/contact",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["emails"] == ["jobs@acme.it"]
    assert body["method"] == "email"
    assert body["source"] == "mailto"
    assert body["sourceUrl"] == "https://acme.example/jobs/1"


def test_contact_endpoint_falls_back_to_the_apply_form(
    search_client, rsa_private_pem, monkeypatch
):
    from app.integrations import contact as contact_module

    job_id = _seed_job(search_client, url="https://acme.example/jobs/2")
    page = '<a href="https://boards.greenhouse.io/acme/jobs/42">Candidati ora</a>'

    monkeypatch.setattr(contact_module, "_read_page", lambda url: (url, page))

    token = make_rs256_token(rsa_private_pem, iss="https://example.supabase.co/auth/v1")
    response = search_client.get(
        f"/api/jobs/{job_id}/contact",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["emails"] == []
    assert body["method"] == "form"
    assert body["applyUrl"] == "https://boards.greenhouse.io/acme/jobs/42"


def test_contact_endpoint_requires_authentication(search_client):
    job_id = _seed_job(search_client, url="https://acme.example/jobs/3")

    response = search_client.get(f"/api/jobs/{job_id}/contact")

    assert response.status_code == 401


def test_contact_endpoint_returns_404_for_an_unknown_job(
    search_client, rsa_private_pem
):
    from uuid import uuid4

    token = make_rs256_token(rsa_private_pem, iss="https://example.supabase.co/auth/v1")
    response = search_client.get(
        f"/api/jobs/{uuid4()}/contact",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
