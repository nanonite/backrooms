"""Build the adoption proposal for the global version table (issue #295).

``adopt`` records the current state of the repository at ``table_version 1``.
The proposal is deterministic and validated against the table schema.
``version_table.py adopt --dry-run`` prints it; ``adopt --apply`` writes it with
the operator comment id that approves the baseline.

``catalog.json`` owns ``catalog_version`` (Amendment 1, A1.4). This module never
copies it into the table: the snapshot and index are not entries, and the
current catalog version is read through ``current_catalog_version``.
"""

from __future__ import annotations

import datetime
import re
from pathlib import Path
from typing import Any

from deterministic_json import ROOT, repo_relative, sha256_file
from version_table import (
    CATALOG_PATH,
    PIN_SUFFIX,
    TABLE_PATH,
    VersionTableError,
    current_index,
    python_const_assignments,
    read_json,
    validate_document,
    version_key,
)

CATALOG_DIR = Path("godot_walk/room_catalog")
VERSION_TOKEN = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._-]*$")
# The t6 chain has its own entry; the plain profile entry must not read it.
T6_FILE_PATTERN = "*-t6-v4.json"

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
    ("surface_coverage", "surface_coverage", "godot_walk/room_catalog/module_surface_palette_coverage_v0.6.0.json", "report_version"),
)

# (entry id, class, script, version const, owner, bump). Runtime layers and
# process contracts keep their literal; the table row proves it is intentional.
RUNTIME_PROCESS_CONST_ENTRIES = (
    ("module_acoustics_history", "module_acoustics", "godot_walk/scripts/module_acoustics.py", "SCRIPT_VERSION", "worker", "new_file_only"),
    ("process_open_scene_coverage", "process_contract", "godot_walk/scripts/open_scene_contract_v1.py", "CONTRACT_VERSION", "operator", "process_contract_change"),
    ("process_operator_label", "process_contract", "godot_walk/scripts/operator_label_records.py", "LABEL_VERSION", "operator", "process_contract_change"),
    ("process_operator_label_status", "process_contract", "godot_walk/scripts/operator_label_status.py", "REPORT_VERSION", "operator", "process_contract_change"),
    ("process_operator_preference", "process_contract", "godot_walk/scripts/operator_label_records.py", "PREFERENCE_VERSION", "operator", "process_contract_change"),
    ("process_picture_seed_review", "process_contract", "godot_walk/scripts/picture_seed_review_contract_v1.py", "REVIEW_SPEC_VERSION", "operator", "process_contract_change"),
    ("process_scene_category", "process_contract", "godot_walk/scripts/scene_category_v1.py", "CONTRACT_VERSION", "operator", "process_contract_change"),
    ("process_seed_review_receipts", "process_contract", "godot_walk/scripts/seed_review_receipts.py", "INDEX_SCHEMA_VERSION", "operator", "process_contract_change"),
    ("process_seed_review_workflow", "process_contract", "godot_walk/scripts/seed_review_workflow.py", "WORKFLOW_SPEC_VERSION", "operator", "process_contract_change"),
    ("runtime_maze_doors", "runtime_layer", "godot_walk/scripts/maze_doors.py", "LAYER_VERSION", "worker", "runtime_layer_change"),
    ("runtime_maze_exit", "runtime_layer", "godot_walk/scripts/maze_exit.py", "EXIT_LAYER_VERSION", "worker", "runtime_layer_change"),
    ("runtime_maze_follower_light", "runtime_layer", "godot_walk/scripts/maze_follower.py", "LIGHT_LAYER_VERSION", "worker", "runtime_layer_change"),
    ("runtime_maze_follower_reverb", "runtime_layer", "godot_walk/scripts/maze_follower.py", "REVERB_LAYER_VERSION", "worker", "runtime_layer_change"),
    ("runtime_maze_reroll", "runtime_layer", "godot_walk/scripts/maze_reroll.py", "ALGORITHM_VERSION", "worker", "runtime_layer_change"),
    ("runtime_maze_rewire", "runtime_layer", "godot_walk/scripts/maze_rewire.py", "RUNTIME_LAYER_VERSION", "worker", "runtime_layer_change"),
    ("runtime_maze_run_save", "runtime_layer", "godot_walk/scripts/maze_run_save.py", "SAVE_VERSION", "worker", "runtime_layer_change"),
    ("runtime_maze_run_save_cache", "runtime_layer", "godot_walk/scripts/maze_run_save.py", "CACHE_KEY_VERSION", "worker", "runtime_layer_change"),
    ("runtime_maze_surface", "runtime_layer", "godot_walk/scripts/maze_surface.py", "SURFACE_LAYER_VERSION", "worker", "runtime_layer_change"),
)

# (class, reason, ((script, const), ...)) for versions that describe a tool or
# a policy instead of a committed artifact.
EXCLUDED_CONST_GROUPS = (
    (
        "policy",
        "The version describes a local guard policy, not a committed artifact; a policy change is reviewed with its code.",
        (
            ("godot_walk/scripts/psx_design_round_resources.py", "GPU_GUARD_POLICY_VERSION"),
            ("godot_walk/scripts/source_ingestion_preflight.py", "INGESTION_GUARD_POLICY_VERSION"),
        ),
    ),
    (
        "tool_provenance",
        "The version describes a tool run or its report, not a committed artifact; tool outputs carry their own hashes.",
        (
            ("godot_walk/scripts/footstep_audit.py", "SCRIPT_VERSION"),
            ("godot_walk/scripts/generate_footstep_audio.py", "SCRIPT_VERSION"),
            ("godot_walk/scripts/generate_palette_0_3_0_textures.py", "SCRIPT_VERSION"),
            ("godot_walk/scripts/generate_surface_variants.py", "SCRIPT_VERSION"),
            ("godot_walk/scripts/freeview_embedding_cache.py", "PREPROCESSING_VERSION"),
            ("godot_walk/scripts/freeview_image_collections.py", "TOOL_VERSION"),
            ("godot_walk/scripts/run_freeview_consensus.py", "TOOL_VERSION"),
            ("godot_walk/scripts/run_freeview_picture_consensus.py", "TOOL_VERSION"),
        ),
    ),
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


def _newest(versions: list[str]) -> str:
    if not versions:
        raise VersionTableError("No version was found for a table entry")
    return max(versions, key=version_key)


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


def _first_existing(
    root: Path, patterns: tuple[str, ...], exclude: tuple[str, ...] = ()
) -> Path:
    for pattern in patterns:
        matches = [
            path
            for path in sorted(root.glob(pattern))
            if not any(path.match(blocked) for blocked in exclude)
        ]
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


def _index_entries(root: Path) -> list[dict[str, Any]]:
    """The index generator and the pin register, both derived from the catalog.

    The generator entry stores the generator version only. Its path is derived
    from ``current_index`` at load time (Amendment 2, G1).
    """
    _, index, _ = current_index(root)
    entries = [
        _entry(
            "library_index_generator",
            "library_index_generator",
            "index_generator_version",
            str(index["index_generator_version"]),
            owner="worker",
            bump="worker_write_then_operator_accept",
            reader="library_index.load_verified_index",
        )
    ]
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
                f"properties.{field}.const",
                _const_version(document, field, relative),
                path=relative,
                sha256=_relative_digest(root, relative),
                owner="operator",
                bump="operator",
            )
        )
    return entries


def _template_entry(root: Path) -> dict[str, Any] | None:
    """The template version that the module profiles carry in template_ref.

    The template document has no machine field of its own, so the entry records
    the profiles that cite it. Amendment 1 A1.4 keeps the doc hash in those
    profiles, not in a second stored copy here.
    """
    patterns = next(patterns for entry_id, _, patterns, _ in CHAIN_ENTRIES if entry_id == "module_profile")
    matches = [
        path
        for path in sorted(root.glob(patterns[0]))
        if not path.match(T6_FILE_PATTERN)
    ]
    if not matches:
        return None
    profile = read_json(matches[0])
    reference = profile.get("template_ref")
    if not isinstance(reference, dict) or "version" not in reference:
        return None
    return _entry(
        "generation_template",
        "generation_template",
        "template_ref.version",
        str(reference["version"]),
        path_globs=patterns,
        owner="operator",
        bump="operator",
    )


def _chain_entries(root: Path) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for entry_id, class_, patterns, field in CHAIN_ENTRIES:
        exclude = (T6_FILE_PATTERN,) if entry_id == "module_profile" else ()
        source = _first_existing(root, patterns, exclude)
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


def _const_entries(root: Path) -> list[dict[str, Any]]:
    """Runtime layers, process contracts and the history acoustic const."""
    entries: list[dict[str, Any]] = []
    for entry_id, class_, relative, const, owner, bump in RUNTIME_PROCESS_CONST_ENTRIES:
        text = (root / relative).read_text(encoding="utf-8")
        value = python_const_assignments(text).get(const)
        if value is None:
            raise VersionTableError(f"{relative} has no version const {const}")
        history_only = entry_id == "module_acoustics_history"
        entries.append(
            {
                "id": entry_id,
                "class": class_,
                "path": relative,
                "version_field": const,
                "version": value,
                "owner": owner,
                "bump": bump,
                "newest_only": not history_only,
                "history_only": history_only,
            }
        )
    return entries


def _excluded_classes(root: Path) -> list[dict[str, Any]]:
    """Tool and policy versions, each admitted only with a recorded reason."""
    del root
    today = datetime.datetime.now(tz=datetime.timezone.utc).date().isoformat()
    return [
        {
            "class": class_,
            "reason": reason,
            "issue": 335,
            "approved_by": "operator",
            "date": today,
            "members": [{"path": path, "const": const} for path, const in members],
        }
        for class_, reason, members in EXCLUDED_CONST_GROUPS
    ]


def _known_versions(root: Path) -> dict[str, list[str]]:
    catalog_dir = root / CATALOG_DIR
    known = {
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
    known["map_generator"] = sorted(map_versions, key=version_key)
    return {name: sorted(set(values), key=version_key) for name, values in known.items()}


def _approval_issues(root: Path) -> list[int]:
    """Generate the approved receipt issue ids from the committed receipts."""
    directory = root / CATALOG_DIR / "operator_approval_receipts"
    issues: set[int] = set()
    for path in sorted(directory.glob("*.json")):
        issue = read_json(path).get("issue_id")
        if isinstance(issue, int) and not isinstance(issue, bool) and issue >= 1:
            issues.add(issue)
    if not issues:
        raise VersionTableError("Adopt found no approval receipt issue ids")
    return sorted(issues)


def _frozen_records(root: Path) -> list[dict[str, Any]]:
    """Every frozen file and its hash.

    The table's own hash pin is not a frozen record: it hashes the table that
    would contain it, so the table cannot record its own pin. ``check``
    verifies that pin as ``table_hash_changed`` instead.
    """
    records: dict[str, dict[str, Any]] = {}
    table_pin = f"{TABLE_PATH.as_posix()}{PIN_SUFFIX}"
    for pattern, reason in FROZEN_PATTERNS:
        for path in sorted(root.glob(pattern)):
            if not path.is_file() or path.is_symlink():
                continue
            relative = repo_relative(path, root)
            if relative == table_pin:
                continue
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
    catalog = read_json(root / CATALOG_PATH)
    catalog_id = catalog.get("catalog_id") if isinstance(catalog, dict) else None
    return {
        "schema_version": 1,
        "table_version": 1,
        "catalog_id": str(catalog_id),
        "approved_by": "operator",
        "issue": 295,
        "comment_id": 0,
        "date": datetime.datetime.now(tz=datetime.timezone.utc).date().isoformat(),
    }


def build_proposed_table(root: Path = ROOT) -> dict[str, Any]:
    """Build the table that ``adopt`` would write at ``table_version 1``.

    The document is deterministic: two calls over an unchanged tree return the
    same bytes. This function writes nothing.
    """
    catalog_path = root / CATALOG_PATH
    if not catalog_path.is_file():
        raise VersionTableError(f"Adopt cannot find {CATALOG_PATH.as_posix()}")
    entries = _index_entries(root)
    entries.extend(_schema_entries(root))
    templated = _template_entry(root)
    if templated is not None:
        entries.append(templated)
    entries.extend(_chain_entries(root))
    entries.extend(_generator_entries(root))
    entries.extend(_const_entries(root))
    entries.sort(key=lambda entry: entry["id"])
    document = dict(_header(root))
    document["table_version"] = 1
    document.update(
        {
            "entries": entries,
            "chain_releases": [],
            "known_versions": _known_versions(root),
            "frozen": _frozen_records(root),
            "exceptions": [],
            "history_readers": [],
            "excluded_classes": _excluded_classes(root),
            "approval_issues": _approval_issues(root),
        }
    )
    return validate_document(document, root)


if __name__ == "__main__":
    raise SystemExit("Use version_table.py adopt --dry-run")
