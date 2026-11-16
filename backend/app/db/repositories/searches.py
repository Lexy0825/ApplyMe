"""Saved search persistence."""

from __future__ import annotations

from typing import Any

from app.core.time import to_iso, utcnow
from app.db.repositories.base import Repository
from app.models.jobs import JobSearchFilters

SEARCH_COLUMNS = (
    "id,name,keywords,location,remote,filters,sources,last_run_at,created_at,updated_at"
)


class SearchRepository(Repository):
    table = "searches"

    def from_filters(self, filters: JobSearchFilters, *, name: str | None = None) -> dict[str, Any]:
        payload = {
            "name": name,
            "keywords": filters.keywords,
            "location": filters.location,
            "remote": filters.remote,
            "filters": filters.model_dump(mode="json", exclude_none=True),
            "sources": filters.sources,
        }
        return self.create(payload)

    def touch(self, search_id: str) -> None:
        self.update(search_id, {"last_run_at": to_iso(utcnow())})
