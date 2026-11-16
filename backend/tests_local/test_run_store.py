"""Run listing is part of the observability API and must exist on every store."""

from __future__ import annotations

from datetime import timedelta

from helpers import USER_ID, FakeSupabase, build_settings

from app.agents.base import AgentError, AgentResult
from app.models.enums import AgentName, RunKind
from app.orchestration.runner import Orchestrator
from app.orchestration.store import InMemoryRunStore, SupabaseRunStore


def _run(store: InMemoryRunStore, state: str) -> str:
    row = store.create_run(
        user_id=USER_ID,
        kind="search",
        intent={},
        idempotency_key=None,
        steps_total=1,
    )
    store.set_state(row["id"], state)
    return row["id"]


def test_in_memory_store_lists_newest_first_and_filters_by_state():
    store = InMemoryRunStore()
    failed = _run(store, "failed")
    awaiting = _run(store, "awaiting_selection")
    store.runs[failed]["created_at"] -= timedelta(seconds=1)

    assert [row["id"] for row in store.list_runs(limit=10)] == [awaiting, failed]
    assert [row["id"] for row in store.list_runs(limit=10, state="failed")] == [failed]
    assert len(store.list_runs(limit=1)) == 1


def test_supabase_store_delegates_listing_to_the_run_repository():
    client = FakeSupabase()
    client.table("agent_runs").rows.extend(
        [
            {
                "id": "00000000-0000-0000-0000-000000000001",
                "user_id": USER_ID,
                "kind": "search",
                "state": "failed",
                "intent": {},
                "steps_total": 1,
                "steps_done": 0,
                "created_at": "2026-01-01T00:00:00+00:00",
            },
            {
                "id": "00000000-0000-0000-0000-000000000002",
                "user_id": USER_ID,
                "kind": "letter",
                "state": "completed",
                "intent": {},
                "steps_total": 1,
                "steps_done": 1,
                "created_at": "2026-01-02T00:00:00+00:00",
            },
        ]
    )
    store = SupabaseRunStore(client, USER_ID)

    rows = store.list_runs(limit=1)

    assert len(rows) == 1
    assert rows[0]["id"] == "00000000-0000-0000-0000-000000000002"
    assert store.list_runs(limit=10, state="failed")[0]["id"] == (
        "00000000-0000-0000-0000-000000000001"
    )


class _FlakyProfilingAgent:
    name = "profiling"

    def __init__(self) -> None:
        self.calls = 0

    def run(self, _ctx, _payload):
        self.calls += 1
        if self.calls == 1:
            raise AgentError("temporary upstream failure", code="upstream", transient=True)
        return AgentResult(agent="profiling", output={"facts": []})


def test_resume_retries_a_step_that_exhausted_its_attempts():
    settings = build_settings(step_max_attempts=1, step_timeout_seconds=5)
    store = InMemoryRunStore()
    agent = _FlakyProfilingAgent()
    orchestrator = Orchestrator(
        settings=settings,
        store=store,
        user_id=USER_ID,
        llm=object(),
        data=object(),
        agents={AgentName.PROFILING.value: agent},
    )

    run = orchestrator.start(kind=RunKind.PROFILE)
    failed = orchestrator.execute(run["id"])

    assert failed["state"] == "failed"
    assert failed["error_code"] == "upstream"
    assert store.get_step(run["id"], "profile_extract")["status"] == "failed"

    resumed = orchestrator.resume(run["id"])

    assert resumed["state"] == "awaiting_selection"
    assert agent.calls == 2
    step = store.get_step(run["id"], "profile_extract")
    assert step["status"] == "succeeded"
    assert step["attempt"] == 1
