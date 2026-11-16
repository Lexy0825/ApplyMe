"""Supabase Storage helpers.

Uploads are not proxied through Python: the browser receives a short-lived
signed upload URL. The backend only downloads a file when it must be parsed, and
always inside the caller's own prefix.
"""

from __future__ import annotations

from typing import Any

from app.core import errors
from app.logging import get_logger

logger = get_logger("storage")


def user_prefix(user_id: str) -> str:
    return f"{user_id}/"


def object_path(user_id: str, document_id: str, filename: str) -> str:
    safe = (filename or "cv.pdf").replace("\\", "/").rsplit("/", 1)[-1]
    return f"{user_prefix(user_id)}{document_id}/{safe}"


def download_object(client: Any, bucket: str, path: str) -> bytes:
    try:
        payload = client.storage.from_(bucket).download(path)
    except Exception as exc:  # noqa: BLE001 - storage failure is an upstream error
        logger.warning("storage_download_failed", extra={"bucket": bucket})
        raise errors.ApiError(
            502, errors.UPSTREAM_ERROR, "Non è stato possibile leggere il file caricato."
        ) from exc
    return payload if isinstance(payload, bytes) else bytes(payload)


def remove_object(client: Any, bucket: str, path: str) -> bool:
    try:
        client.storage.from_(bucket).remove([path])
        return True
    except Exception:  # noqa: BLE001 - metadata deletion still matters
        logger.warning("storage_remove_failed", extra={"bucket": bucket})
        return False


def signed_download_url(client: Any, bucket: str, path: str, *, expires_in: int = 300) -> str:
    try:
        result = client.storage.from_(bucket).create_signed_url(path, expires_in)
    except Exception as exc:  # noqa: BLE001
        raise errors.ApiError(
            502, errors.UPSTREAM_ERROR, "Non è stato possibile firmare il link al file."
        ) from exc
    url = result.get("signedURL") or result.get("signedUrl") or ""
    if not url:
        raise errors.ApiError(502, errors.UPSTREAM_ERROR, "Storage ha restituito un link vuoto.")
    return url
