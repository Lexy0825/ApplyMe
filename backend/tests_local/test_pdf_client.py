"""PDF Agent client: success, rejection, unavailability, timeout, error mapping."""

from __future__ import annotations

import httpx
import pytest
from helpers import install_fake_httpx, json_response

from app.core import errors
from app.pdf_agent import (
    PdfAgentClient,
    PdfAgentNotConfigured,
    PdfAgentRejected,
    PdfAgentUnavailable,
    to_api_error,
)

PDF_BYTES = b"%PDF-1.7\n% local test document\n"


def build(monkeypatch, handler, *, max_attempts: int = 3, timeout: float = 12.0, **kwargs):
    monkeypatch.setattr("time.sleep", lambda *_args, **_kwargs: None)
    calls = install_fake_httpx(monkeypatch, handler)
    client = PdfAgentClient(
        base_url=kwargs.pop("base_url", "http://pdf.local"),
        token="pdf-token",
        timeout=timeout,
        max_attempts=max_attempts,
        **kwargs,
    )
    return client, calls


def test_health_returns_the_service_payload(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/health"
        return json_response({"status": "ok", "version": "0.1.0", "ocr": True})

    client, _ = build(monkeypatch, handler)

    assert client.health()["status"] == "ok"


def test_extract_returns_the_normalised_document(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/extract"
        assert request.headers["authorization"] == "Bearer pdf-token"
        assert request.headers["x-request-id"]
        return json_response(
            {
                "document": {"fullName": "Giulia Ferrari"},
                "provenance": [{"field": "fullName", "page": 1}],
                "warnings": ["OCR low confidence"],
                "pages": 2,
                "ocr_used": True,
            }
        )

    client, calls = build(monkeypatch, handler)

    extraction = client.extract(PDF_BYTES, filename="../../etc/passwd", request_id="req-9")

    assert extraction.document == {"fullName": "Giulia Ferrari"}
    assert extraction.pages == 2
    assert extraction.ocr_used is True
    assert extraction.warnings == ["OCR low confidence"]
    assert extraction.is_scanned is True
    assert calls[-1]["timeout"] == 12.0


def test_render_returns_pdf_bytes(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/render"
        return httpx.Response(200, content=PDF_BYTES, headers={"Content-Type": "application/pdf"})

    client, _ = build(monkeypatch, handler)

    assert client.render({"kind": "cover_letter", "text": "Ciao"}).startswith(b"%PDF-")


def test_rejected_request_keeps_the_service_message(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return json_response({"error": {"message": "File troppo grande."}}, status_code=413)

    client, _ = build(monkeypatch, handler)

    with pytest.raises(PdfAgentRejected) as info:
        client.extract(PDF_BYTES)

    assert "File troppo grande." in str(info.value)


def test_server_error_is_retried_then_reported_as_unavailable(monkeypatch):
    attempts: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(1)
        return httpx.Response(503, content=b"down")

    client, _ = build(monkeypatch, handler, max_attempts=3)

    with pytest.raises(PdfAgentUnavailable) as info:
        client.extract(PDF_BYTES)

    assert info.value.transient is True
    assert len(attempts) == 3


def test_timeout_is_retried_and_reported(monkeypatch):
    attempts: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        attempts.append(1)
        raise httpx.TimeoutException("slow agent", request=request)

    client, _ = build(monkeypatch, handler, max_attempts=2)

    with pytest.raises(PdfAgentUnavailable) as info:
        client.extract(PDF_BYTES)

    assert info.value.transient is True
    assert len(attempts) == 2


def test_unconfigured_client_fails_closed(monkeypatch):
    client, _ = build(monkeypatch, lambda request: json_response({}), base_url="")

    with pytest.raises(PdfAgentNotConfigured):
        client.extract(PDF_BYTES)
    with pytest.raises(PdfAgentNotConfigured):
        client.render({"text": "x"})
    with pytest.raises(PdfAgentNotConfigured):
        client.health()


@pytest.mark.parametrize(
    ("payload", "max_bytes"),
    [
        (b"", 1024),
        (b"not a pdf", 1024),
        (PDF_BYTES + b"x" * 4096, 1024),
    ],
)
def test_invalid_documents_are_rejected_before_any_request(monkeypatch, payload, max_bytes):
    def handler(request: httpx.Request) -> httpx.Response:  # pragma: no cover - must not run
        raise AssertionError("no request should be sent for an invalid document")

    client, _ = build(monkeypatch, handler, max_bytes=max_bytes)

    with pytest.raises(PdfAgentRejected):
        client.extract(payload)


def test_non_pdf_render_payload_is_unavailable(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"<html>not a pdf</html>")

    client, _ = build(monkeypatch, handler)

    with pytest.raises(PdfAgentUnavailable):
        client.render({"text": "x"})


def test_errors_map_to_stable_api_envelopes():
    not_configured = to_api_error(PdfAgentNotConfigured("no url"))
    assert (not_configured.status_code, not_configured.code) == (
        503,
        errors.PDF_AGENT_NOT_CONFIGURED,
    )

    rejected = to_api_error(PdfAgentRejected("not a pdf"))
    assert (rejected.status_code, rejected.code) == (422, errors.VALIDATION_ERROR)
    assert rejected.details == {"service": "pdf_agent"}

    unavailable = to_api_error(PdfAgentUnavailable("down"))
    assert (unavailable.status_code, unavailable.code) == (502, errors.PDF_AGENT_UNAVAILABLE)
