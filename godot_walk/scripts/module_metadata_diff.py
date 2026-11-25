"""Diff helpers for a bound metadata refresh and a superseding accept (#291).

Every value here is pure. A refresh reports the content leaves that changed and
refuses any change that the catalog change does not explain (plan rule 5.1.6 and
5.1.8). An accepted record reports the same list against the prior accepted
record. Binding fields are reported separately and are never content changes.
"""

from __future__ import annotations

from typing import Any

# Binding fields are reported separately in the event payload, not in
# `content_changed`. `supersedes` is the accepted record's own chain.
BINDING_ROOTS = ("library_index", "catalog_snapshot_sha256")
ACCEPTED_IGNORED_ROOTS = BINDING_ROOTS + ("supersedes",)
# A catalog bump can explain a change in these content areas only.
EXPLAINED_ROOTS = (
    "ports", "shape", "features", "voids", "layers", "translation_chain", "eligibility",
)


def leaf_changes(first: Any, second: Any, prefix: str = "") -> list[str]:
    if isinstance(first, dict) and isinstance(second, dict):
        found: list[str] = []
        for key in sorted(set(first) | set(second)):
            child = f"{prefix}.{key}" if prefix else key
            found.extend(leaf_changes(first.get(key), second.get(key), child))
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
        path for path in leaf_changes(first, second)
        if path.split(".", 1)[0] not in skip
    )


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
    "content_changes",
    "leaf_changes",
    "supersedes_accepted",
]
