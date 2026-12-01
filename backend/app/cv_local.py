"""Lettura locale del CV, per quando il PDF Agent non è raggiungibile.

Il servizio PDF resta il lettore principale: questo modulo è il fallback che
gira dentro il backend. Riprende le euristiche deterministiche del PDF Agent
(stesso proprietario, licenza MIT) senza OCR, senza estrazione della foto e
senza rendering: legge solo il text layer con ``pdfplumber`` e restituisce lo
stesso documento normalizzato, così la UI non cambia.

Nessun LLM, nessun testo salvato nei log: ogni valore conserva la pagina e
l'euristica che l'ha prodotto, e il testo originale resta in ``text``.
"""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass, field
from io import BytesIO
from typing import Any

import pdfplumber

_PHOTO_MAX_SIDE = 320
_PHOTO_QUALITY = 82
_PHOTO_RENDER_SCALE = 2.0

MAX_PAGES = 12
# Oltre questa soglia la pagina è una scansione senza text layer: non c'è
# nulla da leggere e l'OCR non è disponibile in questo percorso.
MIN_CHARS_PER_PAGE = 40
MAX_LINE_CHARS = 500

HEADERS: dict[str, frozenset[str]] = {
    "summary": frozenset(
        {
            "profilo",
            "profilo professionale",
            "profilo personale",
            "sommario",
            "obiettivo",
            "chi sono",
            "su di me",
            "summary",
            "about",
            "about me",
            "professional summary",
        }
    ),
    "work": frozenset(
        {
            "esperienza",
            "esperienze",
            "esperienza professionale",
            "esperienze professionali",
            "esperienza lavorativa",
            "esperienze lavorative",
            "esperienze formazione extra",
            "esperienze e formazione",
            "esperienze formazione",
            "esperienze e formazione extra",
            "work experience",
            "experience",
            "professional experience",
            "employment",
        }
    ),
    "education": frozenset(
        {
            "istruzione",
            "istruzione e formazione",
            "formazione",
            "studi",
            "titoli di studio",
            "education",
            "education and training",
        }
    ),
    "skills": frozenset(
        {
            "competenze",
            "competenze tecniche",
            "competenze informatiche",
            "competenze trasversali",
            "capacità",
            "attitudini",
            "skills",
            "technical skills",
            "soft skills",
            "skill",
            "tecnologie",
        }
    ),
    "contacts": frozenset({"contatti", "recapiti", "contact", "contacts"}),
    "languages": frozenset({"lingue", "lingue parlate", "languages"}),
    "projects": frozenset({"progetti", "projects", "portfolio"}),
    "certifications": frozenset({"certificazioni", "certificati", "licenze", "certifications"}),
}

_FALLBACK_SECTIONS = ("projects", "certifications")
_SKIP_FALLBACK = frozenset({"contacts"})
_RICH_SECTIONS = frozenset({"summary", "work", "education", "skills", "languages"})

BULLET_RE = re.compile(r"^\s*(?:[•·▪◦●*]|[-–—])\s*")
DATE_RANGE_RE = re.compile(
    r"((?:19|20)\d{2})\s*(?:[-–—]{1,2}|/|a|al|to|fino a)\s*"
    r"((?:19|20)\d{2}|presente|present|oggi|current|in corso|now)",
    re.IGNORECASE,
)
YEAR_RE = re.compile(r"(?:19|20)\d{2}")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63}){1,4}")
PHONE_CANDIDATE_RE = re.compile(r"\+?\(?\d[\d\s.\-()]{7,}\d")
LINK_RE = re.compile(
    r"(?:https?://|www\.)[^\s|,;]+|(?:linkedin\.com|github\.com|gitlab\.com)/[^\s|,;]+",
    re.IGNORECASE,
)

_SEPARATORS = (" — ", " – ", " - ", " | ", " @ ", " presso ", " at ")
_PRESENT_WORDS = frozenset({"presente", "present", "oggi", "current", "in corso", "now"})
_SEGMENT_SPLIT = re.compile(r"[\u00b7|\u2022]")
_WHITESPACE = re.compile(r"\s+")
_LOCATION_WORDS = (
    "italia",
    "italy",
    "deutschland",
    "germany",
    "spagna",
    "spain",
    "francia",
    "france",
    "svizzera",
    "switzerland",
)

Row = tuple[int, str]


class LocalPdfError(Exception):
    """Il PDF non ha un text layer leggibile."""


@dataclass(slots=True)
class LocalExtraction:
    document: dict[str, Any]
    provenance: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    pages: int = 0
    ocr_used: bool = False
    reader: str = "pdf_local"


def _clip_line(value: str) -> str:
    return str(value or "").strip()[:MAX_LINE_CHARS].strip()


def _prov(field_name: str, page: int, section: str, confidence: float) -> dict[str, Any]:
    return {
        "source": "pdf:text",
        "method": "pdfplumber:text",
        "reference": f"p.{page} §{section}",
        "confidence": round(confidence, 2),
        "field": field_name,
    }


def extract_photo_local(pdf_bytes: bytes) -> str | None:
    """Find the profile photo on page 1 without OpenCV.

    The PDF Agent crops the largest detected face with YuNet. When that service
    is unreachable the embedded image is still in the PDF: here we use the
    image objects pdfplumber already reads, keep a raster in the top-left area
    with a portrait/square shape and render that exact box with pypdfium2.
    """
    if not pdf_bytes:
        return None
    try:
        import pypdfium2 as pdfium

        with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
            if not pdf.pages:
                return None
            page = pdf.pages[0]
            page_width = float(page.width or 0)
            page_height = float(page.height or 0)
            if page_width <= 0 or page_height <= 0:
                return None

            candidates: list[tuple[float, tuple[float, float, float, float]]] = []
            for image in page.images:
                x0 = float(image.get("x0") or 0)
                x1 = float(image.get("x1") or 0)
                top = float(image.get("top") or 0)
                bottom = float(image.get("bottom") or 0)
                width, height = x1 - x0, bottom - top
                if width <= 0 or height <= 0:
                    continue
                # A CV photo sits on the first page, top-left or top-right,
                # and is smaller than a logo band or a full-width header.
                if width < page_width * 0.05 or width > page_width * 0.4:
                    continue
                if height < page_height * 0.04 or height > page_height * 0.45:
                    continue
                if top > page_height * 0.5 or x0 > page_width * 0.9:
                    continue
                aspect = width / height
                if aspect < 0.55 or aspect > 1.9:
                    continue
                candidates.append((width * height, (x0, top, x1, bottom)))
            if not candidates:
                return None
            _, (left, top, right, bottom) = max(candidates, key=lambda item: item[0])

        document = pdfium.PdfDocument(pdf_bytes)
        try:
            if len(document) == 0:
                return None
            target = document[0]
            width_pt, height_pt = target.get_size()
            # Render the whole page and crop in pixels: pdfium's own crop uses
            # PDF points and a bottom-left origin, harder to keep right on
            # every producer. Pillow works with the top-left box already read.
            page_image = target.render(scale=_PHOTO_RENDER_SCALE).to_pil().convert("RGB")
            try:
                scale = page_image.width / width_pt if width_pt else 1.0
                box = (
                    max(0, int(round(left * scale))),
                    max(0, int(round(top * scale))),
                    min(page_image.width, int(round(right * scale))),
                    min(page_image.height, int(round(bottom * scale))),
                )
                if box[2] - box[0] < 8 or box[3] - box[1] < 8:
                    return None
                frame = page_image.crop(box)
                frame.thumbnail((_PHOTO_MAX_SIDE, _PHOTO_MAX_SIDE))
                buffer = BytesIO()
                frame.save(buffer, format="JPEG", quality=_PHOTO_QUALITY, optimize=True)
                frame.close()
            finally:
                page_image.close()
        finally:
            document.close()
    except Exception:  # noqa: BLE001 - the photo is optional, never fail a CV
        return None
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")

def _section_key(line: str) -> str | None:
    normalised = re.sub(r"\s+", " ", line.strip().rstrip(":")).lower()
    if not normalised or len(normalised) > 45:
        return None
    for key, titles in HEADERS.items():
        if normalised in titles:
            return key
    compact = re.sub(r"[^a-zà-ÿ0-9]+", " ", normalised).strip()
    for key, titles in HEADERS.items():
        for title in titles:
            if len(title) < 6:
                continue
            if compact == title:
                return key
            if compact.startswith(title):
                remainder = compact[len(title) :].strip()
                if remainder and len(remainder.split()) == 1 and len(remainder) <= 22:
                    return key
    return None


def _split_role_company(text: str) -> tuple[str, str | None]:
    for separator in _SEPARATORS:
        if separator in text:
            left, _, right = text.partition(separator)
            left = left.strip(" ,;·-")
            right = right.strip(" ,;·-")
            if left and right:
                return left, right
    return text.strip(" ,;·-"), None


def _normalise_end(value: str) -> str:
    return "present" if value.strip().lower() in _PRESENT_WORDS else value.strip()


def _find_phone(text: str) -> str | None:
    for candidate in PHONE_CANDIDATE_RE.findall(text):
        digits = re.sub(r"\D", "", candidate)
        if 8 <= len(digits) <= 15 and not YEAR_RE.fullmatch(candidate.strip()):
            return candidate.strip()
    return None


def _split_keywords(value: str) -> list[str]:
    parts = re.split(r"[,;|·•]|\s+-\s+", value)
    seen: list[str] = []
    for part in parts:
        cleaned = part.strip(" .-·")
        if len(cleaned) > 1 and cleaned not in seen:
            seen.append(cleaned)
    return seen


def _blank_work() -> dict[str, Any]:
    return {
        "role": None,
        "company": None,
        "location": None,
        "start": None,
        "end": None,
        "highlights": [],
    }


def _timeline(
    blocks: list[Row], *, prefix: str, section_title: str, provenance: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for page, raw in blocks:
        if BULLET_RE.match(raw):
            text = BULLET_RE.sub("", raw).strip()
            if not text:
                continue
            if not entries:
                entries.append(_blank_work())
            entries[-1]["highlights"].append(text)
            continue

        match = DATE_RANGE_RE.search(raw)
        if match:
            entry = _blank_work()
            entry["start"] = match.group(1)
            entry["end"] = _normalise_end(match.group(2))
            head = f"{raw[: match.start()]} {raw[match.end() :]}".strip(" ,;·-–—|")
            entry["role"], entry["company"] = _split_role_company(head)
            entries.append(entry)
            provenance.append(_prov(f"{prefix}[{len(entries) - 1}]", page, section_title, 0.55))
            continue

        if entries and not entries[-1]["role"]:
            entries[-1]["role"], entries[-1]["company"] = _split_role_company(raw)
            continue
        if entries and not entries[-1]["company"] and len(raw) < 90:
            entries[-1]["company"] = raw
            continue
        if entries and entries[-1]["company"] and len(raw) > 45:
            entries[-1]["highlights"].append(raw)
            continue

        entry = _blank_work()
        entry["role"] = raw
        entries.append(entry)
        provenance.append(_prov(f"{prefix}[{len(entries) - 1}]", page, section_title, 0.4))

    return [
        entry for entry in entries if entry["role"] or entry["company"] or entry["highlights"]
    ]


def _looks_like_location(segment: str) -> bool:
    lowered = segment.lower()
    return "," in segment or any(word in lowered for word in _LOCATION_WORDS)


def _contact_segments(line: str, basics: dict[str, Any]) -> list[str]:
    text = line
    for value in (basics.get("email"), basics.get("phone")):
        if value:
            text = text.replace(str(value), " ")
    for link in basics.get("links") or []:
        text = text.replace(str(link), " ")

    segments: list[str] = []
    for raw in _SEGMENT_SPLIT.split(text):
        cleaned = _WHITESPACE.sub(" ", raw).strip(" -–—·|;")
        if cleaned:
            segments.append(cleaned)
    return segments


def _basics(
    header: list[Row], provenance: list[dict[str, Any]], warnings: list[str]
) -> dict[str, Any]:
    basics: dict[str, Any] = {
        "name": None,
        "headline": None,
        "email": None,
        "phone": None,
        "location": None,
        "links": [],
    }
    for page, line in header:
        line = _clip_line(line)
        if _section_key(line):
            continue
        email = EMAIL_RE.search(line)
        had_email = False
        if email:
            had_email = True
            if not basics["email"]:
                basics["email"] = email.group(0)
                provenance.append(_prov("basics.email", page, "header", 0.95))
        phone = _find_phone(line)
        had_phone = False
        if phone:
            had_phone = True
            if not basics["phone"]:
                basics["phone"] = phone
                provenance.append(_prov("basics.phone", page, "header", 0.85))
        links = LINK_RE.findall(line)
        had_link = False
        if links:
            had_link = True
            for link in links:
                if link not in basics["links"]:
                    basics["links"].append(link)
            provenance.append(_prov("basics.links", page, "header", 0.9))

        if had_email or had_phone or had_link:
            segments = _contact_segments(line, basics)
            headline_parts = [part for part in segments if not _looks_like_location(part)]
            locations = [part for part in segments if _looks_like_location(part)]
            if headline_parts and not basics["headline"]:
                basics["headline"] = " \u00b7 ".join(headline_parts)
                provenance.append(_prov("basics.headline", page, "header", 0.6))
            if locations and not basics["location"]:
                basics["location"] = locations[0]
                provenance.append(_prov("basics.location", page, "header", 0.5))
            continue

        if not basics["name"]:
            basics["name"] = line
            provenance.append(_prov("basics.name", page, "header", 0.75))
            continue
        if (
            basics["name"].strip()
            and " " not in basics["name"].strip()
            and " " not in line.strip()
            and len(line.strip()) <= 30
            and line.strip().replace("'", "").replace("-", "").isalpha()
        ):
            basics["name"] = f"{basics['name'].strip()} {line.strip()}"
            continue
        if not basics["headline"]:
            basics["headline"] = line
            provenance.append(_prov("basics.headline", page, "header", 0.6))
            continue
        if not basics["location"] and ("," in line or "|" in line) and len(line) < 70:
            basics["location"] = line
            provenance.append(_prov("basics.location", page, "header", 0.5))

    if not basics["name"]:
        warnings.append("Intestazione non riconosciuta: il nome non è stato estratto.")
    return basics


def _contact_details(
    blocks: list[Row], basics: dict[str, Any], provenance: list[dict[str, Any]]
) -> None:
    for page, line in blocks:
        line = _clip_line(line)
        if not basics["email"] and EMAIL_RE.search(line):
            basics["email"] = EMAIL_RE.search(line).group(0)  # type: ignore[union-attr]
            provenance.append(_prov("basics.email", page, "contacts", 0.95))
            continue
        if not basics["phone"] and _find_phone(line):
            basics["phone"] = _find_phone(line)
            provenance.append(_prov("basics.phone", page, "contacts", 0.85))
            continue
        if LINK_RE.search(line):
            for link in LINK_RE.findall(line):
                if link not in basics["links"]:
                    basics["links"].append(link)
            provenance.append(_prov("basics.links", page, "contacts", 0.9))
            continue
        if not basics["location"] and "," in line and len(line) < 70:
            basics["location"] = line.strip(" ,;·-")
            provenance.append(_prov("basics.location", page, "contacts", 0.5))


def _skills(blocks: list[Row], provenance: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: list[dict[str, Any]] = []
    for page, raw in blocks:
        text = BULLET_RE.sub("", raw).strip()
        if not text:
            continue
        label, separator, rest = text.partition(":")
        if separator:
            keywords = _split_keywords(rest)
            entry = {"label": label.strip() or None, "keywords": keywords}
        else:
            entry = {"label": None, "keywords": _split_keywords(text)}
        if not entry["keywords"] and not entry["label"]:
            continue
        groups.append(entry)
        provenance.append(_prov(f"skills[{len(groups) - 1}]", page, "skills", 0.5))
    return groups


LANGUAGE_NAMES = (
    "italiano",
    "inglese",
    "francese",
    "tedesco",
    "spagnolo",
    "portoghese",
    "olandese",
    "russo",
    "cinese",
    "giapponese",
    "coreano",
    "arabo",
    "turco",
    "greco",
    "polacco",
    "rumeno",
    "svedese",
    "norvegese",
    "danese",
    "finlandese",
    "ceco",
    "ucraino",
    "hindi",
    "latino",
)
_LEVEL_RE = re.compile(
    r"\b([A-C][12lI]|L[12]|madrelingua|nativo|native|fluente|intermedio|avanzato|base)\b",
    re.IGNORECASE,
)


def _language_name(text: str) -> str | None:
    compact = re.sub(r"[^a-zà-ÿ0-9]+", "", text.lower())
    for name in LANGUAGE_NAMES:
        if compact.startswith(name):
            return name.capitalize()
    return None


def _languages(blocks: list[Row], provenance: list[dict[str, Any]]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    seen: set[str] = set()
    for page, raw in blocks:
        text = BULLET_RE.sub("", raw).strip()
        if not text:
            continue
        name = _language_name(text)
        if not name:
            continue
        level_match = _LEVEL_RE.search(text)
        level = level_match.group(1) if level_match else None
        if level and re.fullmatch(r"[A-C][lI]", level):
            level = level[0] + "1"
        if level and re.fullmatch(r"[A-C][12]|L[12]", level):
            level = level.upper()
        if name in seen:
            continue
        seen.add(name)
        entries.append({"language": name, "level": level})
        provenance.append(_prov(f"languages[{len(entries) - 1}]", page, "languages", 0.6))
    return entries


def _detect_columns(
    spans: list[tuple[float, float]], page_width: float
) -> list[tuple[float, float]]:
    """Divide la pagina sul corridoio verticale che nessuna parola attraversa."""
    full = [(0.0, page_width)]
    if page_width < 200 or len(spans) < 12:
        return full

    bins = max(1, int(page_width))
    coverage = [0.0] * bins
    for x0, x1 in spans:
        left = max(0, min(bins - 1, int(x0)))
        right = max(left + 1, min(bins, int(x1)))
        for index in range(left, right):
            coverage[index] += 1.0

    margin = int(page_width * 0.05)
    stop = int(page_width - margin)
    if stop <= margin + 50:
        return full

    threshold = max(max(coverage) * 0.01, 1e-6)
    min_gutter = max(16, int(page_width * 0.02))
    empty_runs: list[tuple[int, int]] = []
    run_start: int | None = None
    for index in range(margin, stop):
        if coverage[index] < threshold:
            if run_start is None:
                run_start = index
        elif run_start is not None:
            if index - run_start >= min_gutter:
                empty_runs.append((run_start, index))
            run_start = None
    if run_start is not None and stop - run_start >= min_gutter:
        empty_runs.append((run_start, stop))
    if not empty_runs:
        return full

    total = sum(coverage)
    boundaries: list[float] = [0.0, page_width]
    for start, end in sorted(empty_runs, key=lambda run: run[1] - run[0], reverse=True):
        if len(boundaries) - 1 >= 3:
            break
        cut = (start + end) / 2
        pieces = sorted(boundaries + [cut])
        columns = list(zip(pieces[:-1], pieces[1:], strict=False))
        valid = all(
            right - left >= page_width * 0.12
            and (sum(coverage[int(left) : int(right)]) / total) >= 0.08
            for left, right in columns
        )
        if valid:
            boundaries = pieces

    if len(boundaries) <= 2:
        return full
    return [
        (left, right) for left, right in zip(boundaries[:-1], boundaries[1:], strict=False)
    ]


def _page_lines(page: Any, columns: list[tuple[float, float]]) -> list[str]:
    lines: list[str] = []
    for x0, x1 in columns:
        if len(columns) == 1:
            text = page.extract_text(x_tolerance=1.5, y_tolerance=3) or ""
        else:
            cropped = page.crop((x0, 0, x1, page.height))
            text = cropped.extract_text(x_tolerance=1.5, y_tolerance=3) or ""
        lines.extend(_clip_line(line) for line in text.splitlines() if line.strip())
    return lines


def _read_rows(pdf_bytes: bytes) -> tuple[list[Row], list[str]]:
    rows: list[Row] = []
    page_texts: list[str] = []
    try:
        with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
            if len(pdf.pages) > MAX_PAGES:
                raise LocalPdfError(f"Il PDF supera le {MAX_PAGES} pagine.")
            for index, page in enumerate(pdf.pages, start=1):
                words = page.extract_words(x_tolerance=1.2, y_tolerance=2) or []
                spans = [(float(word["x0"]), float(word["x1"])) for word in words]
                columns = _detect_columns(spans, float(page.width or 0))
                lines = _page_lines(page, columns)
                text = "\n".join(lines)
                page_texts.append(text)
                rows.extend((index, line) for line in lines)
    except LocalPdfError:
        raise
    except Exception as exc:  # noqa: BLE001 - pdfplumber solleva errori eterogenei
        raise LocalPdfError("Il text layer del PDF non è leggibile.") from exc
    return rows, page_texts


def extract_cv_local(pdf_bytes: bytes) -> LocalExtraction:
    """Legge ``pdf_bytes`` e restituisce il CV normalizzato (stessa forma del PDF Agent)."""
    rows, page_texts = _read_rows(pdf_bytes)
    pages = len(page_texts)
    warnings: list[str] = []
    provenance: list[dict[str, Any]] = []

    if not any(text.strip() for text in page_texts):
        raise LocalPdfError(
            "Il PDF non ha un text layer: serve un PDF con testo selezionabile."
        )

    header: list[Row] = []
    sections: dict[str, list[Row]] = {}
    titles: dict[str, str] = {}
    current: str | None = None
    for page, line in rows:
        key = _section_key(line)
        if key:
            current = key
            sections.setdefault(key, [])
            titles.setdefault(key, line.strip().rstrip(":"))
            continue
        if current is None:
            header.append((page, line))
        else:
            sections[current].append((page, line))

    if not sections:
        warnings.append(
            "Nessuna sezione riconosciuta: il testo è disponibile solo in 'text' e 'sections'."
        )

    thin_pages = [
        number
        for number, text in enumerate(page_texts, start=1)
        if len(text.strip()) < MIN_CHARS_PER_PAGE
    ]
    if thin_pages:
        warnings.append(
            "Le pagine "
            + ", ".join(str(n) for n in thin_pages)
            + " hanno poco testo: il contenuto può essere incompleto."
        )

    basics = _basics(header, provenance, warnings)
    _contact_details(sections.get("contacts", []), basics, provenance)

    photo = extract_photo_local(pdf_bytes)
    if photo:
        basics["photo"] = photo
        provenance.append(
            {
                "source": "pdf:image",
                "method": "pdfplumber:image-box",
                "reference": "p.1",
                "confidence": 0.55,
                "field": "basics.photo",
            }
        )

    summary_blocks = sections.get("summary", [])
    summary = " ".join(BULLET_RE.sub("", line).strip() for _, line in summary_blocks).strip()
    if summary:
        provenance.append(
            _prov("summary", summary_blocks[0][0], titles.get("summary", "summary"), 0.65)
        )

    work = _timeline(
        sections.get("work", []),
        prefix="work",
        section_title=titles.get("work", "esperienza"),
        provenance=provenance,
    )
    timeline_education = _timeline(
        sections.get("education", []),
        prefix="education",
        section_title=titles.get("education", "istruzione"),
        provenance=provenance,
    )
    education = [
        {
            "degree": entry["role"],
            "institution": entry["company"],
            "start": entry["start"],
            "end": entry["end"],
            "details": entry["highlights"],
        }
        for entry in timeline_education
    ]

    seen_titles: set[str] = set()
    sections_out: list[dict[str, Any]] = []
    for key in (*_FALLBACK_SECTIONS, *sections.keys()):
        if key not in sections or key in _RICH_SECTIONS or key in _SKIP_FALLBACK:
            continue
        title = titles.get(key, key)
        if title in seen_titles:
            continue
        seen_titles.add(title)
        sections_out.append({"title": title, "lines": [line for _, line in sections[key]]})

    text = "\n".join(page_texts).strip()
    document = {
        "basics": basics,
        "summary": summary or None,
        "work": work,
        "education": education,
        "skills": _skills(sections.get("skills", []), provenance),
        "languages": _languages(sections.get("languages", []), provenance),
        "sections": sections_out,
        "text": text,
        "language": None,
        "meta": {"pages": pages, "scanned_pages": thin_pages, "ocr_used": False},
    }

    truncated = pages > MAX_PAGES
    if truncated:
        warnings.append(f"Lette solo le prime {MAX_PAGES} pagine.")

    return LocalExtraction(
        document=document,
        provenance=provenance,
        warnings=warnings,
        pages=pages,
        ocr_used=False,
    )
