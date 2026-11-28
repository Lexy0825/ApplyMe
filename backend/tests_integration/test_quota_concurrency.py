"""consume_quota under real concurrency: only one of two parallel calls passes."""

from __future__ import annotations

import threading

import pytest

pytestmark = pytest.mark.integration


def test_two_parallel_requests_for_the_last_slot_let_only_one_through(db, two_users) -> None:
    user_a, _ = two_users
    results: list[bool] = []
    barrier = threading.Barrier(2)
    errors: list[BaseException] = []

    def attempt() -> None:
        psycopg = pytest.importorskip("psycopg")
        try:
            with psycopg.connect(db.info.dsn, autocommit=False) as connection:
                barrier.wait(timeout=5)
                with connection.cursor() as cursor:
                    cursor.execute(
                        "select allowed from public.consume_quota(%s, %s, %s, %s, %s)",
                        (str(user_a), "tailoring", 1, 1, None),
                    )
                    results.append(cursor.fetchone()[0])
                connection.commit()
        except BaseException as exc:  # noqa: BLE001 - surfaced below
            errors.append(exc)

    threads = [threading.Thread(target=attempt) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=15)

    assert not errors, errors
    assert sorted(results) == [False, True], results


def test_a_retry_with_the_same_key_does_not_consume_twice(db, two_users) -> None:
    user_a, _ = two_users
    key = "integration-retry-key"

    with db.cursor() as cursor:
        first = cursor.execute(
            "select allowed, used, event_id from public.consume_quota(%s, %s, %s, %s, %s)",
            (str(user_a), "letter", 10, 10, key),
        ).fetchone()
        second = cursor.execute(
            "select allowed, used, event_id from public.consume_quota(%s, %s, %s, %s, %s)",
            (str(user_a), "letter", 10, 10, key),
        ).fetchone()

    assert first[0] is True
    assert second[0] is True
    assert first[2] == second[2]
