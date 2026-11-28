"""Find (and optionally remove) CV storage whose Auth user no longer exists.

A purge that fails half-way, or a user deleted from the Supabase dashboard,
can leave objects under ``{user_id}/`` in the ``cv-uploads`` bucket. This sweep
lists the top-level prefixes, asks Supabase Auth whether the user still exists,
and reports the orphans. It is a **dry run** unless ``--apply`` is passed.

    uv run --extra migrate python scripts/sweep_orphan_storage.py
    uv run --extra migrate python scripts/sweep_orphan_storage.py --apply

Needs SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (the service role is the only
credential that can list every prefix and query Auth admin).
"""

from __future__ import annotations

import argparse
import sys
import uuid
from typing import Any

from app.config import get_settings
from app.db.supabase import SupabaseGateway
from app.logging import configure_logging, get_logger

logger = get_logger("storage_sweep")


def _top_level_prefixes(storage: Any) -> list[str]:
    """Folder names directly under the bucket root (one per user id)."""
    entries = storage.list("", {"limit": 1000}) or []
    return [str(entry.get("name")) for entry in entries if entry.get("name")]


def _objects_under(storage: Any, prefix: str) -> list[str]:
    """Every object path under ``prefix``, walking nested folders."""
    paths: list[str] = []
    pending = [prefix]
    while pending:
        current = pending.pop()
        offset = 0
        while True:
            entries = storage.list(current, {"limit": 100, "offset": offset}) or []
            for entry in entries:
                name = str(entry.get("name") or "")
                if not name:
                    continue
                full = f"{current.rstrip('/')}/{name}"
                if entry.get("id") is None:
                    pending.append(full)
                else:
                    paths.append(full)
            if len(entries) < 100:
                break
            offset += 100
    return paths


def _user_exists(service: Any, user_id: str) -> bool:
    try:
        service.auth.admin.get_user_by_id(user_id)
        return True
    except Exception:  # noqa: BLE001 - "not found" is the normal orphan case
        return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="delete the orphan objects")
    parser.add_argument("--bucket", default="", help="override SUPABASE_STORAGE_BUCKET")
    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.log_level)
    if not settings.service_role_configured:
        print("SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY sono obbligatori.", file=sys.stderr)
        return 2

    service = SupabaseGateway(settings).service()
    bucket_name = args.bucket or settings.supabase_storage_bucket
    storage = service.storage.from_(bucket_name)

    orphans: dict[str, list[str]] = {}
    for prefix in _top_level_prefixes(storage):
        try:
            uuid.UUID(prefix)
        except ValueError:
            continue  # not a user folder: leave it to the humans
        if _user_exists(service, prefix):
            continue
        orphans[prefix] = _objects_under(storage, prefix)

    total = sum(len(paths) for paths in orphans.values())
    for prefix, paths in sorted(orphans.items()):
        print(f"{prefix}: {len(paths)} oggetto/i")
    print(f"Prefissi orfani: {len(orphans)} · oggetti: {total}")

    if not args.apply:
        print("Dry run: nessuna cancellazione. Rilancia con --apply per rimuovere.")
        return 0

    removed = 0
    for prefix, paths in orphans.items():
        for start in range(0, len(paths), 100):
            chunk = paths[start : start + 100]
            try:
                storage.remove(chunk)
                removed += len(chunk)
            except Exception as exc:  # noqa: BLE001 - keep going, report at the end
                logger.error(
                    "orphan_remove_failed",
                    extra={"prefix": prefix, "reason": exc.__class__.__name__},
                )
    print(f"Rimossi: {removed} oggetto/i")
    return 0 if removed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
