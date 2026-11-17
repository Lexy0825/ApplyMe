from __future__ import annotations

import base64
import json
import time
from uuid import uuid4

import jwt
import pytest
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import ValidationError

from app.api.deps import require_user
from app.api.routes_cv import _validated_pdf
from app.config import Settings
from app.core.captcha import issue_captcha, verify_captcha
from app.core.errors import ApiError
from app.core.rate_limit import SlidingWindowLimiter
from app.core.security import TokenVerifier
from app.core.token_revocation import clear_revocations, revoke_token
from app.core.urls import normalize_external_url
from app.models.profiles import ProfileUpsert


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "supabase_url": "",
        "supabase_jwt_secret": "",
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def _decode_captcha_payload(token: str) -> dict[str, object]:
    encoded = token.split(".", 1)[0]
    padded = encoded + "=" * (-len(encoded) % 4)
    return json.loads(base64.urlsafe_b64decode(padded))


def test_captcha_token_does_not_contain_the_answer() -> None:
    settings = _settings(captcha_secret="test-captcha-secret")
    challenge = issue_captcha(settings)
    payload = _decode_captcha_payload(challenge["token"])

    assert "answer" not in payload
    assert isinstance(payload["answer_hash"], str)
    assert "answer_hash" in payload

    parts = challenge["question"].split()
    answer = int(parts[2]) + int(parts[4].rstrip("?"))
    verify_captcha(settings, challenge["token"], str(answer))
    with pytest.raises(ApiError):
        verify_captcha(settings, challenge["token"], str(answer + 1))


def test_external_urls_require_http_or_https_without_credentials() -> None:
    assert normalize_external_url("https://example.com") == "https://example.com/"
    assert normalize_external_url("http://example.com/path?q=1") == (
        "http://example.com/path?q=1"
    )

    for value in (
        "javascript:alert(1)",
        "data:text/html,hello",
        "//example.com",
        "https://user:pass@example.com",
        "https://",
        "https://example.com/\nnext",
    ):
        with pytest.raises(ValueError):
            normalize_external_url(value)

    with pytest.raises(ValidationError):
        ProfileUpsert(links={"Portfolio": "javascript:alert(1)"})


def test_jwt_rejects_algorithms_outside_the_allowlist() -> None:
    secret = "test-jwt-secret-that-is-at-least-32-bytes-long"
    verifier = TokenVerifier(_settings(supabase_jwt_secret=secret))
    now = int(time.time())
    subject = str(uuid4())
    claims = {
        "sub": subject,
        "aud": "authenticated",
        "role": "authenticated",
        "exp": now + 60,
    }

    valid = jwt.encode(claims, "test-jwt-secret-that-is-at-least-32-bytes-long", algorithm="HS256")
    assert str(verifier.verify(valid).user_id) == subject

    unsupported = jwt.encode(claims, secret, algorithm="HS512")
    with pytest.raises(ApiError) as error:
        verifier.verify(unsupported)
    assert error.value.status_code == 401


def test_revoked_access_token_is_rejected() -> None:
    secret = "test-jwt-secret-that-is-at-least-32-bytes-long"
    verifier = TokenVerifier(_settings(supabase_jwt_secret=secret))
    now = int(time.time())
    claims = {
        "sub": str(uuid4()),
        "aud": "authenticated",
        "role": "authenticated",
        "exp": now + 60,
    }
    token = jwt.encode(claims, secret, algorithm="HS256")
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    clear_revocations()
    assert require_user(credentials, verifier).claims["sub"] == claims["sub"]
    revoke_token(token, now + 60)
    with pytest.raises(ApiError) as error:
        require_user(credentials, verifier)
    assert error.value.status_code == 401
    clear_revocations()


def test_upload_rejects_non_pdf_bytes_and_oversized_files() -> None:
    settings = _settings(max_cv_bytes=16)
    assert _validated_pdf(b"%PDF-1.7", settings) == b"%PDF-1.7"
    with pytest.raises(ApiError):
        _validated_pdf(b"not a pdf", settings)
    with pytest.raises(ApiError):
        _validated_pdf(b"%PDF-" + b"x" * 20, settings)


def test_limiter_can_clear_a_successful_key() -> None:
    now = 0.0

    def clock() -> float:
        return now

    limiter = SlidingWindowLimiter(2, 60, clock=clock)
    assert limiter.hit("user") is None
    assert limiter.hit("user") is None
    assert limiter.hit("user") is not None

    limiter.clear("user")
    assert limiter.hit("user") is None
