"""CV documents and versions.

Uploads go browser → Supabase Storage directly with a short-lived signed ticket;
the backend never proxies file bytes for uploads. Parsing is delegated to the
isolated PDF Agent service, which returns a normalised structure. Versions are
append-only and a new version is always created for a tailored CV.
"""

from __future__ import annotations

import hashlib
import re
from typing import Annotated, Any, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, Response, status

from app.api.deps import (
    execute_started_run,
    orchestrator,
    require_user,
    service_client,
    settings_dep,
    user_client,
    user_rate_limit,
)
from app.api.routes_profiles import ProfileExtractionResponse, extraction_response
from app.api.serializers import cv_document_out, cv_version_out
from app.core import errors
from app.core.idempotency import run_idempotent
from app.core.time import to_iso, utcnow
from app.db.repositories.cv import VERSION_COLUMNS, CvDocumentRepository, CvVersionRepository
from app.models.cv import (
    CvDocumentCreate,
    CvDocumentOut,
    CvUploadRequest,
    CvUploadTicket,
    CvVersionCreate,
    CvVersionOut,
)
from app.models.enums import RunKind
from app.orchestration.runner import Orchestrator

router = APIRouter(prefix="/cv", tags=["cv"])

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._ -]")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_PDF_PREFIX = b"%PDF-"

# Testo minimo richiesto dall'agente profiling (vedi app/agents/profiling.py).
_MIN_PROFILE_TEXT = 20


def _safe_name(filename: str) -> str:
    name = (filename or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    cleaned = _SAFE_NAME.sub("", name)[:120].strip(". ") or "cv.pdf"
    return cleaned if cleaned.lower().endswith(".pdf") else f"{cleaned}.pdf"


def _bucket(settings: Any) -> str:
    return settings.supabase_storage_bucket


def _validated_pdf(pdf_bytes: Any, settings: Any) -> bytes:
    """Reject bytes that are too large or do not carry a PDF signature."""
    if not isinstance(pdf_bytes, (bytes, bytearray)):
        raise errors.bad_request("Il file non è leggibile.", code="invalid_pdf")
    data = bytes(pdf_bytes)
    if not data or not data.startswith(_PDF_PREFIX):
        raise errors.bad_request(
            "Il file non è un PDF valido (firma %PDF- mancante).",
            code="invalid_pdf",
        )
    if len(data) > settings.max_cv_bytes:
        raise errors.bad_request(
            f"Il file supera il limite di {settings.max_cv_bytes} byte.",
            code="invalid_pdf",
        )
    return data


def _cv_quota_error(
    settings: Any, *, count: int, stored_bytes: int, extra_bytes: int
) -> errors.ApiError:
    """The per-user document quota, enforced by the backend, not only the UI."""
    return errors.conflict(
        (
            f"Hai raggiunto il limite di {settings.max_cv_documents} CV attivi "
            f"o di {settings.max_cv_storage_bytes // (1024 * 1024)} MB. "
            "Elimina un CV prima di caricarne un altro."
        ),
        code="cv_quota_reached",
        details={
            "kind": "cv_documents",
            "max_documents": settings.max_cv_documents,
            "documents": count,
            "max_bytes": settings.max_cv_storage_bytes,
            "bytes": stored_bytes + max(0, extra_bytes),
        },
    )


def _duplicate_error(document_id: str | None) -> errors.ApiError:
    details = {"document_id": document_id} if document_id else None
    return errors.conflict(
        "Questo CV è già stato caricato: apri la versione esistente oppure scegli "
        "un file diverso.",
        code="cv_duplicate",
        details=details,
    )


def _content_text(content: Any) -> str:
    """Plain text of a parsed CV, rebuilt from sections when `text` is absent."""
    if not isinstance(content, dict):
        return ""
    text = content.get("text")
    if isinstance(text, str) and text.strip():
        return text.strip()

    lines: list[str] = []
    basics = content.get("basics")
    if isinstance(basics, dict):
        for key in ("name", "headline", "email", "phone", "location", "summary"):
            value = basics.get(key)
            if isinstance(value, str) and value.strip():
                lines.append(value.strip())
    for section in ("work", "education", "skills", "projects", "certifications", "languages"):
        items = content.get(section)
        if not isinstance(items, list):
            continue
        for item in items:
            if isinstance(item, str):
                lines.append(item.strip())
            elif isinstance(item, dict):
                lines.extend(
                    str(value).strip()
                    for value in item.values()
                    if isinstance(value, (str, int, float)) and str(value).strip()
                )
    return "\n".join(line for line in lines if line)


@router.post(
    "/upload-url",
    response_model=CvUploadTicket,
    status_code=status.HTTP_201_CREATED,
    summary="Signed upload ticket for a new CV file",
)
def create_upload_ticket(
    payload: CvUploadRequest,
    user: Annotated[Any, Depends(require_user)],
    service: Annotated[Any, Depends(service_client)],
    settings: Annotated[Any, Depends(settings_dep)],
    _rate: Annotated[None, Depends(user_rate_limit("upload"))],
) -> CvUploadTicket:
    if payload.byte_size > settings.max_cv_bytes:
        raise errors.bad_request(
            f"Il file supera il limite di {settings.max_cv_bytes} byte."
        )
    if payload.mime_type not in {"application/pdf"}:
        raise errors.bad_request("Solo PDF sono accettati come CV.")

    stats = CvDocumentRepository(service, str(user.user_id)).active_stats()
    if stats["count"] >= settings.max_cv_documents or (
        stats["bytes"] + payload.byte_size > settings.max_cv_storage_bytes
    ):
        raise _cv_quota_error(
            settings,
            count=stats["count"],
            stored_bytes=stats["bytes"],
            extra_bytes=payload.byte_size,
        )

    document_id = uuid4()
    bucket = _bucket(settings)
    path = f"{user.user_id}/{document_id}/{_safe_name(payload.filename)}"
    expires_in = 300
    storage = service.storage.from_(bucket)
    try:
        ticket = storage.create_signed_upload_url(path)
    except Exception as exc:  # noqa: BLE001 - storage unavailable
        raise errors.ApiError(
            502, errors.UPSTREAM_ERROR, "Non è stato possibile preparare l'upload."
        ) from exc

    return CvUploadTicket(
        document_id=document_id,
        bucket=bucket,
        path=path,
        token=ticket.get("token") or ticket.get("signedToken"),
        signed_url=ticket.get("signedURL") or ticket.get("signedUrl"),
        expires_in=expires_in,
    )


@router.post(
    "/documents",
    response_model=CvDocumentOut,
    status_code=status.HTTP_201_CREATED,
    summary="Register an uploaded CV file",
)
def create_document(
    payload: CvDocumentCreate,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    service: Annotated[Any, Depends(service_client)],
    settings: Annotated[Any, Depends(settings_dep)],
    _rate: Annotated[None, Depends(user_rate_limit("upload"))],
) -> CvDocumentOut:
    from app.integrations.storage import remove_object

    if not payload.storage_path.startswith(f"{user.user_id}/"):
        raise errors.forbidden("The storage path must belong to the current user.")
    if payload.byte_size <= 0:
        raise errors.bad_request("Il file è vuoto.")
    if payload.byte_size > settings.max_cv_bytes:
        raise errors.bad_request(
            f"Il file supera il limite di {settings.max_cv_bytes} byte.",
            code="invalid_pdf",
        )
    if payload.mime_type != "application/pdf":
        raise errors.bad_request("Solo PDF sono accettati come CV.", code="invalid_pdf")
    if not _SHA256.fullmatch(payload.sha256.lower()):
        raise errors.bad_request("L'impronta del PDF non è valida.", code="invalid_pdf")

    repo = CvDocumentRepository(client, str(user.user_id))
    stats = repo.active_stats()
    if stats["count"] >= settings.max_cv_documents or (
        stats["bytes"] + payload.byte_size > settings.max_cv_storage_bytes
    ):
        # The browser already pushed the bytes: a rejected registration must
        # not leave the file behind.
        remove_object(service, _bucket(settings), payload.storage_path)
        raise _cv_quota_error(
            settings,
            count=stats["count"],
            stored_bytes=stats["bytes"],
            extra_bytes=payload.byte_size,
        )

    duplicate = repo.find_by_sha(payload.sha256)
    if duplicate:
        # Il browser ha già caricato i byte per questo tentativo: senza questa
        # pulizia resterebbe un oggetto orfano nello Storage.
        remove_object(service, _bucket(settings), payload.storage_path)
        raise _duplicate_error(duplicate["id"])

    try:
        row = repo.create(
            {
                "title": payload.title,
                "storage_path": payload.storage_path,
                "mime_type": payload.mime_type,
                "byte_size": payload.byte_size,
                "sha256": payload.sha256,
                "original_filename": _safe_name(payload.original_filename),
                "status": "active",
            }
        )
    except errors.ApiError as exc:
        # Corsa fra due registrazioni identiche: il vincolo unico vince, ma
        # l'oggetto caricato va comunque rimosso.
        if exc.status_code != 409:
            raise
        remove_object(service, _bucket(settings), payload.storage_path)
        raise _duplicate_error(None) from exc
    return cv_document_out(row)


@router.get("/documents", response_model=list[CvDocumentOut], summary="My CV documents")
def list_documents(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> list[CvDocumentOut]:
    rows = CvDocumentRepository(client, str(user.user_id)).list_documents()
    return [cv_document_out(row) for row in rows]


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a CV document (soft delete + file removal)",
)
def delete_document(
    document_id: str,
    user: Annotated[Any, Depends(require_user)],
    service: Annotated[Any, Depends(service_client)],
    settings: Annotated[Any, Depends(settings_dep)],
) -> None:
    from app.integrations.storage import remove_object

    repo = CvDocumentRepository(service, str(user.user_id))
    row = repo.require(document_id)
    repo.soft_delete(document_id)
    remove_object(service, _bucket(settings), row["storage_path"])


@router.get(
    "/documents/{document_id}/versions",
    response_model=list[CvVersionOut],
    summary="Versions of one document",
)
def list_document_versions(
    document_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> list[CvVersionOut]:
    rows = CvVersionRepository(client, str(user.user_id)).list_for_document(document_id)
    return [cv_version_out(row) for row in rows]


@router.get("/versions", response_model=list[CvVersionOut], summary="All my CV versions")
def list_versions(
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    limit: int = 50,
) -> list[CvVersionOut]:
    rows = CvVersionRepository(client, str(user.user_id)).list(
        columns=VERSION_COLUMNS, limit=min(limit, 100)
    )
    return [cv_version_out(row) for row in rows]


@router.get("/versions/{version_id}", response_model=CvVersionOut, summary="One CV version")
def get_version(
    version_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> CvVersionOut:
    row = CvVersionRepository(client, str(user.user_id)).require(
        version_id, columns=VERSION_COLUMNS
    )
    return cv_version_out(row)


@router.post(
    "/versions/{version_id}/profile",
    response_model=ProfileExtractionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Extract the profile from a parsed CV version (A2A2U run)",
)
def extract_profile_from_version(
    version_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(service_client)],
    run_orchestrator: Annotated[Orchestrator, Depends(orchestrator)],
    settings: Annotated[Any, Depends(settings_dep)],
    _rate: Annotated[None, Depends(user_rate_limit("llm"))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> ProfileExtractionResponse:
    """First-run onboarding: the CV text stays server-side, the browser only
    sends the version it just parsed."""
    version = CvVersionRepository(client, str(user.user_id)).require(
        version_id, columns=VERSION_COLUMNS
    )
    cv_text = _content_text(version.get("content"))
    if len(cv_text) < _MIN_PROFILE_TEXT:
        raise errors.bad_request(
            "Il CV non contiene testo estraibile. Carica un PDF con testo "
            "selezionabile oppure una versione con OCR attivo.",
            code="insufficient_cv_text",
        )

    content = version.get("content") or {}
    run = run_orchestrator.start(
        kind=RunKind.PROFILE,
        intent={
            # The agent reads the CV document itself (the original file's
            # structured extraction), not a text-only profile.
            "cv_text": cv_text,
            "cv_document": content if isinstance(content, dict) else {},
            "links": {},
            "locale": "it",
            "cv_version_id": version_id,
        },
        idempotency_key=idempotency_key,
    )
    final = execute_started_run(run_orchestrator, run, settings)
    return extraction_response(run_orchestrator, client, str(user.user_id), final)


@router.post(
    "/documents/{document_id}/versions",
    response_model=CvVersionOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a draft version manually",
)
def create_version(
    document_id: str,
    payload: CvVersionCreate,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    service: Annotated[Any, Depends(service_client)],
    settings: Annotated[Any, Depends(settings_dep)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> CvVersionOut:
    def _create() -> dict[str, Any]:
        document = CvDocumentRepository(client, str(user.user_id)).require(document_id)
        if document.get("status") != "active":
            raise errors.conflict("Il documento è stato eliminato.")
        repo = CvVersionRepository(client, str(user.user_id))
        row = repo.create_version(
            {
                "document_id": document_id,
                "version_no": repo.next_version_no(document_id),
                "content": payload.content,
                "status": payload.status,
                "change_summary": payload.change_summary,
                "job_id": str(payload.job_id) if payload.job_id else None,
                "provenance": {"source": "user"},
            }
        )
        return cv_version_out(row).model_dump(mode="json")

    body, _replayed = run_idempotent(
        client=service,
        user_id=str(user.user_id),
        key=idempotency_key,
        endpoint="POST /v1/cv/documents/{document_id}/versions",
        payload={"document_id": document_id, "version": payload.model_dump(mode="json")},
        action=_create,
        ttl_hours=settings.idempotency_ttl_hours,
    )
    return CvVersionOut.model_validate(body)


@router.get(
    "/versions/{version_id}/photo",
    summary="Profile photo extracted from the original CV file",
)
def version_photo(
    version_id: str,
    user: Annotated[Any, Depends(require_user)],
    service: Annotated[Any, Depends(service_client)],
    settings: Annotated[Any, Depends(settings_dep)],
) -> dict[str, Any]:
    """Optional photo for versions parsed before photo extraction existed.

    The photo is never required for a CV: a missing face, a text-only PDF or an
    unavailable PDF Agent all answer ``{"photo": null}``.
    """
    from app.integrations.storage import download_object
    from app.pdf_agent import PdfAgentError, get_pdf_agent_client

    version = CvVersionRepository(service, str(user.user_id)).require(
        version_id, columns="id,document_id,content"
    )
    basics = (version.get("content") or {}).get("basics") or {}
    if isinstance(basics.get("photo"), str):
        return {"photo": basics["photo"]}

    try:
        document = CvDocumentRepository(service, str(user.user_id)).require(
            str(version["document_id"])
        )
        pdf_bytes = download_object(service, _bucket(settings), document["storage_path"])
        pdf_bytes = _validated_pdf(pdf_bytes, settings)
    except Exception:  # noqa: BLE001 - the photo is optional
        return {"photo": None}

    try:
        photo = get_pdf_agent_client().photo(
            pdf_bytes, filename=document.get("original_filename") or "cv.pdf"
        )
    except PdfAgentError:
        # The CV Agent uses OpenCV/YuNet; the local reader only reads text.
        # Versions parsed before this fallback (or when the Agent is down)
        # still get a photo from the embedded image on page 1.
        from app.cv_local import extract_photo_local

        photo = extract_photo_local(pdf_bytes)
    return {"photo": photo}


@router.post(
    "/versions/{version_id}/approve",
    response_model=CvVersionOut,
    summary="Approve a CV version (required before a cover letter)",
)
def approve_version(
    version_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> CvVersionOut:
    row = CvVersionRepository(client, str(user.user_id)).approve(version_id)
    return cv_version_out(row)


@router.delete(
    "/versions/{version_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a CV version",
)
def delete_version(
    version_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
) -> None:
    repo = CvVersionRepository(client, str(user.user_id))
    if not repo.get(version_id, columns="id"):
        raise errors.not_found("cv_version", version_id)
    if not repo.delete(version_id):
        raise errors.not_found("cv_version", version_id)


@router.post(
    "/documents/{document_id}/parse",
    response_model=CvVersionOut,
    status_code=status.HTTP_201_CREATED,
    summary="Parse a stored PDF through the PDF Agent and create a draft version",
)
def parse_document(
    document_id: str,
    user: Annotated[Any, Depends(require_user)],
    service: Annotated[Any, Depends(service_client)],
    settings: Annotated[Any, Depends(settings_dep)],
    _rate: Annotated[None, Depends(user_rate_limit("llm"))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> CvVersionOut:
    from app.cv_local import LocalPdfError, extract_cv_local
    from app.integrations.storage import download_object
    from app.pdf_agent import PdfAgentError, get_pdf_agent_client, to_api_error

    def _parse() -> dict[str, Any]:
        document = CvDocumentRepository(service, str(user.user_id)).require(document_id)
        pdf_bytes = _validated_pdf(
            download_object(service, _bucket(settings), document["storage_path"]),
            settings,
        )

        client = get_pdf_agent_client()
        reader = "pdf_agent"
        try:
            extraction = client.extract(
                pdf_bytes,
                filename=document.get("original_filename") or "cv.pdf",
            )
        except PdfAgentError as exc:
            # Il servizio PDF è la strada principale; se non risponde il CV si
            # legge comunque qui, con le stesse euristiche e senza OCR.
            try:
                extraction = extract_cv_local(pdf_bytes)
            except LocalPdfError:
                raise to_api_error(exc) from exc
            reader = extraction.reader

        warnings = list(extraction.warnings)
        if reader != "pdf_agent":
            warnings.append(
                "CV letto dal lettore interno: il servizio PDF non era raggiungibile."
            )

        repo = CvVersionRepository(service, str(user.user_id))
        row = repo.create_version(
            {
                "document_id": document_id,
                "version_no": repo.next_version_no(document_id),
                "content": extraction.document,
                "status": "draft",
                "change_summary": "Estrazione dal PDF originale",
                "provenance": {
                    "source": reader,
                    "pages": extraction.pages,
                    "ocr_used": extraction.ocr_used,
                    "warnings": warnings,
                    "references": extraction.provenance[:50],
                    "sha256": hashlib.sha256(pdf_bytes).hexdigest(),
                    "parsed_at": to_iso(utcnow()),
                },
            }
        )
        return cv_version_out(row).model_dump(mode="json")

    body, _replayed = run_idempotent(
        client=service,
        user_id=str(user.user_id),
        key=idempotency_key,
        endpoint="POST /v1/cv/documents/{document_id}/parse",
        payload={"document_id": document_id},
        action=_parse,
        ttl_hours=settings.idempotency_ttl_hours,
    )
    return CvVersionOut.model_validate(body)


@router.post(
    "/versions/{version_id}/render",
    summary="Render a CV version to PDF through the PDF Agent",
    responses={200: {"content": {"application/pdf": {}}}},
)
def render_version(
    version_id: str,
    user: Annotated[Any, Depends(require_user)],
    client: Annotated[Any, Depends(user_client)],
    template: Literal["classic", "modern", "compact"] = "modern",
) -> Response:
    """Rende una versione del CV in PDF: sempre un documento nuovo, mai un sovrascrittura."""
    from app.pdf_agent import PdfAgentError, to_api_error
    from app.pdf_local import LocalRenderError, render_pdf_with_fallback
    from app.pdf_local import to_api_error as render_error

    row = CvVersionRepository(client, str(user.user_id)).get(version_id, columns=VERSION_COLUMNS)
    if not row:
        raise errors.not_found("cv_version", version_id)
    content = row.get("content") or {}
    if not content:
        raise errors.conflict("La versione del CV è vuota: non c'è nulla da rendere.")

    try:
        pdf_bytes, _reader = render_pdf_with_fallback(content, template=template)
    except PdfAgentError as exc:
        raise to_api_error(exc) from exc
    except LocalRenderError as exc:
        raise render_error(exc) from exc
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        # The UI says when the internal renderer replaced the PDF service.
        headers={"X-ApplyMe-Pdf-Source": _reader},
    )
