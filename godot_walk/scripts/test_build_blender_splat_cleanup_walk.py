#!/usr/bin/env python3
"""Tests for the #375 evidence builder's pose and job documents.

These are the GPU-free half of the pipeline: if a cleaned scene is missing from
the pose document, or a capture job points at the wrong scene, the render set
silently compares the wrong things. The tests pin the label set, the reused
#373 poses and the resolution policy.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_blender_splat_cleanup_walk as builder

POSES = [
    {"name": "spawn", "eye": [0.0, 1.1, 0.0], "look_at": [0.0, 1.1, -1.0], "description": ""},
    {"name": "doorway", "eye": [1.0, 1.1, 1.0], "look_at": [1.0, 1.1, 2.0], "description": ""},
]


def write_source_evidence(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    document = {
        "schema": "parity_walk_poses_v1",
        "fov_deg": 75.0,
        "eye_height_m": 1.10,
        "library": {
            "scene": "stale",
            "camera_mode": "player",
            "poses": POSES,
        },
        "routes": {
            "fv101": {"scene": "stale", "poses": POSES},
            "fv202": {"scene": "stale", "poses": POSES},
        },
    }
    (root / "poses.json").write_text(json.dumps(document))


def staged() -> dict[str, dict]:
    return {
        "fv101_crop": {"scene": "res://assets/fv101_blender_crop/fv101_blender_crop.tscn"},
        "fv101_floater": {"scene": "res://assets/fv101_blender_floater/fv101_blender_floater.tscn"},
        "fv202_crop": {"scene": "res://assets/fv202_blender_crop/fv202_blender_crop.tscn"},
        "fv202_floater": {"scene": "res://assets/fv202_blender_floater/fv202_blender_floater.tscn"},
    }


def test_prepare_poses_reuses_373_poses_and_adds_originals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "source"
    write_source_evidence(source)
    monkeypatch.setattr(builder, "SOURCE_EVIDENCE", source)
    document = builder.prepare_poses(tmp_path / "evidence", staged())
    assert document["library"]["scene"] == builder.LIBRARY_SCENE
    assert set(document["routes"]) == {
        "fv101_crop",
        "fv101_floater",
        "fv202_crop",
        "fv202_floater",
        "fv101",
        "fv202",
    }
    assert document["routes"]["fv101_crop"]["variant"] == "crop"
    assert document["routes"]["fv101_crop"]["poses"] == POSES
    assert document["routes"]["fv101"]["variant"] == "original"
    assert document["routes"]["fv101"]["scene"] == (
        "res://assets/splat_route_chevron_cross_corridor_z_vggt_freeview_seed101/"
        "splat_route_chevron_cross_corridor_z_vggt_freeview_seed101.tscn"
    )


def test_build_jobs_covers_every_scene_and_limits_1080p(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "source"
    write_source_evidence(source)
    monkeypatch.setattr(builder, "SOURCE_EVIDENCE", source)
    evidence = tmp_path / "evidence"
    document = builder.prepare_poses(evidence, staged())
    jobs = builder.build_jobs(evidence, document)
    labels = {job.label for job in jobs}
    for label in (
        "library_960",
        "fv101_960",
        "fv202_960",
        "fv101_crop_960",
        "fv101_floater_960",
        "fv202_crop_960",
        "fv202_floater_960",
    ):
        assert label in labels
    high = {label for label in labels if label.endswith("_1080")}
    assert high == {"library_1080", "fv101_1080", "fv101_crop_1080", "fv101_floater_1080"}
    library = next(job for job in jobs if job.label == "library_960")
    assert library.camera == "player"
    assert library.scene == builder.LIBRARY_SCENE
    assert library.width == 960 and library.height == 540
    poses = json.loads(Path(next(job for job in jobs if job.label == "fv202_floater_960").poses_path).read_text())
    assert poses["fov"] == 75.0
    assert poses["eye_height_m"] == 1.10
    assert len(poses["poses"]) == len(POSES)


def test_package_readme_lists_every_launch_command() -> None:
    record = {
        "launch": {
            "a": {"command": "godot4 a"},
            "b": {"command": "godot4 b"},
        },
        "scenes": {
            "a": {"variant": "crop", "splat_count": 10, "splat_sha256": "0" * 64, "splat_node_translation_m": [0, 0, 0]},
            "b": {"variant": "original", "splat_count": 20, "splat_sha256": "1" * 64, "splat_node_translation_m": [0, 0, 0]},
        },
    }
    readme = builder.render_package_readme(record)
    assert "godot4 a" in readme and "godot4 b" in readme
    assert "operator_decision.write_here" in readme
