"""Per-user usage quotas, enforced before the expensive work starts.

The counters live in ``usage_events`` and are incremented by ``consume_quota``
(migration 0016), a SECURITY DEFINER function that serialises concurrent calls
for the same (user, kind) with an advisory transaction lock. The application
never decides on its own whether a slot is free: it asks the database and only
starts the work when the answer is ``allowed``.

A retried request reuses its ``Idempotency-Key``, so the retry returns the
existing counters instead of consuming a second slot.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.config import Settings
from app.core import errors
from app.logging import get_logger

logger = get_logger("quota")

DEFAULT_PLAN = "free"
KINDS: tuple[str, ...] = ("profile", "search", "tailoring", "letter", "send")
CREDIT_KINDS: tuple[str, ...] = ("tailoring", "letter")


def limits_for(kind: str, settings: Settings) -> tuple[int, int]:
    """Return ``(monthly, daily)`` for one usage kind."""
    table = {
        "profile": (settings.quota_monthly_profile, settings.quota_daily_profile),
        "search": (settings.quota_monthly_search, settings.quota_daily_search),
        "tailoring": (settings.quota_monthly_tailoring, settings.quota_daily_tailoring),
        "letter": (settings.quota_monthly_letter, settings.quota_daily_letter),
        "send": (settings.quota_monthly_send, settings.quota_daily_send),
    }
    if kind not in table:
        raise ValueError(f"unknown usage kind: {kind}")
    monthly, daily = table[kind]
    return max(0, int(monthly)), max(0, int(daily))


def credits_for_plan(plan: str | None, settings: Settings) -> int:
    """Monthly AI credits included in ``plan`` (unknown plans get the free pool)."""
    table = {
        "free": settings.ai_credits_free,
        "pack": settings.ai_credits_pack,
        "pass": settings.ai_credits_pass,
    }
    return max(0, int(table.get((plan or DEFAULT_PLAN).lower(), settings.ai_credits_free)))


def credit_cost(kind: str, settings: Settings) -> int:
    """How many credits one call of ``kind`` costs."""
    table = {
        "tailoring": settings.ai_credits_cost_tailoring,
        "letter": settings.ai_credits_cost_letter,
        "interview": settings.ai_credits_cost_interview,
        "questionnaire": settings.ai_credits_cost_questionnaire,
    }
    if kind not in table:
        raise ValueError(f"unknown credit kind: {kind}")
    return max(1, int(table[kind]))


def _plan_for_user(client: Any, user_id: str) -> str | None:
    """Piano dell'utente letto dal profilo.

    La funzione SQL ``ai_credits_summary`` è sbagliata nella versione applicata
    (legge ``profiles.id`` invece di ``profiles.user_id``, quindi ogni account
    risulta ``free``): il piano lo legge il backend, così un account con un
    piano a pagamento non resta senza crediti.
    """
    try:
        rows = (
            client.table("profiles")
            .select("plan")
            .eq("user_id", str(user_id))
            .limit(1)
            .execute()
            .data
            or []
        )
    except Exception as exc:  # noqa: BLE001 - un piano non letto vale il default
        logger.warning("plan_lookup_failed", extra={"reason": exc.__class__.__name__})
        return None
    return str(rows[0].get("plan") or "") or None if rows else None


def credits_snapshot(client: Any, *, user_id: str, settings: Settings) -> dict[str, Any]:
    """``plan``, ``used``, ``limit`` and ``resets_at`` for the AI credit pool."""
    rows = _rpc_rows(client, "ai_credits_summary", {"p_user_id": str(user_id)})
    row = rows[0] if rows else {}
    plan = _plan_for_user(client, user_id) or str(row.get("plan") or DEFAULT_PLAN)
    return {
        "plan": plan,
        "used": int(row.get("used") or 0),
        "limit": credits_for_plan(plan, settings),
        "resets_at": _period()["resets_at"],
    }


def consume_credits(
    client: Any,
    *,
    user_id: str,
    kind: str,
    settings: Settings,
    idempotency_key: str | None = None,
) -> str | None:
    """Spend ``kind``'s credit cost from the shared monthly pool.

    Raises the same ``429 quota_exceeded`` envelope as :func:`consume`, so the
    frontend keeps one error handler for every limit.
    """
    snapshot = credits_snapshot(client, user_id=str(user_id), settings=settings)
    cost = credit_cost(kind, settings)
    rows = _rpc_rows(
        client,
        "consume_ai_credits",
        {
            "p_user_id": str(user_id),
            "p_kind": kind,
            "p_cost": cost,
            "p_limit": snapshot["limit"],
            "p_idempotency_key": idempotency_key,
        },
    )
    if not rows:
        raise errors.ApiError(
            503,
            "quota_unavailable",
            "Non è stato possibile verificare i crediti AI. Riprova tra poco.",
        )
    row = rows[0]
    if not row.get("allowed"):
        raise errors.quota_exceeded(
            kind=kind,
            limit=int(row.get("max_credits") or snapshot["limit"]),
            used=int(row.get("used") or 0),
            daily_limit=0,
            daily_used=0,
            resets_at=row.get("resets_at"),
        )
    logger.info(
        "ai_credits_consumed",
        extra={"kind": kind, "cost": cost, "used": row.get("used")},
    )
    return str(row["event_id"]) if row.get("event_id") else None


def _rpc_rows(client: Any, name: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    try:
        return list(client.rpc(name, params).execute().data or [])
    except Exception as exc:  # noqa: BLE001 - a quota check must never fail open
        logger.error("quota_rpc_failed", extra={"rpc": name, "reason": exc.__class__.__name__})
        raise errors.ApiError(
            503,
            "quota_unavailable",
            "Non è stato possibile verificare il limite d'uso. Riprova tra poco.",
        ) from exc


def consume(
    client: Any,
    *,
    user_id: str,
    kind: str,
    settings: Settings,
    idempotency_key: str | None = None,
) -> str | None:
    """Reserve one use of ``kind`` or raise ``429 quota_exceeded``.

    Returns the id of the ``usage_events`` row, so token usage can be attached
    once the model answered.
    """
    monthly, daily = limits_for(kind, settings)
    rows = _rpc_rows(
        client,
        "consume_quota",
        {
            "p_user_id": str(user_id),
            "p_kind": kind,
            "p_monthly_limit": monthly,
            "p_daily_limit": daily,
            "p_idempotency_key": idempotency_key,
        },
    )
    if not rows:
        raise errors.ApiError(
            503,
            "quota_unavailable",
            "Non è stato possibile verificare il limite d'uso. Riprova tra poco.",
        )
    row = rows[0]
    if not row.get("allowed"):
        raise errors.quota_exceeded(
            kind=kind,
            limit=int(row.get("max_monthly") or monthly),
            used=int(row.get("used") or 0),
            daily_limit=int(row.get("max_daily") or daily),
            daily_used=int(row.get("daily_used") or 0),
            resets_at=row.get("resets_at"),
        )
    logger.info("quota_consumed", extra={"kind": kind, "used": row.get("used")})
    return str(row["event_id"]) if row.get("event_id") else None


def record_run_tokens(
    client: Any,
    event_id: str | None,
    store: Any,
    run_id: str | None,
) -> None:
    """Copy the model usage of a finished run into its usage event.

    ``LLMResult.usage`` is no longer discarded: the runner stores it on the
    ``agent_steps`` row, and this sum lands on the event that paid for it.
    """
    if not event_id or not run_id:
        return
    tokens_in = 0
    tokens_out = 0
    model: str | None = None
    try:
        for step in store.list_steps(str(run_id)):
            tokens_in += int(step.get("tokens_in") or 0)
            tokens_out += int(step.get("tokens_out") or 0)
            model = step.get("model") or model
        if not (tokens_in or tokens_out or model):
            return
        (
            client.table("usage_events")
            .update({"tokens_in": tokens_in, "tokens_out": tokens_out, "model": model})
            .eq("id", event_id)
            .execute()
        )
    except Exception as exc:  # noqa: BLE001 - accounting must not fail the request
        logger.warning("quota_tokens_not_recorded", extra={"reason": exc.__class__.__name__})


def _period() -> dict[str, str]:
    now = datetime.now(UTC)
    month = now.strftime("%Y-%m")
    if now.month == 12:
        resets = datetime(now.year + 1, 1, 1, tzinfo=UTC)
    else:
        resets = datetime(now.year, now.month + 1, 1, tzinfo=UTC)
    return {"month": month, "resets_at": resets.isoformat().replace("+00:00", "Z")}


def summary(client: Any, *, user_id: str, settings: Settings) -> dict[str, Any]:
    """Build the ``GET /v1/usage`` payload in the contract's order."""
    credits = credits_snapshot(client, user_id=str(user_id), settings=settings)
    rows = _rpc_rows(client, "usage_counts", {"p_user_id": str(user_id)})
    counts = {str(row.get("kind")): row for row in rows}
    items = []
    for kind in KINDS:
        monthly, daily = limits_for(kind, settings)
        row = counts.get(kind) or {}
        items.append(
            {
                "kind": kind,
                "used": int(row.get("used") or 0),
                "limit": monthly,
                "daily_used": int(row.get("daily_used") or 0),
                "daily_limit": daily,
            }
        )
    return {
        "plan": credits["plan"],
        "period": _period(),
        "credits": {
            "used": credits["used"],
            "limit": credits["limit"],
            "resets_at": credits["resets_at"],
        },
        "items": items,
    }
