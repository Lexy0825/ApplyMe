"""The shared limiter: allowed until the limit, then a retry hint; fail closed."""

from __future__ import annotations

import pytest
from helpers import FakeSupabase

from app.core import errors
from app.core.rate_limit import PostgresRateLimiter


def _limiter(db: FakeSupabase, limit: int = 2, window: int = 60) -> PostgresRateLimiter:
    return PostgresRateLimiter(limit, window, client_factory=lambda: db)


def test_hits_are_allowed_up_to_the_limit() -> None:
    db = FakeSupabase()
    limiter = _limiter(db)

    assert limiter.hit("ip:1.2.3.4") is None
    assert limiter.hit("ip:1.2.3.4") is None


def test_the_next_hit_is_refused_with_a_retry_after() -> None:
    db = FakeSupabase()
    limiter = _limiter(db)

    limiter.hit("email:hash")
    limiter.hit("email:hash")
    retry_after = limiter.hit("email:hash")

    assert retry_after is not None
    assert retry_after >= 1


def test_keys_have_independent_windows() -> None:
    db = FakeSupabase()
    limiter = _limiter(db, limit=1)

    assert limiter.hit("a") is None
    assert limiter.hit("a") is not None
    assert limiter.hit("b") is None


def test_a_database_failure_is_fail_closed() -> None:
    class Broken:
        def rpc(self, *args, **kwargs):
            raise RuntimeError("database down")

    limiter = PostgresRateLimiter(5, 60, client_factory=lambda: Broken())

    with pytest.raises(errors.ApiError) as refused:
        limiter.hit("ip:1.2.3.4")

    assert refused.value.status_code == 503
    assert refused.value.code == "rate_limit_unavailable"
