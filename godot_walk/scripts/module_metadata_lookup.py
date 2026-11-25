"""Resolve operator-accepted module metadata for one library index (issue 304).

Every reader that needs accepted poetics uses `resolve_accepted_metadata`.
One rule: a record counts only when it is `operator_accepted` and its
`library_index.sha256` is the index being read. The newest candidate for the
index's catalog version wins; a missing or unusable record means the module is
not usable. There is no fallback to an older catalog version and no fallback to
the v1 draft.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from deterministic_json import ROOT, repo_relative
from library_index import load_json
from module_poetics_paths import accepted_path, versioned_accepted_path

ACCEPTED_STATUS = "operator_accepted"


@dataclass(frozen=True)
class AcceptedMetadata:
    """The accepted record for one module in one index, or the reason there is none."""

    path: Path | None
    record: dict[str, Any] | None
    catalog_version: str
    reason: str

    @property
    def found(self) -> bool:
        return self.record is not None


def _display(path: Path, root: Path) -> str:
    try:
        return repo_relative(path, root)
    except ValueError:
        return str(path)


def _binding(record: dict[str, Any]) -> dict[str, Any]:
    reference = record.get("library_index")
    return reference if isinstance(reference, dict) else {}


def _bound_to_index(record: dict[str, Any], index_sha256: str) -> bool:
    return _binding(record).get("sha256") == index_sha256


def _bound_index_name(record: dict[str, Any]) -> str:
    return str(_binding(record).get("path") or "an unknown library index")


def _checked_record(
    path: Path, index_sha256: str, catalog_version: str, root: Path
) -> AcceptedMetadata:
    """Read `path` and accept it only when it is for the index in use."""
    record = load_json(path)
    name = _display(path, root)
    if record.get("metadata_status") != ACCEPTED_STATUS:
        return AcceptedMetadata(
            path,
            None,
            catalog_version,
            f"{name} is not {ACCEPTED_STATUS}",
        )
    if not _bound_to_index(record, index_sha256):
        return AcceptedMetadata(
            path,
            None,
            catalog_version,
            f"{name} is bound to {_bound_index_name(record)}, "
            f"not the index for catalog version {catalog_version}",
        )
    return AcceptedMetadata(path, record, catalog_version, "")


def resolve_accepted_metadata(
    entry: dict[str, Any],
    catalog_version: str,
    index_sha256: str,
    root: Path = ROOT,
) -> AcceptedMetadata:
    """The newest accepted record for `catalog_version`, bound to this index.

    The versioned name for the catalog version is the only newest candidate.
    When it exists it decides, even when unusable, so a stale or malformed
    newest record never silently downgrades. The first-accepted fixed name is
    read only when it is bound to the same index; that keeps indexes that
    predate versioned names valid without reading an older record for a newer
    index.
    """
    versioned = versioned_accepted_path(entry, catalog_version, root)
    if versioned.is_file():
        return _checked_record(versioned, index_sha256, catalog_version, root)

    first = accepted_path(entry, root)
    if not first.is_file():
        return AcceptedMetadata(
            None,
            None,
            catalog_version,
            f"no accepted metadata record for catalog version {catalog_version} "
            "(no fallback to an older version or the v1 draft)",
        )

    resolved = _checked_record(first, index_sha256, catalog_version, root)
    if resolved.found:
        return resolved
    return AcceptedMetadata(
        resolved.path,
        None,
        catalog_version,
        f"no accepted metadata record for catalog version {catalog_version}: "
        f"{resolved.reason}",
    )


__all__ = ["ACCEPTED_STATUS", "AcceptedMetadata", "resolve_accepted_metadata"]
