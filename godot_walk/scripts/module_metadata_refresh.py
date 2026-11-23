"""Refresh a stale derived draft by superseding it, never overwriting it.

Plan section 5 (#291): a refresh writes a new versioned draft, keeps the old
bytes untouched and appends one `module_metadata_derived` event that cites both
files. The newest `module_metadata_derived` event decides, so
`verified_draft()` needs no change. Nothing here writes accepted metadata, a
map, the catalog or a frozen file.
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
from integration_preconditions import (
    current_index,
    derived_event,
    require_admission,
    room_entry,
)
from library_index import load_json, resolve_pointer
from module_poetics import (
    accepted_path,
    derive_record,
    draft_path,
    load_index_context,
    versioned_accepted_path,
    versioned_draft_path,
)
from source_ingestion_policy import WorkflowGateError

# Binding fields are reported separately in the event payload, not in
# `content_changed`. `supersedes` is the accepted record's own chain.
BINDING_ROOTS = ("library_index", "catalog_snapshot_sha256")
ACCEPTED_IGNORED_ROOTS = BINDING_ROOTS + ("supersedes",)
# A catalog bump can explain a change in these content areas only.
EXPLAINED_ROOTS = (
    "ports", "shape", "features", "voids", "layers", "translation_chain", "eligibility",
)


def _leaf_changes(first: Any, second: Any, prefix: str = "") -> list[str]:
    if isinstance(first, dict) and isinstance(second, dict):
        found: list[str] = []
        for key in sorted(set(first) | set(second)):
            child = f"{prefix}.{key}" if prefix else key
            found.extend(_leaf_changes(first.get(key), second.get(key), child))
        return found
    if first != second:
        return [prefix or "<root>"]
    return []


def content_changes(
    first: dict[str, Any], second: dict[str, Any], ignored: tuple[str, ...] | None = None
) -> list[str]:
    """Leaf paths whose content changed, minus the binding fields."""
    skip = BINDING_ROOTS if ignored is None else ignored
    return sorted(
        path for path in _leaf_changes(first, second)
        if path.split(".", 1)[0] not in skip
    )


def _require_explained(changes: list[str], relative: str) -> None:
    unexplained = [field for field in changes if field.split(".", 1)[0] not in EXPLAINED_ROOTS]
    if unexplained:
        raise WorkflowGateError(
            f"Refusing to refresh {relative}: {unexplained} changed and the catalog change "
            "does not explain it"
        )


def _require_reproducible(old_record: dict[str, Any], relative: str, root: Path) -> None:
    """The logged draft must equal a derivation from its own recorded index."""
    reference = old_record.get("library_index") or {}
    old_index = root / str(reference.get("path", ""))
    if not old_index.is_file() or sha256_file(old_index) != reference.get("sha256"):
        raise WorkflowGateError(
            f"Cannot verify {relative}: its recorded library index is missing or changed"
        )
    index, snapshot, ref = load_index_context(old_index, root)
    entries = [
        entry for entry in index["modules"]
        if (entry["module_id"], entry["version"])
        == (old_record.get("module_id"), old_record.get("version"))
    ]
    if len(entries) != 1:
        raise WorkflowGateError(
            f"Cannot verify {relative}: its record resolves to {len(entries)} indexed modules"
        )
    module = resolve_pointer(snapshot, entries[0]["location"])
    expected = derive_record(
        entries[0], module, index["connector_pairs"], ref, index["snapshot_sha256"]
    )
    if expected != old_record:
        changed = ", ".join(_leaf_changes(old_record, expected)) or "bytes differ"
        raise WorkflowGateError(
            f"Refusing to refresh {relative}: it does not match a derivation from its "
            f"recorded index ({changed})"
        )


def _logged_file(events: list[dict[str, Any]], entry: dict[str, Any], root: Path) -> dict[str, Any]:
    event = derived_event(events, entry)
    if event is None:
        raise WorkflowGateError(f"{entry['module_id']} has no module_metadata_derived event")
    payload = event["payload"]
    path, digest = payload.get("draft_path"), payload.get("draft_sha256")
    target = root / str(path)
    if not target.is_file() or target.is_symlink() or sha256_file(target) != digest:
        raise WorkflowGateError("Derived draft is missing or changed since it was logged")
    return payload


def plan_refresh(
    source_id: str, room_id: str, reason: str, events: list[dict[str, Any]], root: Path = ROOT
) -> dict[str, Any] | None:
    """Write a versioned refreshed draft; return its event payload (None when current)."""
    text = reason.strip() if isinstance(reason, str) else ""
    if not text:
        raise WorkflowGateError("refresh-module-metadata needs a reason")
    index_path, index, index_sha = current_index(root)
    entry = room_entry(source_id, room_id, index, root)
    require_admission(events, entry, root)
    old = _logged_file(events, entry, root)
    if old.get("library_index_sha256") == index_sha:
        return None
    old_record = load_json(root / old["draft_path"])
    _require_reproducible(old_record, old["draft_path"], root)
    _, snapshot, ref = load_index_context(index_path, root)
    module = resolve_pointer(snapshot, entry["location"])
    record = derive_record(entry, module, index["connector_pairs"], ref, index["snapshot_sha256"])
    changes = content_changes(old_record, record)
    _require_explained(changes, old["draft_path"])
    target = versioned_draft_path(entry, index["catalog_version"], root)
    data = canonical_bytes(record)
    if plan_write(target, data) == "create":
        write_new(target, data)
    return {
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


def accepted_target(
    entry: dict[str, Any], draft_relative: str, catalog_version: str, root: Path = ROOT
) -> Path:
    """The fixed name for the first accepted record; a versioned name after a refresh."""
    if draft_relative == repo_relative(draft_path(entry, root), root):
        return accepted_path(entry, root)
    return versioned_accepted_path(entry, catalog_version, root)


def supersedes_accepted(record: dict[str, Any], relative: str, digest: str) -> dict[str, Any]:
    """The `supersedes_accepted` block: the old record, its hash and the index it cites."""
    reference = record.get("library_index") or {}
    return {
        "path": relative,
        "sha256": digest,
        "library_index_path": reference.get("path"),
        "library_index_sha256": reference.get("sha256"),
    }


__all__ = [
    "ACCEPTED_IGNORED_ROOTS",
    "BINDING_ROOTS",
    "EXPLAINED_ROOTS",
    "accepted_target",
    "content_changes",
    "plan_refresh",
    "supersedes_accepted",
]
