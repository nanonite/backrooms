#!/usr/bin/env python3
"""Checks for the #396 matched-source fusion evidence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[1]
ROOT = EVIDENCE.parents[2]
PROVENANCE = EVIDENCE / "provenance"
ROOM = EVIDENCE / "rooms/cathedral-loft"
FROZEN = [
    "godot_walk/project.godot",
    "godot_walk/scripts/player.gd",
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
]


def read(path: Path) -> dict:
    return json.loads(path.read_text())


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_frozen_files_match_pins() -> None:
    pins = read(PROVENANCE / "pinned_hashes.json")
    for entry in pins["frozen"]:
        assert sha256(ROOT / entry["path"]) == entry["sha256"]


def test_candidate_files_match_pins() -> None:
    pins = read(PROVENANCE / "pinned_hashes.json")
    for entry in pins["candidate"]:
        assert sha256(ROOT / entry["path"]) == entry["sha256"]


def test_specs_use_unique_layout_and_budget() -> None:
    spec = read(ROOM / "geometry_spec_unique_colmap.json")
    assert spec["loft"]["uv"]["uv_layout"] == "unique_two_sided"
    assert len(spec["stations"]) == 20
    assert spec["summary"]["triangle_budget"] <= 3000
    assert spec["loft"]["uv"]["wall_sheet_px"] == [4608, 512]


def test_geometry_gate_g4() -> None:
    geometry = read(PROVENANCE / "geometry.json")
    assert geometry["triangle_count"] <= geometry["triangle_budget"]
    assert geometry["gate_g4"]["pass"] is True
    assert geometry["dihedrals_degrees"]["all"]["near_180"] == 0


def test_projection_receipts_are_present() -> None:
    cathedral = read(PROVENANCE / "projection_cathedral_colmap.json")
    antelope = read(PROVENANCE / "projection_antelope_A.json")
    assert cathedral["uv_layout"] == "unique"
    assert cathedral["wall"]["coverage_fraction"] > 0.5
    assert antelope["arm"] == "antelope"


def test_controlled_fusion_g6_receipt() -> None:
    controlled = read(PROVENANCE / "controlled_fusion.json")
    assert controlled["gate_g6"]["explained_fraction"] >= 0.639
    assert controlled["gate_g6"]["pass"] is False  # energy band misses


def test_leave_one_out_is_now_nonzero() -> None:
    g7 = read(PROVENANCE / "leave_one_out.json")
    assert g7["cathedral"]["summary"]["median_explained_gain"] > 0.5
    assert g7["cathedral"]["records"]
    assert g7["antelope"]["records"]


def test_palette_receipt() -> None:
    palette = read(PROVENANCE / "palette.json")
    assert palette["palette"]["entries"] == 16
    assert "cathedral_colmap_wall" in palette["field_sheets"]


def test_level_coverage_receipt() -> None:
    coverage = read(PROVENANCE / "coverage_level_camera.json")
    assert coverage["arms"]["cathedral"]["wall"]["area_visible_fraction"] > 0.5
    assert coverage["arms"]["cathedral"]["ceiling"]["present"] is False


def test_no_derivative_sheet_in_evidence_tree() -> None:
    for path in EVIDENCE.rglob("*.png"):
        relative = path.relative_to(EVIDENCE)
        assert "crops" in relative.parts, relative


def test_matched_capture_comparison() -> None:
    comparison = read(PROVENANCE / "capture_comparison.json")
    for label in ("cathedral", "antelope"):
        assert comparison["pairs"][label]["aggregate"]["changed_pixel_fraction"] > 0.5
        assert comparison["pairs"][label]["aggregate"]["detail_energy_ratio"] > 1.0
