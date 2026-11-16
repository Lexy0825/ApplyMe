"""Background worker.

Claims pending runs atomically with ``FOR UPDATE SKIP LOCKED`` (SQL function
``claim_agent_runs``) and executes each one with the same orchestrator used by
the HTTP layer.

Run with::

    uv run python -m app.orchestration.worker
"""

from __future__ import annotations

import signal
import threading
import time
from typing import Any

from app.agents.data import SupabaseAgentData
from app.config import get_settings
from app.db.repositories.runs import RunRepository
from app.db.supabase import SupabaseGateway
from app.llm.factory import build_llm
from app.logging import configure_logging, get_logger
from app.orchestration.runner import Orchestrator
from app.orchestration.store import SupabaseRunStore
from app.sources.registry import build_registry

logger = get_logger("worker")


def claim_runs(client: Any, limit: int) -> list[dict[str, Any]]:
    return RunRepository(client).claim_pending(limit=limit)


def process_run(client: Any, run: dict[str, Any], *, settings: Any, llm: Any, sources: Any) -> None:
    user_id = str(run["user_id"])
    orchestrator = Orchestrator(
        settings=settings,
        store=SupabaseRunStore(client, user_id),
        user_id=user_id,
        llm=llm,
        data=SupabaseAgentData(client=client, user_id=user_id),
        sources=sources,
    )
    logger.info("run_claimed", extra={"run_id": str(run["id"]), "kind": run.get("kind")})
    orchestrator.execute(str(run["id"]))


def run_forever(stop: threading.Event | None = None) -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    gateway = SupabaseGateway(settings)
    client = gateway.service()
    llm = build_llm(settings)
    sources = build_registry(settings)
    stop = stop or threading.Event()

    logger.info("worker_started", extra={"sources": sources.ids(), "llm": llm.name})
    while not stop.is_set():
        try:
            runs = claim_runs(client, limit=5)
        except Exception:  # noqa: BLE001 - keep the worker alive
            logger.exception("claim_failed")
            stop.wait(settings.worker_poll_seconds)
            continue
        if not runs:
            stop.wait(settings.worker_poll_seconds)
            continue
        for run in runs:
            if stop.is_set():
                break
            try:
                process_run(client, run, settings=settings, llm=llm, sources=sources)
            except Exception:  # noqa: BLE001 - one bad run must not stop the loop
                logger.exception("run_failed", extra={"run_id": str(run.get("id"))})
    logger.info("worker_stopped")


def main() -> None:
    stop = threading.Event()

    def _handle(signum: int, _frame: Any) -> None:
        logger.info("signal_received", extra={"signal": signum})
        stop.set()

    signal.signal(signal.SIGINT, _handle)
    signal.signal(signal.SIGTERM, _handle)
    run_forever(stop)
    # Give in-flight work a moment to observe the flag.
    time.sleep(0)


if __name__ == "__main__":
    main()
