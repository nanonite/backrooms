#!/usr/bin/env python3
"""Checks for the #397 density-matched fusion follow-up evidence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[1]
ROOT = EVIDENCE.parents[2]
PROVENANCE = EVIDENCE / "provenance"
CANDIDATE = (
    ROOT / "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft"
)
CATALOG = ROOT / "godot_walk/room_catalog/catalog.json"


def read(path: Path) -> dict:
    return json.loads(path.read_text())


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_frozen_files_match_pins() -> None:
    pins = read(PROVENANCE / "pinned_hashes.json")
    for entry in pins["frozen"]:
        assert sha256(ROOT / entry["path"]) == entry["sha256"]


def test_candidate_room_unchanged() -> None:
    pins = read(PROVENANCE / "pinned_hashes.json")
    for entry in pins["candidate"]:
        assert sha256(ROOT / entry["path"]) == entry["sha256"]


def test_atlas_resolution_is_density_matched() -> None:
    atlas = read(PROVENANCE / "atlas_resolution.json")
    wall = atlas["wall"]["choice"]
    floor = atlas["floor"]["choice"]
    assert wall["chosen_px"][0] < atlas["wall"]["reference_px"][0]
    assert floor["chosen_px"][0] < atlas["floor"]["reference_px"][0]
    assert 0.97 <= wall["achieved_over_target"] <= 1.03
    assert 0.97 <= floor["achieved_over_target"] <= 1.03
    assert abs(atlas["wall"]["source_median_px_per_m"] - 132.696) < 0.01
    assert abs(atlas["floor"]["source_median_px_per_m"] - 142.605) < 0.01


def test_g5_sampled_faces_are_not_upsampled() -> None:
    projection = read(PROVENANCE / "projection_density_matched.json")
    for surface in ("wall", "floor"):
        sampled = projection[surface]["density"]["sampled"]
        ratio = sampled["source_over_output_worst_axis"]
        assert ratio["min"] >= 1.0
        assert sampled["faces"] > 100
    assert projection["gate_g5"]["sampled_pass"] is True
    assert (
        0.95
        <= projection["comparison_to_396"]["this_wall_density_ratio_to_source"]
        <= 1.05
    )
    # #396's own receipt gives 173.2/132.7 = 1.31x; its report quotes 1.44x,
    # which does not reproduce from the committed density numbers.
    assert projection["comparison_to_396"]["wall_density_ratio_to_source"] > 1.25


def test_masked_faces_are_counted_by_reason() -> None:
    projection = read(PROVENANCE / "projection_density_matched.json")
    reasons = projection["wall"]["faces"]["reasons"]
    assert reasons["below_density"]["faces"] > 0
    assert reasons["grazing"]["faces"] > 0
    assert reasons["unseen"]["faces"] > 0
    assert projection["wall"]["faces"]["masked_area_fraction"] > 0.3


def test_g7_selects_overlapping_held_out_frames() -> None:
    g7 = read(PROVENANCE / "leave_one_out_overlap_g7.json")
    assert len(g7["selected_held_out"]) >= 3
    assert g7["selected_held_out"] == [
        row["frame"] for row in g7["overlap_table"] if row["eligible"]
    ]
    for row in g7["overlap_table"]:
        if row["eligible"]:
            assert row["covered_by_4_plus_area_fraction"] >= 0.90
            assert row["visible_area_m2"] >= 8.0
    assert len(g7["records"]) == len(g7["selected_held_out"])
    for record in g7["records"]:
        assert record["held_out"] in g7["selected_held_out"]


def test_g7_miss_is_explained_by_geometry() -> None:
    g7 = read(PROVENANCE / "leave_one_out_overlap_g7.json")
    assert g7["summary"]["gate_g7"]["pass"] is False
    ceiling = g7["summary"]["oracle_ceiling"]
    # The held-out frame texturing its own atlas is the instrument ceiling.
    assert 0.0 < ceiling["median_explained"] < 0.5
    geometry = read(PROVENANCE / "geometry_vs_points.json")
    assert geometry["point_to_wall_plan_m"]["median_m"] > 0.1
    assert geometry["high_frequency_implication"]["median_plan_error_px"] > 10.0
    assert geometry["camera_height_above_mesh_floor_m"]["median"] > 1.6


def test_oracle_ceiling_rises_with_density_but_stays_below_one() -> None:
    ladder = read(PROVENANCE / "oracle_ceiling_ladder.json")
    explained = [record["hf_explained_fraction"] for record in ladder["records"]]
    assert explained == sorted(explained)
    assert explained[-1] < 0.5
    assert explained[0] > 0.01


def test_g8_followup_reports_larger_and_dithered_palettes() -> None:
    palette = read(PROVENANCE / "palette_followup.json")
    variants = palette["controlled_patch"]["variants"]
    for label in (
        "rgb555_16",
        "rgb555_32",
        "rgb555_64",
        "rgb555_256",
        "dither_fs_16",
        "dither_ordered_16",
    ):
        assert label in variants
    assert palette["summary"]["best_variant"] in variants
    assert 0.0 <= palette["summary"]["best_explained"] <= 1.0


def test_matched_capture_comparison() -> None:
    comparison = read(PROVENANCE / "capture_comparison.json")
    pair = comparison["pairs"]["cathedral"]
    assert pair["reference_arm"] == "cathedral_swatch"
    assert pair["test_arm"] == "cathedral_matched"
    assert pair["aggregate"]["changed_pixel_fraction"] > 0.5
    assert pair["aggregate"]["detail_energy_ratio"] > 1.0
    assert len(pair["poses"]) >= 8


def test_no_derivative_frame_in_evidence_tree() -> None:
    for path in EVIDENCE.rglob("*.png"):
        raise AssertionError(f"derivative sheet in evidence tree: {path}")
    crops = sorted((EVIDENCE / "crops").glob("*.jpg"))
    assert len(crops) >= 8
    for path in crops:
        assert path.stat().st_size < 120_000


def test_no_catalog_entry_or_layout_flag() -> None:
    catalog_text = CATALOG.read_text()
    assert "cathedral-loft" not in catalog_text
    spec = read(CANDIDATE / "geometry_spec_unique_colmap.json")
    assert spec.get("layout_eligible") in (None, False)
    assert spec["loft"]["uv"]["uv_layout"] == "unique_two_sided"


def test_runtime_sheets_are_pinned_and_outside_repo() -> None:
    pins = read(PROVENANCE / "pinned_hashes.json")
    sheets = pins["runtime_derivative_sheets"]
    assert len(sheets) == 2
    for entry in sheets:
        path = Path(entry["path"])
        assert path.is_file()
        assert ROOT not in path.parents
        assert sha256(path) == entry["sha256"]
