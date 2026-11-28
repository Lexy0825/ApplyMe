"""Orchestration persistence: runs, steps and A2A messages."""

from __future__ import annotations

from typing import Any

from app.core.time import to_iso, utcnow
from app.db.repositories.base import Repository

RUN_COLUMNS = (
    "id,kind,state,intent,error_code,error_message,steps_total,steps_done,"
    "created_at,started_at,finished_at"
)
STEP_COLUMNS = (
    "id,run_id,step_key,agent,status,attempt,max_attempts,input,output,error_code,"
    "error_message,started_at,finished_at,duration_ms,tokens_in,tokens_out,model"
)
MESSAGE_COLUMNS = "id,run_id,from_agent,to_agent,type,payload,confidence,attempt,created_at"


class RunRepository(Repository):
    table = "agent_runs"

    def create_run(
        self,
        *,
        kind: str,
        intent: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        steps_total: int = 0,
    ) -> dict[str, Any]:
        return self.create(
            {
                "kind": kind,
                "state": "created",
                "intent": intent or {},
                "idempotency_key": idempotency_key,
                "steps_total": steps_total,
                "steps_done": 0,
            }
        )

    def list_runs(self, *, limit: int = 30, state: str | None = None) -> list[dict[str, Any]]:
        query = self._scope(self._table().select(RUN_COLUMNS))
        if state:
            query = query.eq("state", state)
        return self._execute(query.order("created_at", desc=True).limit(limit))

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        return self.get(run_id, columns=RUN_COLUMNS)

    def by_idempotency_key(self, key: str) -> dict[str, Any] | None:
        rows = self._execute(
            self._scope(self._table().select(RUN_COLUMNS))
            .eq("idempotency_key", key)
            .limit(1)
        )
        return rows[0] if rows else None

    def set_state(self, run_id: str, state: str, **extra: Any) -> dict[str, Any] | None:
        payload = {"state": state, **extra}
        return self.update(run_id, payload)

    def claim_pending(self, *, limit: int = 5) -> list[dict[str, Any]]:
        """Atomically claim created runs for the background worker.

        ``FOR UPDATE SKIP LOCKED`` lives in a SQL function so parallel workers
        never process the same run twice.
        """
        try:
            result = self.client.rpc("claim_agent_runs", {"p_limit": limit}).execute()
        except Exception as exc:  # noqa: BLE001
            from app.db.errors import translate

            raise translate(exc, entity="agent_runs") from exc
        return list(getattr(result, "data", None) or [])


class RunStepRepository(Repository):
    table = "agent_steps"

    def list_steps(self, run_id: str) -> list[dict[str, Any]]:
        return self._execute(
            self._scope(self._table().select(STEP_COLUMNS))
            .eq("run_id", run_id)
            .order("created_at", desc=False)
            .limit(50)
        )

    def get_step(self, run_id: str, step_key: str) -> dict[str, Any] | None:
        rows = self._execute(
            self._scope(self._table().select(STEP_COLUMNS))
            .eq("run_id", run_id)
            .eq("step_key", step_key)
            .limit(1)
        )
        return rows[0] if rows else None

    def start_step(
        self,
        *,
        run_id: str,
        step_key: str,
        agent: str,
        attempt: int,
        max_attempts: int,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        rows = self._execute(
            self._table().upsert(
                {
                    "user_id": self._require_user(),
                    "run_id": run_id,
                    "step_key": step_key,
                    "agent": agent,
                    "status": "running",
                    "attempt": attempt,
                    "max_attempts": max_attempts,
                    "input": payload,
                    "started_at": to_iso(utcnow()),
                    "error_code": None,
                    "error_message": None,
                },
                on_conflict="run_id,step_key",
            )
        )
        return rows[0] if rows else {}

    def finish_step(
        self,
        *,
        run_id: str,
        step_key: str,
        status: str,
        output: dict[str, Any] | None = None,
        error_code: str | None = None,
        error_message: str | None = None,
        duration_ms: int | None = None,
        tokens_in: int | None = None,
        tokens_out: int | None = None,
        model: str | None = None,
    ) -> dict[str, Any] | None:
        rows = self._execute(
            self._scope(self._table().update(
                {
                    "status": status,
                    "output": output,
                    "error_code": error_code,
                    "error_message": error_message,
                    "duration_ms": duration_ms,
                    "tokens_in": tokens_in,
                    "tokens_out": tokens_out,
                    "model": model,
                    "finished_at": to_iso(utcnow()),
                }
            ))
            .eq("run_id", run_id)
            .eq("step_key", step_key)
        )
        return rows[0] if rows else None


class RunMessageRepository(Repository):
    table = "agent_messages"

    def list_messages(self, run_id: str, *, limit: int = 100) -> list[dict[str, Any]]:
        return self._execute(
            self._scope(self._table().select(MESSAGE_COLUMNS))
            .eq("run_id", run_id)
            .order("created_at", desc=False)
            .limit(limit)
        )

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
    ) -> dict[str, Any]:
        return self.create(
            {
                "run_id": run_id,
                "from_agent": from_agent,
                "to_agent": to_agent,
                "type": type,
                "payload": payload,
                "confidence": confidence,
                "attempt": attempt,
            }
        )
