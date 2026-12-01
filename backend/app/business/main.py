"""Deprecated entrypoint, kept so single-process deployments do not break.

The business portal no longer runs as its own application: ``app.main:app``
mounts the ``/business/v1`` router in the same process, which is what the
three-service Vercel layout expects. This module stays importable because the
local test-suite and the old start commands use it.

Prefer ``uvicorn app.main:app``.
"""

from __future__ import annotations

from fastapi import FastAPI

from app.config import Settings
from app.main import create_app


def create_business_app(settings: Settings | None = None) -> FastAPI:
    """Return the merged application; kept for backwards compatibility."""
    return create_app(settings)


app = create_business_app()
