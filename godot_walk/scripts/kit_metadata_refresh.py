"""Refresh a stale authored kit draft by superseding it (#309, #292 gap 6).

A kit module has no source ledger and no `refresh-module-metadata` room. This
stage is the kit equivalent: it derives the module from the library index in
use, writes a versioned draft at a new path, keeps the old draft bytes, and
appends one `module_metadata_derived` record to the kit metadata ledger. It
refuses a content change that the catalog change does not explain. The operator
accepts the refreshed draft with the existing `accept-kit` step.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from deterministic_json import (
    ROOT,
    canonical_bytes,
    plan_write,
    repo_relative,
    sha256_bytes,
    sha256_file,
    write_new,
)
from kit_metadata_ledger import (
    EVENT_DERIVED,
    append_kit_event,
    load_kit_events,
    newest_event,
)
from library_index import load_json, load_verified_index, resolve_pointer
from module_metadata_diff import content_changes
from module_metadata_refresh import require_explained, require_reproducible
from module_poetics import derive_record, load_index_context
from module_poetics_paths import draft_path, versioned_draft_path
from source_ingestion_policy import WorkflowGateError


def _indexed_entry(index: dict[str, Any], module_id: str) -> dict[str, Any]:
    entries = [entry for entry in index["modules"] if entry["module_id"] == module_id]
    if len(entries) != 1:
        raise WorkflowGateError(f"Unknown module in index: {module_id}")
    entry = entries[0]
    if entry["source_id"] is not None:
        raise WorkflowGateError(
            f"{module_id} has a source video; use refresh-module-metadata for its source room"
        )
    return entry


def _logged_draft(
    events: list[dict[str, Any]], entry: dict[str, Any], root: Path
) -> dict[str, Any]:
    """The newest logged kit draft, or the fixed first draft when nothing is logged."""
    event = newest_event(events, EVENT_DERIVED, entry)
    if event is not None:
        path, digest = event.get("draft_path"), event.get("draft_sha256")
        target = root / str(path)
        if not target.is_file() or target.is_symlink() or sha256_file(target) != digest:
            raise WorkflowGateError("Derived kit draft is missing or changed since it was logged")
        return {
            "draft_path": path,
            "draft_sha256": digest,
            "library_index_path": event.get("library_index_path"),
            "library_index_sha256": event.get("library_index_sha256"),
        }
    fixed = draft_path(entry, root)
    relative = repo_relative(fixed, root)
    if not fixed.is_file() or fixed.is_symlink():
        raise WorkflowGateError(f"No derived kit draft for {entry['module_id']}: {relative}")
    record = load_json(fixed)
    reference = record.get("library_index") or {}
    return {
        "draft_path": relative,
        "draft_sha256": sha256_file(fixed),
        "library_index_path": reference.get("path"),
        "library_index_sha256": reference.get("sha256"),
    }


def plan_kit_refresh(
    index_path: Path, module_id: str, reason: str,
    events: list[dict[str, Any]], root: Path = ROOT,
) -> dict[str, Any] | None:
    """Write a versioned refreshed kit draft; return its ledger record (None when current)."""
    text = reason.strip() if isinstance(reason, str) else ""
    if not text:
        raise WorkflowGateError("refresh-kit needs a reason")
    index = load_verified_index(index_path, root)
    index_sha = sha256_file(index_path)
    entry = _indexed_entry(index, module_id)
    old = _logged_draft(events, entry, root)
    if old.get("library_index_sha256") == index_sha:
        return None
    old_record = load_json(root / old["draft_path"])
    require_reproducible(old_record, old["draft_path"], root)
    _, snapshot, ref = load_index_context(index_path, root)
    module = resolve_pointer(snapshot, entry["location"])
    record = derive_record(entry, module, index["connector_pairs"], ref, index["snapshot_sha256"])
    changes = content_changes(old_record, record)
    require_explained(changes, old["draft_path"])
    target = versioned_draft_path(entry, index["catalog_version"], root)
    data = canonical_bytes(record)
    if plan_write(target, data) == "create":
        write_new(target, data)
    return {
        "event_type": EVENT_DERIVED,
        "module_id": entry["module_id"],
        "version": entry["version"],
        "draft_path": repo_relative(target, root),
        "draft_sha256": sha256_bytes(data),
        "library_index_path": ref["path"],
        "library_index_sha256": index_sha,
        "catalog_snapshot_sha256": index["snapshot_sha256"],
        "supersedes": {
            "draft_path": old["draft_path"],
            "draft_sha256": old["draft_sha256"],
            "library_index_path": old.get("library_index_path"),
            "library_index_sha256": old.get("library_index_sha256"),
        },
        "content_changed": changes,
        "reason": text,
    }


def refresh_kit(
    index_path: Path, module_id: str, reason: str, root: Path = ROOT
) -> int | None:
    """Plan and log one kit refresh; None when the newest draft is already current."""
    payload = plan_kit_refresh(index_path, module_id, reason, load_kit_events(root), root)
    if payload is None:
        return None
    return append_kit_event(payload, root)


__all__ = ["plan_kit_refresh", "refresh_kit"]
