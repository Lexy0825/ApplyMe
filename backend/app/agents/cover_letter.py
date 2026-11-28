"""Cover letter agent.

Runs only against an *approved* CV version, and only after the user asked for
it. The generated text is a draft the user must review and approve.
"""

from __future__ import annotations

import json
import time
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from app.agents.base import AgentContext, AgentError, AgentResult, agent_error_from_llm, load_prompt
from app.agents.cv_payload import bounded_cv
from app.agents.safety import (
    DATA_ONLY_INSTRUCTION,
    find_unexpected_contacts,
    redact,
    untrusted_block,
)
from app.llm.base import LLMError
from app.models.provenance import Provenance
from app.orchestration.machine import guard_letter


class _Letter(BaseModel):
    content: str = Field(min_length=1, max_length=20_000)
    warnings: list[str] = Field(default_factory=list)


class CoverLetterAgent:
    name = "cover_letter"

    def run(self, ctx: AgentContext, payload: dict[str, Any]) -> AgentResult:
        started = time.perf_counter()
        letter_id = payload.get("letter_id")
        job_id = payload.get("job_id")
        version_id = payload.get("cv_version_id")
        if not letter_id or not job_id or not version_id:
            raise AgentError(
                "Cover letter needs letter_id, job_id and cv_version_id.", code="invalid_input"
            )

        job = ctx.data.get_job(str(job_id))
        if not job:
            raise AgentError("Job not found or not visible.", code="not_found")
        version = ctx.data.get_cv_version(str(version_id))
        if not version:
            raise AgentError("CV version not found.", code="not_found")
        # Raises approval_required when the CV has not been approved yet.
        guard_letter(cv_version_status=version.get("status"))

        cv_text = json.dumps(bounded_cv(version.get("content") or {}), ensure_ascii=False)
        job_brief = {
            "title": job.get("title"),
            "company": job.get("company"),
            "location": job.get("location"),
            "description": untrusted_block(
                "job_description", (job.get("description") or "")[:6000]
            ),
        }
        user_prompt = json.dumps(
            {
                "cv": untrusted_block("cv", cv_text),
                "job": job_brief,
                "tone": payload.get("tone") or "professionale",
                "notes": payload.get("extra_notes"),
            },
            ensure_ascii=False,
        )
        try:
            llm_result = ctx.llm.complete_json(
                system=f"{load_prompt('cover_letter')}\n\n{DATA_ONLY_INSTRUCTION}",
                user=user_prompt,
                schema_hint="cover_letter",
                timeout=float(payload.get("timeout", 90)),
            )
        except LLMError as exc:
            raise agent_error_from_llm(exc) from exc
        try:
            letter = _Letter.model_validate(llm_result.content)
        except ValidationError as exc:
            raise AgentError(
                "The model returned a letter in an unexpected shape.",
                code="invalid_model_output",
                transient=True,
            ) from exc

        # A letter must not send the candidate to an address the model (or a
        # hostile ad) invented: anything not present in the inputs is redacted.
        sources = [cv_text, json.dumps(job_brief, ensure_ascii=False)]
        unexpected = find_unexpected_contacts(letter.content, sources)
        if unexpected:
            letter = _Letter(content=redact(letter.content, unexpected), warnings=letter.warnings)

        warnings = list(letter.warnings)
        if unexpected:
            warnings.append(
                "Rimossi riferimenti di contatto (email, URL o telefoni) che non "
                "compaiono nel CV o nell'annuncio."
            )
        if llm_result.is_mock:
            warnings.append("Lettera demo (provider fake): non inviare.")
        ctx.data.update_cover_letter(
            str(letter_id),
            content=letter.content,
            warnings=warnings,
            provider=llm_result.provider,
            is_mock=llm_result.is_mock,
        )

        provenance = Provenance(
            source=f"llm:{llm_result.provider}",
            method="cover_letter",
            url=job.get("url"),
        )
        return AgentResult(
            agent=self.name,
            output={
                "letter_id": letter_id,
                "job_id": job_id,
                "cv_version_id": version_id,
                "characters": len(letter.content),
                "warnings": warnings,
            },
            warnings=warnings,
            provenance=[provenance],
            provider=llm_result.provider,
            model=llm_result.model,
            is_mock=llm_result.is_mock,
            duration_ms=int((time.perf_counter() - started) * 1000),
            usage=llm_result.usage,
        )
