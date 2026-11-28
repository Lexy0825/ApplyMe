"""CV tailoring agent.

Produces a *proposal* only. The original version is never modified: the user
reviews the proposal and, if accepted, a new draft version is created.
"""

from __future__ import annotations

import json
import time
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from app.agents.base import AgentContext, AgentError, AgentResult, agent_error_from_llm, load_prompt
from app.agents.cv_payload import bounded_cv
from app.agents.safety import DATA_ONLY_INSTRUCTION, find_unexpected_contacts, untrusted_block
from app.llm.base import LLMError
from app.models.provenance import Provenance


class _Item(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    original: str | None = Field(default=None, max_length=4000)
    source: str = Field(default="rewritten", pattern="^(original|rewritten)$")
    reason: str | None = Field(default=None, max_length=500)


class _Section(BaseModel):
    heading: str = Field(min_length=1, max_length=200)
    items: list[_Item] = Field(default_factory=list)


class _Proposal(BaseModel):
    sections: list[_Section] = Field(default_factory=list)
    keywords_added: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class CvTailoringAgent:
    name = "cv_tailoring"

    def run(self, ctx: AgentContext, payload: dict[str, Any]) -> AgentResult:
        started = time.perf_counter()
        tailoring_id = payload.get("tailoring_id")
        job_id = payload.get("job_id")
        version_id = payload.get("base_version_id")
        if not tailoring_id or not job_id or not version_id:
            raise AgentError(
                "Tailoring needs tailoring_id, job_id and base_version_id.", code="invalid_input"
            )

        job = ctx.data.get_job(str(job_id))
        if not job:
            raise AgentError("Job not found or not visible.", code="not_found")
        version = ctx.data.get_cv_version(str(version_id))
        if not version:
            raise AgentError("CV version not found.", code="not_found")

        job_brief = {
            "title": job.get("title"),
            "company": job.get("company"),
            "location": job.get("location"),
            "description": untrusted_block(
                "job_description", (job.get("description") or "")[:4000]
            ),
        }
        cv_text = json.dumps(bounded_cv(version.get("content") or {}), ensure_ascii=False)
        user_prompt = json.dumps(
            {
                "cv": untrusted_block("cv", cv_text),
                "job": job_brief,
                "instructions": payload.get("instructions"),
            },
            ensure_ascii=False,
        )
        try:
            llm_result = ctx.llm.complete_json(
                system=f"{load_prompt('cv_tailoring')}\n\n{DATA_ONLY_INSTRUCTION}",
                user=user_prompt,
                schema_hint="cv_tailoring",
                timeout=float(payload.get("timeout", 90)),
            )
        except LLMError as exc:
            raise agent_error_from_llm(exc) from exc
        try:
            proposal = _Proposal.model_validate(llm_result.content)
        except ValidationError as exc:
            raise AgentError(
                "The model returned a tailoring proposal in an unexpected shape.",
                code="invalid_model_output",
                transient=True,
            ) from exc

        # Contacts invented by the model (or planted by a hostile listing) do
        # not belong in a CV: they are dropped, and the user is told.
        sources = [cv_text, json.dumps(job_brief, ensure_ascii=False)]
        kept_sections = []
        dropped = 0
        for section in proposal.sections:
            kept = [
                item
                for item in section.items
                if not find_unexpected_contacts(item.text, sources)
            ]
            dropped += len(section.items) - len(kept)
            kept_sections.append(_Section(heading=section.heading, items=kept))
        if dropped:
            proposal = _Proposal(
                sections=kept_sections,
                keywords_added=proposal.keywords_added,
                warnings=proposal.warnings,
            )

        warnings = list(proposal.warnings)
        if dropped:
            warnings.append(
                f"Rimossi {dropped} riferimenti di contatto (email, URL o telefoni) "
                "che non compaiono nel CV o nell'annuncio."
            )
        if llm_result.is_mock:
            warnings.append("Proposta demo (provider fake): non usare per candidarsi.")
        if not proposal.sections:
            warnings.append(
                "La proposta non contiene sezioni: verifica l'annuncio e il CV di partenza."
            )

        ctx.data.update_tailoring(
            str(tailoring_id),
            proposal=proposal.model_dump(mode="json"),
            warnings=warnings,
            status="proposed",
        )

        provenance = Provenance(
            source=f"llm:{llm_result.provider}",
            method="cv_tailoring",
            url=job.get("url"),
        )
        return AgentResult(
            agent=self.name,
            output={
                "tailoring_id": tailoring_id,
                "job_id": job_id,
                "base_version_id": version_id,
                "sections": len(proposal.sections),
                "keywords_added": proposal.keywords_added,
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
