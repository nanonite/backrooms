#!/usr/bin/env python3
"""Tests over the committed #386 resolution-ladder evidence."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder"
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

BASE_WALL_SHA = "0eecf139385f29f1c4a5691d4dc63d0bcf443f026e626a23b5d6b1bca6942acb"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(relative: str) -> dict:
    return json.loads((EVIDENCE / relative).read_text())


def test_spec_declares_the_authorized_cc0_ladder() -> None:
    spec = load_json("ladder_spec.json")
    assert spec["issue"] == 386
    assert spec["output_px"] == 512
    assert spec["declared_patch_m"] == 4.8
    assert len(spec["materials"]) == 2
    for material in spec["materials"]:
        assert material["licence"] == "CC0"
        assert material["rungs"] == sorted(material["rungs"], reverse=True)
        assert material["pipeline_equivalent_px"] in material["rungs"]
    assert "procedural" in spec["arms"]
    assert spec["no_super_resolution_model"].startswith("No open-licence")


def test_metrics_cover_every_material_rung_and_arm() -> None:
    spec = load_json("ladder_spec.json")
    metrics = load_json("provenance/ladder_metrics.json")
    assert metrics["output_px"] == spec["output_px"]
    assert metrics["non_commercial_research_only"] is True
    for material, declared in zip(metrics["materials"], spec["materials"], strict=True):
        assert material["key"] == declared["key"]
        assert material["licence"] == "CC0"
        assert len(material["rungs"]) == len(declared["rungs"])
        for rung, expected in zip(material["rungs"], declared["rungs"], strict=True):
            assert rung["rung_px"] == expected
            assert set(rung["arms"]) == set(spec["arms"])
            for record in rung["arms"].values():
                assert 0.0 <= record["hf_explained_fraction"] <= 1.0
                assert record["ssim"] <= 1.0


def test_lanczos_beats_nearest_on_psnr_and_ssim() -> None:
    metrics = load_json("provenance/ladder_metrics.json")
    for material in metrics["materials"]:
        for rung in material["rungs"]:
            assert (
                rung["arms"]["lanczos"]["psnr_db"] > rung["arms"]["nearest"]["psnr_db"]
            )
            assert rung["arms"]["lanczos"]["ssim"] > rung["arms"]["nearest"]["ssim"]


def test_pipeline_rung_has_little_recoverable_detail_left() -> None:
    metrics = load_json("provenance/ladder_metrics.json")
    by_key = {material["key"]: material for material in metrics["materials"]}
    sandstone_pipeline = by_key["sandstone"]["rungs"][-1]
    concrete_pipeline = by_key["concrete"]["rungs"][-1]
    assert sandstone_pipeline["rung_kind"] == "pipeline_equivalent"
    assert sandstone_pipeline["rung_px"] == 204
    assert sandstone_pipeline["arms"]["lanczos"]["hf_explained_fraction"] < 0.15
    assert concrete_pipeline["rung_px"] == 98
    assert concrete_pipeline["arms"]["lanczos"]["hf_explained_fraction"] < 0.01
    # The procedural layer adds energy at the floor rung, but it is not the truth.
    assert sandstone_pipeline["arms"]["procedural"]["hf_energy_ratio"] > 0.5
    assert sandstone_pipeline["arms"]["procedural"]["hf_invented_fraction"] > 0.9


def test_inpainting_improves_the_masked_hole_and_leaves_outside_alone() -> None:
    records = load_json("provenance/ladder_metrics.json")["inpainting"]
    assert records
    baselines = {
        (record["material"], record["rung_px"], record["mask"]): record
        for record in records
        if record["arm"] == "lanczos"
    }
    for record in records:
        if record["arm"] == "lanczos":
            continue
        baseline = baselines[(record["material"], record["rung_px"], record["mask"])]
        if record["arm"] in {"telea", "ns"}:
            assert record["mae"] < baseline["mae"]
        assert record["outside_mae"] < 6.0


def test_pipeline_density_audit_names_the_crop_and_panorama_bottlenecks() -> None:
    audit = load_json("provenance/pipeline_density.json")
    surfaces = {entry["surface"]: entry for entry in audit["surfaces"]}
    wall = surfaces["canyon wall"]
    assert wall["unique_source_px_per_output_texel"] == [0.3906, 0.625]
    assert wall["equivalent_source_height_px_for_4p8m"] == 204.0
    hall_wall = surfaces["hall wall"]
    assert hall_wall["unique_source_px_per_output_texel"] == [0.25, 0.1429]
    assert min(hall_wall["source_shortfall_factor"]) >= 4.0
    assert hall_wall["equivalent_source_height_px_for_4p8m"] < 70.0
    panorama = audit["hunyuan_panorama"]
    assert panorama["size_px"] == [512, 256]
    assert panorama["degrees_per_pixel"] == [0.7031, 0.7031]


def test_video_ladder_uses_1080p_truth_and_commits_no_frames() -> None:
    video = load_json("provenance/video_ladder.json")
    assert video["no_new_downloads"] is True
    assert video["derivatives_stay_in_runtime"] is True
    for clip in video["clips"]:
        assert clip["video_pixels"] == [1920, 1080]
        assert clip["licence"] in {"CC BY-SA 4.0", "CC BY 4.0"}
        assert len(clip["rungs"]) == 2
        for rung in clip["rungs"]:
            assert rung["rung_height_px"] in {720, 480}
            assert rung["arms"]["lanczos"]["psnr_db"] > 20.0
    assert not list(EVIDENCE.rglob("*.mp4"))
    assert not list(EVIDENCE.rglob("video_*.png"))


def test_candidate_rooms_keep_geometry_and_only_swap_the_wall_sheet() -> None:
    receipt = load_json("provenance/candidate_rooms.json")
    assert receipt["u_repeat_period_m"] == 4.7066
    assert len(receipt["rooms"]) == 7
    base_spec = json.loads((BASE_ROOM / "geometry_spec.json").read_text())
    base_floor = sha256(BASE_ROOM / "textures/floor_sheet.png")
    for room in receipt["rooms"]:
        room_dir = ROOT / room["room"]
        spec = json.loads((room_dir / "geometry_spec.json").read_text())
        assert spec["candidate_id"] == room_dir.name
        assert spec["stations"] == base_spec["stations"]
        assert spec["matched_poses"] == base_spec["matched_poses"]
        assert spec["authored_path"] == base_spec["authored_path"]
        assert spec["loft"]["uv"]["u_repeat_period_m"] == 4.7066
        base_loft = dict(base_spec["loft"])
        room_loft = dict(spec["loft"])
        base_uv = base_loft.pop("uv")
        room_uv = room_loft.pop("uv")
        assert room_loft == base_loft
        assert room_uv["u_repeat_period_m"] != base_uv["u_repeat_period_m"]
        assert sha256(room_dir / "textures/floor_sheet.png") == base_floor
        wall = room_dir / "textures/wall_section_sheet.png"
        from PIL import Image

        with Image.open(wall) as image:
            assert image.size == (512, 512)
        assert spec["resolution_ladder"]["arm"] == room["arm"]
        script = (room_dir / "room.gd").read_text()
        assert room_dir.name in script
        assert "slot-canyon-loft-v2" not in script


def test_base_room_and_frozen_files_are_byte_unchanged() -> None:
    base_spec = json.loads((BASE_ROOM / "geometry_spec.json").read_text())
    assert base_spec["candidate_id"] == "slot-canyon-loft-v2"
    assert sha256(BASE_ROOM / "textures/wall_section_sheet.png") == BASE_WALL_SHA
    catalog = (ROOT / "godot_walk/room_catalog/catalog.json").read_text()
    assert "resladder" not in catalog
    for path, expected in FROZEN.items():
        assert sha256(ROOT / path) == expected


def test_captures_are_pose_identical_and_ordered_by_rung() -> None:
    captures = load_json("provenance/captures.json")
    assert captures["reference_arm"] == "gt8k"
    assert captures["compositor"]["pixel_size"] == 3
    assert captures["compositor"]["color_levels"] == 24
    arms = {arm["arm"]: arm for arm in captures["arms"]}
    assert set(arms) == {
        "gt8k",
        "r1080",
        "r720",
        "r480",
        "r204",
        "r204-pixel",
        "r720-pixel",
    }
    reference = arms["gt8k"]
    reference_poses = [
        (pose["id"], pose["position"], pose["target"]) for pose in reference["poses"]
    ]
    for arm in arms.values():
        assert arm["pose_count"] == 9
        assert [
            (pose["id"], pose["position"], pose["target"]) for pose in arm["poses"]
        ] == reference_poses
    mean_diff = {
        name: sum(pose["mean_abs_rgb_diff"] for pose in arm["poses"])
        / len(arm["poses"])
        for name, arm in arms.items()
    }
    assert mean_diff["gt8k"] == 0.0
    assert mean_diff["r720"] < mean_diff["r480"] < mean_diff["r204"]
    detail_ratio = {
        name: sum(pose["detail_energy_ratio"] for pose in arm["poses"])
        / len(arm["poses"])
        for name, arm in arms.items()
    }
    assert detail_ratio["r204-pixel"] > detail_ratio["r204"]
    for pose in arms["r204-pixel"]["poses"]:
        assert pose["high_pass_correlation"] < 0.85


def test_committed_images_are_small_and_pinned() -> None:
    images = sorted((EVIDENCE / "crops").glob("*.jpg"))
    assert len(images) >= 9
    for image in images:
        assert image.stat().st_size < 300_000
    ledger = load_json("provenance/pinned_hashes.json")
    for entry in ledger["evidence"]:
        path = ROOT / entry["path"]
        assert path.exists()
        if path.suffix in {".jpg", ".json", ".md"}:
            assert sha256(path) == entry["sha256"]
    for entry in ledger["frozen"]:
        assert sha256(ROOT / entry["path"]) == entry["sha256"]
    assert (
        ledger["frozen"][0]["sha256"] == FROZEN["godot_walk/room_catalog/catalog.json"]
    )
