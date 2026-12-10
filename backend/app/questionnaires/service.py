"""Questionnaire service.

One place decides what a questionnaire contains, what the public page may see
and how an answer is scored. The public page never receives the correct
options: they stay in the database and are used only when the candidate sends
the answers.
"""

from __future__ import annotations

import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from app.config import Settings
from app.core import errors
from app.llm.base import LLMProvider
from app.llm.factory import build_llm
from app.logging import get_logger
from app.questionnaires import generator
from app.questionnaires.models import (
    AnswerFeedback,
    AnswerResult,
    AnswerSubmission,
    PracticeEvaluateRequest,
    QuestionnaireCreate,
    QuestionnaireOut,
    QuestionOut,
)

logger = get_logger("questionnaires")

MAX_OPEN_ANSWER = 4000


def combine_score(
    *, choice_total: int, choice_correct: int, open_total: int, open_score: int
) -> int:
    """Half the score from the closed questions, half from the open ones.

    A questionnaire with only one kind of question uses that kind for the whole
    score, so a missing half never caps the result at 50.
    """
    kinds = (1 if choice_total else 0) + (1 if open_total else 0)
    if not kinds:
        return 0
    score = 0.0
    if choice_total:
        score += 100 * choice_correct / choice_total / kinds
    if open_total:
        score += 100 * open_score / 100 / kinds
    return max(0, min(100, round(score)))


def _now() -> datetime:
    return datetime.now(UTC)


def _parse(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _profile_text(profile: dict[str, Any]) -> str:
    """The candidate's own data, used when there is no CV version.

    A shortlisted profile always carries headline, skills and seniority. The
    demo pool has no CV at all, so without this fallback no questionnaire could
    ever be created from the shortlist.
    """
    parts: list[str] = []
    headline = str(profile.get("headline") or "").strip()
    if headline:
        parts.append(f"Ruolo: {headline}")
    for key, label in (
        ("role_families", "Famiglie di ruolo"),
        ("skills", "Competenze"),
        ("languages", "Lingue"),
        ("locations", "Località"),
        ("work_modes", "Modalità di lavoro"),
    ):
        values = profile.get(key) or []
        if isinstance(values, list) and values:
            parts.append(f"{label}: {', '.join(str(item) for item in values)}")
    years = profile.get("years_experience")
    if years is not None:
        parts.append(f"Anni di esperienza: {years}")
    band = profile.get("seniority_band")
    if band is not None:
        parts.append(f"Seniority (1-5): {band}")
    return "\n".join(parts)


def _flatten(value: Any, *, depth: int = 0) -> str:
    """Turn the stored CV JSON into plain text for the model."""
    if depth > 6:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, list):
        return "\n".join(filter(None, (_flatten(item, depth=depth + 1) for item in value)))
    if isinstance(value, dict):
        parts: list[str] = []
        for key, item in value.items():
            text = _flatten(item, depth=depth + 1)
            if text:
                parts.append(f"{key}: {text}" if isinstance(item, str) else text)
        return "\n".join(parts)
    return ""


class QuestionnaireService:
    def __init__(
        self,
        settings: Settings,
        client: Any,
        llm: LLMProvider | None = None,
    ) -> None:
        self.settings = settings
        self.client = client
        self.llm = llm or build_llm(settings)
        # Origine della richiesta in corso: serve quando PUBLIC_APP_URL non è
        # impostata, così il link non punta a localhost in produzione.
        self.base_url = ""

    # --- reads -----------------------------------------------------------
    def _rows(self, query: Any) -> list[dict[str, Any]]:
        return list(query.execute().data or [])

    def _by_token(self, token: str) -> dict[str, Any] | None:
        rows = self._rows(
            self.client.table("questionnaires").select("*").eq("token", token).limit(1)
        )
        return rows[0] if rows else None

    def _by_id(self, business_id: str, questionnaire_id: str) -> dict[str, Any] | None:
        rows = self._rows(
            self.client.table("questionnaires")
            .select("*")
            .eq("id", questionnaire_id)
            .eq("business_id", business_id)
            .limit(1)
        )
        return rows[0] if rows else None

    def _company_name(self, business_id: str) -> str:
        rows = self._rows(
            self.client.table("business_accounts")
            .select("company_name")
            .eq("id", business_id)
            .limit(1)
        )
        return str(rows[0].get("company_name") or "") if rows else ""

    def _job(self, business_id: str, job_id: str) -> dict[str, Any] | None:
        rows = self._rows(
            self.client.table("business_job_drafts")
            .select("id,title,description")
            .eq("id", job_id)
            .eq("business_id", business_id)
            .limit(1)
        )
        return rows[0] if rows else None

    def _candidate(self, business_id: str, match_candidate_id: str) -> dict[str, Any] | None:
        rows = self._rows(
            self.client.table("business_match_candidates")
            .select("id,candidate_id,candidate_ref")
            .eq("id", match_candidate_id)
            .eq("business_id", business_id)
            .limit(1)
        )
        return rows[0] if rows else None

    def _cv_text_for_profile(self, profile_id: str) -> str:
        rows = self._rows(
            self.client.table("candidate_search_profiles")
            .select(
                "user_id,headline,role_families,skills,languages,locations,"
                "work_modes,seniority_band,years_experience"
            )
            .eq("id", profile_id)
            .limit(1)
        )
        if not rows:
            return ""
        profile = rows[0]
        user_id = str(profile.get("user_id") or "")
        if not user_id:
            return _profile_text(profile)
        versions = self._rows(
            self.client.table("cv_versions")
            .select("content,status,created_at")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .limit(5)
        )
        if not versions:
            return _profile_text(profile)
        approved = [row for row in versions if row.get("status") == "approved"]
        chosen = (approved or versions)[0]
        text = _flatten(chosen.get("content") or {})[:12000]
        return text or _profile_text(profile)

    def _cv_text_for_user(self, user_id: str) -> str:
        versions = self._rows(
            self.client.table("cv_versions")
            .select("content,status,created_at")
            .eq("user_id", user_id)
            .order("created_at", desc=True)
            .limit(5)
        )
        if not versions:
            return ""
        approved = [row for row in versions if row.get("status") == "approved"]
        chosen = (approved or versions)[0]
        return _flatten(chosen.get("content") or {})[:12000]

    def _job_for_user(self, job_id: str) -> dict[str, Any] | None:
        rows = self._rows(
            self.client.table("jobs")
            .select("id,title,company,description")
            .eq("id", job_id)
            .limit(1)
        )
        return rows[0] if rows else None

    # --- output ----------------------------------------------------------
    def _link(self, token: str) -> str:
        base = (self.settings.public_app_url or self.base_url or "").rstrip("/")
        return f"{base}/questionario/{token}" if base else f"/questionario/{token}"

    def _out(self, row: dict[str, Any], *, job_title: str | None = None) -> QuestionnaireOut:
        questions = [
            QuestionOut(
                id=str(item.get("id")),
                kind=str(item.get("kind")),  # type: ignore[arg-type]
                prompt=str(item.get("prompt") or ""),
                options=item.get("options"),
                skill=item.get("skill"),
            )
            for item in (row.get("questions") or [])
        ]
        return QuestionnaireOut(
            id=row["id"],
            token=str(row["token"]),
            status=str(row.get("status") or "sent"),
            job_title=job_title,
            candidate_ref=row.get("candidate_ref"),
            questions=questions,
            created_at=row.get("created_at"),
            expires_at=row.get("expires_at"),
            submitted_at=row.get("submitted_at"),
            score=row.get("score"),
            link=self._link(str(row["token"])),
        )

    # --- company side ----------------------------------------------------
    def create(
        self,
        *,
        business_id: str,
        created_by: str,
        payload: QuestionnaireCreate,
    ) -> QuestionnaireOut:
        job = None
        if payload.job_id:
            job = self._job(business_id, str(payload.job_id))
            if not job:
                raise errors.not_found("job_draft", payload.job_id)

        cv_text = ""
        candidate_ref: str | None = None
        profile_id: str | None = None
        if payload.match_candidate_id:
            candidate = self._candidate(business_id, str(payload.match_candidate_id))
            if not candidate:
                raise errors.not_found("match_candidate", payload.match_candidate_id)
            profile_id = str(candidate["candidate_id"])
            candidate_ref = str(candidate.get("candidate_ref") or "")
            cv_text = self._cv_text_for_profile(profile_id)

        if not cv_text:
            raise errors.bad_request(
                "Per le due domande aperte servono le competenze del candidato: "
                "scegli un candidato dalla shortlist di un annuncio.",
                code="candidate_cv_missing",
            )

        generated = generator.open_questions(
            self.llm,
            cv_text=cv_text,
            job_title=(job or {}).get("title"),
            job_description=(job or {}).get("description"),
        )

        questions: list[dict[str, Any]] = []
        for index, item in enumerate(payload.choice_questions):
            questions.append(
                {
                    "id": f"q{index + 1}",
                    "kind": "choice",
                    "prompt": item.prompt,
                    "options": item.options,
                    "correct_index": item.correct_index,
                }
            )
        for offset, item in enumerate(generated):
            questions.append(
                {
                    "id": f"q{len(payload.choice_questions) + offset + 1}",
                    "kind": "open",
                    "prompt": item.prompt,
                    "skill": item.skill,
                }
            )

        token = secrets.token_urlsafe(24)
        expires_at = _now() + timedelta(days=payload.expires_in_days)
        rows = self._rows(
            self.client.table("questionnaires").insert(
                {
                    "business_id": business_id,
                    "job_id": str(payload.job_id) if payload.job_id else None,
                    "candidate_profile_id": profile_id,
                    "token": token,
                    "status": "sent",
                    "questions": questions,
                    "created_by": created_by,
                    "expires_at": expires_at.isoformat(),
                }
            )
        )
        if not rows:
            raise errors.ApiError(
                502, errors.UPSTREAM_ERROR, "Il questionario non è stato creato."
            )
        row = rows[0]
        row["candidate_ref"] = candidate_ref
        logger.info(
            "questionnaire_created",
            extra={"business_id": business_id, "questions": len(questions)},
        )
        return self._out(row, job_title=(job or {}).get("title"))

    def list_for_business(
        self, business_id: str, *, job_id: str | None = None, limit: int = 50
    ) -> list[QuestionnaireOut]:
        query = (
            self.client.table("questionnaires")
            .select("*")
            .eq("business_id", business_id)
            .order("created_at", desc=True)
            .limit(min(limit, 100))
        )
        if job_id:
            query = query.eq("job_id", job_id)
        rows = self._rows(query)
        refs = self._candidate_refs(business_id, rows)
        for row in rows:
            key = str(row.get("candidate_profile_id") or "")
            if key:
                row["candidate_ref"] = refs.get(key)
        titles: dict[str, str] = {}
        job_ids = {str(row["job_id"]) for row in rows if row.get("job_id")}
        if job_ids:
            jobs = self._rows(
                self.client.table("business_job_drafts")
                .select("id,title")
                .in_("id", list(job_ids))
            )
            titles = {str(job["id"]): str(job.get("title") or "") for job in jobs}
        return [
            self._out(row, job_title=titles.get(str(row.get("job_id") or "")))
            for row in rows
        ]

    def _candidate_refs(
        self, business_id: str, rows: list[dict[str, Any]]
    ) -> dict[str, str]:
        """Ref pseudonima per ogni profilo della shortlist di questi questionari."""
        profile_ids = {
            str(row["candidate_profile_id"])
            for row in rows
            if row.get("candidate_profile_id")
        }
        if not profile_ids:
            return {}
        candidates = self._rows(
            self.client.table("business_match_candidates")
            .select("candidate_id,candidate_ref")
            .eq("business_id", business_id)
            .in_("candidate_id", list(profile_ids))
        )
        refs: dict[str, str] = {}
        for item in candidates:
            refs.setdefault(
                str(item.get("candidate_id") or ""), str(item.get("candidate_ref") or "")
            )
        return refs

    def detail(self, business_id: str, questionnaire_id: str) -> dict[str, Any]:
        row = self._by_id(business_id, questionnaire_id)
        if not row:
            raise errors.not_found("questionnaire", questionnaire_id)
        refs = self._candidate_refs(business_id, [row])
        row["candidate_ref"] = refs.get(str(row.get("candidate_profile_id") or ""))
        job_title = None
        if row.get("job_id"):
            job = self._job(business_id, str(row["job_id"]))
            job_title = (job or {}).get("title")
        answers = self._rows(
            self.client.table("questionnaire_answers")
            .select("answers,score,feedback,created_at")
            .eq("questionnaire_id", questionnaire_id)
            .limit(1)
        )
        payload = self._out(row, job_title=job_title).model_dump(mode="json")
        payload["answers"] = answers[0] if answers else None
        return payload

    # --- candidate side --------------------------------------------------
    def _require_open(self, row: dict[str, Any]) -> None:
        if str(row.get("status")) == "submitted":
            raise errors.ApiError(
                409,
                "questionnaire_already_submitted",
                "Questo questionario è già stato inviato.",
            )
        expires = _parse(row.get("expires_at"))
        if expires and expires < _now():
            self.client.table("questionnaires").update({"status": "expired"}).eq(
                "id", row["id"]
            ).execute()
            raise errors.ApiError(
                410,
                "questionnaire_expired",
                "Questo questionario è scaduto: chiedi un nuovo link all'azienda.",
            )

    def public(self, token: str) -> dict[str, Any]:
        row = self._by_token(token)
        if not row:
            raise errors.not_found("questionnaire", token)
        self._require_open(row)
        job_title = None
        if row.get("job_id"):
            job = self._job(str(row["business_id"]), str(row["job_id"]))
            job_title = (job or {}).get("title")
        return {
            "status": str(row.get("status") or "sent"),
            "company_name": self._company_name(str(row["business_id"])),
            "job_title": job_title,
            "expires_at": row.get("expires_at"),
            "questions": [
                {
                    "id": str(item.get("id")),
                    "kind": str(item.get("kind")),
                    "prompt": str(item.get("prompt") or ""),
                    "options": item.get("options"),
                    "skill": item.get("skill"),
                }
                for item in (row.get("questions") or [])
            ],
        }

    def submit(self, token: str, payload: AnswerSubmission) -> AnswerResult:
        row = self._by_token(token)
        if not row:
            raise errors.not_found("questionnaire", token)
        self._require_open(row)

        questions: list[dict[str, Any]] = list(row.get("questions") or [])
        by_id = {str(item.get("id")): item for item in questions}
        given = {answer.question_id: answer.value for answer in payload.answers}

        missing = [qid for qid in by_id if qid not in given]
        if missing:
            raise errors.bad_request(
                "Rispondi a tutte le domande prima di inviare.",
                code="answers_incomplete",
            )

        choice_items = [item for item in questions if item.get("kind") == "choice"]
        open_items = [item for item in questions if item.get("kind") == "open"]
        correct = 0
        items: list[AnswerFeedback] = []

        for item in choice_items:
            qid = str(item["id"])
            value = given[qid]
            try:
                index = int(value)
            except (TypeError, ValueError):
                raise errors.bad_request(
                    "Una risposta a scelta multipla non è valida.",
                    code="answer_invalid",
                ) from None
            options = list(item.get("options") or [])
            if index < 0 or index >= len(options):
                raise errors.bad_request(
                    "Una risposta a scelta multipla non è valida.",
                    code="answer_invalid",
                )
            is_correct = index == int(item.get("correct_index", -1))
            correct += 1 if is_correct else 0
            items.append(
                AnswerFeedback(
                    question_id=qid,
                    correct=is_correct,
                    verdict="ok" if is_correct else "da_rifare",
                    feedback=(
                        "Risposta corretta."
                        if is_correct
                        else f"La risposta corretta era: {options[int(item.get('correct_index', 0))]}."
                    ),
                )
            )

        open_answers: list[dict[str, Any]] = []
        for item in open_items:
            qid = str(item["id"])
            text = " ".join(str(given[qid]).split())
            if not text:
                raise errors.bad_request(
                    "Rispondi a tutte le domande prima di inviare.",
                    code="answers_incomplete",
                )
            if len(text) > MAX_OPEN_ANSWER:
                raise errors.bad_request(
                    "Una risposta è troppo lunga: massimo 4000 caratteri.",
                    code="answer_too_long",
                )
            open_answers.append({"question_id": qid, "answer": text})

        open_score = 0
        summary = ""
        if open_items:
            evaluation = generator.evaluate(
                self.llm, questions=open_items, answers=open_answers
            )
            open_score = int(evaluation.score)
            summary = evaluation.summary
            verdicts = {item.question_id: item for item in evaluation.items}
            for item in open_items:
                qid = str(item["id"])
                judged = verdicts.get(qid)
                items.append(
                    AnswerFeedback(
                        question_id=qid,
                        verdict=(judged.verdict if judged else "parziale"),
                        feedback=(judged.feedback if judged else ""),
                    )
                )

        score = combine_score(
            choice_total=len(choice_items),
            choice_correct=correct,
            open_total=len(open_items),
            open_score=open_score,
        )

        feedback = {
            "summary": summary,
            "open_score": open_score,
            "choice_correct": correct,
            "choice_total": len(choice_items),
            "items": [item.model_dump(mode="json") for item in items],
        }
        now = _now().isoformat()
        self.client.table("questionnaire_answers").upsert(
            {
                "questionnaire_id": row["id"],
                "answers": [answer.model_dump(mode="json") for answer in payload.answers],
                "score": score,
                "feedback": feedback,
                "created_at": now,
            },
            on_conflict="questionnaire_id",
        ).execute()
        self.client.table("questionnaires").update(
            {
                "status": "submitted",
                "submitted_at": now,
                "score": score,
                "feedback": feedback,
            }
        ).eq("id", row["id"]).execute()

        logger.info("questionnaire_submitted", extra={"score": score})
        return AnswerResult(score=score, summary=summary, items=items)

    # --- B2C practice ----------------------------------------------------
    def practice(self, *, user_id: str, job_id: str) -> list[QuestionOut]:
        job = self._job_for_user(job_id)
        if not job:
            raise errors.not_found("job", job_id)
        cv_text = self._cv_text_for_user(user_id)
        if not cv_text:
            raise errors.bad_request(
                "Carica il CV prima di esercitarti: le domande partono dalle tue competenze.",
                code="cv_missing",
            )
        generated = generator.practice_questions(
            self.llm,
            cv_text=cv_text,
            job_title=job.get("title"),
            job_description=job.get("description"),
        )
        return [
            QuestionOut(
                id=f"q{index + 1}",
                kind="open",
                prompt=item.prompt,
                skill=item.source,
            )
            for index, item in enumerate(generated)
        ]

    def evaluate_practice(self, payload: PracticeEvaluateRequest) -> AnswerResult:
        questions = [
            {"id": item.id, "prompt": item.prompt, "kind": item.kind}
            for item in payload.questions
        ]
        by_id = {item["id"]: item for item in questions}
        answers: list[dict[str, Any]] = []
        for answer in payload.answers:
            if answer.question_id not in by_id:
                raise errors.bad_request(
                    "Una risposta non appartiene a questo colloquio.",
                    code="answer_invalid",
                )
            text = " ".join(str(answer.value).split())
            if not text:
                raise errors.bad_request(
                    "Rispondi a tutte le domande prima di inviare.",
                    code="answers_incomplete",
                )
            if len(text) > MAX_OPEN_ANSWER:
                raise errors.bad_request(
                    "Una risposta è troppo lunga: massimo 4000 caratteri.",
                    code="answer_too_long",
                )
            answers.append({"question_id": answer.question_id, "answer": text})
        if len(answers) != len(questions):
            raise errors.bad_request(
                "Rispondi a tutte le domande prima di inviare.",
                code="answers_incomplete",
            )

        evaluation = generator.evaluate(self.llm, questions=questions, answers=answers)
        verdicts = {item.question_id: item for item in evaluation.items}
        items = [
            AnswerFeedback(
                question_id=question["id"],
                verdict=(verdicts.get(question["id"]).verdict if verdicts.get(question["id"]) else "parziale"),
                feedback=(verdicts.get(question["id"]).feedback if verdicts.get(question["id"]) else ""),
            )
            for question in questions
        ]
        return AnswerResult(score=int(evaluation.score), summary=evaluation.summary, items=items)
