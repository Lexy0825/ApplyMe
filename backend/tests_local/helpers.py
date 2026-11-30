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

    def delete(self) -> FakeTable:
        self.action = "delete"
        self.calls.append("delete")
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
        if self.action == "delete":
            removed = [row for row in self.rows if row in matched]
            self.rows[:] = [row for row in self.rows if row not in matched]
            return Result(removed)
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

    def list(self, path: str = "", options: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        """PostgREST-like listing: entries directly under ``path``."""
        prefix = f"{path.rstrip('/')}/" if path else ""
        entries: dict[str, dict[str, Any]] = {}
        for name in self.objects:
            if not name.startswith(prefix):
                continue
            rest = name[len(prefix) :]
            head, _, tail = rest.partition("/")
            if tail:
                entries.setdefault(head, {"name": head, "id": None})
            else:
                entries.setdefault(head, {"name": head, "id": "object"})
        rows = list(entries.values())
        options = options or {}
        offset = int(options.get("offset") or 0)
        limit = int(options.get("limit") or 100)
        return rows[offset : offset + limit]

    def remove(self, paths: list[str]) -> dict[str, Any]:
        for path in paths:
            self.objects.pop(path, None)
        return {"removed": list(paths)}


class FakeStorage:
    def __init__(self) -> None:
        self.buckets: dict[str, FakeStorageBucket] = {}

    def from_(self, name: str) -> FakeStorageBucket:
        return self.buckets.setdefault(name, FakeStorageBucket())


class FakeRpc:
    """In-memory version of the SQL functions the app calls.

    Mirrors `consume_quota` and `usage_counts` from migration 0016 closely
    enough to test the API surface offline; the real SQL, including the
    advisory lock, is exercised by ``tests_integration`` against Postgres.
    """

    def __init__(self, db: FakeSupabase, name: str, params: dict[str, Any]) -> None:
        self.db = db
        self.name = name
        self.params = params

    def execute(self) -> Result:
        if self.name == "consume_quota":
            return Result([self._consume()])
        if self.name == "usage_counts":
            return Result(self._counts())
        if self.name == "consume_ai_credits":
            return Result([self._consume_credits()])
        if self.name == "ai_credits_summary":
            return Result([self._credits_summary()])
        if self.name == "rate_limit_hit":
            return Result([self._rate_limit()])
        raise ValueError(f"unexpected rpc: {self.name}")

    def _rate_limit(self) -> int:
        from datetime import UTC, datetime, timedelta
        from math import ceil

        key = str(self.params.get("p_key"))
        limit = int(self.params.get("p_limit") or 1)
        window = int(self.params.get("p_window_seconds") or 60)
        now = datetime.now(UTC)
        cutoff = now - timedelta(seconds=window)
        hits = self.db.tables.setdefault("rate_limit_hits", [])
        hits[:] = [
            hit
            for hit in hits
            if hit.get("key") != key or hit.get("hit_at") >= cutoff
        ]
        mine = [hit for hit in hits if hit.get("key") == key]
        if len(mine) >= limit:
            oldest = min(hit["hit_at"] for hit in mine)
            return max(1, ceil((oldest + timedelta(seconds=window) - now).total_seconds()))
        hits.append({"key": key, "hit_at": now})
        return 0

    def _rows(self, kind: str | None = None) -> list[dict[str, Any]]:
        rows = self.db.tables.setdefault("usage_events", [])
        return [
            row
            for row in rows
            if str(row.get("user_id")) == str(self.params.get("p_user_id"))
            and (kind is None or row.get("kind") == kind)
        ]

    def _all_user_rows(self) -> list[dict[str, Any]]:
        rows = self.db.tables.setdefault("usage_events", [])
        return [
            row
            for row in rows
            if str(row.get("user_id")) == str(self.params.get("p_user_id"))
        ]

    def _credits_summary(self) -> dict[str, Any]:
        plan = "free"
        for row in self.db.tables.get("profiles", []):
            if str(row.get("id")) == str(self.params.get("p_user_id")):
                plan = str(row.get("plan") or "free")
        used = max(0, sum(int(row.get("credits") or 0) for row in self._all_user_rows()))
        return {"plan": plan, "used": used}

    def _consume_credits(self) -> dict[str, Any]:
        from datetime import UTC, datetime, timedelta
        from uuid import uuid4

        kind = str(self.params.get("p_kind"))
        cost = int(self.params.get("p_cost") or 0)
        limit = int(self.params.get("p_limit") or 0)
        key = self.params.get("p_idempotency_key")
        rows = self._all_user_rows()
        used = max(0, sum(int(row.get("credits") or 0) for row in rows))
        resets_at = (datetime.now(UTC) + timedelta(days=30)).isoformat()
        for row in rows:
            if key and row.get("kind") == kind and row.get("idempotency_key") == key:
                return {
                    "allowed": True,
                    "used": used,
                    "max_credits": limit,
                    "resets_at": resets_at,
                    "event_id": row["id"],
                }
        if used + cost > limit:
            return {
                "allowed": False,
                "used": used,
                "max_credits": limit,
                "resets_at": resets_at,
                "event_id": None,
            }
        row = {
            "id": str(uuid4()),
            "user_id": self.params.get("p_user_id"),
            "kind": kind,
            "credits": cost,
            "source": "ai_credits",
            "tokens_in": 0,
            "tokens_out": 0,
            "model": None,
            "idempotency_key": key,
            "created_at": datetime.now(UTC).isoformat(),
        }
        self.db.tables["usage_events"].append(row)
        return {
            "allowed": True,
            "used": used + cost,
            "max_credits": limit,
            "resets_at": resets_at,
            "event_id": row["id"],
        }

    def _consume(self) -> dict[str, Any]:
        from datetime import UTC, datetime, timedelta
        from uuid import uuid4

        kind = str(self.params.get("p_kind"))
        monthly_limit = int(self.params.get("p_monthly_limit") or 0)
        daily_limit = int(self.params.get("p_daily_limit") or 0)
        key = self.params.get("p_idempotency_key")
        existing = self._rows(kind)
        resets_at = (datetime.now(UTC) + timedelta(days=1)).isoformat()
        for row in existing:
            if key and row.get("idempotency_key") == key:
                return {
                    "allowed": True,
                    "used": len(existing),
                    "daily_used": len(existing),
                    "max_monthly": monthly_limit,
                    "max_daily": daily_limit,
                    "resets_at": resets_at,
                    "event_id": row["id"],
                }
        over_monthly = monthly_limit > 0 and len(existing) >= monthly_limit
        over_daily = daily_limit > 0 and len(existing) >= daily_limit
        if over_monthly or over_daily:
            return {
                "allowed": False,
                "used": len(existing),
                "daily_used": len(existing),
                "max_monthly": monthly_limit,
                "max_daily": daily_limit,
                "resets_at": resets_at,
                "event_id": None,
            }
        row = {
            "id": str(uuid4()),
            "user_id": self.params.get("p_user_id"),
            "kind": kind,
            "tokens_in": 0,
            "tokens_out": 0,
            "model": None,
            "idempotency_key": key,
            "created_at": datetime.now(UTC).isoformat(),
        }
        self.db.tables["usage_events"].append(row)
        return {
            "allowed": True,
            "used": len(existing) + 1,
            "daily_used": len(existing) + 1,
            "max_monthly": monthly_limit,
            "max_daily": daily_limit,
            "resets_at": resets_at,
            "event_id": row["id"],
        }

    def _counts(self) -> list[dict[str, Any]]:
        return [
            {"kind": kind, "used": len(self._rows(kind)), "daily_used": len(self._rows(kind))}
            for kind in ("profile", "search", "tailoring", "letter", "send")
        ]


class FakeSupabase:
    """Minimal stand-in for ``supabase.Client`` (tables, storage, rpc)."""

    def __init__(self) -> None:
        self.tables: dict[str, list[dict[str, Any]]] = {}
        self.storage = FakeStorage()

    def table(self, name: str) -> FakeTable:
        return FakeTable(self.tables.setdefault(name, []))

    def rpc(self, name: str, params: dict[str, Any] | None = None) -> FakeRpc:
        return FakeRpc(self, name, params or {})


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
