"""Supabase client factory.

Two clients exist on purpose:

* ``for_user`` carries the caller's access token, so PostgREST evaluates the
  Row Level Security policies for that user. Reads and writes of user data use
  this client only.
* ``service`` bypasses RLS and is reserved for orchestration writes, the
  background worker and maintenance, always with a ``user_id`` taken from a
  verified token (never from a request body).
"""

from __future__ import annotations

import threading
from typing import Any

from app.config import Settings
from app.core import errors
from app.logging import get_logger

logger = get_logger("supabase")


class SupabaseGateway:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._service: Any = None
        self._lock = threading.Lock()

    # --- capability checks ------------------------------------------------
    @property
    def configured(self) -> bool:
        return self._settings.supabase_configured

    @property
    def service_configured(self) -> bool:
        return self._settings.service_role_configured

    def _require_configured(self) -> None:
        if not self.configured:
            raise errors.supabase_not_configured()

    # --- clients ----------------------------------------------------------
    def service(self) -> Any:
        self._require_configured()
        if not self.service_configured:
            raise errors.service_role_required()
        if self._service is None:
            with self._lock:
                if self._service is None:
                    from supabase import create_client

                    self._service = create_client(
                        self._settings.supabase_url,
                        self._settings.supabase_service_role_key,
                    )
        return self._service

    def for_user(self, access_token: str) -> Any:
        self._require_configured()
        if not access_token:
            raise errors.unauthorized()
        from supabase import create_client

        client = create_client(self._settings.supabase_url, self._settings.supabase_anon_key)
        # Every subsequent PostgREST call runs with the user's JWT, so RLS applies.
        client.postgrest.auth(access_token)
        return client

    def sign_storage_url(self, path: str, *, expires_in: int = 300, download: bool = False) -> str:
        service = self.service()
        try:
            storage = service.storage.from_(self._settings.supabase_storage_bucket)
            result = storage.create_signed_url(path, expires_in, {"download": download})
        except Exception as exc:  # noqa: BLE001 - storage failures are upstream errors
            logger.warning("storage_sign_failed", extra={"path_prefix": path.split("/")[0]})
            raise errors.ApiError(
                502, errors.UPSTREAM_ERROR, "Could not sign a storage URL."
            ) from exc
        signed = result.get("signedURL") or result.get("signedUrl") or ""
        if not signed:
            raise errors.ApiError(502, errors.UPSTREAM_ERROR, "Storage returned no signed URL.")
        return signed
