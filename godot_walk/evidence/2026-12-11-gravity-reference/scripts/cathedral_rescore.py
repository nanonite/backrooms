#!/usr/bin/env python3
"""#401: re-score the #398 Cathedral plan error with the corrected up axis.

The scoring population and the plan metric are the #398 ones:

* ``legacy``: every point inside the mesh's plan-z range;
* ``fixed wall``: points whose lateral distance is 0.75-1.0 profile
  half-widths plus 0.8 m outside, selected once from the *baseline* profile;
* ``held out``: contiguous station blocks 4-5 and 10-11.

Three frames are scored on the same code path:

1. **buggy #398 frame** -- the shipped VGGT centre convention, 68 deg roll;
2. **convention fixed** -- VGGT world-to-camera centres/up, residual roll;
3. **convention + gravity** -- the independent up cue removes the residual.

The last frame is the one the issue asks for.  A global rotation is a physical
no-op for the mesh shape, so G4 is unchanged; the plan number changes because
the metric discards the *new* vertical component instead of the rolled one.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh

SCRIPTS = Path(__file__).resolve().parent
ALIGNMENT = (
    SCRIPTS.parents[3] / "godot_walk/evidence/2026-12-11-mesh-colmap-alignment/scripts"
)
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ALIGNMENT))

import loft_model

import gravity_common as common
import gravity_geometry as geometry

ROOM_UP = np.array([0.0, 1.0, 0.0])
ARMS = ("baseline", "scale_1.15")


def build_spec(source: dict, camera_centres: np.ndarray) -> dict:
    """Re-station a source spec on ``camera_centres`` and keep its profile."""
    base = source
    stations = []
    positions = camera_centres[:, [0, 2]]
    arc = 0.0
    for index, station in enumerate(source["stations"]):
        if index > 0:
            arc += float(np.linalg.norm(positions[index] - positions[index - 1]))
        stations.append(
            dict(
                station,
                position=[float(positions[index, 0]), float(positions[index, 1])],
                arc_length_m=arc,
            )
        )
    spec = {key: value for key, value in base.items()}
    spec["stations"] = stations
    return spec


def build_meshes(spec: dict) -> tuple[trimesh.Trimesh, trimesh.Trimesh]:
    model = loft_model.build_triangles(spec)
    positions = model["positions"]
    triangles = model["triangles"]
    wall = trimesh.Trimesh(
        vertices=positions,
        faces=np.concatenate([triangles["lower"], triangles["upper"]]),
        process=False,
    )
    full = trimesh.Trimesh(
        vertices=positions,
        faces=np.concatenate(
            [triangles["floor"], triangles["lower"], triangles["upper"]]
        ),
        process=False,
    )
    return wall, full


def plan_distance(wall: trimesh.Trimesh, points: np.ndarray) -> np.ndarray:
    closest, _, _ = trimesh.proximity.closest_point(wall, points)
    return np.linalg.norm(points[:, [0, 2]] - closest[:, [0, 2]], axis=1)


def frame_masks(
    points: np.ndarray, camera_centres: np.ndarray, baseline_source: dict
) -> dict:
    spec = build_spec(baseline_source, camera_centres)
    observations = common.alignment.local_coordinates(points, spec)
    path = common.alignment.path_geometry(spec)
    loft = baseline_source["loft"]
    half = common.alignment.profile_half_width(
        observations["height"],
        path["waist"][observations["segment"]] * (1 - observations["t"])
        + path["waist"][observations["segment"] + 1] * observations["t"],
        path["upper"][observations["segment"]] * (1 - observations["t"])
        + path["upper"][observations["segment"] + 1] * observations["t"],
        path["height"][observations["segment"]] * (1 - observations["t"])
        + path["height"][observations["segment"] + 1] * observations["t"],
        loft,
    )
    ratio = np.abs(observations["lateral"]) / np.maximum(half, 1e-9)
    in_band = (
        (observations["arc"] > common.alignment.ARC_MARGIN_M)
        & (observations["arc"] < path["arc"][-1] - common.alignment.ARC_MARGIN_M)
        & (observations["height"] > 0.30)
    )
    wall = (
        in_band
        & (ratio >= common.alignment.WALL_RATIO_MIN)
        & (ratio <= 1.0 + common.alignment.WALL_OUTSIDE_M / np.maximum(half, 1e-9))
    )
    tight = wall & (ratio >= 0.85) & (ratio <= 1.15)
    held = common.alignment.held_out_stations(len(baseline_source["stations"]))[
        observations["segment"]
    ]
    return {
        "wall": wall,
        "tight": tight,
        "held_out": held,
        "spec": spec,
        "arc_length_m": float(path["arc"][-1]),
    }


def score_arm(
    points: np.ndarray,
    camera_centres: np.ndarray,
    source: dict,
    masks: dict,
) -> dict:
    spec = build_spec(source, camera_centres)
    wall_mesh, full_mesh = build_meshes(spec)
    z_min = float(full_mesh.vertices[:, 2].min())
    z_max = float(full_mesh.vertices[:, 2].max())
    inside = (points[:, 2] > z_min) & (points[:, 2] < z_max)
    wall = masks["wall"]
    tight = masks["tight"]
    held = masks["held_out"]
    return {
        "triangles": len(full_mesh.faces),
        "points_in_z_range": int(inside.sum()),
        "legacy": geometry.summarise(plan_distance(wall_mesh, points[inside])),
        "fixed_wall": geometry.summarise(plan_distance(wall_mesh, points[wall])),
        "fixed_wall_held_out": geometry.summarise(
            plan_distance(wall_mesh, points[wall & held])
        ),
        "fixed_tight": geometry.summarise(plan_distance(wall_mesh, points[tight])),
        "fixed_tight_held_out": geometry.summarise(
            plan_distance(wall_mesh, points[tight & held])
        ),
    }


def score_frame(points: np.ndarray, camera_centres: np.ndarray, sources: dict) -> dict:
    masks = frame_masks(points, camera_centres, sources["baseline"])
    return {
        "arc_length_m": round(masks["arc_length_m"], 4),
        "populations": {
            "fixed_wall": int(masks["wall"].sum()),
            "fixed_wall_held_out": int((masks["wall"] & masks["held_out"]).sum()),
            "fixed_tight": int(masks["tight"].sum()),
            "fixed_tight_held_out": int((masks["tight"] & masks["held_out"]).sum()),
        },
        "arms": {
            name: score_arm(points, camera_centres, sources[name], masks)
            for name in ARMS
        },
    }


def score_same_points(frames: dict, point_mask: np.ndarray, sources: dict) -> dict:
    """Score the identical old-wall point IDs in every frame (diagnostic)."""
    result = {}
    for name, frame in frames.items():
        points = frame["points"]
        centres = frame["camera_centres"]
        arms = {}
        for arm in ARMS:
            spec = build_spec(sources[arm], centres)
            wall_mesh, _ = build_meshes(spec)
            arms[arm] = {
                "wall": geometry.summarise(plan_distance(wall_mesh, points[point_mask]))
            }
        result[name] = arms
    return result


def main() -> int:
    data = common.load_cathedral()
    base = data["base_spec"]
    candidate = common.read_json(common.alignment.PROVENANCE / "spec_scale_1.15.json")
    sources = {"baseline": base, "scale_1.15": candidate}
    corrected = common.load_corrected_cathedral(data)
    receipt = common.read_json(common.PROVENANCE / "cathedral_up.json")
    up_sfm = np.array(receipt["cues"]["combined_up_sfm"], dtype=np.float64)
    camera_up = common.camera_up_sfm(data["sfm"])["mean"]
    up_room = corrected["rotation"] @ up_sfm
    up_room = up_room / np.linalg.norm(up_room)
    camera_up_room = corrected["rotation"] @ camera_up
    camera_up_room = camera_up_room / np.linalg.norm(camera_up_room)
    gravity_rotation = geometry.rotation_between(up_room, ROOM_UP)

    buggy_points = data["points_room"]
    buggy_centres = data["camera_room"]
    fixed_points = corrected["points_room"]
    fixed_centres = corrected["camera_room"]
    rotated_points = fixed_points @ gravity_rotation.T
    rotated_centres = fixed_centres @ gravity_rotation.T
    shift = float(np.median(fixed_centres[:, 1]) - np.median(rotated_centres[:, 1]))
    rotated_points[:, 1] += shift
    rotated_centres[:, 1] += shift

    frames = {
        "buggy_398": {
            "points": buggy_points,
            "camera_centres": buggy_centres,
        },
        "convention_fixed": {
            "points": fixed_points,
            "camera_centres": fixed_centres,
        },
        "convention_plus_gravity": {
            "points": rotated_points,
            "camera_centres": rotated_centres,
        },
    }
    scores = {
        name: score_frame(frame["points"], frame["camera_centres"], sources)
        for name, frame in frames.items()
    }
    old_masks = frame_masks(buggy_points, buggy_centres, base)
    same_points = score_same_points(frames, old_masks["wall"], sources)

    payload = {
        "schema_version": 1,
        "issue": 401,
        "status": "Cathedral plan-error re-score with corrected up",
        "frames": {
            "buggy_398": {
                "description": "#398 shipped VGGT centres (-R t) and roll",
                "camera_up_angle_to_room_y_degrees": round(
                    float(
                        geometry.axis_angle_degrees(
                            data["rotation"] @ camera_up,
                            ROOM_UP,
                        )
                    ),
                    3,
                ),
                "combined_up_angle_to_room_y_degrees": round(
                    float(
                        geometry.axis_angle_degrees(
                            data["rotation"] @ up_sfm,
                            ROOM_UP,
                        )
                    ),
                    3,
                ),
            },
            "convention_fixed": {
                "description": "VGGT world-to-camera centres/up, no gravity cue",
                "camera_up_angle_to_room_y_degrees": round(
                    float(geometry.axis_angle_degrees(camera_up_room, ROOM_UP)), 3
                ),
                "combined_up_angle_to_room_y_degrees": round(
                    float(geometry.axis_angle_degrees(up_room, ROOM_UP)), 3
                ),
            },
            "convention_plus_gravity": {
                "description": "independent up cue removes the residual roll",
                "gravity_rotation_degrees": round(
                    float(geometry.rotation_angle_degrees(gravity_rotation)), 3
                ),
            },
        },
        "scoring_rule": {
            "legacy": "all points inside the mesh plan-z range",
            "fixed_wall": (
                "lateral 0.75-1.0 profile half-widths plus 0.8 m outside, "
                "selected once from the baseline profile"
            ),
            "held_out": "contiguous station blocks 4-5 and 10-11",
            "note": (
                "the fixed wall set is selected by proximity to the baseline "
                "profile; it compares arms fairly but is not an independent "
                "wall label"
            ),
        },
        "scores": scores,
        "same_point_set": {
            "description": (
                "the identical #398 old-wall point IDs scored in every frame; "
                "diagnostic only, because that set was selected by the old "
                "baseline profile"
            ),
            "points": int(old_masks["wall"].sum()),
            "scores": same_points,
        },
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "cathedral_rescore.json", payload)
    for name, score in scores.items():
        arm = score["arms"]["scale_1.15"]
        print(
            f"RESCORE {name} "
            f"wall_held={arm['fixed_wall_held_out']['median_m']}m "
            f"tight_held={arm['fixed_tight_held_out']['median_m']}m"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
