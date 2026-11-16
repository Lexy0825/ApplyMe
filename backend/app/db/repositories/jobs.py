"""Job listing persistence.

The job catalogue is shared reference data: every authenticated user may read
it, only the service role writes it (see the RLS policies in the migrations).
"""

from __future__ import annotations

from typing import Any

from app.core.pagination import apply_keyset
from app.core.time import to_iso, utcnow
from app.db.repositories.base import Repository

JOB_COLUMNS = (
    "id,source_id,external_id,dedup_key,title,company,location,remote,url,description,"
    "salary_min,salary_max,salary_currency,salary_period,salary_is_estimate,"
    "posted_at,first_seen_at,last_seen_at,is_active,created_at,updated_at"
)


class JobRepository(Repository):
    table = "jobs"
    user_scoped = False

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        # Mock/fixture ids are not UUIDs; querying them would raise 22P02.
        try:
            from uuid import UUID

            UUID(str(job_id))
        except (ValueError, AttributeError, TypeError):
            return None
        rows = self._execute(
            self._table().select(JOB_COLUMNS).eq("id", job_id).limit(1)
        )
        return rows[0] if rows else None

    def search(
        self,
        *,
        text: str | None = None,
        location: str | None = None,
        remote: bool | None = None,
        source_id: str | None = None,
        limit: int = 25,
        cursor: str | None = None,
    ) -> list[dict[str, Any]]:
        query = self._table().select(JOB_COLUMNS).eq("is_active", True)
        if text:
            term = text.replace(",", " ").replace("%", "").strip()
            if term:
                query = query.or_(
                    f"title.ilike.%{term}%,company.ilike.%{term}%,description.ilike.%{term}%"
                )
        if location:
            query = query.ilike("location", f"%{location}%")
        if remote is not None:
            query = query.eq("remote", remote)
        if source_id:
            query = query.eq("source_id", source_id)
        query = query.order("posted_at", desc=True, nullsfirst=False)
        # Keyset on the same column the page is ordered by, so a cursor can never
        # repeat or skip a listing while new rows are inserted.
        query = apply_keyset(query, cursor=cursor, column="posted_at", id_column="id")
        return self._execute(query.limit(limit))

    def upsert_many(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not rows:
            return []
        now = to_iso(utcnow())
        prepared: list[dict[str, Any]] = []
        seen: dict[str, int] = {}
        for row in rows:
            item = dict(row)
            item.setdefault("first_seen_at", now)
            item["last_seen_at"] = now
            item.setdefault("is_active", True)
            key = item.get("dedup_key")
            if key is not None and key in seen:
                # Postgres rejects a batch that touches the same conflict key
                # twice (21000); keep the last occurrence instead of failing.
                prepared[seen[key]] = item
            else:
                if key is not None:
                    seen[key] = len(prepared)
                prepared.append(item)
        if not prepared:
            return []
        return self._execute(self._table().upsert(prepared, on_conflict="dedup_key"))

    def salary_sample(self, *, limit: int = 1000) -> list[dict[str, Any]]:
        """Recent active listings, from which salary peers are selected.

        A bounded slice of the catalogue: estimation never scans an unbounded
        table, and listings without a stated currency/period are dropped by the
        caller anyway.
        """
        return self._execute(
            self._table()
            .select(JOB_COLUMNS)
            .eq("is_active", True)
            .order("posted_at", desc=True, nullsfirst=False)
            .limit(limit)
        )

    def by_ids(self, job_ids: list[str]) -> list[dict[str, Any]]:
        from uuid import UUID

        valid = []
        for job_id in job_ids:
            try:
                UUID(str(job_id))
                valid.append(job_id)
            except (ValueError, AttributeError, TypeError):
                continue
        if not valid:
            return []
        return self._execute(
            self._table().select(JOB_COLUMNS).in_("id", valid).limit(len(valid) + 10)
        )

    def by_dedup_keys(self, keys: list[str]) -> list[dict[str, Any]]:
        if not keys:
            return []
        return self._execute(
            self._table().select(JOB_COLUMNS).in_("dedup_key", keys).limit(len(keys) + 10)
        )


class JobSnapshotRepository(Repository):
    table = "job_snapshots"
    user_scoped = False

    def list_for_job(self, job_id: str, *, limit: int = 20) -> list[dict[str, Any]]:
        return self._execute(
            self._table()
            .select("id,job_id,content_hash,fetched_at,source_http_status,payload")
            .eq("job_id", job_id)
            .order("fetched_at", desc=True)
            .limit(limit)
        )

    def add(self, payload: dict[str, Any]) -> dict[str, Any]:
        rows = self._execute(self._table().insert(payload))
        return rows[0] if rows else payload


class SavedJobRepository(Repository):
    table = "saved_jobs"

    def save(self, user_id: str, job_id: str, note: str | None = None) -> dict[str, Any]:
        rows = self._execute(
            self._table().upsert(
                {"user_id": user_id, "job_id": job_id, "note": note},
                on_conflict="user_id,job_id",
            )
        )
        return rows[0] if rows else {"user_id": user_id, "job_id": job_id}

    def unsave(self, job_id: str) -> None:
        self._execute(self._scope(self._table().delete()).eq("job_id", job_id))

    def saved_ids(self, limit: int = 500) -> set[str]:
        rows = self._execute(
            self._scope(self._table().select("job_id")).limit(limit)
        )
        return {str(row["job_id"]) for row in rows}
