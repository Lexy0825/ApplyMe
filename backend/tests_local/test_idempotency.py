"""Idempotency-Key: replay, payload conflict, recorded failures, isolation."""

from __future__ import annotations

import pytest
from helpers import OTHER_USER_ID, USER_ID, FakeSupabase

from app.core import errors
from app.core.idempotency import fingerprint, run_idempotent

ENDPOINT = "POST /v1/tailorings"
PAYLOAD = {"job_id": "job-1", "base_version_id": "cv-1"}


def call(
    db: FakeSupabase,
    action,
    *,
    key: str | None = "key-1",
    payload: dict | None = None,
    user_id: str = USER_ID,
):
    return run_idempotent(
        client=db,
        user_id=user_id,
        key=key,
        endpoint=ENDPOINT,
        payload=PAYLOAD if payload is None else payload,
        action=action,
    )


def test_same_key_and_payload_runs_the_action_once():
    db = FakeSupabase()
    runs: list[int] = []

    def action():
        runs.append(1)
        return {"id": f"tailoring-{len(runs)}"}

    body, replayed = call(db, action)
    assert body == {"id": "tailoring-1"}
    assert replayed is False
    assert runs == [1]

    body_again, replayed_again = call(db, action)
    assert body_again == {"id": "tailoring-1"}
    assert replayed_again is True
    assert runs == [1], "a retry must not create a second resource"

    rows = db.tables["idempotency_keys"]
    assert len(rows) == 1
    assert rows[0]["status_code"] == 200
    assert rows[0]["expires_at"].endswith("Z") or "+" in rows[0]["expires_at"]


def test_same_key_with_a_different_payload_is_rejected():
    db = FakeSupabase()
    runs: list[int] = []

    def action():
        runs.append(1)
        return {"id": "tailoring-1"}

    call(db, action)

    with pytest.raises(errors.ApiError) as info:
        call(db, action, payload={**PAYLOAD, "job_id": "job-2"})

    assert info.value.status_code == 409
    assert info.value.code == errors.IDEMPOTENCY_KEY_REUSED
    assert runs == [1]


def test_a_recorded_failure_is_replayed_instead_of_retried():
    db = FakeSupabase()
    runs: list[int] = []

    def action():
        runs.append(1)
        raise errors.ApiError(502, errors.UPSTREAM_ERROR, "The agent failed.")

    with pytest.raises(errors.ApiError) as first:
        call(db, action)
    assert first.value.status_code == 502
    assert runs == [1]

    with pytest.raises(errors.ApiError) as second:
        call(db, action)
    assert second.value.status_code == 502
    assert second.value.code == errors.UPSTREAM_ERROR
    assert runs == [1], "the side effect must not be repeated on retry"

    stored = db.tables["idempotency_keys"][0]
    assert stored["status_code"] == 502
    assert stored["response"]["error"]["code"] == errors.UPSTREAM_ERROR


def test_without_a_key_the_action_always_runs():
    db = FakeSupabase()
    runs: list[int] = []

    def action():
        runs.append(1)
        return {"id": len(runs)}

    first, replayed_first = call(db, action, key=None)
    second, replayed_second = call(db, action, key=None)

    assert (first, second) == ({"id": 1}, {"id": 2})
    assert replayed_first is False and replayed_second is False
    assert runs == [1, 1]
    assert "idempotency_keys" not in db.tables


def test_a_request_still_in_flight_is_reported():
    db = FakeSupabase()
    db.table("idempotency_keys")
    db.tables["idempotency_keys"].append(
        {
            "user_id": USER_ID,
            "key": "key-1",
            "request_hash": fingerprint(PAYLOAD),
            "status_code": 0,
            "response": None,
        }
    )

    with pytest.raises(errors.ApiError) as info:
        call(db, lambda: {"id": "never"})

    assert info.value.status_code == 409
    assert info.value.code == errors.IDEMPOTENCY_IN_PROGRESS


def test_keys_are_scoped_per_user():
    db = FakeSupabase()
    runs: list[int] = []

    def action():
        runs.append(1)
        return {"id": len(runs)}

    call(db, action, user_id=USER_ID)
    call(db, action, user_id=OTHER_USER_ID)

    assert runs == [1, 1], "another user's key must not replay this response"
    assert len(db.tables["idempotency_keys"]) == 2
