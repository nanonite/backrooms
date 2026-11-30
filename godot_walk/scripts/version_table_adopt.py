"""Build the adoption proposal for the global version table (issue #295).

``adopt`` records the current state of the repository at ``table_version 1``.
Phase 1 only previews that record: the proposal is deterministic, it is
validated against the table schema, and it writes no file. Phase 2 adds the
operator-only ``--apply`` step.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from deterministic_json import ROOT, repo_relative, sha256_file
from version_table import (
    CATALOG_PATH,
    TABLE_PATH,
    VersionTableError,
    read_json,
    validate_document,
)

CATALOG_DIR = Path("godot_walk/room_catalog")
VERSION_TOKEN = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._-]*$")

# (entry id, class, repo-relative schema file, version field) for every schema.
SCHEMA_ENTRIES = (
    ("layout_schema", "layout_schema", "godot_walk/room_catalog/layout.schema.json", "schema_version"),
    ("map_fill_schema", "map_fill_schema", "godot_walk/room_catalog/generative_map_fill.schema.json", "schema_version"),
    ("map_schema", "map_schema", "godot_walk/room_catalog/generative_map_v2.schema.json", "schema_version"),
    ("material_palette_schema", "material_palette_schema", "godot_walk/room_catalog/material_palettes/material_palette_v3.schema.json", "schema_version"),
    ("metadata_schema", "metadata_schema", "godot_walk/room_catalog/module_metadata.schema.json", "metadata_version"),
    ("descriptor_schema", "descriptor_schema", "godot_walk/room_catalog/module_surface_palette.schema.json", "descriptor_version"),
    ("lighting_schema", "lighting_schema", "godot_walk/room_catalog/lighting_scale_overlay.schema.json", "profile_version"),
    ("poetics_schema", "poetics_schema", "godot_walk/room_catalog/module_poetics.schema.json", "schema_version"),
    ("profile_schema", "profile_schema", "godot_walk/room_catalog/module_profile.schema.json", "schema_version"),
    ("proposal_schema", "proposal_schema", "godot_walk/room_catalog/integration_proposal.schema.json", "schema_version"),
    ("receipt_schema", "receipt_schema", "godot_walk/room_catalog/operator_approval_receipt.schema.json", "schema_version"),
    ("shape_room_schema", "shape_room_schema", "godot_walk/room_catalog/shape_room.schema.json", "schema_version"),
    ("source_manifest_schema", "source_manifest_schema", "godot_walk/source_library/source_manifest_v3.schema.json", "schema_version"),
    ("t6_schema", "t6_schema", "godot_walk/room_catalog/module_profile_t6.schema.json", "profile_version"),
    ("video_adaptation_schema", "video_adaptation_schema", "godot_walk/room_catalog/video_adaptation.schema.json", "contract_version"),
)

# (entry id, class, path globs, version field). The first existing file supplies
# the current version.
CHAIN_ENTRIES = (
    (
        "module_profile",
        "module_profile",
        (
            "godot_walk/room_catalog/module_profiles/*-v4.json",
            "godot_walk/source_library/sources/*/rooms/*/module_profile_v4.json",
        ),
        "profile_version",
    ),
    (
        "module_profile_t6",
        "module_profile_t6",
        (
            "godot_walk/room_catalog/module_profiles/*-t6-v4.json",
            "godot_walk/source_library/sources/*/rooms/*/module_profile_t6_v4.json",
        ),
        "profile_version",
    ),
    (
        "module_descriptor",
        "module_descriptor",
        (
            "godot_walk/room_catalog/module_surface_palettes/*-v4_surface_palette_v4.json",
            "godot_walk/source_library/sources/*/rooms/*/module_surface_palette_v4.json",
        ),
        "descriptor_version",
    ),
    (
        "module_metadata",
        "module_metadata",
        (
            "godot_walk/room_catalog/module_metadata/*-v4.json",
            "godot_walk/source_library/sources/*/rooms/*/module_metadata_v4.json",
        ),
        "metadata_version",
    ),
)

# (entry id, class, path, version field) for single-file chain records.
SINGLE_CHAIN_ENTRIES = (
    ("module_acoustics", "module_acoustics", "godot_walk/room_catalog/module_acoustics_v0.7.0.json", "generator_version"),
    ("surface_coverage", "surface_coverage", "godot_walk/room_catalog/module_surface_palette_coverage_v0.5.0.json", "report_version"),
)

# Frozen path patterns and the reason recorded for each match.
FROZEN_PATTERNS = (
    ("godot_walk/room_catalog/**/*.sha256", "Hash pin. Never edited."),
    ("godot_walk/room_catalog/contract_freeze_v*.json", "Contract freeze. Never edited."),
    ("godot_walk/room_catalog/footstep_materials_v*.json", "Footstep material contract. Never edited."),
    ("godot_walk/room_catalog/operator_approval_receipts/*.json", "Approval receipt. Never edited."),
    ("godot_walk/room_catalog/catalog_*admission_decision.json", "Catalog admission decision. Never edited."),
    ("godot_walk/room_catalog/adaptations/*accepted*.json", "Adaptation admission decision. Never edited."),
    ("godot_walk/evidence/**/layout_*.json", "Evidence layout. Never edited."),
)


def _version_key(version: str) -> tuple[tuple[int, int | str], ...]:
    parts: list[tuple[int, int | str]] = []
    for chunk in re.split(r"[._-]", version):
        parts.append((0, int(chunk)) if chunk.isdigit() else (1, chunk))
    return tuple(parts)


def _newest(versions: list[str]) -> str:
    if not versions:
        raise VersionTableError("No version was found for a table entry")
    return max(versions, key=_version_key)


def _versioned_tokens(directory: Path, prefix: str, suffix: str) -> list[str]:
    tokens: list[str] = []
    for path in sorted(directory.glob(f"{prefix}-*{suffix}")):
        name = path.name
        token = name[len(prefix) + 1 : -len(suffix)]
        if VERSION_TOKEN.match(token):
            tokens.append(token)
    return tokens


def _const_version(document: dict[str, Any], field: str, label: str) -> str:
    properties = document.get("properties")
    value = properties.get(field, {}).get("const") if isinstance(properties, dict) else None
    if value is None:
        raise VersionTableError(f"{label} has no const {field}")
    return str(value)


def _relative_digest(root: Path, relative: str) -> str:
    target = root / relative
    if not target.is_file():
        raise VersionTableError(f"Adopt cannot find {relative}")
    return sha256_file(target)


def _first_existing(root: Path, patterns: tuple[str, ...]) -> Path:
    for pattern in patterns:
        matches = sorted(root.glob(pattern))
        if matches:
            return matches[0]
    raise VersionTableError(f"Adopt found no file for {patterns[0]}")


def _entry(
    entry_id: str,
    class_: str,
    version_field: str,
    version: str,
    *,
    path: str | None = None,
    path_glob: str | None = None,
    path_globs: tuple[str, ...] = (),
    sha256: str | None = None,
    owner: str = "worker",
    bump: str = "worker_write_then_operator_accept",
    reader: str | None = None,
) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "id": entry_id,
        "class": class_,
        "version_field": version_field,
        "version": version,
        "owner": owner,
        "bump": bump,
        "newest_only": True,
        "history_only": False,
    }
    if path is not None:
        entry["path"] = path
    if path_glob is not None:
        entry["path_glob"] = path_glob
    if path_globs:
        entry["path_globs"] = list(path_globs)
    if sha256 is not None:
        entry["sha256"] = sha256
    if reader is not None:
        entry["reader"] = reader
    return entry


def _catalog_entries(root: Path, catalog_id: str, catalog_version: str) -> list[dict[str, Any]]:
    entries = [
        _entry(
            "catalog",
            "live_catalog",
            "catalog_version",
            catalog_version,
            path=CATALOG_PATH.as_posix(),
            sha256=_relative_digest(root, CATALOG_PATH.as_posix()),
            owner="operator",
            bump="operator",
            reader="integration_preconditions.current_index",
        )
    ]
    snapshot = (CATALOG_DIR / "catalog_snapshots" / f"{catalog_id}-{catalog_version}.json").as_posix()
    entries.append(
        _entry(
            "catalog_snapshot",
            "catalog_snapshot",
            "catalog_version",
            catalog_version,
            path=snapshot,
            sha256=_relative_digest(root, snapshot),
            owner="operator",
            bump="operator",
            reader="library_index.load_verified_index",
        )
    )
    index_path = (CATALOG_DIR / "library_index" / f"{catalog_id}-{catalog_version}.json").as_posix()
    index = read_json(root / index_path)
    entries.append(
        _entry(
            "library_index",
            "library_index",
            "catalog_version",
            catalog_version,
            path=index_path,
            sha256=_relative_digest(root, index_path),
            owner="operator",
            bump="operator",
            reader="library_index.load_verified_index",
        )
    )
    entries.append(
        _entry(
            "library_index_generator",
            "library_index_generator",
            "index_generator_version",
            str(index["index_generator_version"]),
            path=index_path,
            owner="worker",
            bump="worker_write_then_operator_accept",
            reader="library_index.load_verified_index",
        )
    )
    pins_path = (CATALOG_DIR / "library_index_pins.json").as_posix()
    pins = read_json(root / pins_path)
    entries.append(
        _entry(
            "library_index_pins",
            "library_index_pins",
            "schema_version",
            str(pins["schema_version"]),
            path=pins_path,
            sha256=_relative_digest(root, pins_path),
            owner="operator",
            bump="operator",
            reader="library_index_pins.load_pins",
        )
    )
    return entries


def _schema_entries(root: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for entry_id, class_, relative, field in SCHEMA_ENTRIES:
        document = read_json(root / relative)
        entries.append(
            _entry(
                entry_id,
                class_,
                field,
                _const_version(document, field, relative),
                path=relative,
                sha256=_relative_digest(root, relative),
                owner="operator",
                bump="operator",
            )
        )
    return entries


def _template_entry(root: Path) -> dict[str, Any] | None:
    matches = sorted(root.glob("godot_walk/room_catalog/module_profiles/*-v4.json"))
    if not matches:
        return None
    profile = read_json(matches[0])
    reference = profile.get("template_ref")
    if not isinstance(reference, dict) or "version" not in reference:
        return None
    relative = str(reference.get("path", "docs/GENERATIVE_MAP_TEMPLATE_PROPOSAL.md"))
    return _entry(
        "generation_template",
        "generation_template",
        "template_ref.version",
        str(reference["version"]),
        path=relative,
        sha256=_relative_digest(root, relative),
        owner="operator",
        bump="operator",
    )


def _chain_entries(root: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for entry_id, class_, patterns, field in CHAIN_ENTRIES:
        source = _first_existing(root, patterns)
        version = read_json(source).get(field)
        if not isinstance(version, str):
            raise VersionTableError(f"{source.name} has no string {field}")
        entries.append(
            _entry(entry_id, class_, field, version, path_globs=patterns, reader="module_chain_versions.check")
        )
    for entry_id, class_, relative, field in SINGLE_CHAIN_ENTRIES:
        version = read_json(root / relative).get(field)
        if not isinstance(version, str):
            raise VersionTableError(f"{relative} has no string {field}")
        entries.append(
            _entry(
                entry_id,
                class_,
                field,
                version,
                path=relative,
                sha256=_relative_digest(root, relative),
                reader="module_chain_versions.check",
            )
        )
    mapping = "godot_walk/room_catalog/module_surface_palette_mapping_v0.6.0.md"
    token = re.search(r"_v([0-9][0-9A-Za-z._-]*)\.md$", mapping)
    if token and (root / mapping).is_file():
        entries.append(
            _entry(
                "surface_mapping",
                "surface_mapping",
                "file_name",
                token.group(1),
                path=mapping,
                sha256=_relative_digest(root, mapping),
                reader="module_surface_palette",
            )
        )
    return entries


def _generator_entries(root: Path) -> list[dict[str, Any]]:
    versions: list[str] = []
    for path in sorted(root.glob("godot_walk/room_catalog/generative_maps/gmap-*.json")):
        generator_version = read_json(path).get("generator_version")
        if isinstance(generator_version, str):
            versions.append(generator_version)
    entries = [
        _entry(
            "map_generator",
            "map_generator",
            "generator_version",
            _newest(versions),
            path_glob="godot_walk/room_catalog/generative_maps/gmap-*.json",
            reader="gmap_build",
        )
    ]
    palettes = sorted((root / CATALOG_DIR / "material_palettes").glob("palettes-*.json"))
    if palettes:
        relative = (CATALOG_DIR / "material_palettes" / palettes[-1].name).as_posix()
        registry = read_json(root / relative)
        entries.append(
            _entry(
                "palette_registry",
                "palette_registry",
                "registry_version",
                str(registry["registry_version"]),
                path=relative,
                sha256=_relative_digest(root, relative),
                reader="gmap_palette_registry.load_registry",
            )
        )
    return entries


def _known_versions(root: Path, catalog_id: str) -> dict[str, list[str]]:
    catalog_dir = root / CATALOG_DIR
    known = {
        "live_catalog": _versioned_tokens(catalog_dir / "catalog_snapshots", catalog_id, ".json"),
        "library_index": _versioned_tokens(catalog_dir / "library_index", catalog_id, ".json"),
        "palette_registry": _versioned_tokens(catalog_dir / "material_palettes", "palettes", ".json"),
        "map_schema": ["1", "2"],
        "source_manifest_schema": ["1", "2", "3"],
        "material_palette_schema": ["1", "2", "3"],
    }
    map_versions: set[str] = set()
    for path in sorted(root.glob("godot_walk/room_catalog/generative_maps/gmap-*.json")):
        generator_version = read_json(path).get("generator_version")
        if isinstance(generator_version, str):
            map_versions.add(generator_version)
    known["map_generator"] = sorted(map_versions, key=_version_key)
    return {name: sorted(set(values), key=_version_key) for name, values in known.items()}


def _frozen_records(root: Path) -> list[dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    for pattern, reason in FROZEN_PATTERNS:
        for path in sorted(root.glob(pattern)):
            if not path.is_file() or path.is_symlink():
                continue
            relative = repo_relative(path, root)
            records[relative] = {
                "path": relative,
                "sha256": sha256_file(path),
                "reason": reason,
                "since_table_version": 1,
            }
    return [records[path] for path in sorted(records)]


def _header(root: Path) -> dict[str, Any]:
    target = root / TABLE_PATH
    if target.is_file() and not target.is_symlink():
        existing = read_json(target)
        keys = ("schema_version", "table_version", "catalog_id", "approved_by", "issue", "comment_id", "date")
        return {key: existing[key] for key in keys if key in existing}
    return {
        "schema_version": 1,
        "table_version": 1,
        "catalog_id": "godot_psx_room_kit",
        "approved_by": "operator",
        "issue": 295,
        "comment_id": 0,
        "date": "2026-11-30",
    }


def build_proposed_table(root: Path = ROOT) -> dict[str, Any]:
    """Build the table that ``adopt`` would write at ``table_version 1``.

    The document is deterministic: two calls over an unchanged tree return the
    same bytes. This function writes nothing.
    """
    catalog_path = root / CATALOG_PATH
    if not catalog_path.is_file():
        raise VersionTableError(f"Adopt cannot find {CATALOG_PATH.as_posix()}")
    catalog = read_json(catalog_path)
    catalog_id = str(catalog["catalog_id"])
    catalog_version = str(catalog["catalog_version"])
    entries = _catalog_entries(root, catalog_id, catalog_version)
    entries.extend(_schema_entries(root))
    templated = _template_entry(root)
    if templated is not None:
        entries.append(templated)
    entries.extend(_chain_entries(root))
    entries.extend(_generator_entries(root))
    entries.sort(key=lambda entry: entry["id"])
    document = dict(_header(root))
    document["table_version"] = 1
    document.update(
        {
            "entries": entries,
            "chain_releases": [],
            "known_versions": _known_versions(root, catalog_id),
            "frozen": _frozen_records(root),
            "exceptions": [],
            "excluded_classes": [],
        }
    )
    return validate_document(document, root)


if __name__ == "__main__":
    raise SystemExit("Use version_table.py adopt --dry-run")
