"""A2A2U state machine: every transition and both human-approval guards."""

from __future__ import annotations

import itertools

import pytest

from app.core import errors
from app.models.enums import RunKind, RunState
from app.orchestration import machine

LEGAL_PATH = [
    RunState.CREATED,
    RunState.PROFILING,
    RunState.SEARCHING,
    RunState.RANKING,
    RunState.AWAITING_SELECTION,
    RunState.TAILORING,
    RunState.AWAITING_REVIEW,
    RunState.LETTER,
    RunState.AWAITING_APPROVAL,
    RunState.COMPLETED,
]


def test_every_allowed_transition_is_accepted_and_every_other_rejected():
    checked = 0
    for current, target in itertools.product(list(RunState), repeat=2):
        allowed = target in machine.ALLOWED_TRANSITIONS[current]
        if allowed:
            machine.assert_transition(current, target)
        else:
            with pytest.raises(errors.ApiError) as info:
                machine.assert_transition(current, target)
            assert info.value.status_code == 409
            assert info.value.code == errors.TRANSITION_NOT_ALLOWED
            assert info.value.details["allowed"] == sorted(machine.allowed_next(current))
        checked += 1
    assert checked == len(list(RunState)) ** 2


def test_the_documented_path_advances_until_completed():
    state = LEGAL_PATH[0]
    for target in LEGAL_PATH[1:]:
        machine.assert_transition(state, target)
        state = target
    assert state is RunState.COMPLETED
    assert machine.is_terminal(state)
    assert machine.allowed_next(state) == set()


def test_completed_and_cancelled_are_final_but_failed_can_be_resumed():
    assert machine.is_terminal("completed")
    assert machine.is_terminal("cancelled")
    assert machine.is_terminal("failed")
    assert machine.allowed_next(RunState.COMPLETED) == set()
    assert machine.allowed_next(RunState.CANCELLED) == set()
    assert "profiling" in machine.allowed_next(RunState.FAILED)


def test_tailoring_needs_an_explicit_request_and_a_selected_job():
    with pytest.raises(errors.ApiError) as no_request:
        machine.guard_tailoring(user_requested=False, job_id="job-1")
    assert no_request.value.status_code == 409
    assert no_request.value.code == errors.APPROVAL_REQUIRED

    with pytest.raises(errors.ApiError) as no_job:
        machine.guard_tailoring(user_requested=True, job_id=None)
    assert no_job.value.status_code == 422
    assert no_job.value.code == errors.VALIDATION_ERROR

    machine.guard_tailoring(user_requested=True, job_id="job-1")


def test_letter_requires_an_approved_cv_version():
    for status_value in (None, "draft", "pending_review"):
        with pytest.raises(errors.ApiError) as info:
            machine.guard_letter(cv_version_status=status_value)
        assert info.value.status_code == 409
        assert info.value.code == errors.APPROVAL_REQUIRED

    machine.guard_letter(cv_version_status="approved")


def test_plans_start_and_end_in_the_expected_states():
    for kind in RunKind:
        steps = machine.plan_for(kind)
        assert steps, f"{kind} must have at least one step"
        assert machine.initial_state(kind) is not None
        assert steps[0].next_state in machine.ALLOWED_TRANSITIONS[machine.initial_state(kind)]

    assert machine.initial_state(RunKind.SEARCH) is RunState.SEARCHING
    assert machine.plan_for(RunKind.SEARCH)[-1].next_state is RunState.AWAITING_SELECTION
    assert machine.plan_for(RunKind.TAILORING)[-1].next_state is RunState.AWAITING_REVIEW
    assert machine.plan_for(RunKind.LETTER)[-1].next_state is RunState.AWAITING_APPROVAL


def test_unknown_kind_is_a_validation_error():
    with pytest.raises(errors.ApiError) as info:
        machine.plan_for("does-not-exist")
    assert info.value.status_code == 400
    assert info.value.code == errors.VALIDATION_ERROR
