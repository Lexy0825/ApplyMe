"""RLS with two real users: A writes, B must see nothing and change nothing."""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.integration

# table -> insert statement for user A (job/cv references are created here so the
# test does not depend on the catalogue being seeded).
USER_TABLES = (
    "profiles",
    "profile_facts",
    "searches",
    "cv_documents",
    "cv_versions",
    "cv_tailorings",
    "cover_letters",
    "applications",
    "application_events",
    "matches",
    "saved_jobs",
    "user_sources",
    "agent_runs",
    "agent_steps",
    "agent_messages",
    "user_feedback",
    "usage_events",
)


def _seed_as_service(db, user_id) -> dict[str, str]:
    """Insert one row per user table with the service role (bypasses RLS)."""
    ids: dict[str, str] = {}
    with db.cursor() as cursor:
        cursor.execute(
            "insert into public.profiles (user_id, headline) values (%s, 'Backend') returning id",
            (str(user_id),),
        )
        cursor.execute(
            """
            insert into public.jobs (source_id, external_id, title, company, url)
            values ('test-source', %s, 'Backend Engineer', 'Acme', 'https://acme.test/job')
            on conflict do nothing
            """,
            (f"job-{user_id}",),
        )
        cursor.execute("select id from public.jobs where external_id = %s", (f"job-{user_id}",))
        job_id = cursor.fetchone()[0]
        cursor.execute(
            """
            insert into public.cv_documents (user_id, title, storage_path, mime_type, byte_size, sha256)
            values (%s, 'CV', %s, 'application/pdf', 10, repeat('a', 64)) returning id
            """,
            (str(user_id), f"{user_id}/cv.pdf"),
        )
        document_id = cursor.fetchone()[0]
        cursor.execute(
            """
            insert into public.cv_versions (user_id, document_id, version_no, content, status)
            values (%s, %s, 1, '{}'::jsonb, 'approved') returning id
            """,
            (str(user_id), document_id),
        )
        version_id = cursor.fetchone()[0]
        cursor.execute(
            """
            insert into public.cover_letters (user_id, job_id, cv_version_id, content, status)
            values (%s, %s, %s, 'Lettera', 'approved') returning id
            """,
            (str(user_id), job_id, version_id),
        )
        letter_id = cursor.fetchone()[0]
        cursor.execute(
            """
            insert into public.cv_tailorings (user_id, job_id, base_version_id, status)
            values (%s, %s, %s, 'proposed') returning id
            """,
            (str(user_id), job_id, version_id),
        )
        cursor.execute(
            """
            insert into public.applications (user_id, job_id, status, cv_version_id, cover_letter_id)
            values (%s, %s, 'draft', %s, %s) returning id
            """,
            (str(user_id), job_id, version_id, letter_id),
        )
        application_id = cursor.fetchone()[0]
        cursor.execute(
            "insert into public.application_events (user_id, application_id, event_type) values (%s, %s, 'created')",
            (str(user_id), application_id),
        )
        cursor.execute(
            "insert into public.matches (user_id, job_id, score) values (%s, %s, 0.5)",
            (str(user_id), job_id),
        )
        cursor.execute(
            "insert into public.saved_jobs (user_id, job_id) values (%s, %s) on conflict do nothing",
            (str(user_id), job_id),
        )
        cursor.execute(
            "insert into public.searches (user_id, name, filters) values (%s, 'S', '{}'::jsonb) returning id",
            (str(user_id),),
        )
        cursor.execute(
            "insert into public.profile_facts (user_id, kind, label, source) values (%s, 'skill', 'Python', 'cv') returning id",
            (str(user_id),),
        )
        cursor.execute(
            "insert into public.user_feedback (user_id, page, message) values (%s, '/x', 'test') returning id",
            (str(user_id),),
        )
        cursor.execute(
            "insert into public.usage_events (user_id, kind) values (%s, 'tailoring') returning id",
            (str(user_id),),
        )
        cursor.execute(
            "insert into public.agent_runs (user_id, kind, state) values (%s, 'tailoring', 'created') returning id",
            (str(user_id),),
        )
        run_id = cursor.fetchone()[0]
        cursor.execute(
            """
            insert into public.agent_steps (user_id, run_id, step_key, agent)
            values (%s, %s, 'cv_tailoring', 'cv_tailoring') returning id
            """,
            (str(user_id), run_id),
        )
        cursor.execute(
            """
            insert into public.agent_messages (user_id, run_id, from_agent, to_agent, type)
            values (%s, %s, 'orchestrator', 'cv_tailoring', 'handoff') returning id
            """,
            (str(user_id), run_id),
        )
        cursor.execute(
            "insert into public.user_sources (user_id, source_id) values (%s, 'test-source') on conflict do nothing",
            (str(user_id),),
        )
    del ids
    return {"job_id": str(job_id)}


@pytest.mark.parametrize("table", USER_TABLES)
def test_a_row_of_user_a_is_invisible_and_immutable_for_b(db, two_users, table) -> None:
    from conftest import as_user

    user_a, user_b = two_users
    _seed_as_service(db, user_a)

    with as_user(db, user_b) as connection, connection.cursor() as cursor:
        cursor.execute(f"select count(*) from public.{table}")  # noqa: S608 - fixed list
        assert cursor.fetchone()[0] == 0, f"{table}: B vede le righe di A"

        cursor.execute(f"update public.{table} set user_id = user_id returning id")  # noqa: S608
        assert cursor.rowcount == 0, f"{table}: B può modificare le righe di A"

        cursor.execute(f"delete from public.{table} returning id")  # noqa: S608
        assert cursor.rowcount == 0, f"{table}: B può cancellare le righe di A"

    with db.cursor() as cursor:
        cursor.execute(f"select count(*) from public.{table} where user_id = %s", (str(user_a),))
        assert cursor.fetchone()[0] >= 1, f"{table}: la riga di A è sparita"


def test_a_can_read_its_own_rows(db, two_users) -> None:
    from conftest import as_user

    user_a, _ = two_users
    _seed_as_service(db, user_a)

    with as_user(db, user_a) as connection, connection.cursor() as cursor:
        cursor.execute("select count(*) from public.profiles where user_id = %s", (str(user_a),))
        assert cursor.fetchone()[0] == 1
