"""HTTP surface: auth, error envelope, request id, framework-level failures."""

from __future__ import annotations

import time

from helpers import HS_SECRET, OTHER_USER_ID, make_hs256_token


def test_health_is_public_and_reports_dependencies(api_client):
    # A local .env may hold a real LLM key: the test states its own precondition.
    client = api_client(SUPABASE_URL="", SUPABASE_ANON_KEY="", GROQ_API_KEY="")

    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert "supabase" in body["missing"]
    assert body["mock_mode"] is True
    assert body["dependencies"]["supabase"] is False


def test_missing_token_returns_the_documented_envelope(api_client):
    client = api_client(SUPABASE_JWT_SECRET=HS_SECRET)

    response = client.get("/v1/jobs", headers={"X-Request-Id": "req-abc"})

    assert response.status_code == 401
    error = response.json()["error"]
    assert error["code"] == "unauthorized"
    assert error["message"] == "Missing bearer token."
    assert error["request_id"] == "req-abc"
    assert response.headers["X-Request-Id"] == "req-abc"


def test_request_id_is_generated_when_the_client_sends_none(api_client):
    client = api_client(SUPABASE_JWT_SECRET=HS_SECRET)

    response = client.get("/v1/jobs")

    request_id = response.json()["error"]["request_id"]
    assert len(request_id) == 32
    assert response.headers["X-Request-Id"] == request_id


def test_malformed_token_is_rejected(api_client):
    client = api_client(SUPABASE_JWT_SECRET=HS_SECRET)

    response = client.get("/v1/jobs", headers={"Authorization": "Bearer not-a-jwt"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_expired_token_is_rejected_by_the_api(api_client):
    client = api_client(SUPABASE_JWT_SECRET=HS_SECRET)
    token = make_hs256_token(exp=int(time.time()) - 60)

    response = client.get("/v1/jobs", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Token expired."


def test_valid_token_without_supabase_is_a_503_not_a_crash(api_client):
    client = api_client(
        SUPABASE_JWT_SECRET=HS_SECRET, SUPABASE_URL="", SUPABASE_ANON_KEY=""
    )
    token = make_hs256_token()

    response = client.get("/v1/jobs", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "supabase_not_configured"


def test_estimate_invalidation_is_not_public(api_client):
    client = api_client(SUPABASE_JWT_SECRET=HS_SECRET)

    response = client.post("/v1/estimates/estimate-id/invalidate")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_identity_is_never_taken_from_the_body(api_client):
    client = api_client(SUPABASE_JWT_SECRET=HS_SECRET)

    response = client.post(
        "/v1/runs",
        json={"kind": "search", "intent": {}, "user_id": OTHER_USER_ID},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_unknown_path_uses_the_envelope(api_client):
    client = api_client()

    response = client.get("/definitely-not-here")

    assert response.status_code == 404
    error = response.json()["error"]
    assert error["code"] == "not_found"
    assert error["message"] == "Endpoint not found."
    assert error["request_id"]


def test_wrong_method_uses_the_envelope(api_client):
    client = api_client()

    response = client.delete("/health")

    assert response.status_code == 405
    error = response.json()["error"]
    assert error["code"] == "method_not_allowed"
    assert error["request_id"]


def test_validation_errors_use_the_envelope(api_client):
    from fastapi import Query

    client = api_client()

    def endpoint(limit: int = Query(ge=1)) -> dict:
        return {"limit": limit}

    client.app.add_api_route("/__local/validate", endpoint, methods=["GET"])

    response = client.get("/__local/validate?limit=0")

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"]["fields"]
    assert error["request_id"]


def test_unhandled_errors_stay_inside_the_envelope(api_client):
    client = api_client()

    def boom() -> dict:
        raise RuntimeError("processor exploded")

    client.app.add_api_route("/__local/boom", boom, methods=["GET"])

    response = client.get("/__local/boom")

    assert response.status_code == 500
    error = response.json()["error"]
    assert error["code"] == "internal_error"
    assert error["details"] == {}
    assert error["request_id"]
