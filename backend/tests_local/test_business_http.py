"""HTTP surface for the standalone business entrypoint."""

from __future__ import annotations

from fastapi.testclient import TestClient
from helpers import HS_SECRET, build_settings, make_hs256_token

from app.business.main import create_business_app
from app.business.routes import business_service
from app.core import errors


class StubService:
    def __init__(self) -> None:
        self.verified = False

    def account_for(self, _user):
        return {
            "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            "company_name": "Acme",
            "work_email": "hr@acme.example",
            "contact_name": "Ada",
            "status": "pending",
        }

    def require_verified(self, _user):
        if not self.verified:
            raise errors.ApiError(
                403,
                "business_not_verified",
                "Account in attesa di verifica.",
            )
        return self.account_for(_user)

    def list_jobs(self, _user):
        self.require_verified(_user)
        return []


def _client(stub: StubService) -> TestClient:
    settings = build_settings(
        supabase_jwt_secret=HS_SECRET,
        business_admin_email="admin@example.com",
    )
    app = create_business_app(settings)
    app.dependency_overrides[business_service] = lambda: stub
    return TestClient(app, raise_server_exceptions=False)


def test_business_health_is_public_and_degraded_without_external_services():
    client = _client(StubService())

    # The business surface keeps its own health view, now under its prefix.
    response = client.get("/business/health")

    assert response.status_code == 200
    assert response.json()["service"] == "applyme-business"
    assert "supabase" in response.json()["missing"]
    client.close()


def test_business_endpoint_requires_token():
    client = _client(StubService())

    response = client.get("/business/v1/job-drafts")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
    client.close()


def test_pending_company_is_forbidden_by_the_route_layer():
    client = _client(StubService())
    token = make_hs256_token()

    response = client.get(
        "/business/v1/job-drafts",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "business_not_verified"
    client.close()


def test_verified_company_reaches_the_route():
    stub = StubService()
    stub.verified = True
    client = _client(stub)
    token = make_hs256_token()

    response = client.get(
        "/business/v1/job-drafts",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json() == []
    client.close()


def test_business_route_validation_uses_the_standard_envelope():
    stub = StubService()
    stub.verified = True
    client = _client(stub)
    token = make_hs256_token()

    response = client.post(
        "/business/v1/job-drafts",
        headers={"Authorization": f"Bearer {token}"},
        json={"title": "", "description": "short"},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    client.close()
