from __future__ import annotations

import pytest
from helpers import build_settings

from app.core.pending_signup import (
    PendingSignupError,
    issue_pending_signup,
    read_pending_signup,
)
from app.core.rate_limit import SlidingWindowLimiter


def _settings():
    return build_settings(
        supabase_service_role_key="local-test-service-role-key",
        captcha_secret="local-test-captcha-secret",
        auth_pending_secret="local-test-pending-secret",
        auth_pending_ttl_seconds=600,
    )


def test_pending_signup_round_trip() -> None:
    token = issue_pending_signup(
        _settings(),
        email="User@Example.com",
        full_name="Mario Rossi",
        cookie_consent=True,
        marketing_consent=True,
    )
    pending = read_pending_signup(_settings(), token)
    assert pending.email == "user@example.com"
    assert pending.full_name == "Mario Rossi"
    assert pending.cookie_consent is True
    assert pending.marketing_consent is True


def test_pending_signup_rejects_tampering_and_expiry() -> None:
    settings = _settings()
    token = issue_pending_signup(
        settings,
        email="user@example.com",
        full_name="Mario Rossi",
        cookie_consent=True,
        marketing_consent=False,
    )
    payload, signature = token.split(".", 1)
    with pytest.raises(PendingSignupError):
        read_pending_signup(settings, f"{payload}x.{signature}")

    expired = issue_pending_signup(
        settings,
        email="user@example.com",
        full_name="Mario Rossi",
        cookie_consent=True,
        marketing_consent=False,
        ttl_seconds=-1,
    )
    with pytest.raises(PendingSignupError):
        read_pending_signup(settings, expired)


def test_rate_limiter_window() -> None:
    now = [0.0]
    limiter = SlidingWindowLimiter(2, 10, clock=lambda: now[0])
    assert limiter.hit("127.0.0.1") is None
    assert limiter.hit("127.0.0.1") is None
    retry_after = limiter.hit("127.0.0.1")
    assert retry_after is not None
    assert retry_after >= 1
    now[0] = 11.0
    assert limiter.hit("127.0.0.1") is None
    assert limiter.hit("other") is None
