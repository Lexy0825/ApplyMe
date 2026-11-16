"""Offline end-to-end exercise of the A2A2U engine.

Runs the real state machine, agents and fixture sources with the deterministic
fake LLM and an in-memory store: no Supabase project, no network, no keys.

    uv run python scripts/demo_offline_run.py

Exits non-zero if any invariant fails.
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.agents.data import NullAgentData  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.core.errors import ApiError  # noqa: E402
from app.llm.fake import FakeProvider  # noqa: E402
from app.orchestration.machine import assert_transition, guard_letter  # noqa: E402
from app.orchestration.runner import Orchestrator  # noqa: E402
from app.orchestration.store import InMemoryRunStore  # noqa: E402
from app.sources.indeed import IndeedSource  # noqa: E402
from app.sources.linkedin import LinkedInSource  # noqa: E402
from app.sources.registry import SourceRegistry  # noqa: E402

CV_TEXT = """Mario Demo
Backend engineer
Competenze: Python, FastAPI, PostgreSQL, Docker
Esperienza: 5 anni in sviluppo di API e pipeline dati
"""


def _check(label: str, condition: bool) -> None:
    status = "ok  " if condition else "FAIL"
    print(f"[{status}] {label}")
    if not condition:
        raise SystemExit(1)


def main() -> int:
    settings = get_settings().model_copy(update={"llm_provider": "fake"})
    data = NullAgentData()
    data.cv_versions["cv-1"] = {
        "id": "cv-1",
        "status": "approved",
        "content": {"headline": "Backend engineer", "skills": ["Python", "FastAPI"]},
    }
    store = InMemoryRunStore()
    registry = SourceRegistry({"indeed": IndeedSource(), "linkedin": LinkedInSource()})
    orchestrator = Orchestrator(
        settings=settings,
        store=store,
        user_id="00000000-0000-0000-0000-000000000000",
        llm=FakeProvider(),
        data=data,
        sources=registry,
    )

    # 1. Full flow: profiling → searching → ranking → awaiting_selection
    run = orchestrator.start(
        kind="full",
        intent={
            "cv_text": CV_TEXT,
            "locale": "it",
            "filters": {"keywords": "python", "limit": 5},
        },
    )
    final = orchestrator.execute(str(run["id"]))
    _check("full run reaches awaiting_selection", final["state"] == "awaiting_selection")
    _check("four steps recorded", len(orchestrator.store.list_steps(str(run["id"]))) == 4)
    _check("facts extracted", len(data.facts) > 0)
    _check("jobs stored", len(data.jobs) > 0)
    _check("matches ranked", len(data.matches) > 0)
    _check("breakdown is auditable", "components" in (data.matches[0]["breakdown"] or {}))
    _check("ranking uses the extracted skills", data.matches[0]["score"] > 0)
    skills_component = next(
        component
        for component in data.matches[0]["breakdown"]["components"]
        if component["key"] == "skills"
    )
    _check("skill component is non-zero", skills_component["score"] > 0)
    messages = orchestrator.store.list_messages(str(run["id"]))
    _check(
        "every message is a typed envelope",
        all(message["type"] in {"handoff", "result", "error"} for message in messages),
    )

    # 2. Tailoring on the first stored job
    job_id = next(iter(data.jobs))
    tailoring_run = orchestrator.start(
        kind="tailoring",
        intent={
            "tailoring_id": "tailoring-1",
            "job_id": job_id,
            "base_version_id": "cv-1",
            "instructions": "Evidenzia Python",
        },
    )
    tailoring_final = orchestrator.execute(str(tailoring_run["id"]))
    _check("tailoring awaits review", tailoring_final["state"] == "awaiting_review")
    _check("proposal stored", data.tailorings.get("tailoring-1", {}).get("status") == "proposed")

    # 3. Cover letter (approved CV version)
    letter_run = orchestrator.start(
        kind="letter",
        intent={"letter_id": "letter-1", "job_id": job_id, "cv_version_id": "cv-1"},
    )
    letter_final = orchestrator.execute(str(letter_run["id"]))
    _check("letter awaits approval", letter_final["state"] == "awaiting_approval")
    _check("letter draft stored", bool(data.letters.get("letter-1", {}).get("content")))

    # 4. Guards
    try:
        guard_letter(cv_version_status="draft")
        _check("guard blocks a draft CV", False)
    except ApiError as exc:
        _check("guard blocks a draft CV", exc.code == "approval_required")

    try:
        assert_transition("completed", "letter")
        _check("illegal transition rejected", False)
    except ApiError as exc:
        _check("illegal transition rejected", exc.code == "transition_not_allowed")

    # 5. Human decision closes the run
    decided = orchestrator.decide(str(letter_run["id"]), decision="approve", note="ok")
    _check("decision completes the run", decided["state"] == "completed")
    _check("audit trail written", len(store.audit) >= 3)

    # 6. Retry policy: a step budget failure is retried, then fails the run
    class _BrokenAgent:
        name = "profiling"

        def run(self, ctx, payload):  # noqa: ANN001, ANN202
            from app.agents.base import AgentError

            raise AgentError("boom", code="provider_error", transient=False)

    broken = Orchestrator(
        settings=settings.model_copy(update={"step_max_attempts": 2}),
        store=InMemoryRunStore(),
        user_id="00000000-0000-0000-0000-000000000000",
        llm=FakeProvider(),
        data=NullAgentData(),
        sources=registry,
        agents={"profiling": _BrokenAgent()},
    )
    broken_run = broken.start(kind="profile", intent={"cv_text": CV_TEXT})
    broken_final = broken.execute(str(broken_run["id"]))
    _check("failed run records the error code", broken_final["state"] == "failed")
    _check("dead-letter keeps the code", broken_final["error_code"] == "provider_error")

    print("\nAll offline checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
