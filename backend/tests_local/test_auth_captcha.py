from __future__ import annotations

import time

import pytest
from helpers import build_settings

from app.core import errors
from app.core.captcha import issue_captcha, verify_captcha


def _settings():
    return build_settings(
        supabase_service_role_key="local-test-service-role-key",
        captcha_secret="local-test-captcha-secret",
        captcha_ttl_seconds=600,
    )


def _answer_for(question: str) -> str:
    # "Quanto fa 4 + 7?" -> 11
    left, right = question.removeprefix("Quanto fa ").removesuffix("?").split(" + ")
    return str(int(left) + int(right))


def test_captcha_accepts_the_signed_answer() -> None:
    challenge = issue_captcha(_settings())
    verify_captcha(_settings(), challenge["token"], _answer_for(challenge["question"]))


def test_captcha_rejects_a_wrong_answer() -> None:
    challenge = issue_captcha(_settings())
    with pytest.raises(errors.ApiError) as caught:
        verify_captcha(_settings(), challenge["token"], "999")
    assert caught.value.code == errors.CAPTCHA_INVALID


def test_captcha_rejects_expired_tokens() -> None:
    settings = _settings()
    challenge = issue_captcha(settings, ttl_seconds=1)
    time.sleep(1.1)
    with pytest.raises(errors.ApiError) as caught:
        verify_captcha(settings, challenge["token"], _answer_for(challenge["question"]))
    assert caught.value.code == errors.CAPTCHA_INVALID
