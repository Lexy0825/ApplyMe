"""Provenance and cache-estimate models.

Every value produced by an agent or read from the estimate cache carries its
origin and confidence. Estimated values are never presented as facts verified
in the listing.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class Provenance(BaseModel):
    """Where a value comes from and how it was produced."""

    source: str = Field(description="e.g. 'listing:arbeitnow', 'llm:groq', 'user'.")
    method: str | None = Field(default=None, description="Extraction or estimation method.")
    url: str | None = None
    reference: str | None = Field(
        default=None, description="Page/section reference for CV-derived data."
    )
    collected_at: datetime | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    category: str | None = Field(
        default=None, description="Grouping label, e.g. 'technical' or 'soft' for skills."
    )


class EstimateValue(BaseModel):
    """A cached, explicitly estimated attribute (for example a salary range)."""

    attribute: str
    value_min: float | None = None
    value_max: float | None = None
    value_point: float | None = None
    currency: str | None = None
    period: str | None = Field(default=None, description="year | month | day | hour")
    provenance: Provenance
    confidence: float = Field(ge=0.0, le=1.0)
    method: str
    sample_size: int = 0
    collected_at: datetime
    expires_at: datetime
    is_estimate: bool = True
    is_expired: bool = False
    is_invalidated: bool = False


class SalaryFact(BaseModel):
    """A salary value stated by the listing itself (not an estimate)."""

    min: float | None = None
    max: float | None = None
    currency: str | None = None
    period: str | None = None
    is_estimate: bool = False
    raw: str | None = None


class AgentOutputEnvelope(BaseModel):
    """Metadata attached to every agent result."""

    agent: str
    provider: str
    model: str | None = None
    is_mock: bool = False
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    provenance: list[Provenance] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    extra: dict[str, Any] = Field(default_factory=dict)
