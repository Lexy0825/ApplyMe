"""JWT verification: real JWKS over loopback, HS256 fallback, rejections."""

from __future__ import annotations

import json
import socket
import time
from uuid import UUID

import pytest
from helpers import (
    AUDIENCE,
    HS_SECRET,
    USER_ID,
    b64url,
    build_settings,
    make_hs256_token,
    make_rs256_token,
)

from app.core import errors
from app.core.security import ALLOWED_ASYMMETRIC_ALGORITHMS, TokenVerifier, extract_bearer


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


def _handmade_token(header: dict[str, object], *, signature: bytes = b"sig") -> str:
    """A token whose header is under the attacker's control."""
    claims = {"sub": USER_ID, "aud": AUDIENCE, "exp": int(time.time()) + 300}
    encoded_header = b64url(json.dumps(header).encode())
    encoded_claims = b64url(json.dumps(claims).encode())
    return f"{encoded_header}.{encoded_claims}.{b64url(signature)}"


def test_only_the_asymmetric_allowlist_is_supported():
    assert ALLOWED_ASYMMETRIC_ALGORITHMS == {"RS256", "ES256", "EdDSA"}


def test_alg_none_is_rejected(rsa_private_pem, jwks_server):
    verifier = verifier_with_jwks(jwks_server)

    with pytest.raises(errors.ApiError) as info:
        verifier.verify(_handmade_token({"alg": "none", "typ": "JWT"}, signature=b""))

    assert info.value.status_code == 401
    assert info.value.code == errors.UNAUTHORIZED
    assert info.value.message == "Unsupported token algorithm."


def test_unknown_algorithm_is_rejected(rsa_private_pem, jwks_server):
    verifier = verifier_with_jwks(jwks_server)

    for algorithm in ("HS512", "PS256", "RS512", "ES384", "A128KW"):
        with pytest.raises(errors.ApiError) as info:
            verifier.verify(_handmade_token({"alg": algorithm, "typ": "JWT"}))
        assert info.value.status_code == 401
        assert info.value.message == "Unsupported token algorithm."


def test_token_without_an_algorithm_is_rejected(rsa_private_pem, jwks_server):
    verifier = verifier_with_jwks(jwks_server)

    with pytest.raises(errors.ApiError) as info:
        verifier.verify(_handmade_token({"typ": "JWT"}))

    assert info.value.status_code == 401
    assert info.value.message == "Token has no algorithm."


def test_hs256_is_rejected_when_only_jwks_is_configured(rsa_private_pem, jwks_server):
    """An HS256 token must not downgrade a project that uses asymmetric keys."""
    verifier = verifier_with_jwks(jwks_server)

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
