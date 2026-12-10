"""Supabase persistence for the business domain.

Every method is server-side and uses the service-role client. The route layer
first proves that the caller owns the company (or is an allowlisted admin), so
service-role access never trusts a company id from the request body.
"""

from __future__ import annotations

from typing import Any

from app.config import get_settings
from app.core import errors
from app.core.time import to_iso, utcnow
from app.logging import get_logger

logger = get_logger("business.repository")

ACCOUNT_COLUMNS = (
    "id,user_id,company_name,legal_name,vat_number,website,work_email,contact_name,"
    "status,status_reason,created_at,verified_at"
)
JOB_COLUMNS = (
    "id,business_id,created_by,title,description,requirements,status,analysis,"
    "created_at,updated_at"
)
RUN_COLUMNS = (
    "id,business_id,job_id,status,requirements_hash,idempotency_key,stage_counts,"
    "prefilter_count,scored_count,error,created_at,completed_at"
)
RESULT_COLUMNS = (
    "id,run_id,business_id,candidate_id,candidate_ref,score,rank,explanation,"
    "breakdown,is_demo,created_at"
)
ENTITLEMENT_COLUMNS = (
    "business_id,plan,status,max_active_jobs,max_users,max_match_runs_month,"
    "max_contacts_month,max_candidates_per_run,max_tailorings_month,"
    "runs_used,contacts_used,tailorings_used,period_start"
)


class BusinessRepository:
    def __init__(self, client: Any) -> None:
        self.client = client

    @staticmethod
    def _rows(query: Any) -> list[dict[str, Any]]:
        try:
            return list(query.execute().data or [])
        except Exception as exc:  # noqa: BLE001 - solo lo schema mancante diventa 503
            text = str(exc)
            if "PGRST205" not in text and "Could not find the table" not in text:
                raise
            raise errors.ApiError(
                503,
                "business_schema_missing",
                (
                    "Il portale business non è ancora collegato al database: mancano le "
                    "tabelle aziendali. Applica le migrazioni business e riavvia il backend."
                ),
                details=(
                    {}
                    if get_settings().is_production
                    else {
                        "script": "uv run python ../ApplyMeForBuisness/scripts/apply_migrations.py",
                        "migrations": [
                            "ApplyMeForBuisness/supabase/migrations/0001_business_accounts.sql",
                            "ApplyMeForBuisness/supabase/migrations/0002_candidate_search.sql",
                            "ApplyMeForBuisness/supabase/migrations/0003_business_matching.sql",
                            "ApplyMeForBuisness/supabase/migrations/0004_business_demo_seed.sql",
                            "ApplyMeForBuisness/supabase/migrations/0005_business_plan_limits.sql",
                            "ApplyMeForBuisness/supabase/migrations/0006_business_plan_catalog.sql",
                        ],
                    }
                ),
            ) from exc

    def account_for_user(self, user_id: str) -> dict[str, Any] | None:
        rows = self._rows(
            self.client.table("business_accounts")
            .select(ACCOUNT_COLUMNS)
            .eq("user_id", user_id)
            .limit(1)
        )
        if not rows:
            return None
        account = rows[0]
        members = self._rows(
            self.client.table("business_members")
            .select("role")
            .eq("business_id", account["id"])
            .eq("user_id", user_id)
            .limit(1)
        )
        account["role"] = (members[0] if members else {}).get("role", "owner")
        return account

    def get_account(self, business_id: str) -> dict[str, Any] | None:
        rows = self._rows(
            self.client.table("business_accounts")
            .select(ACCOUNT_COLUMNS)
            .eq("id", business_id)
            .limit(1)
        )
        return rows[0] if rows else None

    def create_account(self, user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        rows = self._rows(
            self.client.table("business_accounts")
            .insert(
                {
                    "user_id": user_id,
                    **payload,
                    "status": "pending",
                    "created_at": to_iso(utcnow()),
                }
            )
        )
        account = rows[0]
        self.client.table("business_members").insert(
            {"business_id": account["id"], "user_id": user_id, "role": "owner"}
        ).execute()
        return account

    def update_account_status(
        self, business_id: str, status: str, reason: str | None = None
    ) -> dict[str, Any] | None:
        payload: dict[str, Any] = {
            "status": status,
            "status_reason": reason,
            "updated_at": to_iso(utcnow()),
        }
        if status == "verified":
            payload["verified_at"] = to_iso(utcnow())
        rows = self._rows(
            self.client.table("business_accounts")
            .update(payload)
            .eq("id", business_id)
        )
        return rows[0] if rows else None

    def list_companies(self, status: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        query = self.client.table("business_accounts").select(
            f"{ACCOUNT_COLUMNS},business_members(role)"
        )
        if status:
            query = query.eq("status", status)
        rows = self._rows(query.order("created_at", desc=True).limit(min(limit, 200)))
        for row in rows:
            row["role"] = "owner"
        return rows

    def jobs_count(self, business_id: str) -> int:
        rows = self._rows(
            self.client.table("business_job_drafts")
            .select("id")
            .eq("business_id", business_id)
        )
        return len(rows)

    def active_jobs_count(self, business_id: str) -> int:
        """Open positions count against the plan; archived ones do not."""
        rows = self._rows(
            self.client.table("business_job_drafts")
            .select("id")
            .eq("business_id", business_id)
            .neq("status", "archived")
        )
        return len(rows)

    # --- plan entitlements ------------------------------------------------
    def entitlement_for(self, business_id: str) -> dict[str, Any] | None:
        rows = self._rows(
            self.client.table("business_entitlements")
            .select(ENTITLEMENT_COLUMNS)
            .eq("business_id", business_id)
            .limit(1)
        )
        return rows[0] if rows else None

    def create_entitlement(
        self, business_id: str, plan: str, values: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Give a new company its conservative trial row, once."""
        existing = self.entitlement_for(business_id)
        if existing:
            return existing
        rows = self._rows(
            self.client.table("business_entitlements").insert(
                {"business_id": business_id, "plan": plan, **(values or {})}
            )
        )
        return rows[0]

    def upsert_entitlement(
        self, business_id: str, values: dict[str, Any]
    ) -> dict[str, Any]:
        rows = self._rows(
            self.client.table("business_entitlements").upsert(
                {"business_id": business_id, **values},
                on_conflict="business_id",
            )
        )
        return rows[0]

    def _consume(self, function: str, business_id: str) -> dict[str, Any]:
        """Call an atomic counter function and normalise its jsonb reply."""
        response = self.client.rpc(
            function, {"target_business_id": business_id}
        ).execute()
        data = response.data
        if isinstance(data, dict):
            return dict(data)
        if isinstance(data, list) and data:
            return dict(data[0])
        return {"allowed": False, "reason": "no_entitlement"}

    def consume_run(self, business_id: str) -> dict[str, Any]:
        return self._consume("business_consume_run", business_id)

    def consume_contact(self, business_id: str) -> dict[str, Any]:
        return self._consume("business_consume_contact", business_id)

    def audit(
        self,
        *,
        actor_user_id: str,
        business_id: str,
        action: str,
        notes: str | None = None,
    ) -> None:
        self.client.table("business_admin_audit").insert(
            {
                "actor_user_id": actor_user_id,
                "business_id": business_id,
                "action": action,
                "notes": notes,
                "created_at": to_iso(utcnow()),
            }
        ).execute()

    def notification(
        self,
        *,
        business_id: str,
        kind: str,
        recipient: str,
        status: str,
        error_code: str | None = None,
    ) -> dict[str, Any]:
        rows = self._rows(
            self.client.table("business_notifications").insert(
                {
                    "business_id": business_id,
                    "kind": kind,
                    "recipient": recipient or None,
                    "status": status,
                    "error_code": error_code,
                    "created_at": to_iso(utcnow()),
                }
            )
        )
        return rows[0]

    def mark_notification(
        self, notification_id: str, status: str, error_code: str | None = None
    ) -> None:
        payload: dict[str, Any] = {"status": status, "error_code": error_code}
        if status == "sent":
            payload["sent_at"] = to_iso(utcnow())
        self.client.table("business_notifications").update(payload).eq(
            "id", notification_id
        ).execute()

    # --- jobs -------------------------------------------------------------
    def create_job(self, business_id: str, user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        rows = self._rows(
            self.client.table("business_job_drafts").insert(
                {
                    "business_id": business_id,
                    "created_by": user_id,
                    **payload,
                    "created_at": to_iso(utcnow()),
                }
            )
        )
        return rows[0]

    def list_jobs(self, business_id: str, limit: int = 50) -> list[dict[str, Any]]:
        return self._rows(
            self.client.table("business_job_drafts")
            .select(JOB_COLUMNS)
            .eq("business_id", business_id)
            .order("created_at", desc=True)
            .limit(min(limit, 100))
        )

    def get_job(self, business_id: str, job_id: str) -> dict[str, Any] | None:
        rows = self._rows(
            self.client.table("business_job_drafts")
            .select(JOB_COLUMNS)
            .eq("business_id", business_id)
            .eq("id", job_id)
            .limit(1)
        )
        return rows[0] if rows else None

    def update_job(
        self, business_id: str, job_id: str, payload: dict[str, Any]
    ) -> dict[str, Any] | None:
        rows = self._rows(
            self.client.table("business_job_drafts")
            .update({**payload, "updated_at": to_iso(utcnow())})
            .eq("business_id", business_id)
            .eq("id", job_id)
        )
        return rows[0] if rows else None

    # --- matching ---------------------------------------------------------
    def find_run_by_key(
        self, business_id: str, idempotency_key: str
    ) -> dict[str, Any] | None:
        rows = self._rows(
            self.client.table("business_match_runs")
            .select(RUN_COLUMNS)
            .eq("business_id", business_id)
            .eq("idempotency_key", idempotency_key)
            .limit(1)
        )
        return rows[0] if rows else None

    def create_run(
        self,
        *,
        business_id: str,
        job_id: str,
        requirements_hash: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        rows = self._rows(
            self.client.table("business_match_runs").insert(
                {
                    "business_id": business_id,
                    "job_id": job_id,
                    "status": "queued",
                    "requirements_hash": requirements_hash,
                    "idempotency_key": idempotency_key,
                    "stage_counts": {},
                    "created_at": to_iso(utcnow()),
                }
            )
        )
        return rows[0]

    def latest_run(self, business_id: str, job_id: str) -> dict[str, Any] | None:
        """The last run of a job, so the page shows the shortlist after a reload."""
        rows = self._rows(
            self.client.table("business_match_runs")
            .select(RUN_COLUMNS)
            .eq("business_id", business_id)
            .eq("job_id", job_id)
            .order("created_at", desc=True)
            .limit(1)
        )
        return rows[0] if rows else None

    def get_run(self, business_id: str, run_id: str) -> dict[str, Any] | None:
        rows = self._rows(
            self.client.table("business_match_runs")
            .select(RUN_COLUMNS)
            .eq("business_id", business_id)
            .eq("id", run_id)
            .limit(1)
        )
        return rows[0] if rows else None

    def get_run_unscoped(self, run_id: str) -> dict[str, Any] | None:
        """Used only by the server-side executor after the run was authorized."""
        rows = self._rows(
            self.client.table("business_match_runs")
            .select(RUN_COLUMNS)
            .eq("id", run_id)
            .limit(1)
        )
        return rows[0] if rows else None

    def update_run(self, run_id: str, payload: dict[str, Any]) -> dict[str, Any] | None:
        rows = self._rows(
            self.client.table("business_match_runs").update(payload).eq("id", run_id)
        )
        return rows[0] if rows else None

    def prefilter_candidates(
        self,
        requirements: dict[str, Any],
        *,
        limit: int,
        embedding: list[float] | None = None,
    ) -> list[dict[str, Any]]:
        payload = {
            "p_roles": requirements.get("role_families") or [],
            "p_skills": requirements.get("must_have_skills") or [],
            "p_languages": requirements.get("languages") or [],
            "p_locations": requirements.get("locations") or [],
            "p_work_modes": requirements.get("work_modes") or [],
            "p_seniority_min": requirements.get("seniority_min") or 1,
            "p_seniority_max": requirements.get("seniority_max") or 5,
            "p_min_years": requirements.get("min_years") or 0,
            "p_remote_ok": bool(requirements.get("remote_ok", True)),
            "p_query": requirements.get("query") or "",
            "p_embedding": embedding,
            "p_limit": limit,
        }
        response = self.client.rpc("business_prefilter_candidates", payload).execute()
        return list(response.data or [])

    def insert_results(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not rows:
            return []
        return self._rows(self.client.table("business_match_candidates").insert(rows))

    def list_results(
        self, business_id: str, run_id: str, *, limit: int = 100, after_rank: int = 0
    ) -> list[dict[str, Any]]:
        return self._rows(
            self.client.table("business_match_candidates")
            .select(RESULT_COLUMNS)
            .eq("business_id", business_id)
            .eq("run_id", run_id)
            .order("rank", desc=False)
            .limit(min(limit, 100))
        )

    def get_result(self, business_id: str, result_id: str) -> dict[str, Any] | None:
        rows = self._rows(
            self.client.table("business_match_candidates")
            .select(RESULT_COLUMNS)
            .eq("business_id", business_id)
            .eq("id", result_id)
            .limit(1)
        )
        return rows[0] if rows else None

    def create_contact_request(
        self,
        *,
        business_id: str,
        run_id: str,
        match_candidate_id: str,
        candidate_id: str,
        message: str,
    ) -> dict[str, Any]:
        rows = self._rows(
            self.client.table("business_contact_requests").insert(
                {
                    "business_id": business_id,
                    "run_id": run_id,
                    "match_candidate_id": match_candidate_id,
                    "candidate_id": candidate_id,
                    "message": message,
                    "status": "pending",
                    "created_at": to_iso(utcnow()),
                }
            )
        )
        return rows[0]

    def contact_request_exists(self, business_id: str, match_candidate_id: str) -> bool:
        rows = self._rows(
            self.client.table("business_contact_requests")
            .select("id")
            .eq("business_id", business_id)
            .eq("match_candidate_id", match_candidate_id)
            .limit(1)
        )
        return bool(rows)

    # --- candidate consent ------------------------------------------------
    def upsert_candidate_projection(self, user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        now = to_iso(utcnow())
        rows = self._rows(
            self.client.table("candidate_search_profiles").upsert(
                {
                    "user_id": user_id,
                    **payload,
                    "updated_at": now,
                },
                on_conflict="user_id",
            )
        )
        return rows[0]

    def candidate_projection(self, user_id: str) -> dict[str, Any] | None:
        rows = self._rows(
            self.client.table("candidate_search_profiles")
            .select("*")
            .eq("user_id", user_id)
            .limit(1)
        )
        return rows[0] if rows else None
