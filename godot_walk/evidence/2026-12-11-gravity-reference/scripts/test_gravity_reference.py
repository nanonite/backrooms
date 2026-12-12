#!/usr/bin/env python3
"""Checks for the #401 gravity-reference evidence."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gravity_common as common
import gravity_geometry as geometry


def load(name: str) -> dict:
    return json.loads((common.PROVENANCE / name).read_text())


def test_rotation_between_maps_source_to_target() -> None:
    source = np.array([0.2, -0.9, 0.4])
    source = source / np.linalg.norm(source)
    target = np.array([0.0, 1.0, 0.0])
    rotation = geometry.rotation_between(source, target)
    assert np.allclose(rotation @ source, target, atol=1e-12)
    assert abs(np.linalg.det(rotation) - 1.0) < 1e-12


def test_world_to_camera_centre_convention() -> None:
    """VGGT extrinsics are world-to-camera: centre is -R.T @ t."""
    rotation = geometry.rotation_between(
        np.array([0.3, 0.5, 0.8]), np.array([0.0, 1.0, 0.0])
    )
    centre = np.array([1.5, -2.0, 0.7])
    translation = -rotation @ centre
    recovered = -rotation.T @ translation
    assert np.allclose(recovered, centre, atol=1e-12)
    wrong = -rotation @ translation
    assert not np.allclose(wrong, centre, atol=1e-6)


def test_signed_roll_sign_is_consistent() -> None:
    axis = np.array([0.0, 0.0, 1.0])
    start = np.array([1.0, 0.0, 0.0])
    target = np.array([0.0, 1.0, 0.0])
    assert abs(geometry.signed_roll_degrees(start, target, axis) - 90.0) < 1e-9
    assert abs(geometry.signed_roll_degrees(target, start, axis) + 90.0) < 1e-9


def test_horizontal_arc_path_plane_recovers_up() -> None:
    angles = np.linspace(0.0, np.pi, 40)
    centres = np.stack(
        [3.0 * np.cos(angles), np.zeros_like(angles), 3.0 * np.sin(angles)],
        axis=1,
    )
    plane = geometry.path_plane(centres)
    assert (
        geometry.axis_angle_degrees(plane["normal"], np.array([0.0, 1.0, 0.0])) < 1e-6
    )
    assert plane["flatness_ratio"] < 1e-6


def test_straight_path_plane_is_ill_conditioned() -> None:
    t = np.linspace(0.0, 1.0, 40)
    centres = np.stack([0.2 * t, 0.1 * t, t], axis=1)
    plane = geometry.path_plane(centres)
    assert plane["flatness_ratio"] < 1e-6


def test_cathedral_roll_reproduces_398() -> None:
    receipt = load("cathedral_up.json")
    buggy = receipt["roll"]["buggy_bridge"]
    fixed = receipt["roll"]["convention_fixed"]
    # #398 reported 67.2 deg for R @ [0, 1, 0]; the physical camera-up cue is
    # within a few degrees of that historical axis angle.
    assert 60.0 < buggy["axis_angle_from_room_y_degrees"] < 80.0
    assert fixed["axis_angle_from_room_y_degrees"] < 10.0
    assert (
        fixed["axis_angle_from_room_y_degrees"]
        < buggy["axis_angle_from_room_y_degrees"]
    )


def test_cathedral_cues_agree_with_camera_up() -> None:
    receipt = load("cathedral_up.json")
    pairwise = receipt["cues"]["pairwise_axis_angles_degrees"]
    camera = np.array(receipt["cues"]["camera_up_sfm"])
    walls = np.array(receipt["cues"]["wall_manhattan_up_sfm"])
    combined = np.array(receipt["cues"]["combined_up_sfm"])
    horizontal = receipt["cues"]["horizontal_plane_up_sfm"]
    assert pairwise["camera_vs_walls"] < 15.0
    assert pairwise["camera_vs_horizontal"] < 15.0
    assert geometry.axis_angle_degrees(camera, walls) < 15.0
    assert geometry.axis_angle_degrees(camera, combined) < 10.0
    assert horizontal is not None


def test_cathedral_floor_is_reported_unsupported() -> None:
    receipt = load("cathedral_up.json")
    assert receipt["cues"]["floor"]["supported"] is False
    assert "one point" in receipt["cues"]["floor"]["reason"]


def test_rescore_reproduces_398_numbers() -> None:
    receipt = load("cathedral_rescore.json")
    baseline = receipt["scores"]["buggy_398"]["arms"]["baseline"]
    candidate = receipt["scores"]["buggy_398"]["arms"]["scale_1.15"]
    assert abs(baseline["legacy"]["median_m"] - 0.4159) < 0.001
    assert abs(baseline["fixed_wall"]["median_m"] - 0.1746) < 0.001
    assert abs(baseline["fixed_wall_held_out"]["median_m"] - 0.2419) < 0.001
    assert abs(candidate["fixed_wall_held_out"]["median_m"] - 0.1856) < 0.001


def test_rescore_improves_but_misses_target() -> None:
    receipt = load("cathedral_rescore.json")
    buggy = receipt["scores"]["buggy_398"]["arms"]["scale_1.15"]["fixed_wall_held_out"][
        "median_m"
    ]
    fixed = receipt["scores"]["convention_fixed"]["arms"]["scale_1.15"][
        "fixed_wall_held_out"
    ]["median_m"]
    final = receipt["scores"]["convention_plus_gravity"]["arms"]["scale_1.15"][
        "fixed_wall_held_out"
    ]["median_m"]
    assert final < fixed < buggy
    assert 0.05 < final < 0.12


def test_curved_clip_cues() -> None:
    receipt = load("curved_clip.json")
    assert receipt["cues"]["camera_up_spread_degrees"] < 1.0
    assert receipt["cues"]["ground_plane_angle_to_camera_degrees"] < 15.0
    assert receipt["path"]["net_turn_degrees"] > 20.0
    assert receipt["path"]["flatness_ratio"] < 0.05
    assert receipt["path"]["angle_to_camera_up_degrees"] > 20.0
    for split in receipt["cues"]["ground_plane_split_half"].values():
        assert split["normal_angle_degrees"] < 3.0


def test_curved_clip_inputs_exist() -> None:
    receipt = load("curved_clip.json")
    assert Path(receipt["input"]["clip"]).is_file()
    assert Path(receipt["input"]["model"]).is_dir()
    assert len(receipt["input"]["model_sha256"]) == 3


def test_pinned_hashes_cover_frozen_files() -> None:
    pins = load("pinned_hashes.json")
    assert {entry["path"] for entry in pins["frozen"]} == {
        "godot_walk/project.godot",
        "godot_walk/scripts/player.gd",
        "godot_walk/room_catalog/catalog.json",
        "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
    }
    assert pins["runtime"]
    assert pins["receipts"]
