"""In-app feedback: problem reports and suggestions.

The payload carries only what the user typed plus the page and, optionally, the
job listing id. CV text, letters and contact details are never sent here, and
the schema rejects messages longer than the UI allows.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, field_validator

from app.api.deps import feedback_rate_limit, require_user, settings_dep, user_client
from app.core.time import to_iso, utcnow

router = APIRouter(prefix="/feedback", tags=["feedback"])


class FeedbackIn(BaseModel):
    page: str = Field(min_length=1, max_length=120)
    job_id: str | None = Field(default=None, max_length=64)
    message: str = Field(min_length=3, max_length=2000)

    @field_validator("page", "message")
    @classmethod
    def _clean(cls, value: str) -> str:
        text = " ".join(value.split())
        if not text:
            raise ValueError("Il testo non può essere vuoto.")
        return text

    @field_validator("job_id")
    @classmethod
    def _job(cls, value: str | None) -> str | None:
        candidate = (value or "").strip()
        return candidate or None


class FeedbackOut(BaseModel):
    id: str
    created_at: str


@router.post(
    "",
    response_model=FeedbackOut,
    status_code=status.HTTP_201_CREATED,
    summary="Send a problem report or a suggestion",
)
def create_feedback(
    payload: FeedbackIn,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    settings: Annotated[Any, Depends(settings_dep)],
    _rate: Annotated[None, Depends(feedback_rate_limit)],
) -> FeedbackOut:
    from datetime import timedelta

    from app.core import errors
    from app.core.time import to_iso as _to_iso

    uid = str(user.user_id)
    # The same message re-sent by the same user within the window is the same
    # report (double click, retry after a timeout): return the stored row.
    cutoff = utcnow() - timedelta(minutes=max(1, settings.feedback_dedupe_minutes))
    recent = (
        client.table("user_feedback")
        .select("id,created_at")
        .eq("user_id", uid)
        .eq("page", payload.page)
        .eq("message", payload.message)
        .order("created_at", desc=True)
        .limit(1)
        .execute()
        .data
        or []
    )
    stored_at = str(recent[0].get("created_at") or _to_iso(utcnow())) if recent else ""
    if recent and stored_at >= _to_iso(cutoff):
        return FeedbackOut(id=str(recent[0]["id"]), created_at=stored_at)

    row = {
        "user_id": str(user.user_id),
        "page": payload.page,
        "job_id": payload.job_id,
        "message": payload.message,
    }
    try:
        rows = client.table("user_feedback").insert(row).execute().data or []
    except Exception as exc:  # noqa: BLE001 - provider error message is not user text
        from app.logging import get_logger

        get_logger("feedback").warning(
            "feedback_insert_failed", extra={"reason": exc.__class__.__name__}
        )
        raise errors.ApiError(
            503,
            errors.UPSTREAM_ERROR,
            "Non è stato possibile salvare la segnalazione. Riprova più tardi.",
        ) from exc
    if not rows:
        raise errors.ApiError(
            502,
            errors.UPSTREAM_ERROR,
            "Non è stato possibile salvare la segnalazione. Riprova più tardi.",
        )
    return FeedbackOut(id=str(rows[0]["id"]), created_at=to_iso(utcnow()))
