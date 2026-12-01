"""Rendering del CV in PDF dentro il backend, quando il PDF Agent non risponde.

Il servizio PDF resta il renderer principale: questo modulo è il fallback che
gira in-process e riprende lo stesso layout HTML/CSS del PDF Agent (stesso
proprietario, licenza MIT), con ``xhtml2pdf`` come motore. Il documento è
sempre nuovo: l'originale caricato non viene mai riscritto.

``xhtml2pdf`` è puro Python (reportlab), quindi può girare in un ambiente
serverless senza GTK né binari esterni. Ogni PDF prodotto viene riaperto con
``pypdfium2`` prima di essere restituito: un PDF illeggibile è un errore, non
un file da scaricare.
"""

from __future__ import annotations

import base64
import html
import re
import warnings
from collections.abc import Mapping
from io import BytesIO
from typing import Any

import pypdfium2 as pdfium
from PIL import Image, UnidentifiedImageError

from app.logging import get_logger

logger = get_logger("pdf_local")

TEMPLATES = frozenset({"classic", "modern", "compact"})
_ALIASES = {"compact": "classic"}

# La foto di un CV usa ~0,1 Mpx: oltre 4 Mpx è un'immagine enorme e Pillow deve
# rifiutarla invece di allocarla (protezione da decompression bomb).
MAX_IMAGE_PIXELS = 4_000_000
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

_MAX_PHOTO_BYTES = 4 * 1024 * 1024
_PHOTO_MIME = {"image/jpeg": "JPEG", "image/png": "PNG"}
_PHOTO_MAX_SIDE = 640
_PHOTO_QUALITY = 85


class LocalRenderError(Exception):
    """Il documento non è stato reso in PDF."""


_BASE_CSS = """
@page { size: A4; margin: 18mm 16mm; }
body { font-family: Helvetica, Arial, sans-serif; font-size: 10.5pt; color: #1a1a1a;
       line-height: 1.38; }
h1 { font-size: 20pt; margin: 0 0 2mm; letter-spacing: 0.4pt; }
.contact, .links { margin: 0 0 1mm; font-size: 9.5pt; color: #444; }
h2 { font-size: 11pt; text-transform: uppercase; letter-spacing: 1pt; margin: 5mm 0 2mm;
     border-bottom: 0.6pt solid #999; padding-bottom: 1mm; }
p { margin: 0 0 1mm; }
.entry { margin: 2mm 0 0; }
.title { font-weight: bold; }
.dates { color: #555; font-size: 9pt; }
ul { margin: 1mm 0 2mm 5mm; padding: 0; }
li { margin: 0 0 0.8mm; }
table.head { width: 100%; margin: 0 0 2mm; }
table.head td { vertical-align: top; padding: 0; border: none; }
td.head-photo { width: 30mm; text-align: right; }
img.photo { width: 28mm; border: 0.6pt solid #999; }
"""

_MODERN_CSS = """
body { color: #131F2E; }
h1 { color: #131F2E; border-left: 2.6pt solid #1F6B4F; padding-left: 3mm; }
h2 { color: #1F6B4F; border-bottom: 0.6pt solid #C9D2CE; }
.contact { color: #3A4A5C; }
.dates { color: #3A4A5C; }
img.photo { border: 0.8pt solid #1F6B4F; }
"""

# Il renderer usa i font base-14 (Latin-1): i trattini tipografici e gli spazi
# esotici non sono codificabili e nell'output diventano caratteri sbagliati.
_REPLACEMENTS = {
    "\u2010": "-",
    "\u2011": "-",
    "\u2012": "-",
    "\u2013": "-",
    "\u2212": "-",
    "\u00a0": " ",
    "\u202f": " ",
    "\u2009": " ",
    "\u200b": "",
    # I font base-14 sono WinAnsi: senza questa mappa l'euro esce come carattere
    # sostitutivo e le virgolette tipografiche come simboli sbagliati.
    "\u20ac": "EUR",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2026": "...",
    "\u2022": "-",
    "\u00b7": ".",
}

_TRANSLATION = str.maketrans(_REPLACEMENTS)

# Emoji e pittogrammi non hanno un glifo: nel PDF uscirebbero come quadratini.
# Si tolgono invece di lasciare rumore grafico nel documento.
_NO_GLYPH_RE = re.compile(
    "[\U0001F000-\U0001FAFF\u2190-\u21FF\u2300-\u27BF\u2B00-\u2BFF\uFE0F\u200D]"
)


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def _text(value: Any) -> str:
    if value is None:
        return ""
    return _NO_GLYPH_RE.sub("", str(value).translate(_TRANSLATION)).strip()


def _as_dict(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _as_list(value: Any) -> list[Any]:
    return list(value) if isinstance(value, (list, tuple)) else []


def _dates(start: Any, end: Any) -> str:
    first, last = _text(start), _text(end)
    if first and last:
        return f"{first} - {last}"
    return first or last


def _section(title: str, body: list[str]) -> str:
    inner = "".join(part for part in body if part)
    return f"<h2>{_esc(title)}</h2>{inner}" if inner else ""


def _css(template: str) -> str:
    if _ALIASES.get(template, template) == "modern":
        return _BASE_CSS + _MODERN_CSS
    return _BASE_CSS


def _photo_source(content: Mapping[str, Any]) -> str | None:
    """Ritorna un ``data:`` URL validato e ricodificato per ``basics.photo``.

    Il MIME dichiarato non prova nulla: i byte sono decodificati con Pillow,
    sono accettati solo JPEG e PNG, oltre il budget di pixel l'immagine viene
    scartata e quello che arriva al renderer è un piccolo JPEG prodotto qui.
    """
    photo = _as_dict(content.get("basics")).get("photo")
    if not isinstance(photo, str):
        return None
    header, _, payload = photo.partition(",")
    mime = header[5:].split(";")[0].strip().lower() if header.startswith("data:") else ""
    if mime not in _PHOTO_MIME or ";base64" not in header or not payload:
        return None
    try:
        raw = base64.b64decode(payload, validate=True)
    except Exception:  # noqa: BLE001 - una foto malformata non rompe il CV
        return None
    if not raw or len(raw) > _MAX_PHOTO_BYTES:
        return None

    buffer = BytesIO()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            image = Image.open(BytesIO(raw))
        with image:
            if image.format != _PHOTO_MIME[mime]:
                return None
            if image.width * image.height > MAX_IMAGE_PIXELS:
                return None
            frame = image.convert("RGB")
            frame.thumbnail((_PHOTO_MAX_SIDE, _PHOTO_MAX_SIDE))
            frame.save(buffer, format="JPEG", quality=_PHOTO_QUALITY)
            frame.close()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        return None
    return f"data:image/jpeg;base64,{base64.b64encode(buffer.getvalue()).decode('ascii')}"


def _photo_tag(photo_src: str | None) -> str:
    if not photo_src:
        return ""
    return f'<img class="photo" src="{_esc(photo_src)}" alt="" />'


def _letter_html(content: Mapping[str, Any], basics: Mapping[str, Any]) -> str:
    """A letter is a separate document, never a CV with the title changed."""
    name = _text(basics.get("name")) or "Lettera di presentazione"
    contact = [
        item
        for item in (
            _text(basics.get("email")),
            _text(basics.get("phone")),
            _text(basics.get("location")),
        )
        if item
    ]
    parts = [f"<h1>{_esc(name)}</h1>"]
    if contact:
        parts.append(f'<p class="contact">{" · ".join(_esc(item) for item in contact)}</p>')
    paragraphs = [line.strip() for line in _text(content.get("text")).split("\n") if line.strip()]
    if paragraphs:
        parts.append("".join(f"<p>{_esc(line)}</p>" for line in paragraphs))
    body = "".join(parts)
    return (
        '<!doctype html><html lang="it"><head><meta charset="utf-8">'
        f"<style>{_css('classic')}</style></head><body>{body}</body></html>"
    )


def _cv_html(
    content: Mapping[str, Any], template: str, photo_src: str | None = None
) -> str:
    basics = _as_dict(content.get("basics"))
    if _text(content.get("kind")) == "cover_letter":
        return _letter_html(content, basics)

    contact = [
        item
        for item in (
            _text(basics.get("headline")),
            _text(basics.get("email")),
            _text(basics.get("phone")),
            _text(basics.get("location")),
        )
        if item
    ]
    links = [_text(item) for item in _as_list(basics.get("links")) if _text(item)]

    who: list[str] = [f"<h1>{_esc(_text(basics.get('name')) or 'Curriculum Vitae')}</h1>"]
    if contact:
        who.append(f'<p class="contact">{" · ".join(_esc(item) for item in contact)}</p>')
    if links:
        who.append('<p class="links">' + " · ".join(_esc(item) for item in links) + "</p>")

    photo = _photo_tag(photo_src)
    if photo:
        header = (
            '<table class="head"><tr>'
            f'<td class="head-text">{"".join(who)}</td>'
            f'<td class="head-photo">{photo}</td>'
            "</tr></table>"
        )
    else:
        header = "".join(who)
    parts: list[str] = [header]

    summary = _text(content.get("summary"))
    if summary:
        parts.append(_section("Profilo", [f"<p>{_esc(summary)}</p>"]))

    work_html: list[str] = []
    for item in _as_list(content.get("work")):
        entry = _as_dict(item)
        head = " - ".join(
            value for value in (_text(entry.get("role")), _text(entry.get("company"))) if value
        )
        if not head:
            continue
        dates = _dates(entry.get("start"), entry.get("end"))
        block = [f'<p class="entry"><span class="title">{_esc(head)}</span>']
        if dates:
            block.append(f'<span class="dates"> · {_esc(dates)}</span>')
        block.append("</p>")
        highlights = [_text(h) for h in _as_list(entry.get("highlights")) if _text(h)]
        if highlights:
            block.append("<ul>" + "".join(f"<li>{_esc(h)}</li>" for h in highlights) + "</ul>")
        work_html.append("".join(block))
    parts.append(_section("Esperienza", work_html))

    education_html: list[str] = []
    for item in _as_list(content.get("education")):
        entry = _as_dict(item)
        head = " - ".join(
            value
            for value in (_text(entry.get("degree")), _text(entry.get("institution")))
            if value
        )
        if not head:
            continue
        dates = _dates(entry.get("start"), entry.get("end"))
        block = [f'<p class="entry"><span class="title">{_esc(head)}</span>']
        if dates:
            block.append(f'<span class="dates"> · {_esc(dates)}</span>')
        block.append("</p>")
        details = [_text(d) for d in _as_list(entry.get("details")) if _text(d)]
        if details:
            block.append("<ul>" + "".join(f"<li>{_esc(d)}</li>" for d in details) + "</ul>")
        education_html.append("".join(block))
    parts.append(_section("Istruzione", education_html))

    skills_html: list[str] = []
    for item in _as_list(content.get("skills")):
        entry = _as_dict(item)
        keywords = [_text(k) for k in _as_list(entry.get("keywords")) if _text(k)]
        label = _text(entry.get("label"))
        joined = ", ".join(keywords)
        if not keywords and not label:
            continue
        if label and joined:
            skills_html.append(f"<p><strong>{_esc(label)}</strong>: {_esc(joined)}</p>")
        else:
            skills_html.append(f"<p>{_esc(label or joined)}</p>")
    parts.append(_section("Competenze", skills_html))

    languages_html = [
        f"<li>{_esc(_text(_as_dict(item).get('language'))) or 'Lingua'}"
        + (
            f" - {_esc(_text(_as_dict(item).get('level')))}"
            if _text(_as_dict(item).get("level"))
            else ""
        )
        + "</li>"
        for item in _as_list(content.get("languages"))
        if _text(_as_dict(item).get("language"))
    ]
    parts.append(
        _section("Lingue", ["<ul>" + "".join(languages_html) + "</ul>"] if languages_html else [])
    )

    for item in _as_list(content.get("sections")):
        entry = _as_dict(item)
        title = _text(entry.get("title"))
        lines = [_text(line) for line in _as_list(entry.get("lines")) if _text(line)]
        if not title or not lines:
            continue
        bullets = "".join(f"<li>{_esc(line)}</li>" for line in lines)
        parts.append(_section(title, [f"<ul>{bullets}</ul>"]))

    # I blocchi prodotti dal tailoring sono aggiunti come sezione dedicata:
    # l'originale resta intatto e il PDF scaricato contiene l'adattamento.
    for item in _as_list(content.get("tailored_sections")):
        entry = _as_dict(item)
        heading = _text(entry.get("heading")) or "Adattamento"
        lines = [
            _text(_as_dict(line).get("text"))
            for line in _as_list(entry.get("items"))
            if _text(_as_dict(line).get("text"))
        ]
        if not lines:
            continue
        bullets = "".join(f"<li>{_esc(line)}</li>" for line in lines)
        parts.append(_section(f"Adattamento · {heading}", [f"<ul>{bullets}</ul>"]))

    body = "".join(part for part in parts if part)
    if not content.get("work") and not content.get("education") and _text(content.get("text")):
        # Last resort: a raw-text CV still becomes a readable PDF.
        paragraphs = [line for line in _text(content["text"]).splitlines() if line.strip()]
        body += _section("Curriculum", [f"<p>{_esc(line)}</p>" for line in paragraphs])

    return (
        '<!doctype html><html lang="it"><head><meta charset="utf-8">'
        f"<style>{_css(template)}</style></head><body>{body}</body></html>"
    )


def _html_to_pdf(markup: str) -> bytes:
    try:
        from xhtml2pdf import pisa
    except ImportError as exc:  # pragma: no cover - dipendenza dichiarata
        raise LocalRenderError(
            "Il renderer PDF locale non è installato (manca xhtml2pdf)."
        ) from exc

    buffer = BytesIO()
    result = pisa.CreatePDF(BytesIO(markup.encode("utf-8")), dest=buffer, encoding="utf-8")
    pdf_bytes = buffer.getvalue()
    if result.err or not pdf_bytes:
        raise LocalRenderError("Il renderer PDF locale ha rifiutato il documento.")
    return pdf_bytes


def _page_count(pdf_bytes: bytes) -> int:
    try:
        document = pdfium.PdfDocument(pdf_bytes)
    except Exception as exc:  # noqa: BLE001 - qualsiasi errore pdfium è un PDF non valido
        raise LocalRenderError("Il PDF prodotto non è leggibile.") from exc
    try:
        return len(document)
    finally:
        document.close()


def render_pdf(content: Mapping[str, Any], template: str = "modern") -> bytes:
    """Rende ``content`` (CV normalizzato o lettera) e restituisce un PDF verificato."""
    if template not in TEMPLATES:
        raise LocalRenderError(f"Template sconosciuto: {template}")
    if not content:
        raise LocalRenderError("Non c'è nulla da rendere: il documento è vuoto.")

    photo = _photo_source(content) if _text(content.get("kind")) != "cover_letter" else None
    pdf_bytes = _html_to_pdf(_cv_html(content, template, photo))
    pages = _page_count(pdf_bytes)
    if pages < 1:
        raise LocalRenderError("Il PDF prodotto non ha pagine.")
    logger.info(
        "pdf_render_local_ok",
        extra={"bytes_out": len(pdf_bytes), "template": template, "pages": pages},
    )
    return pdf_bytes


def to_api_error(exc: LocalRenderError) -> Any:
    """Errore API stabile per un rendering locale fallito."""
    from app.core import errors

    return errors.ApiError(500, "pdf_render_failed", str(exc))


def render_pdf_with_fallback(
    content: Mapping[str, Any],
    *,
    template: str = "modern",
    request_id: str | None = None,
) -> tuple[bytes, str]:
    """Il PDF Agent se risponde, altrimenti il renderer interno.

    Un rifiuto esplicito del servizio (``PdfAgentRejected``) resta un errore da
    mostrare all'utente: non si inventa un PDF quando il documento è invalido.
    """
    from app.pdf_agent import PdfAgentError, PdfAgentRejected, get_pdf_agent_client

    try:
        return get_pdf_agent_client().render(
            dict(content), template=template, request_id=request_id
        ), "pdf_agent"
    except PdfAgentRejected:
        raise
    except PdfAgentError as exc:
        logger.info(
            "pdf_render_local_fallback",
            extra={"reason": exc.__class__.__name__, "template": template},
        )
        return render_pdf(content, template), "pdf_local"
