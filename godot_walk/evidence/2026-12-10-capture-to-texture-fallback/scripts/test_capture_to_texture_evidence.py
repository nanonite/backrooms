#!/usr/bin/env python3
"""Tests over the committed #394 capture-to-texture fallback evidence.

The runtime sheets and captures are not committed (CC BY-SA derivatives), so
these tests read the provenance receipts, never the runtime images.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-capture-to-texture-fallback"
BASE_ROOM = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-v2"
)

FROZEN = {
    "godot_walk/room_catalog/catalog.json": "fffa4e49157e0364986aa5551de338b67777be8167ab9528f55dcc07cbc45a3a",
    "godot_walk/scripts/player.gd": "67746b987e8db645bb72bebd915d0ea263167c12d2e9fcb020ab72b07ab18c23",
    "godot_walk/project.godot": "a84e5567df657859d4265f2f36a9f2a18d2fe69ebf39f05b36bb95eadf59ccf7",
    "godot_walk/scenes/player.tscn": "2fc7064e58713029897facd54812886154f6661d8e4ba14c5f7a3d99bda5dbea",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md": "0e479479da8069ecbce0a56914517e43fbfa6ae564b173c76aba6390587fcc86",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(relative: str) -> dict:
    return json.loads((EVIDENCE / "provenance" / relative).read_text())


def test_frozen_files_are_byte_unchanged() -> None:
    for relative, expected in FROZEN.items():
        assert sha256(ROOT / relative) == expected


def test_pinned_hashes_cover_the_consumed_sources() -> None:
    pinned = load("pinned_hashes.json")
    assert pinned["issue"] == 394
    clip = pinned["consumed_inputs"]["clip"]
    assert clip["path"].endswith("slot-canyon-cathedral-gorge.mp4")
    assert clip["sha256"].startswith("c0cf28224e8110e9")
    assert clip["licence"] == "CC BY-SA 4.0"
    patch = pinned["consumed_inputs"]["polyhaven_patch"]
    assert patch["licence"] == "CC0"
    assert pinned["frozen_files_unchanged"] == FROZEN
    assert pinned["evidence_scripts"]


def test_sfm_is_the_perspective_only_local_window() -> None:
    sfm = load("sfm.json")
    assert sfm["issue"] == 394
    assert sfm["solver"]["cpu_only"] is True
    assert sfm["no_gpu"] is True
    assert sfm["window"]["start_s"] == 44.0
    assert sfm["window"]["duration_s"] == 4.0
    assert sfm["window"]["frame_count"] == 24
    reconstruction = sfm["reconstruction"]
    assert reconstruction["num_images"] == 24
    assert reconstruction["num_points3d"] > 5000
    assert reconstruction["mean_track_length"] > 5.0
    assert reconstruction["mean_reprojection_error_px"] < 1.5
    assert 900.0 < reconstruction["focal_px"] < 1800.0


def test_bridge_is_declared_not_metric() -> None:
    bridge = load("bridge.json")
    assert bridge["declared_anchor"]["eye_height_m"] == 1.6
    assert "cross-canyon" in bridge["status"]
    similarity = bridge["similarity"]
    assert similarity["scale_policy"].startswith("forced to loft path length")
    assert 1.4 < similarity["scale_m_per_sfm_unit"] < 1.6
    fit = bridge["fit"]
    assert fit["camera_count"] == 24
    assert fit["rms_residual_m"] > 1.0
    assert fit["combined_uncertainty_fraction"] >= 0.13
    assert bridge["scale_calibrated"] is False
    assert bridge["operator_approved"] is False


def test_projection_scores_g5_honestly() -> None:
    projection = load("projection.json")
    wall = projection["wall"]
    floor = projection["floor"]
    assert wall["coverage_fraction"] > 0.4
    assert floor["coverage_fraction"] > 0.4
    wall_density = wall["density"]
    floor_density = floor["density"]
    assert wall_density["face_count"] == 2360
    assert wall_density["gate_g5_pass"] is False
    assert floor_density["gate_g5_pass"] is False
    assert wall_density["source_px_per_output_texel"]["median"] >= 1.0
    assert wall_density["source_px_per_output_texel"]["conservative"] < 1.0
    assert projection["wall_sides"]["side_split_applied"] is True
    assert (
        projection["wall_sides"]["left_faces"] + projection["wall_sides"]["right_faces"]
        == 2360
    )
    # The base UV is shared by both walls; the candidate declares the split.
    assert "both walls onto the same u" in projection["parameters"]["wall_uv"]


def test_controlled_fusion_g6_is_scored_both_ways() -> None:
    controlled = load("controlled_fusion.json")
    assert controlled["views"]["count"] == 12
    assert controlled["views"]["jpeg_quality"] == 85
    assert controlled["fusion"]["no_ground_truth_used_for_alignment"] is True
    metrics = controlled["metrics"]
    assert metrics["hf_explained_fraction"] >= 0.639
    # The energy gate is the honest failure: denoising fusion removes noise HF.
    assert metrics["hf_energy_ratio"] < 0.8
    assert controlled["gate_g6"]["pass"] is False
    assert (
        controlled["single_view_metrics"]["hf_explained_fraction"]
        < metrics["hf_explained_fraction"]
    )


def test_leave_one_out_g7_cannot_transfer_across_canyons() -> None:
    leave_one_out = load("leave_one_out.json")
    assert len(leave_one_out["records"]) == 4
    for record in leave_one_out["records"]:
        assert record["fused"]["hf_explained_fraction"] < 0.05
    assert leave_one_out["summary"]["gate_g7_pass"] is False
    assert "cross-canyon" in leave_one_out["caveat"]


def test_palette_g8_reports_the_loss() -> None:
    palette = load("palette.json")
    assert palette["entries_per_surface"] == 16
    assert palette["rgb555"] is True
    assert len(palette["wall"]["entries_rgb"]) == 16
    assert len(palette["floor"]["entries_rgb"]) == 16
    assert palette["wall"]["mean_abs_rgb_shift"] > 3.0
    assert palette["gate_g8"]["pass"] is False
    assert palette["gate_g8"]["explained_fraction"] < 0.639
    control = palette["controlled_256_entry_control"]
    assert len(control["entries_rgb"]) == 256
    assert (
        control["metrics_vs_truth"]["hf_explained_fraction"]
        > palette["gate_g8"]["explained_fraction"]
    )


def test_geometry_g4_is_unchanged_and_inside_budget() -> None:
    geometry = load("geometry.json")
    assert geometry["triangle_count"] == 2882
    assert geometry["triangle_budget"] == 3000
    assert geometry["geometry_identical"] is True
    assert geometry["uv_changed"] is True
    assert geometry["gate_g4"]["pass"] is True
    assert geometry["surface_triangles"] == {
        "floor": 472,
        "lower": 1180,
        "upper": 1180,
        "cap": 50,
    }


def test_capture_comparison_has_all_four_arms_and_no_g9_claim() -> None:
    comparison = load("capture_comparison.json")
    assert comparison["reference_arm"] == "loft-v2"
    assert set(comparison["arms"]) == {
        "loft-v2",
        "pixel-v1",
        "fusion-v1",
        "fusion-palette-v1",
    }
    base = comparison["arms"]["loft-v2"]["aggregate"]
    assert base["hf_correlation"] == 1.0
    fusion = comparison["arms"]["fusion-v1"]["aggregate"]
    assert fusion["changed_pixel_fraction"] > 0.5
    assert fusion["mean_abs_rgb_difference"] > 10.0
    pixel = comparison["arms"]["pixel-v1"]["aggregate"]
    assert pixel["mean_abs_rgb_difference"] < 2.0
    assert comparison["gate_g9"]["measured"] is False
    crops = comparison["committed_crops"]["records"]
    assert len(crops) == 8
    for crop in crops:
        assert (ROOT / crop["path"]).exists()
        assert crop["path"].endswith(".jpg")
        assert crop["crop_px"] == [320, 180]


def test_candidate_rooms_and_renders_are_declared_runtime_only() -> None:
    rooms = load("candidate_rooms.json")
    assert rooms["committed"] is False
    assert len(rooms["rooms"]) == 2
    for record in rooms["rooms"]:
        assert record["committed"] is False
        assert record["directory"].endswith(record["room"])
    runs = load("render_runs.json")
    assert runs["guard"]["vram_floor_passed"] is True
    assert len(runs["runs"]) == 4
    for run in runs["runs"]:
        assert run["runtime_output"].startswith(
            "/mnt/sharedOs/backrooms-track-a-runtime/"
        )
        assert len(run["images"]) == 9


def test_base_room_textures_are_unchanged() -> None:
    pinned = load("pinned_hashes.json")
    assert pinned["consumed_inputs"]["base_wall_sheet"]["sha256"] == (
        "0eecf139385f29f1c4a5691d4dc63d0bcf443f026e626a23b5d6b1bca6942acb"
    )
    assert sha256(BASE_ROOM / "textures/wall_section_sheet.png") == (
        "0eecf139385f29f1c4a5691d4dc63d0bcf443f026e626a23b5d6b1bca6942acb"
    )
