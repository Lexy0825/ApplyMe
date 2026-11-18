"""Security hardening proven through the HTTP layer.

Covers the points that were implemented in the app but only unit-tested (or not
tested at all): hostile profile links, per-user and per-email rate limits,
logout that revokes the Supabase session and the access token, the CORS
allowlist and the CV upload checks.

Nothing talks to the network: PostgREST is the dict-backed double from
``helpers``, the JWKS is served on loopback by ``conftest`` and Supabase Auth
calls are replaced by a recording fake.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from helpers import FakeSupabase, build_settings, make_rs256_token

from app.api.routes_cv import _validated_pdf
from app.config import get_settings
from app.core import errors
from app.core.token_revocation import clear_revocations
from app.db.supabase import SupabaseGateway
from app.main import create_app

ISSUER = "https://example.supabase.co/auth/v1"
TOKEN_ISSUER = {"iss": ISSUER}


@pytest.fixture(autouse=True)
def _clean_revocation_store():
    """Logout tests must not leak a revoked token into the rest of the suite."""
    clear_revocations()
    yield
    clear_revocations()


@pytest.fixture()
def secure_api(monkeypatch, rsa_private_pem, jwks_server):
    """Build TestClients over a fake Supabase, with per-test environment values."""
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

    yield _make
    for client in clients:
        client.close()
    get_settings.cache_clear()


def _headers(private_pem: bytes) -> dict[str, str]:
    token = make_rs256_token(private_pem, **TOKEN_ISSUER)
    return {"Authorization": f"Bearer {token}"}


# --- 1. Profile links ------------------------------------------------------


@pytest.mark.parametrize(
    "link",
    [
        "javascript:alert(1)",
        "JavaScript:alert(document.cookie)",
        "data:text/html;base64,PHNjcmlwdD4=",
        "https://user:password@example.com/cv",
        "ftp://example.com/cv.pdf",
        "//evil.example/cv",
        "https://example.com/" + "a" * 3000,
        "https://example.com/cv\nSet-Cookie: x=1",
    ],
)
def test_hostile_profile_link_is_rejected_before_any_write(
    secure_api, rsa_private_pem, link: str
) -> None:
    """A link that would become an anchor must never be stored."""
    client = secure_api()

    response = client.put(
        "/v1/profiles/me",
        headers=_headers(rsa_private_pem),
        json={"headline": "Backend", "links": {"portfolio": link}},
    )

    assert response.status_code == 422, response.text
    body = response.json()["error"]
    assert body["code"] == "validation_error"
    assert any("links" in field["loc"] for field in body["details"]["fields"])
    # Validation happens before the handler: nothing was written.
    assert client.fake_db.tables.get("profiles", []) == []


def test_valid_profile_link_is_stored_as_an_absolute_http_url(
    secure_api, rsa_private_pem
) -> None:
    client = secure_api()

    response = client.put(
        "/v1/profiles/me",
        headers=_headers(rsa_private_pem),
        json={"links": {"portfolio": "https://example.com/cv"}},
    )

    assert response.status_code == 200, response.text
    assert response.json()["links"]["portfolio"] == "https://example.com/cv"
    stored = client.fake_db.tables["profiles"][0]
    assert stored["links"] == {"portfolio": "https://example.com/cv"}


# --- 2. Rate limits --------------------------------------------------------


def test_per_user_search_limit_answers_429_with_retry_after(
    secure_api, rsa_private_pem
) -> None:
    client = secure_api(SEARCH_RATE_LIMIT_PER_MINUTE="1")
    headers = _headers(rsa_private_pem)
    payload = {"keywords": "python", "limit": 3}

    first = client.post("/v1/search", headers=headers, json=payload)
    second = client.post("/v1/search", headers=headers, json=payload)

    assert first.status_code == 200, first.text
    assert second.status_code == 429, second.text
    retry_after = second.headers["Retry-After"]
    assert retry_after.isdigit() and int(retry_after) >= 1
    error = second.json()["error"]
    assert error["code"] == "rate_limited"
    assert error["details"]["retry_after_seconds"] >= 1


def test_login_limit_is_per_email_and_independent_per_address(api_client) -> None:
    client = api_client(
        SUPABASE_URL="", SUPABASE_ANON_KEY="", AUTH_LOGIN_RATE_LIMIT_PER_WINDOW="1"
    )

    def attempt(email: str):
        return client.post(
            "/v1/auth/login", json={"email": email, "password": "Wrong-Password-1"}
        )

    first = attempt("candidato@example.com")
    assert first.status_code != 429
    limited = attempt("candidato@example.com")

    assert limited.status_code == 429, limited.text
    assert int(limited.headers["Retry-After"]) >= 1
    assert limited.json()["error"]["code"] == "rate_limited"
    # A different address has its own bucket.
    assert attempt("altro@example.com").status_code != 429


def test_limiter_prunes_stale_buckets() -> None:
    """A long-running process must not accumulate one bucket per user."""
    from app.core.rate_limit import SlidingWindowLimiter

    now = [1000.0]
    limiter = SlidingWindowLimiter(5, 60, clock=lambda: now[0])
    for user in ("a", "b", "c"):
        limiter.hit(user)
    now[0] += 120  # every bucket is now outside the window

    limiter.prune(max_keys=1)

    assert limiter._hits == {}


# --- 3. CV upload ----------------------------------------------------------


def test_bytes_without_the_pdf_signature_are_rejected() -> None:
    with pytest.raises(errors.ApiError) as info:
        _validated_pdf(b"<html>not a pdf</html>", build_settings())

    assert info.value.status_code == 400
    assert info.value.code == "invalid_pdf"


def test_pdf_over_max_cv_bytes_is_rejected() -> None:
    settings = build_settings(max_cv_bytes=64)

    with pytest.raises(errors.ApiError) as info:
        _validated_pdf(b"%PDF-1.4" + b"0" * 200, settings)

    assert info.value.status_code == 400
    assert info.value.code == "invalid_pdf"
    assert "64" in info.value.message


def test_pdf_with_the_signature_and_size_is_accepted() -> None:
    data = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n"
    assert _validated_pdf(data, build_settings()) == data


def test_invalid_sha256_is_rejected_end_to_end(secure_api, rsa_private_pem) -> None:
    client = secure_api()

    response = client.post(
        "/v1/cv/documents",
        headers=_headers(rsa_private_pem),
        json={
            "title": "CV",
            "storage_path": "3f1a2c4e-5b6d-4e8f-9a0b-1c2d3e4f5a6b/x/CV.pdf",
            "mime_type": "application/pdf",
            "byte_size": 1024,
            # 64 characters, so the request model accepts it, but not hex.
            "sha256": "z" * 64,
            "original_filename": "CV.pdf",
        },
    )

    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "invalid_pdf"
    assert client.fake_db.tables.get("cv_documents", []) == []


# --- 4. Logout -------------------------------------------------------------


def test_logout_revokes_the_supabase_session_and_the_access_token(
    secure_api, rsa_private_pem, monkeypatch
) -> None:
    import httpx

    client = secure_api()
    token = make_rs256_token(rsa_private_pem, **TOKEN_ISSUER)
    calls: list[dict[str, object]] = []

    def fake_post(url: str, headers=None, timeout=None, **_kwargs):
        calls.append({"url": url, "headers": dict(headers or {}), "timeout": timeout})
        return httpx.Response(204, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake_post)

    logout = client.post("/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})

    assert logout.status_code == 204, logout.text
    assert calls, "Supabase Auth was never called"
    assert str(calls[0]["url"]).endswith("/auth/v1/logout")
    assert calls[0]["headers"]["Authorization"] == f"Bearer {token}"

    # The access token is a stateless JWT: the denylist must stop it at once.
    after = client.get("/v1/jobs", headers={"Authorization": f"Bearer {token}"})
    assert after.status_code == 401
    assert after.json()["error"]["message"] == "Sessione revocata."


# --- 5. CORS ---------------------------------------------------------------


def test_cors_allows_only_the_configured_dev_origins(secure_api) -> None:
    client = secure_api(
        BACKEND_CORS_ORIGINS="http://localhost:5173,http://127.0.0.1:5174"
    )

    allowed = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    foreign = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in foreign.headers

    preflight = client.options(
        "/v1/jobs",
        headers={
            "Origin": "http://127.0.0.1:5174",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == "http://127.0.0.1:5174"


def test_default_cors_origins_are_the_two_dev_ports() -> None:
    origins = set(build_settings().cors_origins)

    assert {
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    } <= origins
