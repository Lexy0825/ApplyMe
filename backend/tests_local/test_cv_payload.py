"""The prompt payload stays small: Groq rejects oversized requests (413)."""

from __future__ import annotations

from app.agents.cv_payload import bounded_cv


def test_bounded_cv_drops_text_and_photo() -> None:
    content = {
        "basics": {
            "name": "Marco Bellini",
            "headline": "Backend",
            "photo": "data:image/png;base64,AAAA",
        },
        "summary": "Profilo",
        "text": "x" * 50_000,
        "work": [
            {
                "company": f"Azienda {index}",
                "highlights": ["uno", "due", "tre", "quattro", "cinque", "sei"],
            }
            for index in range(10)
        ],
        "tailored_sections": [
            {"label": "Backend", "items": ["a", "b", "c", "d", "e", "f", "g"]}
            for _ in range(6)
        ],
    }

    bounded = bounded_cv(content)

    assert "text" not in bounded
    assert "photo" not in bounded["basics"]
    assert len(bounded["work"]) == 6
    assert all(len(item["highlights"]) == 4 for item in bounded["work"])
    assert len(bounded["tailored_sections"]) == 4
    assert all(len(section["items"]) == 6 for section in bounded["tailored_sections"])
