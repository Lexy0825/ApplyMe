"""Regression: the documented keyset cursor must actually reach the query.

Before this test the router accepted ``?cursor=`` and silently ignored it, so a
client walking pages saw the first page again. The repository now applies the
keyset filter and the router forwards the cursor.
"""

from __future__ import annotations

from types import SimpleNamespace

from helpers import USER_ID

from app.api import routes_jobs
from app.core.pagination import encode_cursor
from app.db.repositories.jobs import JobRepository


class Result:
    def __init__(self, rows):
        self.data = rows


class RecordingQuery:
    """Records builder calls so the emitted PostgREST filter can be asserted."""

    def __init__(self, rows: list[dict]) -> None:
        self.rows = rows
        self.log: list[tuple] = []

    def select(self, *args, **kwargs):
        self.log.append(("select", args))
        return self

    def eq(self, *args):
        self.log.append(("eq", args))
        return self

    def or_(self, expression: str):
        self.log.append(("or_", expression))
        return self

    def ilike(self, *args):
        self.log.append(("ilike", args))
        return self

    def order(self, *args, **kwargs):
        self.log.append(("order", args, kwargs))
        return self

    def limit(self, count: int):
        self.log.append(("limit", count))
        return self

    def execute(self):
        return Result(self.rows)


class RecordingClient:
    def __init__(self, rows: list[dict]) -> None:
        self.query = RecordingQuery(rows)

    def table(self, _name: str) -> RecordingQuery:
        return self.query


def test_repository_applies_the_keyset_filter():
    client = RecordingClient([{"id": "job-1", "posted_at": "2026-11-11T10:00:00Z"}])
    cursor = encode_cursor("2026-11-11T10:00:00Z", "job-9")

    JobRepository(client).search(limit=5, cursor=cursor)

    filters = [entry for entry in client.query.log if entry[0] == "or_"]
    assert filters == [
        (
            "or_",
            'posted_at.lt."2026-11-11T10:00:00Z",'
            'and(posted_at.eq."2026-11-11T10:00:00Z",id.lt.job-9)',
        )
    ]
    assert ("order", ("posted_at",), {"desc": True, "nullsfirst": False}) in client.query.log
    assert ("limit", 5) in client.query.log


def test_repository_without_cursor_has_no_keyset_filter():
    client = RecordingClient([])
    JobRepository(client).search(limit=5)
    assert [entry for entry in client.query.log if entry[0] == "or_"] == []


def test_router_forwards_the_cursor_to_the_repository(monkeypatch):
    captured: dict = {}

    class StubJobRepository:
        def __init__(self, _client) -> None:
            pass

        def search(self, **kwargs):
            captured.update(kwargs)
            return []

    monkeypatch.setattr(routes_jobs, "JobRepository", StubJobRepository)
    monkeypatch.setattr(
        routes_jobs,
        "SavedJobRepository",
        lambda *args, **kwargs: SimpleNamespace(saved_ids=lambda: set()),
    )
    monkeypatch.setattr(
        routes_jobs,
        "EstimateRepository",
        lambda *args: SimpleNamespace(for_job=lambda *a, **k: []),
    )

    page = routes_jobs.list_jobs(
        user=SimpleNamespace(user_id=USER_ID),
        client=object(),
        keywords=None,
        location=None,
        remote=None,
        source_id=None,
        limit=10,
        cursor="cursor-value",
    )

    assert captured["cursor"] == "cursor-value"
    assert page.items == []


def test_page_without_a_publish_date_does_not_emit_a_cursor(monkeypatch):
    rows = [{"id": f"job-{index}", "posted_at": None} for index in range(3)]

    class StubJobRepository:
        def __init__(self, _client) -> None:
            pass

        def search(self, **_kwargs):
            return rows

    monkeypatch.setattr(routes_jobs, "JobRepository", StubJobRepository)
    monkeypatch.setattr(
        routes_jobs,
        "SavedJobRepository",
        lambda *args, **kwargs: SimpleNamespace(saved_ids=lambda: set()),
    )
    monkeypatch.setattr(
        routes_jobs,
        "EstimateRepository",
        lambda *args: SimpleNamespace(for_job=lambda *a, **k: []),
    )
    monkeypatch.setattr(
        routes_jobs, "job_out", lambda row, **kwargs: {"id": row["id"], "posted_at": None}
    )

    page = routes_jobs.list_jobs(
        user=SimpleNamespace(user_id=USER_ID),
        client=object(),
        keywords=None,
        location=None,
        remote=None,
        source_id=None,
        limit=1,
        cursor=None,
    )

    assert page.has_more is True
    assert page.next_cursor is None, "no cursor is better than a cursor that skips rows"
