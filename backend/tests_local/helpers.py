"""Shared constants, token builders and in-process doubles.

Nothing here talks to the network: PostgREST becomes a dict-backed table store
and HTTP clients are rebuilt on ``httpx.MockTransport``.
"""

from __future__ import annotations

import base64
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import jwt

from app.config import Settings

TESTS_DIR = Path(__file__).resolve().parent
FIXTURES_DIR = TESTS_DIR / "fixtures"

USER_ID = "3f1a2c4e-5b6d-4e8f-9a0b-1c2d3e4f5a6b"
OTHER_USER_ID = "8c7d6e5f-4a3b-4c2d-9e1f-0a1b2c3d4e5f"
AUDIENCE = "authenticated"
KID = "local-test-kid"
HS_SECRET = "local-test-hs256-secret-value-0123456789"


def b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def build_settings(**overrides: Any) -> Settings:
    """Settings with no env-file, no credentials, no enabled sources."""
    base: dict[str, Any] = {
        "app_env": "test",
        "log_level": "ERROR",
        "groq_api_key": "",
        "sources_enabled": "",
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)


def _claims(**overrides: Any) -> dict[str, Any]:
    now = int(time.time())
    claims: dict[str, Any] = {
        "sub": USER_ID,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + 300,
        "role": "authenticated",
        "email": "giulia@example.com",
    }
    claims.update(overrides)
    return claims


def make_rs256_token(private_pem: bytes, **overrides: Any) -> str:
    return jwt.encode(
        _claims(**overrides), private_pem, algorithm="RS256", headers={"kid": KID}
    )


def make_hs256_token(secret: str = HS_SECRET, **overrides: Any) -> str:
    return jwt.encode(_claims(**overrides), secret, algorithm="HS256")


def load_fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


# --- PostgREST double -----------------------------------------------------
class Result:
    def __init__(self, data: list[dict[str, Any]] | None = None) -> None:
        self.data = data or []


class FakeTable:
    """The slice of the PostgREST builder the app actually uses."""

    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows
        self.action = "select"
        self.filters: list[tuple[str, Any]] = []
        self._in_filters: list[tuple[str, list[str]]] = []
        self._order: tuple[str, bool] | None = None
        self.payload: dict[str, Any] = {}
        self.max_rows: int | None = None
        self.calls: list[str] = []

    def select(self, *_args: Any, **_kwargs: Any) -> FakeTable:
        self.action = "select"
        self.calls.append("select")
        return self

    def insert(self, payload: dict[str, Any]) -> FakeTable:
        self.action = "insert"
        self.payload = dict(payload)
        self.calls.append("insert")
        return self

    def upsert(self, payload: dict[str, Any], **_kwargs: Any) -> FakeTable:
        self.action = "upsert"
        if isinstance(payload, list):
            self.payload = [dict(p) for p in payload]
        else:
            self.payload = dict(payload)
        self.calls.append("upsert")
        return self

    def in_(self, column: str, values: list[Any]) -> FakeTable:
        self._in_filters = getattr(self, "_in_filters", [])
        self._in_filters.append((column, [str(v) for v in values]))
        self.calls.append("in_")
        return self

    def is_(self, column: str, value: str) -> FakeTable:
        if value == "null":
            self.filters.append((column, None))
        else:
            self.filters.append((column, value))
        self.calls.append("is_")
        return self

    def order(
        self, column: str, *, desc: bool = False, nullsfirst: bool = False, **_kwargs: Any
    ) -> FakeTable:
        self._order = (column, desc)
        self.calls.append("order")
        return self

    def update(self, payload: dict[str, Any]) -> FakeTable:
        self.action = "update"
        self.payload = dict(payload)
        self.calls.append("update")
        return self

    def eq(self, column: str, value: Any) -> FakeTable:
        self.filters.append((column, value))
        return self

    def limit(self, count: int) -> FakeTable:
        self.max_rows = count
        return self

    def _matches(self) -> list[dict[str, Any]]:
        result = [
            row
            for row in self.rows
            if all(
                (row.get(column) is None if value is None else str(row.get(column)) == str(value))
                for column, value in self.filters
            )
        ]
        for column, values in getattr(self, "_in_filters", []):
            result = [row for row in result if str(row.get(column)) in values]
        return result

    def _apply_order(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        order = getattr(self, "_order", None)
        if order:
            column, desc = order
            rows = sorted(rows, key=lambda r: str(r.get(column) or ""), reverse=desc)
        return rows

    def execute(self) -> Result:
        self._in_filters = getattr(self, "_in_filters", [])
        if self.action == "insert":
            import uuid as _uuid
            row = {"id": str(_uuid.uuid4()), **self.payload}
            self.rows.append(row)
            return Result([row])
        if self.action == "upsert":
            payload = self.payload
            if isinstance(payload, list):
                rows = []
                for item in payload:
                    import uuid as _uuid
                    row = {"id": str(_uuid.uuid4()), **item}
                    self.rows.append(row)
                    rows.append(row)
                return Result(rows)
            # single upsert: check if a row with same id/external_id exists
            existing = None
            for r in self.rows:
                if self.payload.get("id") and r.get("id") == self.payload.get("id"):
                    existing = r
                    break
                if self.payload.get("source_id") and self.payload.get("external_id") and \
                   r.get("source_id") == self.payload.get("source_id") and \
                   r.get("external_id") == self.payload.get("external_id"):
                    existing = r
                    break
            if existing:
                existing.update(self.payload)
                return Result([existing])
            import uuid as _uuid
            row = {"id": str(_uuid.uuid4()), **self.payload}
            self.rows.append(row)
            return Result([row])
        matched = self._matches()
        matched = self._apply_order(matched)
        if self.action == "update":
            for row in matched:
                row.update(self.payload)
            return Result(matched)
        return Result(matched[: self.max_rows] if self.max_rows else matched)


class FakeStorageBucket:
    """The Storage calls the app makes: ticket, download, remove."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def create_signed_upload_url(self, path: str) -> dict[str, Any]:
        return {"token": "fake-token", "signedURL": f"/object/upload/sign/fake/{path}"}

    def create_signed_url(self, path: str, expires_in: int) -> dict[str, Any]:
        return {"signedURL": f"https://example.invalid/{path}?expires={expires_in}"}

    def download(self, path: str) -> bytes:
        return self.objects[path]

    def remove(self, paths: list[str]) -> dict[str, Any]:
        for path in paths:
            self.objects.pop(path, None)
        return {"removed": list(paths)}


class FakeStorage:
    def __init__(self) -> None:
        self.buckets: dict[str, FakeStorageBucket] = {}

    def from_(self, name: str) -> FakeStorageBucket:
        return self.buckets.setdefault(name, FakeStorageBucket())


class FakeSupabase:
    """Minimal stand-in for ``supabase.Client`` (tables and storage)."""

    def __init__(self) -> None:
        self.tables: dict[str, list[dict[str, Any]]] = {}
        self.storage = FakeStorage()

    def table(self, name: str) -> FakeTable:
        return FakeTable(self.tables.setdefault(name, []))


# --- HTTP double ----------------------------------------------------------
def install_fake_httpx(
    monkeypatch, handler: Callable[[httpx.Request], httpx.Response]
) -> list[dict[str, Any]]:
    """Patch ``httpx.Client`` so modules under test use a MockTransport.

    Returns the ``Client(**kwargs)`` calls, so a test can assert which timeout
    the production code asked for.
    """
    real_client = httpx.Client
    calls: list[dict[str, Any]] = []

    class FakeClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            calls.append(kwargs)
            self._client = real_client(
                transport=httpx.MockTransport(handler), timeout=kwargs.get("timeout")
            )

        def __enter__(self) -> FakeClient:
            return self

        def __exit__(self, *_exc: Any) -> None:
            self._client.close()

        def get(self, url: str, **kwargs: Any) -> httpx.Response:
            return self._client.get(url, **kwargs)

        def post(self, url: str, **kwargs: Any) -> httpx.Response:
            return self._client.post(url, **kwargs)

        def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
            return self._client.request(method, url, **kwargs)

    monkeypatch.setattr(httpx, "Client", FakeClient)
    return calls


def json_response(
    payload: Any, status_code: int = 200, headers: dict[str, str] | None = None
) -> httpx.Response:
    return httpx.Response(
        status_code,
        content=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", **(headers or {})},
    )
