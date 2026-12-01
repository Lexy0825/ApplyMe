"""APP_ENV: preview is a public deploy, unknown values never boot silently."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.config import Settings


def test_preview_is_a_deployed_environment() -> None:
    preview = Settings(app_env="preview")

    assert preview.is_preview is True
    assert preview.is_deployed is True
    assert preview.is_local is False
    assert preview.is_production is False


def test_production_is_still_deployed() -> None:
    production = Settings(app_env="production")

    assert production.is_deployed is True
    assert production.is_preview is False


def test_local_is_not_deployed() -> None:
    local = Settings(app_env="local")

    assert local.is_deployed is False
    assert local.is_local is True


def test_an_unknown_environment_is_refused() -> None:
    with pytest.raises(ValidationError):
        Settings(app_env="prod-2")
