"""Run storage backends for the orchestrator.

``SupabaseRunStore`` is durable and idempotent through the unique index on
``(run_id, step_key)``. ``InMemoryRunStore`` lets the state machine be exercised
without a database (offline demo, local checks).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol
from uuid import uuid4

from app.core.time import utcnow
from app.db.repositories.audit import AuditRepository
from app.db.repositories.runs import RunMessageRepository, RunRepository, RunStepRepository


class RunStore(Protocol):
    def create_run(
        self,
        *,
        user_id: str,
        kind: str,
        intent: dict[str, Any],
        idempotency_key: str | None,
        steps_total: int,
    ) -> dict[str, Any]: ...

    def get_run(self, run_id: str) -> dict[str, Any] | None: ...

    def list_runs(self, *, limit: int = 30, state: str | None = None) -> list[dict[str, Any]]: ...

    def find_run_by_idempotency_key(self, key: str) -> dict[str, Any] | None: ...

    def update_run(self, run_id: str, payload: dict[str, Any]) -> dict[str, Any] | None: ...

    def set_state(self, run_id: str, state: str, **extra: Any) -> dict[str, Any] | None: ...

    def set_step(
        self,
        *,
        run_id: str,
        step_key: str,
        agent: str,
        status: str,
        attempt: int,
        max_attempts: int,
        payload: dict[str, Any] | None = None,
        output: dict[str, Any] | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
        duration_ms: int | None = None,
    ) -> dict[str, Any]: ...

    def get_step(self, run_id: str, step_key: str) -> dict[str, Any] | None: ...

    def list_steps(self, run_id: str) -> list[dict[str, Any]]: ...

    def add_message(
        self,
        *,
        run_id: str,
        from_agent: str,
        to_agent: str,
        type: str,
        payload: dict[str, Any],
        confidence: float | None = None,
        attempt: int = 0,
    ) -> None: ...

    def list_messages(self, run_id: str) -> list[dict[str, Any]]: ...

    def record_audit(
        self,
        *,
        action: str,
        entity_type: str,
        entity_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None: ...


class SupabaseRunStore:
    def __init__(self, client: Any, user_id: str) -> None:
        self.client = client
        self.user_id = user_id
        self._runs = RunRepository(client, user_id)
        self._steps = RunStepRepository(client, user_id)
        self._messages = RunMessageRepository(client, user_id)
        self._audit = AuditRepository(client, user_id)

    def create_run(
        self,
        *,
        user_id: str,
        kind: str,
        intent: dict[str, Any],
        idempotency_key: str | None,
        steps_total: int,
    ) -> dict[str, Any]:
        return self._runs.create_run(
            kind=kind,
            intent=intent,
            idempotency_key=idempotency_key,
            steps_total=steps_total,
        )

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        return self._runs.get_run(run_id)

    def list_runs(self, *, limit: int = 30, state: str | None = None) -> list[dict[str, Any]]:
        return self._runs.list_runs(limit=limit, state=state)

    def find_run_by_idempotency_key(self, key: str) -> dict[str, Any] | None:
        return self._runs.by_idempotency_key(key)

    def update_run(self, run_id: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        return self._runs.update(run_id, payload)

    def set_state(self, run_id: str, state: str, **extra: Any) -> dict[str, Any] | None:
        return self._runs.set_state(run_id, state, **extra)

    def set_step(
        self,
        *,
        run_id: str,
        step_key: str,
        agent: str,
        status: str,
        attempt: int,
        max_attempts: int,
        payload: dict[str, Any] | None = None,
        output: dict[str, Any] | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
        duration_ms: int | None = None,
        tokens_in: int | None = None,
        tokens_out: int | None = None,
        model: str | None = None,
    ) -> dict[str, Any]:
        if status == "running":
            return self._steps.start_step(
                run_id=run_id,
                step_key=step_key,
                agent=agent,
                attempt=attempt,
                max_attempts=max_attempts,
                payload=payload or {},
            )
        finished = self._steps.finish_step(
            run_id=run_id,
            step_key=step_key,
            status=status,
            output=output,
            error_code=error_code,
            error_message=error_message,
            duration_ms=duration_ms,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            model=model,
        )
        return finished or {}

    def get_step(self, run_id: str, step_key: str) -> dict[str, Any] | None:
        return self._steps.get_step(run_id, step_key)

    def list_steps(self, run_id: str) -> list[dict[str, Any]]:
        return self._steps.list_steps(run_id)

    def add_message(
        self,
        *,
        run_id: str,
        from_agent: str,
        to_agent: str,
        type: str,  # noqa: A002 - mirrors the column name
        payload: dict[str, Any],
        confidence: float | None = None,
        attempt: int = 0,
    ) -> None:
        try:
            self._messages.add_message(
                run_id=run_id,
                from_agent=from_agent,
                to_agent=to_agent,
                type=type,
                payload=payload,
                confidence=confidence,
                attempt=attempt,
            )
        except Exception:  # noqa: BLE001 - a message must not break a run
            from app.logging import get_logger

            get_logger("orchestration").warning("message_write_failed", extra={"run_id": run_id})

    def list_messages(self, run_id: str) -> list[dict[str, Any]]:
        return self._messages.list_messages(run_id)

    def record_audit(
        self,
        *,
        action: str,
        entity_type: str,
        entity_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self._audit.record(
            actor="system",
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            metadata=metadata,
        )


class InMemoryRunStore:
    """Volatile store used by the offline demo and local checks."""

    def __init__(self) -> None:
        self.runs: dict[str, dict[str, Any]] = {}
        self.steps: dict[str, dict[str, Any]] = {}
        self.messages: dict[str, list[dict[str, Any]]] = {}
        self.audit: list[dict[str, Any]] = []

    def create_run(
        self,
        *,
        user_id: str,
        kind: str,
        intent: dict[str, Any],
        idempotency_key: str | None,
        steps_total: int,
    ) -> dict[str, Any]:
        run_id = str(uuid4())
        run = {
            "id": run_id,
            "user_id": user_id,
            "kind": kind,
            "state": "created",
            "intent": intent,
            "error_code": None,
            "error_message": None,
            "steps_total": steps_total,
            "steps_done": 0,
            "idempotency_key": idempotency_key,
            "created_at": utcnow(),
            "started_at": None,
            "finished_at": None,
        }
        self.runs[run_id] = run
        self.messages[run_id] = []
        return run

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        return self.runs.get(run_id)

    def list_runs(self, *, limit: int = 30, state: str | None = None) -> list[dict[str, Any]]:
        rows = [row for row in self.runs.values() if not state or row.get("state") == state]
        rows.sort(key=lambda row: row.get("created_at") or 0, reverse=True)
        return rows[:limit]

    def find_run_by_idempotency_key(self, key: str) -> dict[str, Any] | None:
        for run in self.runs.values():
            if run.get("idempotency_key") == key:
                return run
        return None

    def update_run(self, run_id: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        run = self.runs.get(run_id)
        if run is None:
            return None
        run.update(payload)
        return run

    def set_state(self, run_id: str, state: str, **extra: Any) -> dict[str, Any] | None:
        return self.update_run(run_id, {"state": state, **extra})

    def set_step(
        self,
        *,
        run_id: str,
        step_key: str,
        agent: str,
        status: str,
        attempt: int,
        max_attempts: int,
        payload: dict[str, Any] | None = None,
        output: dict[str, Any] | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
        duration_ms: int | None = None,
        tokens_in: int | None = None,
        tokens_out: int | None = None,
        model: str | None = None,
    ) -> dict[str, Any]:
        key = f"{run_id}:{step_key}"
        row = self.steps.get(key) or {
            "id": str(uuid4()),
            "run_id": run_id,
            "step_key": step_key,
            "agent": agent,
            "created_at": utcnow(),
        }
        row.update(
            {
                "status": status,
                "attempt": attempt,
                "max_attempts": max_attempts,
                "input": payload if payload is not None else row.get("input"),
                "output": output if output is not None else row.get("output"),
                "error_code": error_code,
                "error_message": error_message,
                "duration_ms": duration_ms,
                "tokens_in": tokens_in if tokens_in is not None else row.get("tokens_in"),
                "tokens_out": tokens_out if tokens_out is not None else row.get("tokens_out"),
                "model": model if model is not None else row.get("model"),
                "started_at": row.get("started_at") or (utcnow() if status == "running" else None),
                "finished_at": utcnow() if status in {"succeeded", "failed", "skipped"} else None,
            }
        )
        self.steps[key] = row
        return row

    def get_step(self, run_id: str, step_key: str) -> dict[str, Any] | None:
        return self.steps.get(f"{run_id}:{step_key}")

    def list_steps(self, run_id: str) -> list[dict[str, Any]]:
        return [row for key, row in self.steps.items() if key.startswith(f"{run_id}:")]

    def add_message(
        self,
        *,
        run_id: str,
        from_agent: str,
        to_agent: str,
        type: str,  # noqa: A002 - mirrors the column name
        payload: dict[str, Any],
        confidence: float | None = None,
        attempt: int = 0,
    ) -> None:
        self.messages.setdefault(run_id, []).append(
            {
                "id": str(uuid4()),
                "from_agent": from_agent,
                "to_agent": to_agent,
                "type": type,
                "payload": payload,
                "confidence": confidence,
                "attempt": attempt,
                "created_at": datetime.now().astimezone(),
            }
        )

    def list_messages(self, run_id: str) -> list[dict[str, Any]]:
        return list(self.messages.get(run_id, []))

    def record_audit(
        self,
        *,
        action: str,
        entity_type: str,
        entity_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.audit.append(
            {
                "action": action,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "metadata": metadata or {},
            }
        )
