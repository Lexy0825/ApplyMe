# ruff: noqa: E402 - the environment must be set before the app is imported.
"""Fixtures for the local verification suite.

Runs with no Supabase project, no API keys and no external network: the
Supabase JWKS is served by a loopback HTTP server built from a locally
generated RSA key, so the asymmetric verification path is exercised for real.
"""

from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# APP_ENV is mandatory, and `app.main` builds its module-level app at import
# time: state the suite's environment before any app import happens.
os.environ.setdefault("APP_ENV", "test")

# A developer machine may have a real `.env` with a live Supabase project. The
# local suite is hermetic: environment variables win over the dotenv file, so
# blanking these names keeps every test off the network.
for _key in (
    "SUPABASE_URL",
    "SUPABASE_ANON_KEY",
    "SUPABASE_SERVICE_ROLE_KEY",
    "SUPABASE_JWT_SECRET",
    "SUPABASE_JWKS_URL",
    "GROQ_API_KEY",
    "GEMINI_API_KEY",
    "PDF_AGENT_URL",
    "PDF_AGENT_TOKEN",
    "SMTP_HOST",
    "MAIL_FROM",
    "DATABASE_URL",
):
    os.environ[_key] = ""

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from helpers import KID, b64url, build_settings

from app.config import get_settings
from app.main import create_app


@pytest.fixture(autouse=True, scope="session")
def _require_app_env() -> None:
    """APP_ENV is mandatory; the suite states its own value when unset."""
    os.environ.setdefault("APP_ENV", "test")


@pytest.fixture(scope="session")
def rsa_private_pem() -> bytes:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )


@pytest.fixture(scope="session")
def jwks_document(rsa_private_pem: bytes) -> dict:
    key = serialization.load_pem_private_key(rsa_private_pem, password=None)
    numbers = key.public_key().public_numbers()
    return {
        "keys": [
            {
                "kty": "RSA",
                "kid": KID,
                "use": "sig",
                "alg": "RS256",
                "n": b64url(numbers.n.to_bytes((numbers.n.bit_length() + 7) // 8, "big")),
                "e": b64url(numbers.e.to_bytes((numbers.e.bit_length() + 7) // 8, "big")),
            }
        ]
    }


@pytest.fixture()
def jwks_server(jwks_document: dict):
    """Serve a real JWKS document over loopback HTTP."""
    body = json.dumps(jwks_document).encode()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - stdlib hook name
            if self.path.endswith("/auth/v1/.well-known/jwks.json"):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404)
                self.send_header("Content-Length", "0")
                self.end_headers()

        def log_message(self, *_args):  # keep pytest output readable
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.fixture()
def settings_factory():
    return build_settings


@pytest.fixture()
def api_client(monkeypatch):
    """Build a TestClient for an app configured only through env vars."""
    created: list[TestClient] = []

    def _make(**env: str) -> TestClient:
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        get_settings.cache_clear()
        client = TestClient(create_app(), raise_server_exceptions=False)
        created.append(client)
        return client

    yield _make
    for client in created:
        client.close()
    get_settings.cache_clear()
