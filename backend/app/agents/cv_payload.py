"""Bound the CV document before it reaches an LLM.

Groq (the default provider) rejects oversized requests with a 413, and the full
document doubles in size after a tailoring because it carries ``text``,
``tailored_sections`` and the base64 photo. The agents only need the substance,
so every prompt gets the same bounded view.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


def bounded_cv(
    content: Mapping[str, Any],
    *,
    max_work: int = 6,
    max_sections: int = 4,
    max_tailored: int = 4,
) -> dict[str, Any]:
    basics = content.get("basics") if isinstance(content.get("basics"), Mapping) else {}
    work: list[dict[str, Any]] = []
    for item in list(content.get("work") or [])[:max_work]:
        if not isinstance(item, Mapping):
            continue
        entry = dict(item)
        entry["highlights"] = list(entry.get("highlights") or [])[:4]
        work.append(entry)
    education: list[dict[str, Any]] = []
    for item in list(content.get("education") or [])[:4]:
        if not isinstance(item, Mapping):
            continue
        entry = dict(item)
        entry["details"] = list(entry.get("details") or [])[:3]
        education.append(entry)
    tailored: list[dict[str, Any]] = []
    for section in list(content.get("tailored_sections") or [])[:max_tailored]:
        if not isinstance(section, Mapping):
            continue
        entry = dict(section)
        entry["items"] = list(entry.get("items") or [])[:6]
        tailored.append(entry)
    sections: list[dict[str, Any]] = []
    for section in list(content.get("sections") or [])[:max_sections]:
        if not isinstance(section, Mapping):
            continue
        entry = dict(section)
        entry["lines"] = list(entry.get("lines") or [])[:5]
        sections.append(entry)
    return {
        "basics": {key: basics.get(key) for key in ("name", "headline", "location")},
        "summary": content.get("summary"),
        "work": work,
        "education": education,
        "skills": list(content.get("skills") or [])[:12],
        "languages": list(content.get("languages") or [])[:6],
        "tailored_sections": tailored,
        "sections": sections,
    }
