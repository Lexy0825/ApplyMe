"""Tests for the PDF Agent HTTP client (``app.pdf_agent``).

The PDF service is replaced by an in-process HTTP server, so these tests cover
the client contract — request shape, auth header, size/type guards, error
mapping and retries — with no network access and no PDF library dependency.
"""

from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from app import pdf_agent as pa
from app.core import errors

TOKEN = "test-token"

# Enough of a PDF for the client's magic-byte check and for the fake service to
# confirm that the uploaded bytes survived the multipart encoding.
SAMPLE_PDF = b"%PDF-1.4\nBT /F1 12 Tf 72 720 Td (Mario Rossi - Curriculum Vitae) Tj ET\n%%EOF\n"

EXTRACT_PAYLOAD: dict[str, Any] = {
    "document": {"basics": {"name": "Mario Rossi"}},
    "provenance": [{"source": "pdf:text", "reference": "p.1"}],
    "warnings": ["sezione COMPETENZE a bassa confidenza"],
    "pages": 2,
    "ocr_used": False,
}

_FILENAME_RE = re.compile(rb'filename="([^"]*)"')


class FakePdfAgent(ThreadingHTTPServer):
    """Local stand-in for the PDF Agent service."""

    mode = "ok"
    requests = 0
    last_auth: str | None = None
    last_filename: str = ""


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: FakePdfAgent

    def log_message(self, *args: Any) -> None:  # keep pytest output clean
        return

    def _json(self, status: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _error(self, status: int, code: str, message: str) -> None:
        self._json(status, {"error": {"code": code, "message": message}})

    def do_GET(self) -> None:  # noqa: N802 - stdlib naming
        self.server.requests += 1
        if self.path == "/health":
            self._json(200, {"status": "ok", "version": "0.1.0", "ocr": True})
            return
        self._error(404, "not_found", "unknown path")

    def do_POST(self) -> None:  # noqa: N802 - stdlib naming
        self.server.requests += 1
        self.server.last_auth = self.headers.get("Authorization")
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""

        if self.path == "/v1/extract":
            if self.server.mode == "boom":
                self._error(500, "internal_error", "engine exploded")
                return
            if self.server.mode == "flaky":
                self.server.mode = "ok"
                self._error(500, "internal_error", "transient")
                return
            if self.server.last_auth != f"Bearer {TOKEN}":
                self._error(401, "unauthorized", "missing token")
                return
            ctype = self.headers.get("Content-Type", "")
            match = _FILENAME_RE.search(body)
            self.server.last_filename = match.group(1).decode() if match else ""
            if "multipart/form-data" not in ctype or b"Mario Rossi" not in body:
                self._error(400, "validation_error", "bad multipart payload")
                return
            self._json(200, EXTRACT_PAYLOAD)
            return

        if self.path == "/v1/render":
            payload = json.loads(body or b"{}")
            if self.server.mode == "html":
                out = b"<html>non un pdf</html>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)
                return
            if payload.get("template") != "classic":
                self._error(422, "validation_error", "template sconosciuto")
                return
            out = b"%PDF-1.4\n% finto render\n%%EOF\n"
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)
            return

        self._error(404, "not_found", "unknown path")


@pytest.fixture()
def fake_agent():
    server = FakePdfAgent(("127.0.0.1", 0), _Handler)
    server.mode = "ok"
    server.requests = 0
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", server
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()


def _client(base_url: str, **kwargs: Any) -> pa.PdfAgentClient:
    return pa.PdfAgentClient(base_url=base_url, token=TOKEN, timeout=10, **kwargs)


def test_unconfigured_client_raises_and_maps_to_503() -> None:
    client = pa.PdfAgentClient(base_url="")

    assert client.configured is False
    with pytest.raises(pa.PdfAgentNotConfigured):
        client.extract(SAMPLE_PDF)

    api_error = pa.to_api_error(pa.PdfAgentNotConfigured("not configured"))
    assert api_error.status_code == 503
    assert api_error.code == errors.PDF_AGENT_NOT_CONFIGURED


def test_health_reports_service_state(fake_agent) -> None:
    base_url, _server = fake_agent

    payload = _client(base_url).health()

    assert payload["status"] == "ok"
    assert payload["version"] == "0.1.0"


def test_extract_sends_multipart_and_returns_structure(fake_agent) -> None:
    base_url, server = fake_agent

    extraction = _client(base_url).extract(SAMPLE_PDF, filename="../../etc/passwd", language="it")

    assert extraction.document["basics"]["name"] == "Mario Rossi"
    assert extraction.pages == 2
    assert extraction.ocr_used is False
    assert extraction.is_scanned is False
    assert extraction.warnings == ["sezione COMPETENZE a bassa confidenza"]
    assert extraction.provenance == [{"source": "pdf:text", "reference": "p.1"}]
    assert server.last_auth == f"Bearer {TOKEN}"
    # A client-supplied path must never reach the service verbatim.
    assert server.last_filename == "passwd.pdf"


def test_extract_rejects_foreign_content_before_any_request(fake_agent) -> None:
    base_url, server = fake_agent
    client = _client(base_url)

    with pytest.raises(pa.PdfAgentRejected, match="not a PDF"):
        client.extract(b"non sono un pdf" * 20)

    assert server.requests == 0
    assert pa.to_api_error(pa.PdfAgentRejected("x")).status_code == 422


def test_extract_rejects_files_over_the_limit(fake_agent) -> None:
    base_url, _server = fake_agent

    with pytest.raises(pa.PdfAgentRejected, match="exceeds"):
        _client(base_url, max_bytes=64).extract(SAMPLE_PDF)


def test_extract_rejects_empty_upload(fake_agent) -> None:
    base_url, _server = fake_agent

    with pytest.raises(pa.PdfAgentRejected, match="empty"):
        _client(base_url).extract(b"")


def test_render_returns_pdf_bytes(fake_agent) -> None:
    base_url, _server = fake_agent

    rendered = _client(base_url).render({"basics": {"name": "Mario Rossi"}})

    assert rendered.startswith(b"%PDF-")


def test_render_refuses_non_pdf_payload(fake_agent) -> None:
    base_url, server = fake_agent
    server.mode = "html"

    with pytest.raises(pa.PdfAgentUnavailable, match="non-PDF"):
        _client(base_url).render({"basics": {"name": "Mario Rossi"}})


def test_render_rejects_empty_content(fake_agent) -> None:
    base_url, _server = fake_agent

    with pytest.raises(pa.PdfAgentRejected, match="Nothing to render"):
        _client(base_url).render({})


def test_bad_token_is_surfaced_as_validation_error(fake_agent) -> None:
    base_url, _server = fake_agent
    client = pa.PdfAgentClient(base_url=base_url, token="sbagliato", timeout=10, max_attempts=1)

    with pytest.raises(pa.PdfAgentRejected, match="missing token"):
        client.extract(SAMPLE_PDF)


def test_server_error_maps_to_502(fake_agent) -> None:
    base_url, server = fake_agent
    server.mode = "boom"

    with pytest.raises(pa.PdfAgentUnavailable) as excinfo:
        _client(base_url, max_attempts=1).extract(SAMPLE_PDF)

    api_error = pa.to_api_error(excinfo.value)
    assert api_error.status_code == 502
    assert api_error.code == errors.PDF_AGENT_UNAVAILABLE


def test_transient_error_is_retried(fake_agent) -> None:
    base_url, server = fake_agent
    server.mode = "flaky"

    extraction = _client(base_url, max_attempts=2).extract(SAMPLE_PDF)

    assert extraction.pages == 2
    assert server.requests == 2
