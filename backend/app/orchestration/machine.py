"""Explicit A2A2U state machine.

The flow is intentionally linear around human approval points:

    created → profiling → searching → ranking → awaiting_selection
            → tailoring → awaiting_review → letter → awaiting_approval
            → completed

Tailoring only happens on an explicit user request for a selected job, and a
cover letter only exists for an *approved* CV version. Both rules are enforced
here (and again in the database).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.core import errors
from app.models.enums import AgentName, RunKind, RunState

TERMINAL_STATES: frozenset[RunState] = frozenset(
    {RunState.COMPLETED, RunState.FAILED, RunState.CANCELLED}
)

# Every legal transition. Anything not listed is rejected.
ALLOWED_TRANSITIONS: dict[RunState, frozenset[RunState]] = {
    RunState.CREATED: frozenset(
        {
            RunState.PROFILING,
            RunState.SEARCHING,
            RunState.RANKING,
            RunState.TAILORING,
            RunState.LETTER,
            RunState.FAILED,
            RunState.CANCELLED,
        }
    ),
    RunState.PROFILING: frozenset(
        {
            RunState.SEARCHING,
            RunState.RANKING,
            RunState.AWAITING_SELECTION,
            RunState.FAILED,
            RunState.CANCELLED,
        }
    ),
    RunState.SEARCHING: frozenset(
        {RunState.RANKING, RunState.AWAITING_SELECTION, RunState.FAILED, RunState.CANCELLED}
    ),
    RunState.RANKING: frozenset(
        {RunState.AWAITING_SELECTION, RunState.AWAITING_REVIEW, RunState.FAILED, RunState.CANCELLED}
    ),
    RunState.AWAITING_SELECTION: frozenset(
        {
            RunState.TAILORING,
            RunState.AWAITING_REVIEW,
            RunState.LETTER,
            RunState.COMPLETED,
            RunState.FAILED,
            RunState.CANCELLED,
        }
    ),
    RunState.TAILORING: frozenset(
        {RunState.AWAITING_REVIEW, RunState.FAILED, RunState.CANCELLED}
    ),
    RunState.AWAITING_REVIEW: frozenset(
        {
            RunState.TAILORING,
            RunState.LETTER,
            RunState.COMPLETED,
            RunState.FAILED,
            RunState.CANCELLED,
        }
    ),
    RunState.LETTER: frozenset(
        {RunState.AWAITING_APPROVAL, RunState.FAILED, RunState.CANCELLED}
    ),
    RunState.AWAITING_APPROVAL: frozenset(
        {RunState.COMPLETED, RunState.LETTER, RunState.FAILED, RunState.CANCELLED}
    ),
    # Terminal states. FAILED may be resumed explicitly by the user.
    RunState.COMPLETED: frozenset(),
    RunState.FAILED: frozenset(
        {
            RunState.CREATED,
            RunState.PROFILING,
            RunState.SEARCHING,
            RunState.TAILORING,
            RunState.LETTER,
            RunState.CANCELLED,
        }
    ),
    RunState.CANCELLED: frozenset(),
}


@dataclass(frozen=True, slots=True)
class StepSpec:
    """One unit of agent work inside a run plan."""

    key: str
    agent: AgentName
    next_state: RunState


# Plans are data, not control flow: the runner only walks this list.
PLANS: dict[RunKind, tuple[StepSpec, ...]] = {
    RunKind.PROFILE: (
        StepSpec("profile_extract", AgentName.PROFILING, RunState.AWAITING_SELECTION),
    ),
    RunKind.SEARCH: (
        StepSpec("job_search", AgentName.JOB_SEARCH, RunState.RANKING),
        # Estimates are derived from the catalogue right after it grew, so the
        # ranking step can score listings that do not state a salary.
        StepSpec("salary_estimates", AgentName.SALARY_ESTIMATES, RunState.RANKING),
        StepSpec("ranking", AgentName.RANKING, RunState.AWAITING_SELECTION),
    ),
    RunKind.RANKING: (
        StepSpec("ranking", AgentName.RANKING, RunState.AWAITING_SELECTION),
    ),
    RunKind.TAILORING: (
        StepSpec("cv_tailoring", AgentName.CV_TAILORING, RunState.AWAITING_REVIEW),
    ),
    RunKind.LETTER: (
        StepSpec("cover_letter", AgentName.COVER_LETTER, RunState.AWAITING_APPROVAL),
    ),
    RunKind.FULL: (
        StepSpec("profile_extract", AgentName.PROFILING, RunState.SEARCHING),
        StepSpec("job_search", AgentName.JOB_SEARCH, RunState.RANKING),
        StepSpec("salary_estimates", AgentName.SALARY_ESTIMATES, RunState.RANKING),
        StepSpec("ranking", AgentName.RANKING, RunState.AWAITING_SELECTION),
    ),
}


def plan_for(kind: RunKind | str) -> tuple[StepSpec, ...]:
    try:
        return PLANS[RunKind(str(kind))]
    except (KeyError, ValueError) as exc:
        raise errors.bad_request(f"Unknown run kind: {kind}") from exc


def is_terminal(state: RunState | str) -> bool:
    return str(state) in {value.value for value in TERMINAL_STATES}


def allowed_next(state: RunState | str) -> set[str]:
    try:
        return {item.value for item in ALLOWED_TRANSITIONS[RunState(str(state))]}
    except (KeyError, ValueError):
        return set()


def assert_transition(current: RunState | str, target: RunState | str) -> None:
    allowed = allowed_next(current)
    if str(target) not in allowed:
        raise errors.ApiError(
            409,
            errors.TRANSITION_NOT_ALLOWED,
            f"Cannot move run from '{current}' to '{target}'.",
            details={"allowed": sorted(allowed)},
        )


def guard_tailoring(*, user_requested: bool, job_id: Any) -> None:
    """Tailoring costs tokens and edits the user's CV: it needs both inputs."""
    if not user_requested:
        raise errors.ApiError(
            409,
            errors.APPROVAL_REQUIRED,
            "CV tailoring must be explicitly requested by the user.",
        )
    if not job_id:
        raise errors.ApiError(
            422, errors.VALIDATION_ERROR, "CV tailoring needs a selected job."
        )


def guard_letter(*, cv_version_status: str | None) -> None:
    if cv_version_status != "approved":
        raise errors.ApiError(
            409,
            errors.APPROVAL_REQUIRED,
            "The CV version must be approved before generating a cover letter.",
        )


def initial_state(kind: RunKind | str) -> RunState:
    return {
        RunKind.PROFILE: RunState.PROFILING,
        RunKind.SEARCH: RunState.SEARCHING,
        RunKind.RANKING: RunState.RANKING,
        RunKind.TAILORING: RunState.TAILORING,
        RunKind.LETTER: RunState.LETTER,
        RunKind.FULL: RunState.PROFILING,
    }[RunKind(str(kind))]
