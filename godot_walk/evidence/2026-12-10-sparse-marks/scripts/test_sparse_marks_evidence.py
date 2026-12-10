"""Evidence tests for the #393 sparse connected strata-mark experiment (no Godot)."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-sparse-marks"
CANYON = ROOT / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
BASE_ROOM = CANYON / "slot-canyon-loft-v2"
GRAIN_ROOM = CANYON / "slot-canyon-pixel-v1"

sys.path.insert(0, str(ROOT / "scripts/splat_pipeline"))
sys.path.insert(0, str(EVIDENCE / "scripts"))

import pixel_detail
import sparse_marks


def load(path: Path) -> dict:
    return json.loads(path.read_text())


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


ROOMS = [
    "slot-canyon-sparse-marks-v1",
    "slot-canyon-sparse-marks-half-v1",
    "slot-canyon-sparse-palette-v1",
    "slot-canyon-sparse-rgb555-v1",
]


def test_spec_matches_the_generator_registry() -> None:
    spec = load(EVIDENCE / "sparse_marks_spec.json")
    sparse_marks.validate_spec(spec)
    assert spec["issue"] == 393
    assert spec["compositor"]["pixel_size"] == 3
    assert spec["compositor"]["color_levels"] == 24
    assert spec["marks"]["pixel_block"] == 3
    assert spec["marks"]["detail_levels"] == 6


def test_sheet_receipt_matches_the_committed_sheets() -> None:
    receipt = load(EVIDENCE / "provenance/sparse_sheets.json")
    sheets = receipt["sheets"]
    assert set(sheets) == {
        "wall_section_sheet.png",
        "wall_section_sheet_half.png",
        "wall_section_sheet_palette16.png",
        "wall_section_sheet_rgb555.png",
    }
    for name, record in sheets.items():
        path = EVIDENCE / "sheets" / name
        assert digest(path) == record["sha256"], name
        assert record["darkest_channel_255"] >= 12
    assert receipt["no_new_source_frames"] is True
    assert receipt["no_model_run"] is True
    assert receipt["no_frozen_file_edited"] is True


def test_budget_is_matched_and_the_half_arm_is_weaker() -> None:
    receipt = load(EVIDENCE / "provenance/sparse_sheets.json")
    full = receipt["sheets"]["wall_section_sheet.png"]
    half = receipt["sheets"]["wall_section_sheet_half.png"]
    assert full["detail_budget"]["match_fraction"] == pytest.approx(1.0, abs=0.02)
    assert half["detail_budget"]["match_fraction"] == pytest.approx(1.0, abs=0.02)
    assert half["config"]["amplitude"] < full["config"]["amplitude"]
    assert half["near_black_pixels"] < full["near_black_pixels"]


def test_marks_are_sparse_connected_and_band_aligned() -> None:
    stats = load(EVIDENCE / "provenance/sparse_sheets.json")["stats"]
    assert 100 <= stats["cluster_count"] <= 1200
    assert 0.01 <= stats["detail_nonzero_fraction"] <= 0.12
    assert stats["detail_band_correlation"] > 0.2
    enrichment = stats["covered_band_mean"] / stats["global_band_mean"]
    assert enrichment > 1.8, enrichment
    assert (
        stats["cluster_lengths_cells"]["max"]
        >= stats["cluster_lengths_cells"]["min"]
        >= 2
    )
    assert stats["cluster_thickness_cells"]["max"] <= 2
    assert stats["detail_levels"] == 6
    assert stats["pixel_block"] == 3
    assert stats["darkest_channel_255"] >= 14
    deciles = stats["detail_abs_by_height_decile"]
    assert len(deciles) == 10
    # Sparse marks leave some heights untouched: that is the candid trade-off.
    assert min(deciles) < 0.01


def test_generator_is_deterministic_on_the_real_sheet() -> None:
    from PIL import Image

    with Image.open(BASE_ROOM / "textures/wall_section_sheet.png") as image:
        base = np.asarray(image.convert("RGB"))[:128, :384]
    grid = pixel_detail.TexelGrid(width=384, height=128, u_span_m=4.0, v_span_m=1.2)
    config = sparse_marks.CANON_WALL_MARKS
    first = sparse_marks.generate(base, grid, config)
    second = sparse_marks.generate(base, grid, config)
    assert first.png_bytes() == second.png_bytes()
    different = sparse_marks.generate(base, grid, config.replace(seed=394))
    assert first.pixel_sha256 != different.pixel_sha256


@pytest.mark.parametrize("slug", ROOMS)
def test_candidate_room_geometry_is_the_base_room(slug: str) -> None:
    spec = load(CANYON / slug / "geometry_spec.json")
    base = load(BASE_ROOM / "geometry_spec.json")
    assert spec["candidate_id"] == slug
    assert spec["sparse_marks"]["geometry_unchanged"] is True
    assert spec["sparse_marks"]["uv_unchanged"] is True
    assert spec["stations"] == base["stations"]
    if "profile" in base:
        assert spec["profile"] == base["profile"]
    for key in ("ring_count", "ring_vertex_count", "strata", "subdivision"):
        assert spec["loft"][key] == base["loft"][key]
    assert spec["sparse_marks"]["base_room"] == BASE_ROOM.name
    assert spec["loft"]["uv"]["swatch_manifest_path"].endswith(
        f"{slug}/textures/sparse_marks_manifest.json"
    )


@pytest.mark.parametrize("slug", ROOMS)
def test_candidate_bake_is_reissued_unchanged(slug: str) -> None:
    candidate = load(CANYON / slug / "ao_bake.json")
    base = load(BASE_ROOM / "ao_bake.json")
    spec = CANYON / slug / "geometry_spec.json"
    assert candidate["geometry_spec_sha256"] == digest(spec)
    assert candidate["geometry_sha256"] == base["geometry_sha256"]
    assert candidate["vertices"] == base["vertices"]
    assert candidate["base_bake_sha256"] == digest(BASE_ROOM / "ao_bake.json")


@pytest.mark.parametrize("slug", ROOMS)
def test_candidate_manifest_matches_its_sheet(slug: str) -> None:
    manifest = load(CANYON / slug / "textures/sparse_marks_manifest.json")
    assert manifest["issue"] == 393
    assert manifest["geometry_unchanged"] is True
    assert manifest["operator_approved"] is False
    assert manifest["sheet"] == "wall_section_sheet.png"
    assert manifest["sheet_sha256"] == digest(
        CANYON / slug / "textures/wall_section_sheet.png"
    )
    assert manifest["floor_sheet_sha256"] == digest(
        GRAIN_ROOM / "textures/floor_sheet.png"
    )
    assert manifest["detail_budget"]["match_fraction"] == pytest.approx(1.0, abs=0.02)


def test_toggle_sheets_are_real_palette_and_five_bit() -> None:
    from PIL import Image

    with Image.open(EVIDENCE / "sheets/wall_section_sheet_palette16.png") as image:
        palette = np.asarray(image.convert("RGB"))
    colours = np.unique(palette.reshape(-1, 3), axis=0)
    assert colours.shape[0] <= 16
    with Image.open(EVIDENCE / "sheets/wall_section_sheet_rgb555.png") as image:
        framebuffer = np.asarray(image.convert("RGB")).astype(np.int64)
    assert np.all(framebuffer % 8 == 4)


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
    for slug in ROOMS:
        assert slug not in catalog
    assert "sparse_marks" not in catalog


def test_matched_captures_are_pose_identical() -> None:
    comparison = load(EVIDENCE / "provenance/capture_comparison.json")
    assert comparison["issue"] == 393
    assert len(comparison["pairs"]) == 8
    for pair in comparison["pairs"]:
        assert pair["poses_identical"] is True
        assert pair["camera_identical"] is True
        assert pair["pose_count"] == 3
        assert {pose["id"] for pose in pair["poses"]} == {
            "west_wall_strata",
            "walk_01_mid",
            "bend_exit",
        }


def test_capture_budget_and_dither_repeat() -> None:
    comparison = load(EVIDENCE / "provenance/capture_comparison.json")
    pairs = {pair["pair"]: pair for pair in comparison["pairs"]}
    grain = pairs["b_vs_a"]["mean_abs_rgb_diff"]
    sparse = pairs["c_vs_a"]["mean_abs_rgb_diff"]
    assert sparse == pytest.approx(grain, rel=0.15)
    assert pairs["h_vs_a"]["mean_abs_rgb_diff"] < sparse
    repeat = pairs["c_repeat_vs_c"]
    assert repeat["mean_abs_rgb_diff"] < 0.2
    assert repeat["changed_pixel_fraction"] < 0.03
    capture_files = comparison["capture_files"]
    assert len(capture_files) == 28
    for record in capture_files:
        path = ROOT / record["path"]
        if path.exists():
            assert digest(path) == record["sha256"], record["path"]


def test_report_quotes_the_launch_commands() -> None:
    report = (EVIDENCE / "REPORT.md").read_text()
    assert "godot4 --path godot_walk" in report
    assert "sparse_capture.gd" in report
    assert "pixel_size 3" in report
    assert "color_levels 24" in report
    assert "not approved" in report.lower() or "operator decides" in report.lower()


def test_pinned_ledger_matches_the_tree() -> None:
    ledger = load(EVIDENCE / "provenance/pinned_hashes.json")
    for group in ("candidate_rooms", "base_rooms", "evidence", "generator", "frozen"):
        for record in ledger[group]:
            assert digest(ROOT / record["path"]) == record["sha256"], record["path"]
