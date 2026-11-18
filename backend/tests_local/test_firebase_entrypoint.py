"""The Cloud Functions URL layout must reach the FastAPI routes.

In production the frontend calls
``https://<region>-<project>.cloudfunctions.net/server/<fastapi path>``: the
function name is part of the public path. `functions_framework` forwards
``PATH_INFO`` unchanged, so the entrypoint strips the ``/server`` prefix when it
arrives. These tests exercise exactly that shape through the real WSGI adapter.

The deploy-only SDK is optional for the rest of the suite, so the module is
skipped when `uv run` is used without `--extra deploy`.
"""

from __future__ import annotations

import io
from typing import Any

import pytest

pytest.importorskip("firebase_functions")
pytest.importorskip("a2wsgi")

from firebase_functions import https_fn  # noqa: E402
from werkzeug.test import EnvironBuilder  # noqa: E402

import main as entrypoint  # noqa: E402

BASE_URL = "https://europe-west1-applyme-demo.cloudfunctions.net"


def _call(path: str, method: str = "GET") -> https_fn.Response:
    """Build a request the way the Cloud Functions front end would."""
    environ = EnvironBuilder(path=path, method=method, base_url=BASE_URL).get_environ()
    assert environ["PATH_INFO"] == path
    return entrypoint.server(https_fn.Request(environ))


def _post_environ(
    path: str, body: bytes, *, chunked: bool = False
) -> dict[str, Any]:
    """A JSON POST environ; ``chunked`` drops the length, as a real chunked request does."""
    environ = EnvironBuilder(
        path=path,
        method="POST",
        data=body,
        content_type="application/json",
        base_url=BASE_URL,
    ).get_environ()
    if chunked:
        environ.pop("CONTENT_LENGTH", None)
        environ["HTTP_TRANSFER_ENCODING"] = "chunked"
        environ["wsgi.input_terminated"] = True
        environ["wsgi.input"] = io.BytesIO(body)
    return environ


def _missing_fields(response: https_fn.Response) -> set[str]:
    """Body fields the app reported as missing in its validation error."""
    fields = response.get_json()["error"]["details"]["fields"]
    return {
        field["loc"].split(".", 1)[1]
        for field in fields
        if field["loc"].startswith("body.")
    }


@pytest.mark.parametrize("prefix", [f"/{entrypoint.FUNCTION_NAME}", ""])
def test_health_is_reachable_with_and_without_the_function_prefix(prefix: str) -> None:
    response = _call(f"{prefix}/health")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["status"] in {"ok", "degraded"}
    assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_public_v1_route_answers_under_the_function_prefix() -> None:
    response = _call(f"/{entrypoint.FUNCTION_NAME}/v1/auth/captcha")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["token"] and payload["question"]


def test_root_answers_under_the_function_prefix() -> None:
    response = _call(f"/{entrypoint.FUNCTION_NAME}/")

    assert response.status_code == 200
    assert response.get_json()["name"] == "ApplyMe API"


def test_unknown_route_stays_a_json_404_under_the_function_prefix() -> None:
    response = _call(f"/{entrypoint.FUNCTION_NAME}/v1/does-not-exist")

    assert response.status_code == 404
    payload = response.get_json()
    assert payload["error"]["code"] == "not_found"


def test_request_body_is_replayable_for_the_framework_hook() -> None:
    """`functions_framework.read_request` re-reads the body after the view.

    Without buffering, that second read hits the already-exhausted WSGI stream
    and werkzeug raises ClientDisconnected, so every POST with a body answered
    500 with no body.
    """
    body = b'{"email":"candidato@applyme.it","password":"segreto"}'
    environ = _post_environ(f"/{entrypoint.FUNCTION_NAME}/v1/does-not-exist", body)

    response = entrypoint.server(https_fn.Request(environ))

    assert response.status_code == 404  # the route, not a stream failure
    # Simulate the framework hook: read the whole body once more.
    assert environ["wsgi.input"].read(int(environ["CONTENT_LENGTH"])) == body


def test_chunked_body_without_content_length_reaches_the_app() -> None:
    """A chunked POST has no CONTENT_LENGTH; it must not arrive as an empty body."""
    body = b'{"email":"candidato@applyme.it"}'
    environ = _post_environ(
        f"/{entrypoint.FUNCTION_NAME}/v1/auth/signup", body, chunked=True
    )

    response = entrypoint.server(https_fn.Request(environ))

    assert response.status_code == 422
    # Only a body that actually arrived can reveal which fields are missing.
    assert {"password", "full_name", "captcha_token"} <= _missing_fields(response)
    assert environ["CONTENT_LENGTH"] == str(len(body))
    assert environ["wsgi.input"].read(int(environ["CONTENT_LENGTH"])) == body


def test_prefix_is_only_stripped_once_at_the_start() -> None:
    # `/server/v1/server` must keep the second segment: it is a real path part.
    assert (
        entrypoint._strip_function_prefix({"PATH_INFO": "/server/v1/server"})["PATH_INFO"]
        == "/v1/server"
    )
    # A different first segment is left alone.
    assert (
        entrypoint._strip_function_prefix({"PATH_INFO": "/serverless"})["PATH_INFO"]
        == "/serverless"
    )
    # The bare function URL becomes the root.
    assert (
        entrypoint._strip_function_prefix({"PATH_INFO": "/server"})["PATH_INFO"] == "/"
    )
