"""Run executor: timeouts, retries, idempotency and observable state.

The runner is the only place that moves a run between states. It walks the plan
described in :mod:`app.orchestration.machine`, executes one agent per step and
records everything that happened.
"""

from __future__ import annotations

import random
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from dataclasses import dataclass, field
from typing import Any

from app.agents.base import Agent, AgentContext, AgentDataAccess, AgentError, AgentResult
from app.agents.registry import build_agents
from app.config import Settings
from app.core import errors
from app.core.time import to_iso, utcnow
from app.llm.base import LLMProvider
from app.llm.pricing import estimate_cost_usd
from app.logging import get_logger
from app.models.enums import RunKind, RunState
from app.orchestration.machine import (
    StepSpec,
    assert_transition,
    initial_state,
    is_terminal,
    plan_for,
)
from app.orchestration.store import RunStore

logger = get_logger("orchestration")


def _call_with_timeout(fn: Any, timeout: float) -> Any:
    """Run ``fn`` with a wall-clock budget.

    A Python thread cannot be killed, so a hung upstream call keeps its thread
    alive after the timeout; the run is marked failed and the abandoned thread
    is documented as a known limitation instead of being hidden.
    """
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="agent")
    future = executor.submit(fn)
    try:
        return future.result(timeout=timeout)
    except FutureTimeout as exc:
        raise AgentError(
            f"Agent step exceeded its {timeout:.0f}s budget.", code="step_timeout", transient=True
        ) from exc
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


@dataclass(slots=True)
class Orchestrator:
    settings: Settings
    store: RunStore
    user_id: str
    llm: LLMProvider
    data: AgentDataAccess
    sources: Any = None
    agents: dict[str, Agent] = field(default_factory=build_agents)

    # --- lifecycle --------------------------------------------------------
    def start(
        self,
        *,
        kind: RunKind | str,
        intent: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        # A retried request must reuse the run it already created instead of
        # failing on the unique index (user_id, idempotency_key).
        if idempotency_key:
            existing = self.store.find_run_by_idempotency_key(idempotency_key)
            if existing:
                return existing

        plan = plan_for(kind)
        try:
            run = self.store.create_run(
                user_id=self.user_id,
                kind=str(kind),
                intent=intent or {},
                idempotency_key=idempotency_key,
                steps_total=len(plan),
            )
        except errors.ApiError as exc:
            if idempotency_key and exc.status_code == 409:
                existing = self.store.find_run_by_idempotency_key(idempotency_key)
                if existing:
                    return existing
            raise
        now = to_iso(utcnow())
        self.store.set_state(
            run["id"],
            initial_state(kind).value,
            started_at=now,
        )
        self.store.record_audit(
            action="run_started",
            entity_type="agent_run",
            entity_id=run["id"],
            metadata={"kind": str(kind)},
        )
        return self.store.get_run(run["id"]) or run

    def execute(self, run_id: str, *, retry_failed: bool = False) -> dict[str, Any]:
        run = self._require_run(run_id)
        if is_terminal(run["state"]):
            return run

        plan = plan_for(run["kind"])
        for spec in plan:
            run = self._require_run(run_id)
            if is_terminal(run["state"]):
                break

            step = self.store.get_step(run_id, spec.key)
            if step and step.get("status") == "succeeded":
                # Idempotent replay: the step already produced its output.
                self._advance(run_id, spec, already_done=True)
                continue

            if not self._run_step(
                run,
                spec,
                step,
                reset_attempts=retry_failed and bool(step and step.get("status") == "failed"),
            ):
                break

        return self._finalise(run_id)

    def resume(self, run_id: str) -> dict[str, Any]:
        run = self._require_run(run_id)
        if run["state"] == RunState.FAILED.value:
            self.store.set_state(
                run_id,
                initial_state(run["kind"]).value,
                error_code=None,
                error_message=None,
                finished_at=None,
            )
            # A failed step may have consumed its whole attempt budget. An
            # explicit resume is the human decision to try it again, so give
            # that step a fresh budget instead of returning immediately.
            return self.execute(run_id, retry_failed=True)
        return self.execute(run_id)

    def cancel(self, run_id: str) -> dict[str, Any]:
        run = self._require_run(run_id)
        if is_terminal(run["state"]):
            return run
        assert_transition(run["state"], RunState.CANCELLED)
        self.store.set_state(
            run_id,
            RunState.CANCELLED.value,
            finished_at=to_iso(utcnow()),
        )
        self.store.record_audit(
            action="run_cancelled", entity_type="agent_run", entity_id=run_id
        )
        return self._require_run(run_id)

    def decide(
        self,
        run_id: str,
        *,
        decision: str,
        note: str | None = None,
    ) -> dict[str, Any]:
        """Apply a human decision at an approval gate."""
        run = self._require_run(run_id)
        state = RunState(run["state"])
        decision = (decision or "").lower()

        if state is RunState.AWAITING_SELECTION:
            target = RunState.TAILORING if decision == "select" else RunState.COMPLETED
        elif state is RunState.AWAITING_REVIEW:
            target = RunState.LETTER if decision == "approve" else RunState.COMPLETED
        elif state is RunState.AWAITING_APPROVAL:
            target = RunState.COMPLETED
        else:
            raise errors.ApiError(
                409,
                errors.TRANSITION_NOT_ALLOWED,
                f"Run is not waiting for a decision (state={run['state']}).",
            )

        assert_transition(state, target)
        extra: dict[str, Any] = {}
        if is_terminal(target):
            extra["finished_at"] = to_iso(utcnow())
        if note:
            extra["error_message"] = None
        self.store.set_state(run_id, target.value, **extra)
        self.store.add_message(
            run_id=run_id,
            from_agent="user",
            to_agent="orchestrator",
            type="approval_decision",
            payload={"decision": decision, "note": note, "to_state": target.value},
        )
        self.store.record_audit(
            action="approval_decision",
            entity_type="agent_run",
            entity_id=run_id,
            metadata={"decision": decision, "state": target.value},
        )
        return self._require_run(run_id)

    # --- internals --------------------------------------------------------
    def _require_run(self, run_id: str) -> dict[str, Any]:
        run = self.store.get_run(run_id)
        if not run:
            raise errors.not_found("agent_run", run_id)
        return run

    def _context(self, run: dict[str, Any], spec: StepSpec) -> AgentContext:
        return AgentContext(
            user_id=self.user_id,
            run_id=str(run["id"]),
            step_key=spec.key,
            settings=self.settings,
            llm=self.llm,
            data=self.data,
            sources=self.sources,
        )

    def _payload_for(self, run: dict[str, Any], spec: StepSpec) -> dict[str, Any]:
        intent = dict(run.get("intent") or {})
        if spec.key == "job_search":
            return {"filters": intent.get("filters") or {}}
        if spec.key == "salary_estimates":
            # The step works on what the search step stored, so the job ids come
            # from the recorded step output instead of a fresh catalogue scan.
            return {
                "job_ids": self._job_ids_from_run(str(run["id"])),
                "filters": intent.get("filters") or {},
            }
        if spec.key == "ranking":
            # Rank exactly the listings returned by this search. A fresh
            # catalogue scan can miss older results and leave stale scores.
            return {**intent, "job_ids": self._job_ids_from_run(str(run["id"]))}
        return intent

    def _job_ids_from_run(self, run_id: str) -> list[str]:
        step = self.store.get_step(run_id, "job_search")
        output = (step or {}).get("output") or {}
        # The store keeps result.model_dump(), which nests the agent output.
        agent_output = output.get("output") if isinstance(output.get("output"), dict) else output
        return [str(job_id) for job_id in (agent_output.get("job_ids") or []) if job_id]

    def _run_step(
        self,
        run: dict[str, Any],
        spec: StepSpec,
        step: dict[str, Any] | None,
        *,
        reset_attempts: bool = False,
    ) -> bool:
        run_id = str(run["id"])
        agent = self.agents.get(spec.agent.value)
        if agent is None:
            self._fail(run_id, spec, "agent_missing", f"No agent for {spec.agent.value}")
            return False

        payload = self._payload_for(run, spec)
        self.store.add_message(
            run_id=run_id,
            from_agent="orchestrator",
            to_agent=spec.agent.value,
            type="handoff",
            payload={"step_key": spec.key, "input_keys": sorted(payload)},
        )

        starting_attempt = 0 if reset_attempts else int((step or {}).get("attempt") or 0)
        max_attempts = max(1, int(self.settings.step_max_attempts))

        for attempt in range(starting_attempt + 1, max_attempts + 1):
            started = time.monotonic()
            self.store.set_step(
                run_id=run_id,
                step_key=spec.key,
                agent=spec.agent.value,
                status="running",
                attempt=attempt,
                max_attempts=max_attempts,
                payload=payload,
            )
            try:
                result = _call_with_timeout(
                    lambda: agent.run(self._context(run, spec), payload),
                    timeout=float(self.settings.step_timeout_seconds),
                )
            except AgentError as exc:
                duration = int((time.monotonic() - started) * 1000)
                logger.warning(
                    "step_failed",
                    extra={
                        "run_id": run_id,
                        "step": spec.key,
                        "code": exc.code,
                        "attempt": attempt,
                    },
                )
                if exc.transient and attempt < max_attempts:
                    # Jittered backoff, and the provider's Retry-After wins when
                    # it sent one.
                    delay = exc.retry_after or min(1.5 * attempt, 6.0)
                    time.sleep(min(delay, 10.0) * random.uniform(0.75, 1.25))
                    continue
                self.store.set_step(
                    run_id=run_id,
                    step_key=spec.key,
                    agent=spec.agent.value,
                    status="failed",
                    attempt=attempt,
                    max_attempts=max_attempts,
                    error_code=exc.code,
                    error_message=str(exc)[:500],
                    duration_ms=duration,
                )
                self._fail(run_id, spec, exc.code, str(exc)[:500])
                return False
            except errors.ApiError as exc:
                self.store.set_step(
                    run_id=run_id,
                    step_key=spec.key,
                    agent=spec.agent.value,
                    status="failed",
                    attempt=attempt,
                    max_attempts=max_attempts,
                    error_code=exc.code,
                    error_message=exc.message[:500],
                    duration_ms=int((time.monotonic() - started) * 1000),
                )
                self._fail(run_id, spec, exc.code, exc.message[:500])
                return False
            except Exception as exc:  # noqa: BLE001 - never leave a run "running"
                logger.exception("step_crashed", extra={"run_id": run_id, "step": spec.key})
                self.store.set_step(
                    run_id=run_id,
                    step_key=spec.key,
                    agent=spec.agent.value,
                    status="failed",
                    attempt=attempt,
                    max_attempts=max_attempts,
                    error_code="agent_crashed",
                    error_message=exc.__class__.__name__,
                    duration_ms=int((time.monotonic() - started) * 1000),
                )
                self._fail(run_id, spec, "agent_crashed", exc.__class__.__name__)
                return False

            assert isinstance(result, AgentResult)
            duration = int((time.monotonic() - started) * 1000)
            # ``LLMResult.usage`` used to be thrown away; it is what the quota
            # accounting and the cost review need.
            usage = result.usage or {}
            tokens_in = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
            tokens_out = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
            self.store.set_step(
                run_id=run_id,
                step_key=spec.key,
                agent=spec.agent.value,
                status="succeeded",
                attempt=attempt,
                max_attempts=max_attempts,
                output=result.model_dump(mode="json"),
                duration_ms=duration,
                tokens_in=tokens_in or None,
                tokens_out=tokens_out or None,
                model=result.model,
            )
            self.store.add_message(
                run_id=run_id,
                from_agent=spec.agent.value,
                to_agent="orchestrator",
                type="result",
                payload={
                    "step_key": spec.key,
                    "is_mock": result.is_mock,
                    "warnings": result.warnings,
                    "provider": result.provider,
                },
                confidence=result.confidence,
                attempt=attempt,
            )
            self._advance(run_id, spec)
            return True

        return False

    def _advance(self, run_id: str, spec: StepSpec, *, already_done: bool = False) -> None:
        run = self._require_run(run_id)
        done = int(run.get("steps_done") or 0) + (0 if already_done else 1)
        if run["state"] == spec.next_state.value:
            # Consecutive steps may share a target state (job_search →
            # salary_estimates → ranking): only the counter moves.
            if not already_done:
                self.store.update_run(run_id, {"steps_done": done})
            return
        if not is_terminal(run["state"]):
            try:
                assert_transition(run["state"], spec.next_state)
            except errors.ApiError:
                # A resumed run may already be past this step; keep it moving.
                logger.info(
                    "state_already_past",
                    extra={"run_id": run_id, "state": run["state"], "next": spec.next_state.value},
                )
        self.store.set_state(
            run_id,
            spec.next_state.value,
            steps_done=done,
        )

    def _fail(self, run_id: str, spec: StepSpec, code: str, message: str) -> None:
        self.store.set_state(
            run_id,
            RunState.FAILED.value,
            error_code=code,
            error_message=message,
            finished_at=to_iso(utcnow()),
        )
        self.store.add_message(
            run_id=run_id,
            from_agent=spec.agent.value,
            to_agent="orchestrator",
            type="error",
            payload={"step_key": spec.key, "code": code, "message": message},
        )
        self.store.record_audit(
            action="run_failed",
            entity_type="agent_run",
            entity_id=run_id,
            metadata={"step": spec.key, "code": code},
        )

    def _finalise(self, run_id: str) -> dict[str, Any]:
        """Return the run as it stands; approval gates deliberately stay open."""
        run = self._require_run(run_id)
        cost = self._run_cost(run_id)
        if cost["tokens_in"] or cost["tokens_out"]:
            logger.info("run_cost", extra={"run_id": run_id, **cost})
            self.store.record_audit(
                action="run_cost",
                entity_type="agent_run",
                entity_id=run_id,
                metadata=cost,
            )
        return run

    def _run_cost(self, run_id: str) -> dict[str, Any]:
        """Sum the tokens recorded on each step and price them."""
        tokens_in = 0
        tokens_out = 0
        for step in self.store.list_steps(run_id):
            tokens_in += int(step.get("tokens_in") or 0)
            tokens_out += int(step.get("tokens_out") or 0)
        cost = estimate_cost_usd(
            tokens_in,
            tokens_out,
            input_per_million=self.settings.llm_price_input_usd_per_million,
            output_per_million=self.settings.llm_price_output_usd_per_million,
        )
        return {
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "cost_usd": cost,
        }
