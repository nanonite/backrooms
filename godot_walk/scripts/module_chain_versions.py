"""Fail loudly when an admitted module is still bound to a superseded chain row.

Issue #311 rebuilt chain 2 for twelve modules on catalog ``0.12.0``. Issue #318
rebuilt chain 3 on ``0.14.0`` with thirteen modules. Issue #317 rebuilt chain 4
on ``0.15.0`` with fifteen modules. Issue #327 moved the guard to the global
version table (plan section 10.2): the current ``chain_releases[]`` row is the
only source for a chain token. No version constant is imported.

Every admitted module must carry every current chain file. A missing file is
``missing_chain_file``. A file that cites a token from a non-current row is
``leftover_chain_file``. The profile version is checked exactly, which closes
the schema gap at ``module_profile.schema.json``: that schema accepts any string
that matches ``^module-profile-[0-9]+\\.[0-9]+\\.[0-9]+$`` and no other code
accepts the exact current value.

The current index comes from ``version_table.current_index``; no constant names
it (plan section 9 row 5).

Usage:
    python3 godot_walk/scripts/module_chain_versions.py check
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import module_metadata as metadata
import module_surface_palette as palette
from backfill_module_profiles import ExpectedProfile, expected_profiles
from deterministic_json import ROOT, repo_relative, sha256_file
from library_index import load_json
from module_profile_t6 import t6_path
from version_table import TABLE_PATH, VersionTableError, current_index, load_table

CHAIN_ID_FIELD = "chain_id"
CURRENT_CHAIN_ROW_FIELDS = (
    "profile_file_version",
    "profile_version",
    "t6_file_version",
    "t6_version",
    "descriptor_file_version",
    "descriptor_version",
    "acoustics_file_version",
    "acoustics_version",
    "metadata_file_version",
    "metadata_version",
    "coverage_file_version",
    "mapping_file_version",
)
PROFILE_DIRECTORY = palette.PROFILE_DIRECTORY
CATALOG_DIRECTORY = TABLE_PATH.parent
ACOUSTICS_NAME = "module_acoustics_v{token}.json"
COVERAGE_NAME = "module_surface_palette_coverage_v{token}.json"
MAPPING_NAME = "module_surface_palette_mapping_v{token}.md"
FILE_VERSION_PATTERN = re.compile(r"[-_]v([0-9][0-9.]*)\.[A-Za-z0-9]+$")
MISSING = "missing_chain_file"
LEFTOVER = "leftover_chain_file"
LAYERS = ("profile", "t6", "descriptor", "acoustics", "poetics")


def _relative(path: Path, root: Path) -> str:
    return repo_relative(path, root)


def _token(value: str) -> str:
    """A row token without its leading ``v`` (``v4`` for the file name)."""
    return value.removeprefix("v")


def _file_token(path: Path) -> str | None:
    match = FILE_VERSION_PATTERN.search(path.name)
    return match.group(1) if match else None


def _issue(
    code: str, path: str, expected: Any, found: Any, label: str, detail: str
) -> dict[str, Any]:
    return {
        "code": code,
        "path": path,
        "expected": expected,
        "found": found,
        "message": f"{label}: {code}: {detail}",
    }


def current_chain_release(
    table: dict[str, Any] | None = None, root: Path = ROOT
) -> dict[str, Any]:
    """The single ``chain_releases[]`` row with ``current: true``."""
    document = load_table(root=root) if table is None else table
    rows = document.get("chain_releases")
    if not isinstance(rows, list):
        raise VersionTableError("The version table needs a chain_releases array")
    current = [row for row in rows if row.get("current") is True]
    if len(current) != 1:
        raise VersionTableError(
            f"chain_releases must hold exactly one current row; found {len(current)}"
        )
    row = current[0]
    missing = [field for field in CURRENT_CHAIN_ROW_FIELDS if not row.get(field)]
    if missing:
        raise VersionTableError(
            f"Current chain row {row.get(CHAIN_ID_FIELD)} is missing {', '.join(missing)}"
        )
    return row


def _expected_profile_path(
    module: ExpectedProfile, row: dict[str, Any]
) -> Path:
    token = _token(row["profile_file_version"])
    if module.path.name.startswith("module_profile_v"):
        return module.path.with_name(f"module_profile_v{token}.json")
    return module.path.with_name(f"{module.module_id}-v{token}.json")


def _expected_metadata_path(
    module: ExpectedProfile, profile_path: Path, row: dict[str, Any], root: Path
) -> Path:
    token = _token(row["metadata_file_version"])
    if profile_path.parent.name == PROFILE_DIRECTORY.name:
        return root / metadata.OUTPUT / f"{module.module_id}-v{token}.json"
    return profile_path.with_name(f"module_metadata_v{token}.json")


def _catalog_file(root: Path, name: str, row: dict[str, Any], field: str) -> Path:
    return root / CATALOG_DIRECTORY / name.format(token=_token(row[field]))


def _missing(
    path: Path, expected: Any, label: str, kind: str, root: Path
) -> dict[str, Any]:
    return _issue(
        MISSING,
        _relative(path, root),
        expected,
        "file is missing",
        label,
        f"current {kind} missing at {_relative(path, root)}",
    )


def _name_issue(
    path: Path, expected: str, label: str, root: Path, kind: str
) -> list[dict[str, Any]]:
    """A current chain file must carry the current row's token in its name."""
    found = _file_token(path)
    if found is not None and _token(found) == _token(expected):
        return []
    return [
        _issue(
            LEFTOVER,
            _relative(path, root),
            expected,
            found,
            label,
            f"{kind} file name cites {found}, current row requires {expected}",
        )
    ]


def _version_issue(
    document: dict[str, Any],
    path: Path,
    field: str,
    expected: str,
    label: str,
    root: Path,
    kind: str,
) -> list[dict[str, Any]]:
    """A current chain file must cite the current row's contract version."""
    found = document.get(field) if isinstance(document, dict) else None
    if found == expected:
        return []
    return [
        _issue(
            LEFTOVER,
            _relative(path, root),
            expected,
            found,
            label,
            f"{kind} cites {found}, current row requires {expected}",
        )
    ]


def _reference(path: Path, root: Path) -> dict[str, str]:
    return {"path": _relative(path, root), "sha256": sha256_file(path)}


def _optional_reference(path: Path, root: Path) -> dict[str, str] | None:
    """A layer reference, or None when the file is already reported missing."""
    return _reference(path, root) if path.is_file() else None


def _profile_issues(
    module: ExpectedProfile, row: dict[str, Any], root: Path, index: dict[str, Any]
) -> tuple[list[dict[str, Any]], Path | None]:
    label = module.module_id
    profile_path = _expected_profile_path(module, row)
    if not profile_path.is_file():
        return [_missing(profile_path, row["profile_version"], label, "profile", root)], None
    profile = load_json(profile_path)
    issues = _name_issue(profile_path, row["profile_file_version"], label, root, "profile")
    issues += _version_issue(
        profile, profile_path, "profile_version", row["profile_version"], label, root, "profile"
    )
    if profile.get("catalog_snapshot_sha256") != index["snapshot_sha256"]:
        issues.append(
            _issue(
                LEFTOVER,
                _relative(profile_path, root),
                index["snapshot_sha256"],
                profile.get("catalog_snapshot_sha256"),
                label,
                "profile is bound to a superseded snapshot "
                f"{profile.get('catalog_snapshot_sha256')}",
            )
        )
    expected_poetics = module.record["poetics_ref"]["path"]
    poetics_path = profile.get("poetics_ref", {}).get("path", "")
    if poetics_path != expected_poetics:
        issues.append(
            _issue(
                LEFTOVER,
                _relative(profile_path, root),
                expected_poetics,
                poetics_path,
                label,
                f"profile cites superseded poetics {poetics_path}",
            )
        )
    return issues, profile_path


def _t6_issues(
    profile_path: Path,
    profile_reference: dict[str, str],
    row: dict[str, Any],
    label: str,
    root: Path,
) -> list[dict[str, Any]]:
    overlay = t6_path(profile_path)
    if not overlay.is_file():
        return [_missing(overlay, row["t6_version"], label, "T6 overlay", root)]
    document = load_json(overlay)
    issues = _name_issue(overlay, row["t6_file_version"], label, root, "T6 overlay")
    issues += _version_issue(
        document, overlay, "profile_version", row["t6_version"], label, root, "T6 overlay"
    )
    if document.get("base_profile") != profile_reference:
        issues.append(
            _issue(
                LEFTOVER,
                _relative(overlay, root),
                profile_reference["path"],
                document.get("base_profile", {}).get("path"),
                label,
                "T6 overlay is bound to a superseded profile",
            )
        )
    return issues


def _descriptor_issues(
    profile_path: Path,
    profile_reference: dict[str, str],
    row: dict[str, Any],
    label: str,
    root: Path,
) -> list[dict[str, Any]]:
    descriptor = palette.descriptor_path(profile_path, root)
    if not descriptor.is_file():
        return [
            _missing(descriptor, row["descriptor_version"], label, "surface descriptor", root)
        ]
    document = load_json(descriptor)
    issues = _name_issue(
        descriptor, row["descriptor_file_version"], label, root, "surface descriptor"
    )
    issues += _version_issue(
        document,
        descriptor,
        "descriptor_version",
        row["descriptor_version"],
        label,
        root,
        "surface descriptor",
    )
    if document.get("profile_ref") != profile_reference:
        issues.append(
            _issue(
                LEFTOVER,
                _relative(descriptor, root),
                profile_reference["path"],
                document.get("profile_ref", {}).get("path"),
                label,
                "surface descriptor is bound to a superseded profile",
            )
        )
    return issues


def _metadata_issues(
    module: ExpectedProfile,
    profile_path: Path,
    row: dict[str, Any],
    label: str,
    root: Path,
    layers: dict[str, dict[str, str]] | None,
) -> list[dict[str, Any]]:
    record_path = _expected_metadata_path(module, profile_path, row, root)
    if not record_path.is_file():
        return [_missing(record_path, row["metadata_version"], label, "module metadata", root)]
    document = load_json(record_path)
    issues = _name_issue(
        record_path, row["metadata_file_version"], label, root, "module metadata"
    )
    issues += _version_issue(
        document,
        record_path,
        "metadata_version",
        row["metadata_version"],
        label,
        root,
        "module metadata",
    )
    if layers is None:
        return issues
    recorded = document.get("source_layers", {})
    for layer in LAYERS:
        expected = layers[layer]
        if expected is None:
            continue
        if recorded.get(layer) != expected:
            found = recorded.get(layer)
            issues.append(
                _issue(
                    LEFTOVER,
                    _relative(record_path, root),
                    expected["path"],
                    found.get("path") if isinstance(found, dict) else found,
                    label,
                    f"strict record layer {layer} is bound to a superseded file",
                )
            )
    return issues


def _acoustic_record_issues(
    module: ExpectedProfile,
    acoustic_document: dict[str, Any],
    acoustics_path: Path,
    profile_reference: dict[str, str],
    expected_poetics: str,
    root: Path,
) -> list[dict[str, Any]]:
    label = module.module_id
    key = f"{module.module_id}@{module.version}"
    record = acoustic_document.get("modules", {}).get(key)
    if record is None:
        return [
            _issue(
                MISSING,
                _relative(acoustics_path, root),
                key,
                "no record",
                label,
                f"acoustic {acoustics_path.name} has no record",
            )
        ]
    issues: list[dict[str, Any]] = []
    if record.get("profile") != profile_reference:
        issues.append(
            _issue(
                LEFTOVER,
                _relative(acoustics_path, root),
                profile_reference["path"],
                record.get("profile", {}).get("path"),
                label,
                "acoustic record is bound to a superseded profile",
            )
        )
    if record.get("poetics", {}).get("path") != expected_poetics:
        issues.append(
            _issue(
                LEFTOVER,
                _relative(acoustics_path, root),
                expected_poetics,
                record.get("poetics", {}).get("path"),
                label,
                "acoustic record cites superseded poetics",
            )
        )
    carried = record.get("measurement_carry_forward", {})
    if carried.get("values_changed") is not False:
        issues.append(
            _issue(
                LEFTOVER,
                _relative(acoustics_path, root),
                False,
                carried.get("values_changed"),
                label,
                "acoustic record does not record a value-preserving carry",
            )
        )
    return issues


def _acoustics_document_issues(
    row: dict[str, Any], root: Path, index_label: str
) -> tuple[list[dict[str, Any]], Path, dict[str, Any]]:
    path = _catalog_file(root, ACOUSTICS_NAME, row, "acoustics_file_version")
    if not path.is_file():
        return (
            [_missing(path, row["acoustics_version"], "chain", "acoustics document", root)],
            path,
            {},
        )
    document = load_json(path)
    issues = _version_issue(
        document, path, "generator_version", row["acoustics_version"], "chain", root,
        "acoustics document",
    )
    if document.get("source_index", {}).get("path") != index_label:
        issues.append(
            _issue(
                LEFTOVER,
                _relative(path, root),
                index_label,
                document.get("source_index", {}).get("path"),
                "chain",
                "acoustic source index is superseded",
            )
        )
    return issues, path, document


def _shared_document_issues(row: dict[str, Any], root: Path) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for name, field, kind in (
        (COVERAGE_NAME, "coverage_file_version", "coverage document"),
        (MAPPING_NAME, "mapping_file_version", "mapping table"),
    ):
        path = _catalog_file(root, name, row, field)
        if not path.is_file():
            issues.append(_missing(path, row[field], "chain", kind, root))
        else:
            issues += _name_issue(path, row[field], "chain", root, kind)
    return issues


def issues(root: Path = ROOT, table: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Every chain failure for the current row, as structured records."""
    row = current_chain_release(table, root)
    index_path, index, _ = current_index(root)
    index_label = _relative(index_path, root)
    modules = expected_profiles(root)
    acoustics_issues, acoustics_path, acoustic_document = _acoustics_document_issues(
        row, root, index_label
    )
    failures: list[dict[str, Any]] = list(acoustics_issues)
    for module in modules:
        profile_issues, profile_path = _profile_issues(module, row, root, index)
        failures += profile_issues
        if profile_path is None:
            continue
        profile_reference = _reference(profile_path, root)
        expected_poetics = module.record["poetics_ref"]["path"]
        failures += _t6_issues(profile_path, profile_reference, row, module.module_id, root)
        failures += _descriptor_issues(
            profile_path, profile_reference, row, module.module_id, root
        )
        if acoustics_path.is_file():
            layers = {
                "profile": profile_reference,
                "t6": _optional_reference(t6_path(profile_path), root),
                "descriptor": _optional_reference(
                    palette.descriptor_path(profile_path, root), root
                ),
                "acoustics": _reference(acoustics_path, root),
                "poetics": _optional_reference(root / expected_poetics, root),
            }
            failures += _metadata_issues(
                module, profile_path, row, module.module_id, root, layers
            )
            failures += _acoustic_record_issues(
                module,
                acoustic_document,
                acoustics_path,
                profile_reference,
                expected_poetics,
                root,
            )
        else:
            failures += _metadata_issues(
                module, profile_path, row, module.module_id, root, None
            )
    failures += _shared_document_issues(row, root)
    return _deduplicated(failures)


def _deduplicated(failures: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, str, str]] = set()
    unique: list[dict[str, Any]] = []
    for failure in failures:
        key = (
            failure["code"],
            failure["path"],
            str(failure["expected"]),
            str(failure["found"]),
        )
        if key in seen:
            continue
        seen.add(key)
        unique.append(failure)
    return unique


def check(root: Path = ROOT, table: dict[str, Any] | None = None) -> list[str]:
    """The human-readable chain failures; empty means the chain is current."""
    return [failure["message"] for failure in issues(root, table)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check",))
    parser.parse_args(argv)
    errors = check()
    print(json.dumps({"valid": not errors, "errors": errors}, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
