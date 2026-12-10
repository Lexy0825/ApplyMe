"""Business workflows: onboarding, job drafts, match runs and admin review."""

from __future__ import annotations

import hashlib
import time
from typing import Any

from app.business.matching import (
    extract_requirements,
    hash_embedding,
    rank_candidates,
    requirements_hash,
)
from app.business.models import (
    AdminCompanyOut,
    CandidateVisibilityOut,
    CompanyAccountOut,
    ContactRequestOut,
    EntitlementOut,
    JobDraftOut,
    JobRequirements,
    MatchCandidateOut,
    MatchRunOut,
    OnboardingOut,
)
from app.business.plans import DEFAULT_PLAN, entitlement_values, plan_names
from app.config import Settings
from app.core import errors
from app.core.security import UserContext
from app.core.time import to_iso, utcnow
from app.integrations.email import send_email
from app.logging import get_logger

logger = get_logger("business.service")


def account_out(row: dict[str, Any]) -> CompanyAccountOut:
    return CompanyAccountOut.model_validate(row)


def job_out(row: dict[str, Any]) -> JobDraftOut:
    raw_requirements = row.get("requirements") or {}
    try:
        requirements = JobRequirements.model_validate(raw_requirements)
    except ValueError:
        requirements = JobRequirements()
    return JobDraftOut(
        id=row["id"],
        title=row["title"],
        description=row["description"],
        status=row["status"],
        requirements=requirements,
        analysis=dict(row.get("analysis") or {}),
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
    )


def run_out(row: dict[str, Any]) -> MatchRunOut:
    return MatchRunOut(
        id=row["id"],
        job_id=row["job_id"],
        status=row["status"],
        stage_counts=dict(row.get("stage_counts") or {}),
        prefilter_count=int(row.get("prefilter_count") or 0),
        scored_count=int(row.get("scored_count") or 0),
        error=row.get("error"),
        requirements_hash=row["requirements_hash"],
        created_at=row.get("created_at"),
        completed_at=row.get("completed_at"),
    )


def _as_int(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def entitlement_out(row: dict[str, Any]) -> EntitlementOut:
    return EntitlementOut(
        plan=str(row.get("plan") or DEFAULT_PLAN),
        status=str(row.get("status") or "active"),
        max_active_jobs=int(row.get("max_active_jobs") or 0),
        max_users=int(row.get("max_users") or 0),
        max_match_runs_month=int(row.get("max_match_runs_month") or 0),
        max_contacts_month=int(row.get("max_contacts_month") or 0),
        max_candidates_per_run=int(row.get("max_candidates_per_run") or 0),
        max_tailorings_month=int(row.get("max_tailorings_month") or 0),
        runs_used=int(row.get("runs_used") or 0),
        contacts_used=int(row.get("contacts_used") or 0),
        tailorings_used=int(row.get("tailorings_used") or 0),
    )


def candidate_out(row: dict[str, Any]) -> MatchCandidateOut:
    return MatchCandidateOut(
        id=row["id"],
        run_id=row["run_id"],
        candidate_ref=row["candidate_ref"],
        score=float(row["score"]),
        rank=int(row["rank"]),
        explanation=row.get("explanation") or "",
        breakdown=dict(row.get("breakdown") or {}),
        is_demo=bool(row.get("is_demo")),
    )


class BusinessService:
    def __init__(self, settings: Settings, repository: Any) -> None:
        self.settings = settings
        self.repository = repository

    # --- account and access ----------------------------------------------
    def account_for(self, user: UserContext) -> dict[str, Any]:
        account = self.repository.account_for_user(str(user.user_id))
        if not account:
            raise errors.ApiError(
                404,
                "business_account_not_found",
                "Non hai ancora completato l'onboarding aziendale.",
            )
        return account

    def require_verified(self, user: UserContext) -> dict[str, Any]:
        account = self.account_for(user)
        if account.get("status") != "verified":
            raise errors.ApiError(
                403,
                "business_not_verified",
                "L'account aziendale è in attesa di verifica da parte dell'admin.",
                details={"status": account.get("status")},
            )
        return account

    def require_admin(self, user: UserContext) -> None:
        if not self.settings.is_business_admin(user.email):
            raise errors.ApiError(
                403,
                errors.FORBIDDEN,
                "Questa area è riservata agli amministratori di ApplyMe.",
            )

    # --- onboarding -------------------------------------------------------
    def onboard(self, user: UserContext, payload: dict[str, Any]) -> OnboardingOut:
        existing = self.repository.account_for_user(str(user.user_id))
        if existing:
            raise errors.conflict(
                "Esiste già un account aziendale per questo utente.",
                code="business_account_exists",
                details={"status": existing.get("status")},
            )
        account = self.repository.create_account(str(user.user_id), payload)
        # Fail-closed: every company starts on the conservative trial plan, and
        # only an admin can move it to a paid catalogue.
        self.repository.create_entitlement(
            str(account["id"]), DEFAULT_PLAN, entitlement_values(DEFAULT_PLAN)
        )
        notification_status = self._notify_admin(account)
        messages = {
            "sent": "Richiesta inviata: l'admin riceverà l'email di verifica.",
            "queued": (
                "Richiesta registrata. L'email all'admin è in coda: "
                "controlla la configurazione SMTP."
            ),
            "failed": (
                "Richiesta registrata, ma l'invio all'admin non è riuscito. "
                "L'admin vede comunque la coda."
            ),
            "not_configured": (
                "Richiesta registrata, ma l'email admin non è configurata. "
                "L'admin vede la coda nel portale."
            ),
        }
        return OnboardingOut(
            account=account_out({**account, "role": "owner"}),
            admin_notification=notification_status,
            message=messages[notification_status],
        )

    def _notify_admin(self, account: dict[str, Any]) -> str:
        recipient = self.settings.business_admin_recipient
        if not recipient or not self.settings.email_configured:
            self.repository.notification(
                business_id=account["id"],
                kind="company_pending",
                recipient=recipient,
                status="queued",
                error_code="email_not_configured" if recipient else "admin_email_not_configured",
            )
            return "not_configured" if not recipient else "queued"
        note = self.repository.notification(
            business_id=account["id"],
            kind="company_pending",
            recipient=recipient,
            status="queued",
        )
        portal = self.settings.business_portal_url.rstrip("/")
        body = (
            f"Nuova richiesta di account aziendale su ApplyMe.\n\n"
            f"Azienda: {account.get('company_name')}\n"
            f"Referente: {account.get('contact_name')}\n"
            f"Email aziendale: {account.get('work_email')}\n"
            f"Partita IVA: {account.get('vat_number') or 'non indicata'}\n"
            f"Sito: {account.get('website') or 'non indicato'}\n\n"
            f"Verifica la richiesta dal portale: {portal}/admin\n"
        )
        try:
            send_email(
                settings=self.settings,
                to_email=recipient,
                subject=f"[ApplyMe Business] Verifica azienda: {account.get('company_name')}",
                body=body,
            )
        except errors.ApiError as exc:
            logger.warning(
                "business_admin_notification_failed",
                extra={"business_id": account["id"], "reason": exc.code},
            )
            self.repository.mark_notification(str(note["id"]), "failed", exc.code)
            return "failed"
        self.repository.mark_notification(str(note["id"]), "sent")
        return "sent"

    # --- jobs -------------------------------------------------------------
    def list_jobs(self, user: UserContext) -> list[JobDraftOut]:
        account = self.require_verified(user)
        return [job_out(row) for row in self.repository.list_jobs(str(account["id"]))]

    def get_job(self, user: UserContext, job_id: str) -> JobDraftOut:
        account = self.require_verified(user)
        row = self.repository.get_job(str(account["id"]), job_id)
        if not row:
            raise errors.not_found("business_job_draft", job_id)
        return job_out(row)

    def create_job(
        self, user: UserContext, title: str, description: str, provided: JobRequirements | None
    ) -> JobDraftOut:
        account = self.require_verified(user)
        self._require_job_slot(str(account["id"]))
        requirements = extract_requirements(title, description, provided)
        status = "analyzed" if provided else "draft"
        row = self.repository.create_job(
            str(account["id"]),
            str(user.user_id),
            {
                "title": title,
                "description": description,
                "requirements": requirements.model_dump(mode="json"),
                "status": status,
                "analysis": self._analysis(requirements, provided is not None),
            },
        )
        return job_out(row)

    def update_job(
        self,
        user: UserContext,
        job_id: str,
        *,
        title: str | None,
        description: str | None,
        provided: JobRequirements | None,
    ) -> JobDraftOut:
        account = self.require_verified(user)
        current = self.repository.get_job(str(account["id"]), job_id)
        if not current:
            raise errors.not_found("business_job_draft", job_id)
        payload: dict[str, Any] = {}
        if title is not None:
            payload["title"] = " ".join(title.split())
        if description is not None:
            payload["description"] = description
        if provided is not None:
            payload["requirements"] = provided.model_dump(mode="json")
            payload["analysis"] = self._analysis(provided, True)
            payload["status"] = "analyzed"
        updated = self.repository.update_job(str(account["id"]), job_id, payload)
        if not updated:
            raise errors.not_found("business_job_draft", job_id)
        return job_out(updated)

    def analyze_job(
        self, user: UserContext, job_id: str, provided: JobRequirements | None = None
    ) -> JobDraftOut:
        account = self.require_verified(user)
        row = self.repository.get_job(str(account["id"]), job_id)
        if not row:
            raise errors.not_found("business_job_draft", job_id)
        requirements = extract_requirements(
            str(row["title"]), str(row["description"]), provided
        )
        updated = self.repository.update_job(
            str(account["id"]),
            job_id,
            {
                "requirements": requirements.model_dump(mode="json"),
                "analysis": self._analysis(requirements, provided is not None),
                "status": "analyzed",
            },
        )
        if not updated:
            raise errors.not_found("business_job_draft", job_id)
        return job_out(updated)

    @staticmethod
    def _analysis(requirements: JobRequirements, explicit: bool) -> dict[str, Any]:
        warnings: list[str] = []
        if not requirements.role_families:
            warnings.append(
                "Nessuna famiglia di ruolo riconosciuta: aggiungine una prima del matching."
            )
        if not requirements.must_have_skills:
            warnings.append(
                "Nessuna competenza obbligatoria: il ranking userà soprattutto ruolo e seniority."
            )
        return {
            "source": "recruiter" if explicit else "deterministic_extraction",
            "role_families": requirements.role_families,
            "skills": requirements.must_have_skills + requirements.nice_to_have_skills,
            "warnings": warnings,
        }

    # --- plan limits ------------------------------------------------------
    @staticmethod
    def _limit_error(
        reason: str,
        *,
        limit: int | None = None,
        used: int | None = None,
        plan: str | None = None,
    ) -> errors.ApiError:
        messages = {
            "no_entitlement": (
                "Nessun piano attivo per questa azienda: contatta ApplyMe per attivarlo."
            ),
            "past_due": "Il pagamento del piano è scaduto: contatta ApplyMe per riattivarlo.",
            "suspended": "Il piano è sospeso: contatta ApplyMe per riattivarlo.",
            "runs_exhausted": "Hai esaurito le run di matching del periodo.",
            "contacts_exhausted": "Hai esaurito le richieste di contatto del periodo.",
            "jobs_exhausted": "Hai raggiunto il numero di posizioni aperte del tuo piano.",
        }
        details: dict[str, Any] = {"reason": reason}
        if limit is not None:
            details["limit"] = limit
        if used is not None:
            details["used"] = used
        if plan:
            details["plan"] = plan
        return errors.ApiError(
            402,
            errors.PLAN_LIMIT_REACHED,
            messages.get(reason, "Limite del piano raggiunto."),
            details=details,
        )

    def _entitlement(self, business_id: str) -> dict[str, Any]:
        row = self.repository.entitlement_for(business_id)
        if not row:
            raise self._limit_error("no_entitlement")
        return row

    def _require_active_plan(self, business_id: str) -> dict[str, Any]:
        entitlement = self._entitlement(business_id)
        status = str(entitlement.get("status") or "")
        if status != "active":
            raise self._limit_error(status, plan=str(entitlement.get("plan") or ""))
        return entitlement

    def _require_job_slot(self, business_id: str) -> None:
        entitlement = self._require_active_plan(business_id)
        limit = int(entitlement.get("max_active_jobs") or 0)
        used = self.repository.active_jobs_count(business_id)
        if used >= limit:
            raise self._limit_error(
                "jobs_exhausted",
                limit=limit,
                used=used,
                plan=str(entitlement.get("plan") or ""),
            )

    def _consume(self, business_id: str, counter: str, exhausted: str) -> None:
        """Spend one atomic slot, or fail with 402 before doing the work."""
        result = getattr(self.repository, counter)(business_id)
        if result.get("allowed"):
            return
        reason = str(result.get("reason") or exhausted)
        raise self._limit_error(
            reason,
            limit=_as_int(result.get("limit")),
            used=_as_int(result.get("used")),
        )

    # --- matching ---------------------------------------------------------
    def start_run(
        self, user: UserContext, job_id: str, idempotency_key: str
    ) -> tuple[MatchRunOut, bool]:
        account = self.require_verified(user)
        job = self.repository.get_job(str(account["id"]), job_id)
        if not job:
            raise errors.not_found("business_job_draft", job_id)
        if not idempotency_key or len(idempotency_key) < 8:
            raise errors.bad_request(
                "Serve un header Idempotency-Key di almeno 8 caratteri.",
                code="idempotency_key_required",
            )
        existing = self.repository.find_run_by_key(
            str(account["id"]), idempotency_key
        )
        if existing:
            return run_out(existing), True
        try:
            requirements = JobRequirements.model_validate(job.get("requirements") or {})
        except ValueError as exc:
            raise errors.bad_request(
                "La bozza non ha requisiti validi. Analizzala di nuovo."
            ) from exc
        if not requirements.role_families:
            raise errors.bad_request(
                "Aggiungi almeno una famiglia di ruolo prima di avviare il matching."
            )
        self._consume(str(account["id"]), "consume_run", "runs_exhausted")
        run = self.repository.create_run(
            business_id=str(account["id"]),
            job_id=job_id,
            requirements_hash=requirements_hash(requirements),
            idempotency_key=idempotency_key,
        )
        self.repository.update_job(
            str(account["id"]), job_id, {"status": "matching"}
        )
        return run_out(run), False

    def latest_run(self, user: UserContext, job_id: str) -> MatchRunOut | None:
        """The most recent run of a job, or None when the job was never matched."""
        account = self.require_verified(user)
        job = self.repository.get_job(str(account["id"]), job_id)
        if not job:
            raise errors.not_found("business_job_draft", job_id)
        row = self.repository.latest_run(str(account["id"]), job_id)
        return run_out(row) if row else None

    def execute_run(self, run_id: str) -> None:
        started = time.perf_counter()
        run = self._run_by_id(run_id)
        if not run or run.get("status") == "completed":
            return
        self.repository.update_run(
            run_id,
            {
                "status": "running",
                "started_at": to_iso(utcnow()),
                "error": None,
            },
        )
        try:
            job = self.repository.get_job(str(run["business_id"]), str(run["job_id"]))
            if not job:
                raise RuntimeError("job_not_found")
            requirements = JobRequirements.model_validate(job.get("requirements") or {})
            entitlement = self.repository.entitlement_for(str(run["business_id"])) or {}
            prefilter_limit = max(1, min(self.settings.business_prefilter_limit, 1000))
            per_run_cap = int(entitlement.get("max_candidates_per_run") or 0)
            if per_run_cap:
                prefilter_limit = min(prefilter_limit, per_run_cap)
            candidate_rows = self.repository.prefilter_candidates(
                requirements.model_dump(mode="json"),
                limit=prefilter_limit,
                embedding=hash_embedding(requirements.query or job["title"]),
            )
            ranked, counts = rank_candidates(
                requirements,
                candidate_rows,
                limit=max(1, min(self.settings.business_max_results, 100)),
            )
            now = to_iso(utcnow())
            result_rows = [
                {
                    "run_id": run_id,
                    "business_id": run["business_id"],
                    "candidate_id": row["candidate_id"],
                    "candidate_ref": self._candidate_ref(run_id, row["candidate_id"]),
                    "score": row["score"],
                    "rank": row["rank"],
                    "explanation": row["explanation"],
                    "breakdown": row["breakdown"],
                    "is_demo": row["is_demo"],
                    "created_at": now,
                }
                for row in ranked
            ]
            self.repository.insert_results(result_rows)
            stage_counts = {
                "eligible": len(candidate_rows),
                "prefiltered": counts["prefiltered"],
                "hard_filtered": counts["hard_filtered"],
                "scored": counts["scored"],
                "returned": counts["returned"],
            }
            self.repository.update_run(
                run_id,
                {
                    "status": "completed",
                    "stage_counts": stage_counts,
                    "prefilter_count": counts["prefiltered"],
                    "scored_count": counts["scored"],
                    "completed_at": now,
                    "duration_ms": int((time.perf_counter() - started) * 1000),
                },
            )
            self.repository.update_job(
                str(run["business_id"]), str(run["job_id"]), {"status": "matched"}
            )
            logger.info(
                "business_match_completed",
                extra={"run_id": run_id, "stage_counts": stage_counts},
            )
        except Exception as exc:  # noqa: BLE001 - persist a visible failure
            logger.warning(
                "business_match_failed",
                extra={"run_id": run_id, "reason": exc.__class__.__name__},
            )
            self.repository.update_run(
                run_id,
                {
                    "status": "failed",
                    "error": "matching_failed",
                    "completed_at": to_iso(utcnow()),
                    "duration_ms": int((time.perf_counter() - started) * 1000),
                },
            )
            raise

    def _run_by_id(self, run_id: str) -> dict[str, Any] | None:
        # Runs are addressed by opaque UUID; the ownership check happens in
        # get_run() before every externally reachable read.
        return self.repository.get_run_unscoped(run_id)

    @staticmethod
    def _candidate_ref(run_id: str, candidate_id: str) -> str:
        digest = hashlib.sha256(f"{run_id}:{candidate_id}".encode()).hexdigest()
        return f"cand-{digest[:12]}"

    def get_run(self, user: UserContext, run_id: str) -> MatchRunOut:
        account = self.require_verified(user)
        row = self.repository.get_run(str(account["id"]), run_id)
        if not row:
            raise errors.not_found("business_match_run", run_id)
        return run_out(row)

    def candidates(
        self, user: UserContext, run_id: str, *, limit: int = 50
    ) -> list[MatchCandidateOut]:
        account = self.require_verified(user)
        run = self.repository.get_run(str(account["id"]), run_id)
        if not run:
            raise errors.not_found("business_match_run", run_id)
        return [
            candidate_out(row)
            for row in self.repository.list_results(
                str(account["id"]), run_id, limit=limit
            )
        ]

    def request_contact(
        self, user: UserContext, result_id: str, message: str
    ) -> ContactRequestOut:
        account = self.require_verified(user)
        result = self.repository.get_result(str(account["id"]), result_id)
        if not result:
            raise errors.not_found("business_match_candidate", result_id)
        if self.repository.contact_request_exists(str(account["id"]), result_id):
            raise errors.conflict(
                "Hai già inviato una richiesta di contatto per questo candidato.",
                code="contact_request_exists",
            )
        self._consume(str(account["id"]), "consume_contact", "contacts_exhausted")
        row = self.repository.create_contact_request(
            business_id=str(account["id"]),
            run_id=str(result["run_id"]),
            match_candidate_id=result_id,
            candidate_id=str(result["candidate_id"]),
            message=message,
        )
        return ContactRequestOut(
            id=row["id"],
            match_candidate_id=row["match_candidate_id"],
            status=row["status"],
            message=row["message"],
            created_at=row.get("created_at"),
        )

    # --- candidate consent ------------------------------------------------
    def set_candidate_visibility(
        self, user: UserContext, payload: dict[str, Any]
    ) -> CandidateVisibilityOut:
        visible = bool(payload.pop("visible"))
        values = {
            "recruiter_visible": visible,
            "is_demo": False,
            **payload,
            "last_active_at": to_iso(utcnow()) if visible else None,
        }
        row = self.repository.upsert_candidate_projection(str(user.user_id), values)
        return CandidateVisibilityOut(
            visible=bool(row.get("recruiter_visible")),
            updated_at=row.get("updated_at"),
            message=(
                "Profilo visibile ai recruiter verificati."
                if visible
                else "Profilo rimosso dalle ricerche dei recruiter."
            ),
        )

    # --- admin ------------------------------------------------------------
    def admin_companies(self, user: UserContext, status: str | None) -> list[AdminCompanyOut]:
        self.require_admin(user)
        rows = self.repository.list_companies(status)
        result: list[AdminCompanyOut] = []
        for row in rows:
            result.append(
                AdminCompanyOut(
                    **account_out({**row, "role": "owner"}).model_dump(),
                    owner_user_id=row["user_id"],
                    jobs_count=self.repository.jobs_count(str(row["id"])),
                )
            )
        return result

    def decide_company(
        self, user: UserContext, business_id: str, status: str, reason: str | None
    ) -> CompanyAccountOut:
        self.require_admin(user)
        account = self.repository.get_account(business_id)
        if not account:
            raise errors.not_found("business_account", business_id)
        if status not in {"verified", "rejected", "suspended"}:
            raise errors.bad_request("Stato non valido.")
        updated = self.repository.update_account_status(business_id, status, reason)
        if not updated:
            raise errors.not_found("business_account", business_id)
        self.repository.audit(
            actor_user_id=str(user.user_id),
            business_id=business_id,
            action=status,
            notes=reason,
        )
        self._notify_company_decision(updated)
        return account_out({**updated, "role": "owner"})

    # --- plan administration ----------------------------------------------
    def get_entitlement(self, user: UserContext, business_id: str) -> EntitlementOut:
        self.require_admin(user)
        row = self.repository.entitlement_for(business_id)
        if not row:
            raise errors.not_found("business_entitlement", business_id)
        return entitlement_out(row)

    def set_entitlement(
        self,
        user: UserContext,
        business_id: str,
        plan: str,
        status: str,
        overrides: dict[str, Any] | None = None,
    ) -> EntitlementOut:
        self.require_admin(user)
        try:
            values = entitlement_values(plan, status=status)
        except ValueError as exc:
            raise errors.ApiError(
                400,
                "unknown_plan",
                "Piano sconosciuto.",
                details={"plans": plan_names()},
            ) from exc
        if not self.repository.get_account(business_id):
            raise errors.not_found("business_account", business_id)
        # Contract-specific caps (Enterprise) win over the catalogue defaults.
        for key, value in (overrides or {}).items():
            if key in values and value is not None:
                values[key] = value
        row = self.repository.upsert_entitlement(business_id, values)
        self.repository.audit(
            actor_user_id=str(user.user_id),
            business_id=business_id,
            action="plan_changed",
            notes=plan,
        )
        return entitlement_out(row)

    def _notify_company_decision(self, account: dict[str, Any]) -> None:
        if not self.settings.email_configured:
            self.repository.notification(
                business_id=account["id"],
                kind=f"company_{account['status']}",
                recipient=account.get("work_email") or "",
                status="queued",
                error_code="email_not_configured",
            )
            return
        note = self.repository.notification(
            business_id=account["id"],
            kind=f"company_{account['status']}",
            recipient=account.get("work_email") or "",
            status="queued",
        )
        status = account["status"]
        if status == "verified":
            body = (
                "La verifica della tua azienda è completata. "
                "Ora puoi pubblicare bozze e avviare il matching."
            )
        else:
            body = (
                "La verifica della tua azienda non è stata approvata."
                + (
                    f"\nMotivo: {account.get('status_reason')}"
                    if account.get("status_reason")
                    else ""
                )
            )
        try:
            send_email(
                settings=self.settings,
                to_email=account["work_email"],
                subject="[ApplyMe Business] Esito verifica azienda",
                body=body,
            )
        except errors.ApiError as exc:
            self.repository.mark_notification(str(note["id"]), "failed", exc.code)
            return
        self.repository.mark_notification(str(note["id"]), "sent")
