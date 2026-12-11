#!/usr/bin/env python3
"""Determinism and regression tests for issue 395 (unique two-sided UV layout)."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-unique-uv-layout"
SCRIPTS = EVIDENCE / "scripts"
sys.path.insert(0, str(SCRIPTS))

import build_unique_sheets
import generate_uv_layout_spec
import reissue_ao_bake
import uv_layout_model

SOURCE_SLUG = "video-22909eb734e4d8e2"
ROOMS = ROOT / "godot_walk/source_library/sources" / SOURCE_SLUG / "rooms"
V2_ROOM = ROOMS / "slot-canyon-loft-v2"
V3_ROOM = ROOMS / "slot-canyon-loft-v3-unique"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_spec_generation_is_deterministic() -> None:
    first = generate_uv_layout_spec.build_spec()
    second = generate_uv_layout_spec.build_spec()
    first_bytes = (json.dumps(first, indent="\t") + "\n").encode()
    second_bytes = (json.dumps(second, indent="\t") + "\n").encode()
    assert first_bytes == second_bytes
    assert generate_uv_layout_spec.SPEC_PATH.read_bytes() == first_bytes


def test_spec_check_command_passes() -> None:
    assert generate_uv_layout_spec.main(["--check"]) == 0


def test_wall_atlas_is_deterministic() -> None:
    source = build_unique_sheets.Image.open(
        build_unique_sheets.SOURCE_TEXTURES / build_unique_sheets.WALL_SHEET
    )
    rebuilt = build_unique_sheets._encode(build_unique_sheets.build_wall_sheet(source))
    committed = (V3_ROOM / "textures" / build_unique_sheets.WALL_SHEET).read_bytes()
    assert rebuilt == committed
    assert build_unique_sheets.main(["--check"]) == 0
    assert (V3_ROOM / "textures" / build_unique_sheets.FLOOR_SHEET).read_bytes() == (
        V2_ROOM / "textures" / build_unique_sheets.FLOOR_SHEET
    ).read_bytes()


def test_atlas_is_two_distinct_halves() -> None:
    import numpy as np

    pixels = np.asarray(
        build_unique_sheets.Image.open(
            V3_ROOM / "textures" / build_unique_sheets.WALL_SHEET
        ).convert("RGB")
    )
    left = pixels[:, :2304]
    right = pixels[:, 2304:]
    assert left.shape == right.shape
    assert np.array_equal(left, np.fliplr(right))
    assert not np.array_equal(left, right)


def test_spec_layout_contract() -> None:
    spec = load(V3_ROOM / "geometry_spec.json")
    uv = spec["loft"]["uv"]
    model = uv_layout_model.unique_uv_model(load(V2_ROOM / "geometry_spec.json"))
    assert uv["uv_layout"] == "unique_two_sided"
    assert uv["wall_sheet_px"] == [4608, 512]
    assert uv["wall_side_px"] == 2304
    assert uv["side_ranges"] == {"left": [0.0, 0.5], "right": [0.5, 1.0]}
    assert uv["wall_variants"] == 18
    assert uv["wall_variants_per_side"] == 9
    assert uv["u_spans_m"]["left"] == pytest.approx(model["left_span_m"], abs=1e-3)
    assert uv["u_spans_m"]["right"] == pytest.approx(model["right_span_m"], abs=1e-3)
    assert uv["u_spans_m"]["floor"] == pytest.approx(model["floor_span_m"], abs=1e-3)
    assert uv["v_spans_m"]["left"] == pytest.approx(
        model["left_section_span_m"], abs=1e-3
    )
    assert uv["v_spans_m"]["right"] == pytest.approx(
        model["right_section_span_m"], abs=1e-3
    )
    assert uv["texel_density"]["target_max_over_min"] == 2.0
    assert spec["summary"]["texel_density_target_max_ratio"] == 2.0


def test_model_density_inside_target() -> None:
    model = uv_layout_model.unique_uv_model(load(V2_ROOM / "geometry_spec.json"))
    for surface in ("lower", "upper", "floor"):
        assert model["density"][surface]["ratio"] <= 2.0, surface


def test_ao_bake_reissue_is_deterministic_and_unchanged() -> None:
    assert reissue_ao_bake.main(["--check"]) == 0
    v2 = load(V2_ROOM / "ao_bake.json")
    v3 = load(V3_ROOM / "ao_bake.json")
    assert v3["vertices"] == v2["vertices"]
    assert v3["stats"] == v2["stats"]
    assert v3["issue"] == 395
    assert v3["geometry_spec_sha256"] == sha256(
        (V3_ROOM / "geometry_spec.json").read_bytes()
    )


def test_geometry_blocks_are_unchanged() -> None:
    v2 = load(V2_ROOM / "geometry_spec.json")
    v3 = load(V3_ROOM / "geometry_spec.json")
    for key in ("stations", "authored_path", "matched_poses", "measurement"):
        assert v3[key] == v2[key], key
    for key in (
        "strata",
        "subdivision",
        "ring_count",
        "ring_vertex_count",
        "triangle_count",
        "samples_per_station_interval",
        "end_overlap_m",
        "rim_lip_m",
        "waist_top_m",
        "upper_shoulder_m",
        "vertex_ao",
    ):
        assert v3["loft"][key] == v2["loft"][key], key


def test_godot_layout_receipt() -> None:
    receipt = load(EVIDENCE / "provenance/layout_comparison.json")
    for name, passed in receipt["checks"].items():
        assert passed, name
    model = uv_layout_model.unique_uv_model(load(V2_ROOM / "geometry_spec.json"))
    unique = receipt["v3_builder_v3_spec"]["metrics"]
    assert unique["uv_layout"] == "unique_two_sided"
    assert unique["uv_left_span_m"] == pytest.approx(model["left_span_m"], abs=1e-4)
    assert unique["uv_right_span_m"] == pytest.approx(model["right_span_m"], abs=1e-4)
    assert unique["uv_floor_span_m"] == pytest.approx(model["floor_span_m"], abs=1e-4)
    assert unique["uv_left_section_span_m"] == pytest.approx(
        model["left_section_span_m"], abs=1e-4
    )
    baseline = receipt["v2_builder_v2_spec"]["metrics"]
    assert unique["vertex_hash_sha256"] == baseline["vertex_hash_sha256"]
    assert unique["colour_hash_sha256"] == baseline["colour_hash_sha256"]


def test_texel_density_receipt() -> None:
    receipt = load(EVIDENCE / "provenance/texel_density.json")
    unique = receipt["unique_two_sided"]
    assert unique["target_met"]
    assert unique["corridor_combined"]["ratio"] <= 2.0
    for surface in ("lower", "upper", "floor"):
        assert unique["surfaces"][surface]["density"]["ratio"] <= 2.0, surface
    baseline = receipt["swatch_baseline"]
    assert not baseline["target_met"]
    assert baseline["corridor_combined"]["ratio"] > 2.0
    # #394 reported 695 px/m as the swatch output density at the slivers; the
    # measured u-axis maximum must reproduce that number.
    assert baseline["surfaces"]["lower"]["u_axis"]["max"] == pytest.approx(
        695.0, abs=1.5
    )


def test_capture_receipt() -> None:
    receipt = load(EVIDENCE / "provenance/capture_comparison.json")
    assert receipt["pose_ids_identical"]
    assert receipt["poses_identical"]
    assert receipt["camera_identical"]
    assert len(receipt["poses"]) == 9
    assert receipt["mean_hf_correlation"] > 0.5
    assert 0.9 <= receipt["mean_detail_ratio"] <= 1.1


def test_render_receipt() -> None:
    receipt = load(EVIDENCE / "provenance/render_runs.json")
    assert receipt["guard"]["status"] in ("passed", "blocked")
    assert len(receipt["runs"]) == 2
    for run in receipt["runs"]:
        assert run["frame_count"] == 9
        assert run["manifest_sha256"]
    assert (V3_ROOM / "captures/capture_manifest.json").exists()


def test_crops_exist() -> None:
    crops = sorted((EVIDENCE / "crops").glob("*.jpg"))
    assert len(crops) == 8
    for crop in crops:
        assert crop.stat().st_size > 1000


def test_existing_rooms_and_frozen_files_unchanged() -> None:
    receipt = load(EVIDENCE / "provenance/pinned_hashes.json")
    for record in receipt["frozen"]:
        assert sha256((ROOT / record["path"]).read_bytes()) == record["sha256"], record[
            "path"
        ]
    for room, records in receipt["existing_rooms"].items():
        for record in records:
            path = ROOT / record["path"]
            assert path.exists(), record["path"]
            assert sha256(path.read_bytes()) == record["sha256"], (
                f"{room}: {record['path']}"
            )
    for record in receipt["candidate"]:
        assert sha256((ROOT / record["path"]).read_bytes()) == record["sha256"], record[
            "path"
        ]


@pytest.mark.skipif(shutil.which("godot4") is None, reason="godot4 is not installed")
def test_godot_builder_regression() -> None:
    import tempfile as _tempfile

    with _tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "layout_comparison.json"
        command = [
            "godot4",
            "--headless",
            "--path",
            "godot_walk",
            "--script",
            "res://evidence/2026-12-10-unique-uv-layout/fixture/compare_layouts.gd",
            "--",
            f"--out={output}",
        ]
        result = subprocess.run(
            command, cwd=ROOT, capture_output=True, text=True, timeout=180, check=False
        )
        assert result.returncode == 0, result.stdout + result.stderr
        receipt = load(output)
        for name, passed in receipt["checks"].items():
            assert passed, name


@pytest.mark.skipif(shutil.which("godot4") is None, reason="godot4 is not installed")
def test_godot_room_acceptance() -> None:
    command = [
        "godot4",
        "--headless",
        "--path",
        "godot_walk",
        "--script",
        "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/test_room.gd",
    ]
    result = subprocess.run(
        command, cwd=ROOT, capture_output=True, text=True, timeout=240, check=False
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "SLOT_CANYON_LOFT_V3_UNIQUE_TESTS_PASSED" in result.stdout
