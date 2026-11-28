"""Security response headers for the JSON APIs."""

from __future__ import annotations

from typing import Any

_BASE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}

# The interactive docs load assets from a CDN; keep their CSP permissive enough
# to work while the JSON API itself stays locked down.
_DOCS_PATHS = ("/docs", "/redoc", "/business/docs")


def apply_security_headers(
    response: Any, settings: Any, *, path: str = ""
) -> None:
    # API answers carry per-user data (usage, applications, exports): a shared
    # cache or the browser's back-forward cache must not serve them to someone
    # else.
    if path.startswith(("/v1", "/api")):
        response.headers.setdefault("Cache-Control", "no-store")
    for name, value in _BASE_HEADERS.items():
        response.headers.setdefault(name, value)
    if not any(path.endswith(suffix) for suffix in _DOCS_PATHS):
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
    if getattr(settings, "is_production", False):
        response.headers.setdefault(
            "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
        )
