"""Common response models."""

from __future__ import annotations

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


# Pydantic generic models keep `Generic[T]` for the declared pydantic floor.
class Page(BaseModel, Generic[T]):  # noqa: UP046
    items: list[T] = Field(default_factory=list)
    next_cursor: str | None = None
    has_more: bool = False


class DeletedResponse(BaseModel):
    deleted: bool = True
    id: str | None = None


class HealthResponse(BaseModel):
    status: str = Field(description="ok | degraded")
    version: str
    environment: str
    mock_mode: bool
    dependencies: dict[str, bool]
    missing: list[str] = Field(default_factory=list)


class ConfigResponse(BaseModel):
    """Non-secret configuration surface for the frontend."""

    environment: str
    api_prefix: str
    supabase_configured: bool
    llm_provider: str
    llm_is_mock: bool
    pdf_agent_configured: bool
    enabled_sources: list[str]
    max_cv_bytes: int
