"""Generate a sample CV PDF (modern template) and a PNG preview.

Used to check the rendered layout and as the demo CV for the end-to-end test.
Run from the repository root:

    PYTHONPATH=PDF_Agent PDF_Agent/.venv/Scripts/python.exe scripts/make_sample_cv.py
"""

from __future__ import annotations

import base64
import io
import sys
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageDraw

from app.render import render_pdf

OUT = Path(".runtime")
OUT.mkdir(exist_ok=True)


def portrait(path: Path) -> str:
    """Use ``.runtime/portrait_ai.jpg`` when present, else draw a placeholder."""
    if path.exists():
        return "data:image/jpeg;base64," + base64.b64encode(path.read_bytes()).decode()
    image = Image.new("RGB", (480, 480), (232, 236, 233))
    draw = ImageDraw.Draw(image)
    draw.ellipse((150, 90, 330, 270), fill=(196, 170, 148))
    draw.polygon([(90, 480), (240, 300), (390, 480)], fill=(31, 107, 79))
    draw.ellipse((205, 150, 225, 170), fill=(19, 31, 46))
    draw.ellipse((255, 150, 275, 170), fill=(19, 31, 46))
    draw.arc((205, 180, 275, 235), 20, 160, fill=(19, 31, 46), width=4)
    image.save(path, format="JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(path.read_bytes()).decode()


def content(photo: str) -> dict:
    return {
        "basics": {
            "name": "Marco Bellini",
            "headline": "Senior Backend Engineer",
            "email": "marco.bellini@applyme.it",
            "phone": "+39 340 555 0198",
            "location": "Milano, Italia",
            "links": ["github.com/marcobellini", "linkedin.com/in/marcobellini"],
            "photo": photo,
        },
        "summary": (
            "Backend engineer con sette anni di esperienza su API Python, dati e "
            "piattaforme cloud. Lavoro su servizi ad alta disponibilita, "
            "osservabilita e automazione dei rilasci."
        ),
        "work": [
            {
                "role": "Senior Backend Engineer",
                "company": "Northwind Data",
                "start": "2021",
                "end": "Presente",
                "highlights": [
                    "Ridisegnato le API di ricerca riducendo la latenza p95 da 900ms a 320ms.",
                    "Guidato un team di quattro sviluppatori su un servizio con 2M richieste al giorno.",
                    "Introdotto migrazioni versionate e test di carico nel percorso di rilascio.",
                ],
            },
            {
                "role": "Backend Engineer",
                "company": "Studio Kappa",
                "start": "2019",
                "end": "2021",
                "highlights": [
                    "Costruito l'ingestion di dati da sei fonti esterne con deduplicazione.",
                    "Portato la copertura dei test dal 34% all'82% in un anno.",
                ],
            },
        ],
        "education": [
            {
                "degree": "Laurea Magistrale in Ingegneria Informatica",
                "institution": "Politecnico di Milano",
                "start": "2016",
                "end": "2019",
                "details": ["Tesi su sistemi di raccomandazione distribuiti."],
            }
        ],
        "skills": [
            {"label": "Backend", "keywords": ["Python", "FastAPI", "PostgreSQL", "Redis"]},
            {"label": "Cloud e dati", "keywords": ["AWS", "Docker", "Airflow", "dbt"]},
            {"label": "Qualita", "keywords": ["pytest", "OpenAPI", "CI/CD"]},
        ],
        "languages": [
            {"language": "Italiano", "level": "Madrelingua"},
            {"language": "Inglese", "level": "C1"},
        ],
    }


def main() -> int:
    template = sys.argv[1] if len(sys.argv) > 1 else "modern"
    photo = portrait(OUT / "portrait_ai.jpg")
    pdf_bytes = render_pdf(content(photo), template)
    pdf_path = OUT / f"cv-{template}.pdf"
    pdf_path.write_bytes(pdf_bytes)

    document = pdfium.PdfDocument(pdf_bytes)
    page = document[0]
    image = page.render(scale=2).to_pil()
    png_path = OUT / f"cv-{template}.png"
    image.save(png_path)
    print(f"{pdf_path} ({len(pdf_bytes)} bytes), preview {png_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
