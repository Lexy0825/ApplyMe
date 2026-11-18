"""Entry point for Firebase Cloud Functions (2nd gen).

The public URL of an HTTP function is
``https://<region>-<project>.cloudfunctions.net/<function_name>`` and, in the
words of the Firebase docs, "the function name is added as a prefix to the URL
paths in the app you define". What the container actually receives is decided
before this code: `functions_framework` (the server Google runs for Python)
mounts the handler on both ``/`` and ``/<path:path>`` and forwards ``PATH_INFO``
untouched, while `firebase_functions.https_fn.on_request` does no path rewriting
either (both verified in the installed packages, see FIREBASE.md).

So the prefix may or may not survive, depending on the front door. Removing it
when it is there makes the same container answer both:

* ``…/server/health``   (call through cloudfunctions.net, prefix present)
* ``…/health``          (direct Cloud Run URL, no prefix)

The application routes never start with ``/server``, so stripping is unambiguous.

Locally the API still runs unchanged:

    uvicorn app.main:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import io
from typing import Any

from a2wsgi import ASGIMiddleware
from firebase_functions import https_fn
from firebase_functions.options import MemoryOption

from app.main import app as fastapi_app

FUNCTION_NAME = "server"
_FUNCTION_PREFIX = f"/{FUNCTION_NAME}"

_MAX_BUFFERED_BODY = 16 * 1024 * 1024  # safety cap for bodies of unknown length
_READ_CHUNK = 64 * 1024

# `ASGIMiddleware` wraps an ASGI app as a WSGI callable (the direction needed
# here) and also drives the ASGI lifespan, so startup hooks run once.
_wsgi = ASGIMiddleware(fastapi_app)


def _strip_function_prefix(environ: dict[str, Any]) -> dict[str, Any]:
    """Drop a leading ``/<function_name>`` from ``PATH_INFO``, if present."""
    path = environ.get("PATH_INFO") or ""
    if path == _FUNCTION_PREFIX:
        environ["PATH_INFO"] = "/"
    elif path.startswith(f"{_FUNCTION_PREFIX}/"):
        environ["PATH_INFO"] = path[len(_FUNCTION_PREFIX) :]
    return environ


def _body_is_streamed(environ: dict[str, Any]) -> bool:
    """True when the server terminates the body instead of declaring a length."""
    transfer_encoding = environ.get("HTTP_TRANSFER_ENCODING") or ""
    return "chunked" in transfer_encoding.lower() or "wsgi.input_terminated" in environ


def _read_stream_to_end(stream: Any) -> bytes:
    """Drain a stream of unknown length (chunked transfer), up to a safe cap."""
    chunks: list[bytes] = []
    remaining = _MAX_BUFFERED_BODY
    while remaining > 0:
        chunk = stream.read(min(_READ_CHUNK, remaining))
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _buffer_request_body(environ: dict[str, Any]) -> bytes:
    """Read the body once, publish its length, and make ``wsgi.input`` replayable.

    Two readers need the same bytes: ``ASGIMiddleware`` hands them to the ASGI
    app, and `functions_framework`'s ``after_request`` hook
    (`read_request`, which calls ``flask.request.get_data()``) reads them again
    *after* the view returned. Both size their read from ``CONTENT_LENGTH``:
    a2wsgi stops once it has consumed that many bytes, and werkzeug's
    ``LimitedStream`` raises ``ClientDisconnected`` when a read returns zero
    bytes before reaching it.

    That makes the raw stream unusable for the second reader — every POST with a
    body answered 500 with no body — and makes a chunked request, which has no
    ``CONTENT_LENGTH`` at all, reach the app empty. So the body is read here,
    ``CONTENT_LENGTH`` is set to what was actually read, and both readers get a
    fresh ``BytesIO``.
    """
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except (TypeError, ValueError):
        length = 0
    stream = environ.get("wsgi.input")

    if stream is None:
        body = b""
    elif length > 0:
        body = stream.read(length)
    elif _body_is_streamed(environ):
        body = _read_stream_to_end(stream)
    else:
        body = b""

    environ["CONTENT_LENGTH"] = str(len(body))
    environ["wsgi.input"] = io.BytesIO(body)
    return body


@https_fn.on_request(
    region="europe-west1",
    timeout_sec=300,
    memory=MemoryOption.MB_512,
    # Only the keys whose leak would expose user data or spend money live in
    # Secret Manager. Everything else comes from `backend/.env.<project>`
    # (git-ignored), loaded by the Firebase CLI at deploy time.
    secrets=[
        "SUPABASE_SERVICE_ROLE_KEY",
        "SUPABASE_JWT_SECRET",
        "GROQ_API_KEY",
    ],
)
def server(request: https_fn.Request) -> https_fn.Response:
    """Expose the whole FastAPI app through one HTTPS function."""
    environ = _strip_function_prefix(request.environ)
    body = _buffer_request_body(environ)
    response = https_fn.Response.from_app(_wsgi, environ, buffered=True)
    # `from_app` consumed the stream above: hand a fresh copy to
    # `functions_framework.read_request`, which reads the body once more before
    # the response is sent.
    environ["wsgi.input"] = io.BytesIO(body)
    return response
