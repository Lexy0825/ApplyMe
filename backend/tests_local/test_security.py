"""JWT verification: real JWKS over loopback, HS256 fallback, rejections."""

from __future__ import annotations

import socket
import time
from uuid import UUID

import pytest
from helpers import HS_SECRET, USER_ID, build_settings, make_hs256_token, make_rs256_token

from app.core import errors
from app.core.security import TokenVerifier, extract_bearer


def verifier_with_jwks(jwks_server: str) -> TokenVerifier:
    return TokenVerifier(
        build_settings(supabase_jwks_url=f"{jwks_server}/auth/v1/.well-known/jwks.json")
    )


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_extract_bearer_handles_prefix_and_whitespace():
    assert extract_bearer(None) == ""
    assert extract_bearer("   ") == ""
    assert extract_bearer("  Bearer abc.def ") == "abc.def"
    assert extract_bearer("abc.def") == "abc.def"


def test_rs256_token_is_accepted_through_a_real_jwks(jwks_server, rsa_private_pem):
    verifier = verifier_with_jwks(jwks_server)
    token = make_rs256_token(rsa_private_pem)

    user = verifier.verify(token)

    assert user.user_id == UUID(USER_ID)
    assert user.email == "giulia@example.com"
    assert user.role == "authenticated"
    assert user.token == token
    assert user.is_service is False


def test_bearer_prefix_is_accepted(rsa_private_pem, jwks_server):
    verifier = verifier_with_jwks(jwks_server)
    token = make_rs256_token(rsa_private_pem)
    assert verifier.verify(f"Bearer {token}").user_id == UUID(USER_ID)


def test_hs256_token_is_accepted_with_shared_secret():
    verifier = TokenVerifier(build_settings(supabase_jwt_secret=HS_SECRET))
    user = verifier.verify(make_hs256_token())
    assert user.user_id == UUID(USER_ID)


def test_service_role_claim_is_flagged():
    verifier = TokenVerifier(build_settings(supabase_jwt_secret=HS_SECRET))
    user = verifier.verify(make_hs256_token(role="service_role"))
    assert user.is_service is True


def test_expired_token_is_rejected_with_envelope():
    verifier = TokenVerifier(build_settings(supabase_jwt_secret=HS_SECRET))
    expired = make_hs256_token(exp=int(time.time()) - 1000)

    with pytest.raises(errors.ApiError) as info:
        verifier.verify(expired)

    assert info.value.status_code == 401
    assert info.value.code == errors.UNAUTHORIZED
    envelope = info.value.to_envelope("req-1")
    assert envelope["error"]["request_id"] == "req-1"
    assert envelope["error"]["code"] == "unauthorized"


def test_tampered_signature_is_rejected(rsa_private_pem, jwks_server):
    token = make_rs256_token(rsa_private_pem)
    head, payload, signature = token.split(".")
    tampered = f"{head}.{payload}.{signature[:-4]}AAAA"

    with pytest.raises(errors.ApiError) as info:
        verifier_with_jwks(jwks_server).verify(tampered)

    assert info.value.status_code == 401
    assert info.value.code == errors.UNAUTHORIZED


def test_wrong_audience_is_rejected():
    verifier = TokenVerifier(build_settings(supabase_jwt_secret=HS_SECRET))
    with pytest.raises(errors.ApiError) as info:
        verifier.verify(make_hs256_token(aud="anon"))
    assert info.value.status_code == 401


def test_missing_token_is_rejected():
    verifier = TokenVerifier(build_settings(supabase_jwt_secret=HS_SECRET))
    with pytest.raises(errors.ApiError) as info:
        verifier.verify("")
    assert info.value.status_code == 401
    assert info.value.message == "Missing bearer token."


def test_subject_must_be_a_user_id():
    verifier = TokenVerifier(build_settings(supabase_jwt_secret=HS_SECRET))
    with pytest.raises(errors.ApiError) as info:
        verifier.verify(make_hs256_token(sub="not-a-uuid"))
    assert info.value.status_code == 401


def test_unconfigured_verifier_fails_closed():
    verifier = TokenVerifier(build_settings())
    with pytest.raises(errors.ApiError) as info:
        verifier.verify(make_hs256_token())
    assert info.value.status_code == 503
    assert info.value.code == errors.PROVIDER_NOT_CONFIGURED


def test_unreachable_jwks_is_an_unauthorized_not_a_crash(rsa_private_pem):
    verifier = TokenVerifier(
        build_settings(
            supabase_jwks_url=(
                f"http://127.0.0.1:{free_port()}/auth/v1/.well-known/jwks.json"
            )
        )
    )
    with pytest.raises(errors.ApiError) as info:
        verifier.verify(make_rs256_token(rsa_private_pem))
    assert info.value.status_code == 401
    assert info.value.code == errors.UNAUTHORIZED
