"""Integration fixtures: a real Postgres with the Supabase schema.

These tests are skipped unless ``DATABASE_URL`` points at a database where the
migrations in ``supabase/migrations`` have been applied (``supabase start``
gives ``postgresql://postgres:postgres@127.0.0.1:54322/postgres``).

They are the only tests that exercise the real RLS policies and the advisory
lock in ``consume_quota``; the local suite uses an in-memory double.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from contextlib import contextmanager

import pytest

pytestmark = pytest.mark.integration

DATABASE_URL = os.environ.get("DATABASE_URL", "")


@pytest.fixture(scope="session")
def database_url() -> str:
    if not DATABASE_URL:
        pytest.skip("DATABASE_URL non impostato: vedi docs/deploy.md, sezione test RLS")
    return DATABASE_URL


@pytest.fixture()
def db(database_url: str):
    psycopg = pytest.importorskip("psycopg")
    with psycopg.connect(database_url, autocommit=True) as connection:
        yield connection


uid = uuid.uuid4


@contextmanager
def as_user(connection, user_id):
    """Run the block as the ``authenticated`` role with a JWT-like claim."""
    with connection.cursor() as cursor:
        cursor.execute("set local role authenticated")
        cursor.execute(
            "select set_config('request.jwt.claims', %s, true)", (f'{{"sub": "{user_id}"}}',)
        )
    try:
        yield connection
    finally:
        with connection.cursor() as cursor:
            cursor.execute("reset role")


@pytest.fixture()
def two_users(db) -> Iterator[tuple[uuid.UUID, uuid.UUID]]:
    first, second = uuid.uuid4(), uuid.uuid4()
    with db.cursor() as cursor:
        for user_id, email in (
            (first, f"{first}@example.test"),
            (second, f"{second}@example.test"),
        ):
            cursor.execute(
                """
                insert into auth.users
                  (id, instance_id, aud, role, email, encrypted_password,
                   email_confirmed_at, created_at, updated_at)
                values (%s, '00000000-0000-0000-0000-000000000000', 'authenticated',
                        'authenticated', %s, 'x', now(), now(), now())
                """,
                (str(user_id), email),
            )
    yield first, second
    with db.cursor() as cursor:
        cursor.execute("delete from auth.users where id in (%s, %s)", (str(first), str(second)))
