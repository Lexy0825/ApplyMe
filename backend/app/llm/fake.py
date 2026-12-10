"""Deterministic offline provider.

Used when no Groq key is configured so the whole flow can be exercised locally.
Every result is flagged ``is_mock`` and carries a warning: the UI must show that
the content is demo output, never a real model answer.
"""

from __future__ import annotations

import json
import re
import time

from app.llm.base import LLMResult


def _split_lines(text: str) -> list[str]:
    return [line.strip(" -•\t") for line in text.splitlines() if line.strip(" -•\t")]


def _skills_from(text: str) -> list[str]:
    match = re.search(r"(?:competenze|skills)\s*[:\-]\s*(.+)", text, re.IGNORECASE)
    raw = match.group(1) if match else text
    tokens = re.split(r"[,;/\n]", raw)
    cleaned = [token.strip(" .;:-") for token in tokens if 2 < len(token.strip()) < 40]
    seen: list[str] = []
    for token in cleaned:
        if token.lower() not in {item.lower() for item in seen}:
            seen.append(token)
    return seen[:12]


class FakeProvider:
    """Produces structurally valid, clearly-marked demo output."""

    name = "fake"
    is_mock = True

    def __init__(self, model: str = "fake-deterministic") -> None:
        self.model = model

    def complete_json(
        self,
        *,
        system: str,
        user: str,
        schema_hint: str,
        timeout: float = 60.0,
        max_tokens: int | None = None,
    ) -> LLMResult:
        started = time.perf_counter()
        content = self._build(schema_hint, user)
        return LLMResult(
            content=content,
            provider=self.name,
            model=self.model,
            is_mock=True,
            latency_ms=int((time.perf_counter() - started) * 1000),
            usage={},
            raw_text=json.dumps(content, ensure_ascii=False),
        )

    def _build(self, schema_hint: str, user: str) -> dict:
        if schema_hint == "profile_extraction":
            skills = _skills_from(user)
            headline = next(
                (line for line in _split_lines(user) if 5 < len(line) < 90), None
            )
            return {
                "headline": headline,
                "summary": (
                    "Profilo demo generato offline: "
                    "nessun modello reale è stato interrogato."
                ),
                "skills": [
                    {"label": skill, "confidence": 0.5} for skill in skills
                ],
                "experiences": [],
                "education": [],
                "languages": [],
                "warnings": [
                    "Output demo (provider fake): contenuti non prodotti da un modello reale."
                ],
            }
        if schema_hint == "profile_catalog":
            return {
                "headline": None,
                "summary": None,
                "technical_skills": [],
                "soft_skills": [],
                "experiences": [],
                "warnings": [
                    "Catalogo demo (provider fake): non prodotto da un modello reale."
                ],
            }
        if schema_hint == "cv_tailoring":
            return {
                "sections": [
                    {
                        "heading": "Competenze",
                        "items": [
                            {
                                "text": "Riordino demo delle competenze in base all'annuncio.",
                                "source": "rewritten",
                                "reason": "Output demo offline",
                            }
                        ],
                    }
                ],
                "keywords_added": [],
                "warnings": [
                    "Output demo (provider fake): proposta non generata da un modello reale."
                ],
            }
        if schema_hint == "cover_letter":
            return {
                "content": (
                    "Gentile team,\n\n"
                    "questa è una lettera di presentazione demo generata offline "
                    "(provider fake). Nessun modello reale è stato interrogato: "
                    "sostituire il provider per ottenere un testo utilizzabile.\n\n"
                    "Cordiali saluti"
                ),
                "warnings": ["Output demo (provider fake), non inviare."],
            }
        return {"warnings": ["Output demo (provider fake)."]}
