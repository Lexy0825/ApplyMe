"""HTTP client for the isolated PDF Agent service (``/PDF_Agent``).

The PDF subsystem runs as its own process: this backend never imports a PDF
library, never parses a document in-process and never decides where a file is
stored. The client only moves bytes to a URL and back, so a malicious document
is parsed by a service that holds no Supabase credentials and no user session.

Contract (owned by the PDF Agent, versioned by path):

    GET  {base}/health
        -> {"status": "ok", "version": "0.1.0", "ocr": true}

    POST {base}/v1/extract          multipart/form-data
        file=<pdf bytes>, language=<optional>
        -> {"document": {...}, "provenance": [...], "warnings": [...],
            "pages": 2, "ocr_used": false}

    POST {base}/v1/photo            multipart/form-data
        file=<pdf bytes>
        -> {"photo": "data:image/jpeg;base64,..."} or {"photo": null}

    POST {base}/v1/render           application/json
        {"content": {...}, "template": "classic"}
        -> application/pdf bytes (always a *new* version: the original stored
           file is never overwritten, and the response is validated as a PDF)

Calls are server-to-server: the browser never sees this URL or the token.
Personal data (file bytes, extracted CV text, generated letters) is never
logged; only counters, durations and status codes are.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any
from uuid import uuid4

import httpx

from app.config import Settings
from app.core import errors
from app.logging import get_logger

logger = get_logger("pdf_agent")

EXTRACT_PATH = "/v1/extract"
PHOTO_PATH = "/v1/photo"
RENDER_PATH = "/v1/render"
HEALTH_PATH = "/health"

# Reject a document locally before spending a round trip on an oversized file.
DEFAULT_MAX_BYTES = 8 * 1024 * 1024

_PDF_MAGIC = b"%PDF-"


class PdfAgentError(Exception):
    """The PDF service refused or failed. Always scoped to this subsystem."""

    code = "pdf_agent_unavailable"
    transient = False

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        transient: bool = False,
    ) -> None:
        super().__init__(message)
        if code:
            self.code = code
        self.transient = transient


class PdfAgentNotConfigured(PdfAgentError):
    code = "pdf_agent_not_configured"


class PdfAgentUnavailable(PdfAgentError):
    code = "pdf_agent_unavailable"


class PdfAgentRejected(PdfAgentError):
    """The service answered, and the answer is a refusal we must show the user."""

    code = "pdf_agent_rejected"


@dataclass(slots=True)
class PdfExtraction:
    """Normalised CV extracted by the PDF service."""

    document: dict[str, Any] = field(default_factory=dict)
    provenance: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    pages: int = 0
    ocr_used: bool = False
    # "pdf_agent" dal servizio esterno, "pdf_local" dal lettore interno.
    reader: str = "pdf_agent"

    @property
    def is_scanned(self) -> bool:
        return self.ocr_used


def _safe_filename(filename: str) -> str:
    """Never trust a client-supplied filename: keep it short and inert."""
    name = (filename or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    cleaned = "".join(ch for ch in name if ch.isalnum() or ch in "._- ")
    cleaned = cleaned[:120].strip(". ") or "cv.pdf"
    return cleaned if cleaned.lower().endswith(".pdf") else f"{cleaned}.pdf"


class PdfAgentClient:
    """Thin, synchronous client for the PDF Agent service."""

    def __init__(
        self,
        *,
        base_url: str,
        token: str = "",
        timeout: float = 60.0,
        max_attempts: int = 3,
        max_bytes: int = DEFAULT_MAX_BYTES,
    ) -> None:
        self._base_url = (base_url or "").rstrip("/")
        self._token = token or ""
        self._timeout = timeout
        self._max_attempts = max(1, max_attempts)
        self._max_bytes = max_bytes

    @classmethod
    def from_settings(cls, settings: Settings) -> PdfAgentClient:
        return cls(
            base_url=settings.pdf_agent_url,
            token=settings.pdf_agent_token,
            timeout=settings.pdf_agent_timeout_seconds,
            max_bytes=settings.max_cv_bytes,
        )

    @property
    def configured(self) -> bool:
        return bool(self._base_url)

    # --- public API -------------------------------------------------------
    def health(self) -> dict[str, Any]:
        """Readiness probe; never raises for a missing configuration."""
        if not self.configured:
            raise PdfAgentNotConfigured("PDF Agent URL is not configured.")
        payload = self._request_json("GET", HEALTH_PATH, attempts=1)
        return payload if isinstance(payload, dict) else {}

    def extract(
        self,
        pdf_bytes: bytes,
        *,
        filename: str = "cv.pdf",
        language: str | None = None,
        request_id: str | None = None,
    ) -> PdfExtraction:
        """Send one CV to the service and return its normalised structure."""
        if not self.configured:
            raise PdfAgentNotConfigured("PDF Agent URL is not configured.")
        if not pdf_bytes:
            raise PdfAgentRejected("The uploaded file is empty.")
        if len(pdf_bytes) > self._max_bytes:
            raise PdfAgentRejected(
                f"The file exceeds the {self._max_bytes} byte limit.",
                code="validation_error",
            )
        if not pdf_bytes.startswith(_PDF_MAGIC):
            raise PdfAgentRejected("The uploaded file is not a PDF.", code="validation_error")

        data: dict[str, str] = {}
        if language:
            data["language"] = language[:32]

        started = time.perf_counter()
        payload = self._request_json(
            "POST",
            EXTRACT_PATH,
            files={"file": (_safe_filename(filename), pdf_bytes, "application/pdf")},
            data=data or None,
            request_id=request_id,
        )
        document = payload.get("document") if isinstance(payload, dict) else None
        if not isinstance(document, dict):
            raise PdfAgentUnavailable("The PDF Agent returned no document.")

        extraction = PdfExtraction(
            document=document,
            provenance=list(payload.get("provenance") or []),
            warnings=[str(item) for item in (payload.get("warnings") or [])],
            pages=int(payload.get("pages") or 0),
            ocr_used=bool(payload.get("ocr_used")),
        )
        logger.info(
            "pdf_extract_ok",
            extra={
                "bytes": len(pdf_bytes),
                "pages": extraction.pages,
                "ocr_used": extraction.ocr_used,
                "warnings": len(extraction.warnings),
                "duration_ms": int((time.perf_counter() - started) * 1000),
            },
        )
        return extraction

    def photo(
        self,
        pdf_bytes: bytes,
        *,
        filename: str = "cv.pdf",
        request_id: str | None = None,
    ) -> str | None:
        """Ask the PDF Agent for the profile photo; ``None`` when no face exists."""
        if not self.configured:
            raise PdfAgentNotConfigured("PDF Agent URL is not configured.")
        if not pdf_bytes:
            raise PdfAgentRejected("The uploaded file is empty.")
        payload = self._request_json(
            "POST",
            PHOTO_PATH,
            files={"file": (_safe_filename(filename), pdf_bytes, "application/pdf")},
            request_id=request_id,
        )
        photo = payload.get("photo")
        return photo if isinstance(photo, str) and photo.startswith("data:image/") else None

    def render(
        self,
        content: dict[str, Any],
        *,
        template: str = "classic",
        request_id: str | None = None,
    ) -> bytes:
        """Render a CV version to a fresh PDF. The service must answer a PDF."""
        if not self.configured:
            raise PdfAgentNotConfigured("PDF Agent URL is not configured.")
        if not content:
            raise PdfAgentRejected("Nothing to render: the CV version is empty.")

        started = time.perf_counter()
        response = self._request(
            "POST",
            RENDER_PATH,
            json={"content": content, "template": template[:40]},
            request_id=request_id,
        )
        body = response.content
        if not body.startswith(_PDF_MAGIC):
            raise PdfAgentUnavailable("The PDF Agent returned a non-PDF payload.")
        logger.info(
            "pdf_render_ok",
            extra={
                "bytes_out": len(body),
                "template": template,
                "duration_ms": int((time.perf_counter() - started) * 1000),
            },
        )
        return body

    # --- internals --------------------------------------------------------
    def _headers(self, request_id: str | None) -> dict[str, str]:
        headers = {"Accept": "application/json", "X-Request-Id": request_id or uuid4().hex}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        return headers

    def _request_json(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        response = self._request(method, path, **kwargs)
        try:
            payload = response.json()
        except ValueError as exc:
            raise PdfAgentUnavailable("The PDF Agent answered a malformed payload.") from exc
        return payload if isinstance(payload, dict) else {}

    def _request(self, method: str, path: str, *, attempts: int | None = None, **kwargs: Any):
        if not self.configured:
            raise PdfAgentNotConfigured("PDF Agent URL is not configured.")

        request_id = kwargs.pop("request_id", None)
        headers = self._headers(request_id)
        limit = self._max_attempts if attempts is None else max(1, attempts)
        url = f"{self._base_url}{path}"
        last_error: PdfAgentError | None = None

        for attempt in range(1, limit + 1):
            try:
                with httpx.Client(timeout=self._timeout, follow_redirects=False) as client:
                    response = client.request(method, url, headers=headers, **kwargs)
            except httpx.TimeoutException as exc:
                last_error = PdfAgentUnavailable("The PDF Agent timed out.", transient=True)
                last_error.__cause__ = exc
            except httpx.HTTPError as exc:
                last_error = PdfAgentUnavailable(
                    f"PDF Agent unreachable: {exc.__class__.__name__}", transient=True
                )
                last_error.__cause__ = exc
            else:
                if response.status_code >= 500:
                    last_error = PdfAgentUnavailable(
                        f"The PDF Agent failed ({response.status_code}).", transient=True
                    )
                elif response.status_code >= 400:
                    raise PdfAgentRejected(self._error_message(response), code="validation_error")
                else:
                    return response

            if not getattr(last_error, "transient", False) or attempt == limit:
                break
            time.sleep(min(1.5 * attempt, 5.0))

        raise last_error or PdfAgentUnavailable("The PDF Agent call failed.")

    @staticmethod
    def _error_message(response: httpx.Response) -> str:
        try:
            payload = response.json()
        except ValueError:
            return f"The PDF Agent rejected the request ({response.status_code})."
        error = payload.get("error") if isinstance(payload, dict) else None
        if isinstance(error, dict) and error.get("message"):
            return str(error["message"])[:300]
        return f"The PDF Agent rejected the request ({response.status_code})."


def to_api_error(exc: PdfAgentError) -> errors.ApiError:
    """Map a client failure to the stable API error envelope."""
    if isinstance(exc, PdfAgentNotConfigured):
        return errors.ApiError(
            503,
            errors.PDF_AGENT_NOT_CONFIGURED,
            "The PDF service is not configured. Set PDF_AGENT_URL.",
        )
    if isinstance(exc, PdfAgentRejected):
        return errors.ApiError(
            422, errors.VALIDATION_ERROR, str(exc), details={"service": "pdf_agent"}
        )
    return errors.ApiError(
        502,
        errors.PDF_AGENT_UNAVAILABLE,
        "The PDF service is unavailable. Try again in a moment.",
        details={"service": "pdf_agent"},
    )


@lru_cache(maxsize=1)
def get_pdf_agent_client() -> PdfAgentClient:
    from app.config import get_settings

    return PdfAgentClient.from_settings(get_settings())
