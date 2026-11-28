"""Production boot checks: APP_ENV, docs, required secrets, no-store headers."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from helpers import build_settings

from app.main import create_app

PRODUCTION_READY = {
    "app_env": "production",
    "supabase_url": "https://example.supabase.co",
    "supabase_anon_key": "anon-key",
    "supabase_service_role_key": "service-role-key",
    "supabase_jwt_secret": "jwt-secret",
    "groq_api_key": "gsk-real-key",
    "llm_provider": "groq",
    "pdf_agent_url": "https://pdf.example",
    "pdf_agent_token": "pdf-token",
    "auth_confirm_redirect_url": "https://applyme.example/auth/conferma",
    "captcha_secret": "captcha-secret",
    "auth_pending_secret": "pending-secret",
    "mail_from": "candidature@applyme.example",
}


def test_a_missing_app_env_is_fatal() -> None:
    with pytest.raises(RuntimeError) as info:
        create_app(build_settings(app_env=""))

    assert "APP_ENV" in str(info.value)


def test_every_missing_production_variable_is_listed_at_once() -> None:
    settings = build_settings(app_env="production", supabase_url="", supabase_anon_key="")

    with pytest.raises(RuntimeError) as info:
        create_app(settings)

    message = str(info.value)
    for name in ("AUTH_CONFIRM_REDIRECT_URL", "CAPTCHA_SECRET", "AUTH_PENDING_SECRET"):
        assert name in message
    assert "PDF_AGENT_TOKEN" in message
    assert "GROQ_API_KEY" in message


def test_captcha_secret_cannot_reuse_the_service_role_key() -> None:
    settings = build_settings(
        **{
            **PRODUCTION_READY,
            "captcha_secret": "service-role-key",
            "auth_pending_secret": "pending-secret",
        }
    )

    with pytest.raises(RuntimeError) as info:
        create_app(settings)

    assert "CAPTCHA_SECRET" in str(info.value)


def test_docs_are_only_available_in_local() -> None:
    local = TestClient(create_app(build_settings(app_env="local")))
    assert local.get("/openapi.json").status_code == 200

    production_settings = build_settings(**PRODUCTION_READY)
    production = TestClient(create_app(production_settings))

    assert production.get("/openapi.json").status_code == 404
    assert production.get("/docs").status_code == 404


def test_personal_data_responses_are_not_cacheable() -> None:
    client = TestClient(create_app(build_settings(app_env="local")))

    response = client.get("/v1/usage")

    assert response.headers.get("cache-control") == "no-store"
