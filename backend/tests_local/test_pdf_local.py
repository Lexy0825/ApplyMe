"""Renderer PDF interno e import degli annunci inseriti dall'utente."""

from __future__ import annotations

import io
from pathlib import Path

import pdfplumber
import pytest

from app.cv_local import extract_cv_local
from app.integrations.manual_job import dedup_key_for, extract_listing, normalise_url
from app.pdf_local import render_pdf

DOCUMENT = {
    "basics": {
        "name": "Giulia Ferrari",
        "headline": "Backend Engineer",
        "email": "giulia@example.com",
        "phone": "+39 340 0000000",
        "location": "Milano",
        "links": [],
    },
    "summary": "Backend engineer con esperienza su API e dati.",
    "work": [
        {
            "role": "Senior Backend Engineer",
            "company": "Northwind Data",
            "start": "2021",
            "end": "present",
            "highlights": ["API in FastAPI con PostgreSQL"],
        }
    ],
    "education": [
        {
            "degree": "Ingegneria Informatica",
            "institution": "Politecnico di Milano",
            "start": "2014",
            "end": "2017",
        }
    ],
    "skills": [{"label": "Backend", "keywords": ["Python", "FastAPI"]}],
    "languages": [{"language": "Inglese", "level": "B2"}],
    "sections": [],
}


def _text(pdf_bytes: bytes) -> tuple[int, str]:
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as opened:
        first = opened.pages[0].extract_text() or ""
        return len(opened.pages), first


def test_render_pdf_produces_a_readable_cv() -> None:
    pages, text = _text(render_pdf(DOCUMENT, "modern"))
    assert pages == 1
    assert "Giulia Ferrari" in text
    assert "Northwind Data" in text
    assert "FastAPI" in text


def test_render_pdf_keeps_euro_and_drops_emoji() -> None:
    pages, text = _text(
        render_pdf(
            {
                "basics": {"name": "Test Simboli"},
                "work": [{"role": "Dev", "company": "ACME", "highlights": ["RAL 50.000 € 🚀"]}],
            },
            "modern",
        )
    )
    assert pages == 1
    assert "50.000 EUR" in text
    assert "\U0001f680" not in text


def test_render_pdf_produces_a_letter() -> None:
    pages, text = _text(
        render_pdf(
            {
                "kind": "cover_letter",
                "text": "Gentile azienda,\nsono interessata al ruolo.",
                "basics": DOCUMENT["basics"],
            }
        )
    )
    assert pages == 1
    assert "Gentile azienda" in text


def test_extract_listing_reads_json_ld_job_posting() -> None:
    page = """
    <html><head><title>Senior Backend Engineer - Northwind</title>
    <meta property="og:site_name" content="Esempio Lavoro" />
    <script type="application/ld+json">
    {"@context":"https://schema.org","@type":"JobPosting","title":"Senior Backend Engineer",
     "hiringOrganization":{"@type":"Organization","name":"Northwind Data"},
     "jobLocation":{"@type":"Place","address":{"addressLocality":"Milano"}},
     "description":"<p>Cerchiamo una persona per le API.</p>"}
    </script></head><body>testo</body></html>
    """
    listing = extract_listing(page)
    assert listing["title"] == "Senior Backend Engineer"
    assert listing["company"] == "Northwind Data"
    assert listing["location"] == "Milano"
    assert "API" in listing["description"]


def test_local_reader_extracts_the_embedded_photo() -> None:
    sample = (
        Path(__file__).resolve().parents[2]
        / "docs/evidence/2026-11-27-e2e/08-cv-Marco-Bellini.pdf"
    )
    if not sample.exists():
        pytest.skip("PDF di esempio non disponibile")
    extraction = extract_cv_local(sample.read_bytes())
    photo = (extraction.document.get("basics") or {}).get("photo")
    assert isinstance(photo, str)
    assert photo.startswith("data:image/jpeg;base64,")


def test_normalise_url_and_dedup_key_are_stable() -> None:
    assert normalise_url("Example.com/annuncio/1#frag") == "https://example.com/annuncio/1"
    first = dedup_key_for(url="https://example.com/a", title="T", company="C", text="x")
    second = dedup_key_for(url="https://example.com/a", title="T", company="C", text="x")
    assert first == second
    assert first.startswith("manual:")
