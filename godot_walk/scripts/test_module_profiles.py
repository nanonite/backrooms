"""Backfilled module profiles for the current and frozen admitted chains."""

from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import backfill_module_profiles as backfill
import module_metadata as metadata
import template_validate as tv
import version_table
from deterministic_json import ROOT, sha256_file
from module_profile import PLACEHOLDER_CIRCULATION_ROLE, PROFILE_VERSION, SURFACES

TEMPLATE = ROOT / "docs/GENERATIVE_MAP_TEMPLATE_PROPOSAL.md"
SNAPSHOT_DIR = ROOT / "godot_walk/room_catalog/catalog_snapshots"
SOURCE_ID = re.compile(r"^(video|picture-set)-[0-9a-f]{16}$")

EXPECTED = backfill.expected_profiles()
EXPECTED_V3 = backfill.expected_profiles_v3()
PROFILE_PATHS = [item.path for item in EXPECTED]
PROFILES = {item.module_id: json.loads(item.path.read_text(encoding="utf-8")) for item in EXPECTED}


def profile(module_id: str) -> dict[str, Any]:
    return PROFILES[module_id]


def accepted_flags(value: Any, path: tuple[str, ...] = ()) -> list[tuple[str, Any]]:
    """Every key that looks like an acceptance flag, wherever it appears."""
    flags: list[tuple[str, Any]] = []
    if isinstance(value, dict):
        for key, child in value.items():
            child_path = path + (key,)
            if "accept" in key.lower() or "approv" in key.lower():
                flags.append((".".join(child_path), child))
            flags.extend(accepted_flags(child, child_path))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            flags.extend(accepted_flags(child, path + (str(index),)))
    return flags


# --- inventory ------------------------------------------------------------


def test_current_chain_has_fifteen_admitted_modules() -> None:
    assert len(EXPECTED) == backfill.ADMITTED_MODULE_COUNT == 15
    assert len(backfill.legacy_profiles()) == backfill.LEGACY_MODULE_COUNT == 11
    assert len({item.module_id for item in EXPECTED}) == 15


def test_the_current_chain_reads_the_index_from_the_version_table() -> None:
    index_path, index, _ = version_table.current_index()
    expected = backfill.expected_profiles(ROOT)
    assert index_path.name == f"godot_psx_room_kit-{index['catalog_version']}.json"
    assert all(
        item.record["catalog_snapshot_sha256"] == index["snapshot_sha256"]
        for item in expected
    )


def test_expected_profiles_rejects_a_superseded_index(tmp_path: Path) -> None:
    catalog_dir = tmp_path / "godot_walk/room_catalog"
    index_dir = catalog_dir / "library_index"
    index_dir.mkdir(parents=True)
    (catalog_dir / "catalog.json").write_text(
        json.dumps(
            {"catalog_id": "godot_psx_room_kit", "catalog_version": "9.9.9"}
        ),
        encoding="utf-8",
    )
    stale = index_dir / "godot_psx_room_kit-9.9.9.json"
    stale.write_text(
        (ROOT / "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.15.0.json").read_text(
            encoding="utf-8"
        ),
        encoding="utf-8",
    )

    with pytest.raises(backfill.BackfillError, match="superseded index"):
        backfill.expected_profiles(tmp_path)


def test_frozen_chain3_keeps_thirteen_admitted_profiles() -> None:
    assert len(EXPECTED_V3) == 13
    assert len({item.module_id for item in EXPECTED_V3}) == 13
    for item in EXPECTED_V3:
        assert item.path.is_file()


def test_committed_profile_paths_are_exactly_the_expected_sidecars() -> None:
    assert set(tv.module_profile_paths()) == set(PROFILE_PATHS)
    assert len(tv.module_profile_paths()) == 15


def test_profile_locations_never_overwrite_frozen_records() -> None:
    for path in PROFILE_PATHS:
        relative = path.relative_to(ROOT).as_posix()
        assert relative.startswith(backfill.PROFILE_DIR.as_posix() + "/") or (
            relative.endswith("/" + backfill.SOURCE_PROFILE_NAME)
            and relative.startswith(backfill.SOURCE_ROOM_PREFIX)
        ), relative


# --- schema and frozen references ----------------------------------------


@pytest.mark.parametrize("module_id", sorted(PROFILES), ids=sorted(PROFILES))
def test_profile_validates_with_every_frozen_reference(module_id: str) -> None:
    assert tv.module_profile_errors(profile(module_id)) == []


@pytest.mark.parametrize("module_id", sorted(PROFILES), ids=sorted(PROFILES))
def test_profile_keeps_its_poetics_identity_and_hash(module_id: str) -> None:
    record = profile(module_id)
    reference = record["poetics_ref"]
    poetics_path = ROOT / reference["path"]
    assert poetics_path.is_file()
    assert sha256_file(poetics_path) == reference["sha256"]
    poetics = json.loads(poetics_path.read_text(encoding="utf-8"))
    assert poetics["metadata_status"] == "operator_accepted"
    assert (record["module_id"], record["version"]) == (
        poetics["module_id"],
        poetics["version"],
    )
    assert record["catalog_snapshot_sha256"] == poetics["catalog_snapshot_sha256"]


@pytest.mark.parametrize("module_id", sorted(PROFILES), ids=sorted(PROFILES))
def test_profile_references_a_committed_catalog_snapshot(module_id: str) -> None:
    digest = profile(module_id)["catalog_snapshot_sha256"]
    snapshots = {
        sha256_file(path) for path in sorted(SNAPSHOT_DIR.glob("*.json"))
    }
    assert digest in snapshots


def test_every_profile_references_the_approved_template() -> None:
    expected = {
        "version": "generation-template-0.1.0",
        "path": "docs/GENERATIVE_MAP_TEMPLATE_PROPOSAL.md",
        "sha256": sha256_file(TEMPLATE),
    }
    for module_id in PROFILES:
        assert profile(module_id)["template_ref"] == expected


# --- mechanical derivation ------------------------------------------------


@pytest.mark.parametrize("module_id", sorted(PROFILES), ids=sorted(PROFILES))
def test_mechanical_fields_still_match_the_frozen_inputs(module_id: str) -> None:
    actual = profile(module_id)
    expected = next(item.record for item in EXPECTED if item.module_id == module_id)
    assert backfill.mechanical_projection(actual) == backfill.mechanical_projection(
        expected
    )


@pytest.mark.parametrize("module_id", sorted(PROFILES), ids=sorted(PROFILES))
def test_surface_and_acoustic_tags_match_the_resolved_sidecar(module_id: str) -> None:
    resolved = metadata.acoustics_record(f"{module_id}@1")
    assert resolved is not None
    _path, acoustic = resolved
    tag = acoustic["acoustic"]
    record = profile(module_id)
    assert record["acoustics"]["tag"] == tag
    assert record["acoustics"]["status"] == "tag_only"
    for surface in SURFACES:
        assert record["surfaces"][surface]["acoustic"] == tag


@pytest.mark.parametrize("module_id", sorted(PROFILES), ids=sorted(PROFILES))
def test_origins_and_translation_chains_match_the_poetics(module_id: str) -> None:
    record = profile(module_id)
    poetics = json.loads(
        (ROOT / record["poetics_ref"]["path"]).read_text(encoding="utf-8")
    )
    if record["origin"] == "authored_kit":
        assert record["source_id"] is None
        assert record["translation_chain"] == []
        return
    assert SOURCE_ID.fullmatch(record["source_id"])
    assert record["translation_chain"]
    assert record["translation_chain"][0]["stage"] == "direct_frame"
    assert record["translation_chain"] == poetics["translation_chain"]


# --- unreviewed placeholders ---------------------------------------------


@pytest.mark.parametrize("module_id", sorted(PROFILES), ids=sorted(PROFILES))
def test_semantic_fields_are_unreviewed_placeholders(module_id: str) -> None:
    record = profile(module_id)
    assert record["profile_version"] == PROFILE_VERSION == "module-profile-0.3.0"
    assert record["roles"]["map_role"] == record["roles"]["form_role"]
    assert record["roles"]["semantic_tags"] == []
    assert record["roles"]["sightline_tags"] == []
    assert record["roles"]["circulation_role"] == PLACEHOLDER_CIRCULATION_ROLE
    for field in ("tension", "dread", "curiosity", "safety", "anomaly"):
        assert record["mood"][field] is None
    assert record["mood"]["tags"] == []
    assert record["mood"]["evidence"] == []
    assert record["lighting"]["status"] == "unknown"
    assert record["lighting"]["tier"] is None
    assert record["lighting"]["evidence"] == []
    assert record["scale"]["status"] == "uncalibrated"
    assert record["scale"]["anchor"] is None
    assert record["scale"]["evidence"] == []
    assert record["acoustics"]["absorption"]["status"] == "unknown"
    assert record["acoustics"]["absorption"]["confidence"] == 0.0
    assert record["acoustics"]["probe"] == {
        "probe_version": None,
        "mean_distance_m": None,
        "max_distance_m": None,
        "ceiling_height_m": None,
        "openness": None,
        "room_size": None,
        "damping": None,
        "wet": None,
        "predelay_msec": None,
        "sample_points": [],
        "evidence": [],
    }
    for surface in SURFACES:
        assert record["surfaces"][surface]["palette_id"] is None
    assert record["runtime"]["mutation_eligible"] is False
    assert record["runtime"]["mutation_classes"] == []
    if module_id in {
        "video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1",
        "video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1",
    }:
        assert record["eligibility"]["catalog_layout_eligible"] is True
    else:
        assert record["eligibility"]["catalog_layout_eligible"] in (None, False)


@pytest.mark.parametrize("module_id", sorted(PROFILES), ids=sorted(PROFILES))
def test_no_accepted_or_approved_flag_is_set(module_id: str) -> None:
    assert accepted_flags(profile(module_id)) == []


# --- backfill script ------------------------------------------------------


def test_backfill_check_is_clean() -> None:
    assert backfill.check() == []


def test_backfill_build_is_idempotent() -> None:
    results = backfill.build()
    assert len(results) == 15
    assert {result["status"] for result in results} == {"unchanged"}


def test_backfill_check_detects_changed_mechanical_content() -> None:
    record = copy.deepcopy(profile(min(PROFILES)))
    changed = copy.deepcopy(record)
    changed["shape"]["area_m2"] += 1.0
    assert backfill._projection_errors(
        backfill.mechanical_projection(changed),
        backfill.mechanical_projection(record),
    )
