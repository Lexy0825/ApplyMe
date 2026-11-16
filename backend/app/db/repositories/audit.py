"""Minimal audit trail.

Only identifiers and decisions are stored: never CV text, e-mail addresses or
agent payloads.
"""

from __future__ import annotations

from typing import Any

from app.db.repositories.base import Repository


class AuditRepository(Repository):
    table = "audit_log"

    def record(
        self,
        *,
        actor: str,
        action: str,
        entity_type: str,
        entity_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        # Audit failures must never break the user request.
        try:
            self.create(
                {
                    "actor": actor,
                    "action": action,
                    "entity_type": entity_type,
                    "entity_id": entity_id,
                    "metadata": metadata or {},
                }
            )
        except Exception:  # noqa: BLE001
            from app.logging import get_logger

            get_logger("audit").warning(
                "audit_write_failed", extra={"action": action, "entity_type": entity_type}
            )
