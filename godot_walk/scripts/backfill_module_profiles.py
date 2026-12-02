"""Backfill the newest module profile sidecars for the admitted library modules.

The profile is a derived projection of an operator-accepted module_poetics record.
This script never edits a poetics record, a module scene, the catalog or a
catalog snapshot. Kit modules get a flat sidecar in ``room_catalog/module_profiles``;
source-room modules get ``module_profile_v3.json`` beside their newest accepted
poetics record.

Issue #311 rebuilt the strict chain for all twelve admitted modules against the
``0.12.0`` index. Issue #318 rebuilt chain 3 against ``0.14.0`` with thirteen
modules. Issue #317 rebuilt chain 4 against ``0.15.0`` and added the two
tested chevron socket variants (fifteen modules). Older profiles stay
byte-identical as history. ``frozen_legacy_profiles()`` still exposes the original eleven
chain-1 profiles because the pinned ``module_acoustics_v0.2.0.json`` measurement
is reproduced from them.

Only mechanical fields are derived here. Semantic fields (roles, mood, lighting,
scale, absorption) are written as explicit unreviewed placeholders and are the
operator's to accept or edit later; see docs/GENERATIVE_MAP_TEMPLATE_PROPOSAL.md
sections 4.2, 4.5 and 6.5.

Usage:
    python3 godot_walk/scripts/backfill_module_profiles.py build
    python3 godot_walk/scripts/backfill_module_profiles.py check
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import template_validate as tv
from deterministic_json import (
    ROOT,
    canonical_bytes,
    plan_write,
    repo_relative,
    sha256_bytes,
    sha256_file,
    write_new,
)
from gmap_library import accepted_path
from library_index import load_json, load_verified_index
from module_metadata_lookup import resolve_accepted_metadata
from module_poetics_paths import SOURCE_ROOM_PREFIX
from module_profile import SURFACES, build_profile
from version_table import (
    current_catalog_version,
    current_chain_file_version,
    current_index,
)

# History only. The live chain reads the table (plan section 9 row 5); chain 3
# and chain 1 keep the indexes they were built against as explicit arguments.
CHAIN3_HISTORY_INDEX = Path(
    "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.14.0.json"
)
FROZEN_HISTORY_INDEX = Path(
    "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.5.0.json"
)
CHEVRON_V2_MODULE_ID = (
    "video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1"
)
WOODEN_HALL_MODULE_ID = (
    "video_c9115d943f6c3fe4_wooden_verdure_hall_v2_north_south_socket_v1"
)
CHEVRON_CORRIDOR_V2_MODULE_ID = (
    "video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1"
)
CHEVRON_CROSS_CORRIDOR_V2_MODULE_ID = (
    "video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1"
)
LEGACY_MODULE_IDS = (
    "godot_early_pocket_pass_through_v1",
    "godot_early_pocket_single_west_v1",
    "godot_early_pocket_three_way_v1",
    "godot_later_bay_column_bounded_v1",
    "godot_source_textured_large_room_hall_end_v1",
    "godot_source_textured_large_room_v1",
    "godot_gopro_industrial_hall_frame1097_v1",
    "godot_gopro_industrial_hall_south_socket_v1",
    "video_b9161c467ed2d30a_bill_viola_single_room_v1",
    "video_ccf9722164a0bdc8_debris_window_rock_room_v1",
    "video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1",
)
ADMITTED_MODULE_IDS = (
    *LEGACY_MODULE_IDS,
    CHEVRON_V2_MODULE_ID,
    WOODEN_HALL_MODULE_ID,
    CHEVRON_CORRIDOR_V2_MODULE_ID,
    CHEVRON_CROSS_CORRIDOR_V2_MODULE_ID,
)
CHAIN3_MODULE_IDS = tuple(
    module_id
    for module_id in ADMITTED_MODULE_IDS
    if module_id
    not in {CHEVRON_CORRIDOR_V2_MODULE_ID, CHEVRON_CROSS_CORRIDOR_V2_MODULE_ID}
)
PROFILE_DIR = Path("godot_walk/room_catalog/module_profiles")
LEGACY_PROFILE_DIR = PROFILE_DIR
CHAIN3_SOURCE_PROFILE_NAME = "module_profile_v3.json"
FROZEN_SOURCE_PROFILE_NAME = "module_profile_v1.json"
# The eleven legacy modules keep chain-1 frozen profiles for the pinned 0.2.0
# acoustic projection; the newest chain is read from the version table.
LEGACY_MODULE_COUNT = 11
ADMITTED_MODULE_COUNT = 15
CHAIN3_MODULE_COUNT = 13
SHAPE_MECHANICAL_FIELDS = (
    "footprint_xz",
    "bbox_xz",
    "area_m2",
    "vertex_count",
    "aspect",
    "convexity",
    "rectilinear",
    "primitive",
    "shape_stage",
    "symmetry",
)
EXIT_MECHANICAL_FIELDS = (
    "socket_id",
    "kind",
    "compatibility_type",
    "width_m",
    "elevation_m",
    "tested_pair_ids",
    "provenance",
)


class BackfillError(ValueError):
    """An admitted module cannot be projected into a profile."""


@dataclass(frozen=True)
class ExpectedProfile:
    """One admitted module and the record derived from its frozen inputs."""

    module_id: str
    version: int
    path: Path
    record: dict[str, Any]


def profile_path(entry: dict[str, Any], root: Path = ROOT) -> Path:
    """Newest chain profile; mirrors the two locations in section 4.2.

    The chain token comes from the current ``chain_releases[]`` row, so a
    catalog bump moves the expected sidecar with the table instead of needing
    a code edit.
    """
    token = current_chain_file_version("profile_file_version", root=root)
    room_dir = entry.get("room_dir")
    if room_dir and room_dir.startswith(SOURCE_ROOM_PREFIX):
        return root / room_dir / f"module_profile_{token}.json"
    return root / PROFILE_DIR / f"{entry['module_id']}-{token}.json"


def chain3_profile_path(entry: dict[str, Any], root: Path = ROOT) -> Path:
    """The frozen chain-3 location used by its historical validator."""
    room_dir = entry.get("room_dir")
    if room_dir and room_dir.startswith(SOURCE_ROOM_PREFIX):
        return root / room_dir / CHAIN3_SOURCE_PROFILE_NAME
    return root / PROFILE_DIR / f"{entry['module_id']}-v3.json"


def frozen_profile_path(entry: dict[str, Any], root: Path = ROOT) -> Path:
    """Chain-1 profile, kept byte-identical for the pinned 0.2.0 measurement."""
    room_dir = entry.get("room_dir")
    if room_dir and room_dir.startswith(SOURCE_ROOM_PREFIX):
        return root / room_dir / FROZEN_SOURCE_PROFILE_NAME
    return root / LEGACY_PROFILE_DIR / f"{entry['module_id']}-v1.json"


def _checked_poetics(
    entry: dict[str, Any], index: dict[str, Any], index_sha256: str, root: Path
) -> tuple[dict[str, Any], str]:
    resolved = resolve_accepted_metadata(
        entry, index["catalog_version"], index_sha256, root
    )
    if not resolved.found:
        raise BackfillError(
            f"{entry['module_id']} has no operator-accepted poetics record: "
            f"{resolved.reason}"
        )
    record = resolved.record
    if (
        record.get("module_id") != entry["module_id"]
        or record.get("version") != entry["version"]
    ):
        raise BackfillError(f"{entry['module_id']} poetics identity does not match the index")
    if record.get("catalog_snapshot_sha256") != index["snapshot_sha256"]:
        raise BackfillError(f"{entry['module_id']} poetics cites another snapshot")
    return record, repo_relative(resolved.path, root)


def _profiles_from_loaded_index(
    index_path: Path,
    index: dict[str, Any],
    module_ids: tuple[str, ...],
    path_for,
    root: Path,
) -> list[ExpectedProfile]:
    index_sha256 = sha256_file(index_path)
    by_id = {entry["module_id"]: entry for entry in index["modules"]}
    missing = [module_id for module_id in module_ids if module_id not in by_id]
    if missing:
        raise BackfillError(
            f"{index_path.name} does not admit {', '.join(missing)}"
        )
    expected = []
    for module_id in module_ids:
        entry = by_id[module_id]
        poetics, poetics_path = _checked_poetics(entry, index, index_sha256, root)
        record = build_profile(
            poetics, poetics_path, entry, index["snapshot_sha256"], root
        )
        expected.append(
            ExpectedProfile(
                entry["module_id"], entry["version"], path_for(entry, root), record
            )
        )
    return expected


def _resolve_index_path(index_path: Path, root: Path) -> Path:
    """Absolute path for an explicit history argument or a CLI path."""
    return index_path if index_path.is_absolute() else root / index_path


def _profiles_from_index(
    index_path: Path, module_ids: tuple[str, ...], path_for, root: Path
) -> list[ExpectedProfile]:
    """Load one history index from its recorded path, then project the profiles."""
    resolved = _resolve_index_path(index_path, root)
    index = load_verified_index(resolved, root)
    return _profiles_from_loaded_index(resolved, index, module_ids, path_for, root)


def _current_index_document(root: Path) -> tuple[Path, dict[str, Any]]:
    """The current index, refusing a document that names another catalog version."""
    index_path, index, _ = current_index(root)
    version = current_catalog_version(root)
    if index.get("catalog_version") != version:
        raise BackfillError(
            f"{index_path.name} is a superseded index: it names catalog "
            f"{index.get('catalog_version')}, not the current {version}"
        )
    return index_path, index


def expected_profiles(root: Path = ROOT) -> list[ExpectedProfile]:
    """Derive the newest profile for every admitted module from the current index."""
    index_path, index = _current_index_document(root)
    expected = _profiles_from_loaded_index(
        index_path, index, ADMITTED_MODULE_IDS, profile_path, root
    )
    if len(expected) != ADMITTED_MODULE_COUNT:
        raise BackfillError(
            f"expected {ADMITTED_MODULE_COUNT} profiles, found {len(expected)}"
        )
    return expected


def expected_profiles_v3(
    root: Path = ROOT, index_path: Path = CHAIN3_HISTORY_INDEX
) -> list[ExpectedProfile]:
    """Reproduce the frozen 0.14.0 / chain-3 projection for historical checks."""
    expected = _profiles_from_index(
        index_path, CHAIN3_MODULE_IDS, chain3_profile_path, root
    )
    if len(expected) != CHAIN3_MODULE_COUNT:
        raise BackfillError(f"expected {CHAIN3_MODULE_COUNT} chain-3 profiles, found {len(expected)}")
    return expected


def frozen_legacy_profiles(
    root: Path = ROOT, index_path: Path = FROZEN_HISTORY_INDEX
) -> list[ExpectedProfile]:
    """The original eleven chain-1 profiles, reproduced from the frozen 0.5.0 index."""
    resolved = _resolve_index_path(index_path, root)
    index = load_verified_index(resolved, root)
    entries = index["modules"]
    if len(entries) != LEGACY_MODULE_COUNT:
        raise BackfillError(
            f"expected {LEGACY_MODULE_COUNT} legacy modules, found {len(entries)}"
        )
    expected = []
    for entry in entries:
        source = accepted_path(entry, root)
        if not source.is_file():
            raise BackfillError(
                f"{entry['module_id']} has no operator-accepted poetics record"
            )
        poetics = load_json(source)
        if poetics.get("metadata_status") != "operator_accepted":
            raise BackfillError(f"{entry['module_id']} poetics is not operator-accepted")
        poetics_path = repo_relative(source, root)
        record = build_profile(
            poetics, poetics_path, entry, index["snapshot_sha256"], root
        )
        expected.append(
            ExpectedProfile(
                entry["module_id"],
                entry["version"],
                frozen_profile_path(entry, root),
                record,
            )
        )
    return expected


def legacy_profiles(root: Path = ROOT) -> list[ExpectedProfile]:
    """Alias kept for the pinned 0.2.0 acoustic generator; frozen chain 1 only."""
    return frozen_legacy_profiles(root)


def build(root: Path = ROOT) -> list[dict[str, str]]:
    """Write missing chain-3 profiles; refuse to overwrite different content."""
    results = []
    for expected in expected_profiles(root):
        data = canonical_bytes(expected.record)
        status = plan_write(expected.path, data)
        if status == "create":
            write_new(expected.path, data)
        results.append(
            {
                "module_id": expected.module_id,
                "path": repo_relative(expected.path, root),
                "sha256": sha256_bytes(data),
                "status": status,
            }
        )
    return results


def mechanical_projection(record: dict[str, Any]) -> dict[str, Any]:
    """The fields #215 owns; later template issues may edit the rest."""
    return {
        "module_id": record["module_id"],
        "version": record["version"],
        "source_id": record["source_id"],
        "origin": record["origin"],
        "poetics_ref": record["poetics_ref"],
        "catalog_snapshot_sha256": record["catalog_snapshot_sha256"],
        "template_ref": record["template_ref"],
        "shape": {
            field: record["shape"].get(field) for field in SHAPE_MECHANICAL_FIELDS
        },
        "exits": [
            {field: exit_record.get(field) for field in EXIT_MECHANICAL_FIELDS}
            for exit_record in record["exits"]
        ],
        "surface_acoustics": {
            surface: record["surfaces"][surface]["acoustic"] for surface in SURFACES
        },
        "acoustics_tag": record["acoustics"]["tag"],
        "eligibility": record["eligibility"],
        "translation_chain": record["translation_chain"],
    }


def _projection_errors(actual: dict[str, Any], expected: dict[str, Any]) -> list[str]:
    if actual == expected:
        return []
    errors = []
    for key, expected_value in expected.items():
        if actual.get(key) != expected_value:
            errors.append(
                f"{key}: derived value changed "
                f"(expected {expected_value!r}, found {actual.get(key)!r})"
            )
    return errors


def check(root: Path = ROOT) -> list[str]:
    """Validate the committed chain-3 profiles against the frozen inputs and the schema."""
    errors: list[str] = []
    try:
        expected = expected_profiles(root)
    except (BackfillError, OSError, ValueError, KeyError) as error:
        return [f"cannot derive expected profiles: {error}"]
    expected_paths = {item.path for item in expected}
    committed_paths = set(tv.module_profile_paths(root))
    for missing in sorted(expected_paths - committed_paths):
        errors.append(f"{repo_relative(missing, root)}: missing")
    for extra in sorted(committed_paths - expected_paths):
        errors.append(f"{repo_relative(extra, root)}: unexpected module profile")
    for item in expected:
        label = repo_relative(item.path, root)
        if not item.path.is_file():
            continue
        try:
            actual = json.loads(item.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            errors.append(f"{label}: cannot read module profile: {error}")
            continue
        problems = tv.module_profile_errors(actual, root)
        errors.extend(f"{label}: {problem}" for problem in problems)
        if problems:
            continue
        projected = mechanical_projection(actual)
        errors.extend(
            f"{label}: {problem}"
            for problem in _projection_errors(projected, mechanical_projection(item.record))
        )
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "check"))
    arguments = parser.parse_args(argv)
    if arguments.command == "build":
        print(json.dumps(build(), indent=2, sort_keys=True))
        return 0
    problems = check()
    print(json.dumps({"valid": not problems, "errors": problems}, indent=2))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
