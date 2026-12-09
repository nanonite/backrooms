"""Evidence tests for the #387 pixel-art detail candidate (no Godot needed).

They prove the committed artifact set is self-consistent: every sheet is the one
its manifest describes, the recipes are the spec's recipes, the geometry inputs
are the base rooms' inputs, the frozen files are untouched, the catalog does not
know the new rooms, and the matched captures really are pose-identical.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-09-pixel-art-detail"
CANYON = ROOT / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
HALL = ROOT / "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms"

sys.path.insert(0, str(ROOT / "scripts/splat_pipeline"))

import pixel_detail


def load(path: Path) -> dict:
    return json.loads(path.read_text())


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


ROOMS = [
    {
        "slug": "slot-canyon-pixel-v1",
        "base": "slot-canyon-loft-v2",
        "dir": CANYON / "slot-canyon-pixel-v1",
        "base_dir": CANYON / "slot-canyon-loft-v2",
        "sheets": ["wall_section_sheet.png", "floor_sheet.png"],
    },
    {
        "slug": "industrial-hall-pixel-v1",
        "base": "industrial-hall-loft-v1",
        "dir": HALL / "industrial-hall-pixel-v1",
        "base_dir": HALL / "industrial-hall-loft-v1",
        "sheets": [
            "wall_section_sheet.png",
            "floor_sheet.png",
            "ceiling_sheet.png",
        ],
    },
]


def test_spec_matches_the_generator_registry() -> None:
    spec = load(EVIDENCE / "pixel_detail_spec.json")
    pixel_detail.validate_spec(spec)
    assert spec["issue"] == 387
    assert spec["compositor"]["pixel_size"] == 3
    assert spec["compositor"]["color_levels"] == 24


@pytest.mark.parametrize("room", ROOMS, ids=lambda room: room["slug"])
def test_every_sheet_is_the_manifest_output(room: dict) -> None:
    manifest = load(room["dir"] / "textures/pixel_detail_manifest.json")
    assert manifest["issue"] == 387
    assert manifest["no_new_source_frames"] is True
    assert manifest["no_super_resolution"] is True
    assert manifest["spec_sha256"] == digest(EVIDENCE / "pixel_detail_spec.json")
    assert set(manifest["sheets"]) == set(room["sheets"])
    for sheet in room["sheets"]:
        record = manifest["sheets"][sheet]
        assert record["output_sha256"] == digest(room["dir"] / "textures" / sheet)
        assert record["output_sha256"] != record["base_sha256"]
        assert int(record["stats"]["detail_stddev"] * 10000) > 40
        assert (
            abs(
                record["stats"]["output_mean_luminance"]
                - record["stats"]["base_mean_luminance"]
            )
            < 0.012
        )
        assert record["stats"]["final_levels"] == 0
        assert record["stats"]["detail_levels"] == 6
        assert record["stats"]["pixel_block"] == 3


@pytest.mark.parametrize("room", ROOMS, ids=lambda room: room["slug"])
def test_geometry_inputs_are_the_base_room_inputs(room: dict) -> None:
    spec = load(room["dir"] / "geometry_spec.json")
    base = load(room["base_dir"] / "geometry_spec.json")
    assert spec["candidate_id"] == room["slug"]
    assert spec["pixel_detail"]["base_room"].endswith(room["base"])
    assert spec["pixel_detail"]["geometry_unchanged"] is True
    assert spec["pixel_detail"]["uv_unchanged"] is True
    assert spec["stations"] == base["stations"]
    if "profile" in base:
        assert spec["profile"] == base["profile"]
    assert spec["loft"]["ring_count"] == base["loft"]["ring_count"]
    assert spec["loft"]["ring_vertex_count"] == base["loft"]["ring_vertex_count"]


def test_canyon_bake_is_reissued_unchanged() -> None:
    candidate = load(CANYON / "slot-canyon-pixel-v1/ao_bake.json")
    base = load(CANYON / "slot-canyon-loft-v2/ao_bake.json")
    spec = CANYON / "slot-canyon-pixel-v1/geometry_spec.json"
    assert candidate["geometry_spec_sha256"] == digest(spec)
    assert candidate["geometry_sha256"] == base["geometry_sha256"]
    assert candidate["vertices"] == base["vertices"]
    assert candidate["base_bake_sha256"] == digest(
        CANYON / "slot-canyon-loft-v2/ao_bake.json"
    )


def test_frozen_files_are_unchanged() -> None:
    frozen = {
        "godot_walk/room_catalog/catalog.json": "fffa4e49157e0364986aa5551de338b67777be8167ab9528f55dcc07cbc45a3a",
        "godot_walk/scripts/player.gd": "67746b987e8db645bb72bebd915d0ea263167c12d2e9fcb020ab72b07ab18c23",
        "godot_walk/project.godot": "a84e5567df657859d4265f2f36a9f2a18d2fe69ebf39f05b36bb95eadf59ccf7",
        "godot_walk/scenes/player.tscn": "2fc7064e58713029897facd54812886154f6661d8e4ba14c5f7a3d99bda5dbea",
        "godot_walk/room_catalog/MATERIAL_LANGUAGE.md": "0e479479da8069ecbce0a56914517e43fbfa6ae564b173c76aba6390587fcc86",
    }
    for relative, expected in frozen.items():
        assert digest(ROOT / relative) == expected, relative


def test_catalog_does_not_know_the_new_rooms() -> None:
    catalog = (ROOT / "godot_walk/room_catalog/catalog.json").read_text()
    for room in ROOMS:
        assert room["slug"] not in catalog


def test_matched_captures_are_pose_identical() -> None:
    comparison = load(EVIDENCE / "provenance/capture_comparison.json")
    assert comparison["issue"] == 387
    assert len(comparison["pairs"]) == 2
    for pair in comparison["pairs"]:
        assert pair["poses_identical"] is True
        assert pair["camera_identical"] is True
        assert pair["pose_count"] >= 9


def test_texel_density_is_recorded_per_surface() -> None:
    receipt = load(EVIDENCE / "provenance/pixel_sheets.json")
    densities = {
        sheet["key"]: sheet["density"]["texel_density_px_per_m_u"]
        for sheet in receipt["sheets"]
    }
    assert densities["canyon_wall"] == pytest.approx(108.784, abs=0.01)
    assert densities["canyon_floor"] == pytest.approx(101.489, abs=0.01)
    assert densities["hall_wall"] == pytest.approx(81.627, abs=0.01)
    assert densities["hall_floor"] == pytest.approx(61.22, abs=0.01)
    assert densities["hall_ceiling"] == pytest.approx(61.22, abs=0.01)
    for sheet in receipt["sheets"]:
        assert sheet["density"]["pixel_block_texels"] == 3
        assert sheet["density"]["clamped_motifs"] == []


def test_pinned_ledger_matches_the_tree() -> None:
    ledger = load(EVIDENCE / "provenance/pinned_hashes.json")
    for group in ("candidate", "base_rooms", "evidence", "frozen"):
        for record in ledger[group]:
            assert digest(ROOT / record["path"]) == record["sha256"], record["path"]
