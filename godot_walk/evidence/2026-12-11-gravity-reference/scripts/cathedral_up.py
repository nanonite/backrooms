#!/usr/bin/env python3
"""#401: recover the Cathedral up axis and explain the room-frame roll.

The #398 room frame came from a 3-D similarity fitted to the 20 COLMAP camera
*centres* only.  A nearly straight path leaves the rotation about that path
poorly constrained, so the room ``y`` was not forced to the physical vertical.

This script separates two effects that were previously conflated:

1. **A VGGT coordinate-convention error.**  VGGT extrinsics are OpenCV
   world-to-camera, so the camera centre is ``-R.T @ t`` and the world camera
   up is ``R.T @ [0, -1, 0]``.  The shared measurement helper used ``-R @ t``
   and ``R @ [0, -1, 0]``, which bent the target path and rolled the fitted
   similarity.
2. **The genuine near-collinear gauge freedom.**  After the convention fix a
   residual roll of a few degrees remains because the path is almost a line.

Gravity evidence is estimated independently in the COLMAP frame from the mean
camera up, the Manhattan vertical of the dominant wall planes, and a large
horizontal overhang plane.  The floor itself is not recoverable from this
sparse, wall-only solve and is reported as unsupported.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gravity_common as common
import gravity_geometry as geometry

SEED = 11
WALL_THRESHOLD_M = 0.15
WALL_PLANES = 6
WALL_ITERATIONS = 4000
HORIZONTAL_THRESHOLD_M = 0.05
HORIZONTAL_ITERATIONS = 40000
ROOM_UP = np.array([0.0, 1.0, 0.0])


def cue_receipts(data: dict) -> dict:
    rng = np.random.default_rng(SEED)
    camera = common.camera_up_sfm(data["sfm"])
    camera_up = camera["mean"]
    planes = geometry.iterative_planes(
        data["points_sfm"],
        WALL_THRESHOLD_M,
        WALL_PLANES,
        rng,
        iterations=WALL_ITERATIONS,
    )
    walls = geometry.manhattan_vertical(planes)
    if float(walls["vertical"] @ camera_up) < 0.0:
        walls["vertical"] = -walls["vertical"]
    horizontal = geometry.horizontal_plane_axis(
        data["points_sfm"],
        camera_up,
        HORIZONTAL_THRESHOLD_M,
        HORIZONTAL_ITERATIONS,
        rng,
    )
    horizontal_up = None
    if horizontal["normal"] is not None:
        horizontal_up = horizontal["normal"]
        if float(horizontal_up @ camera_up) < 0.0:
            horizontal_up = -horizontal_up
    axes = [camera_up, walls["vertical"]]
    if horizontal_up is not None:
        axes.append(horizontal_up)
    return {
        "camera": camera,
        "walls": walls,
        "horizontal": horizontal,
        "horizontal_up": horizontal_up,
        "combined_up": geometry.combine_axes(axes, camera_up),
    }


def frame_roll(rotation: np.ndarray, up: np.ndarray, path: dict) -> dict:
    up_room = rotation @ up
    up_room = up_room / np.linalg.norm(up_room)
    path_room = rotation @ path["direction"]
    return {
        "up_room": up_room,
        "axis_angle_degrees": geometry.axis_angle_degrees(up_room, ROOM_UP),
        "angle_from_up_to_room_y_degrees": geometry.angle_from_to_degrees(
            up_room, ROOM_UP
        ),
        "signed_roll_about_path_degrees": geometry.signed_roll_degrees(
            up_room, ROOM_UP, path_room
        ),
    }


def main() -> int:
    data = common.load_cathedral()
    cues = cue_receipts(data)
    up = cues["combined_up"]
    path = geometry.path_plane(common.camera_path_sfm(data["sfm"]))
    buggy = frame_roll(data["rotation"], up, path)
    corrected = common.load_corrected_cathedral(data)
    fixed = frame_roll(corrected["rotation"], up, path)
    alignment = geometry.rotation_between(fixed["up_room"], ROOM_UP)
    correction_degrees = geometry.rotation_angle_degrees(alignment)

    camera_up = cues["camera"]["mean"]
    buggy_camera = frame_roll(data["rotation"], camera_up, path)
    fixed_camera = frame_roll(corrected["rotation"], camera_up, path)
    wall_up = cues["walls"]["vertical"]
    horizontal_up = cues["horizontal_up"]
    payload = {
        "schema_version": 1,
        "issue": 401,
        "status": "Cathedral up axis and room-frame roll",
        "inputs": {
            "sfm": str(common.alignment.SFM),
            "bridge": str(common.alignment.BRIDGE),
            "vggt_geometry": str(common.VGGT_GEOMETRY),
            "similarity_rms_m": round(float(data["similarity_rms_m"]), 9),
            "camera_count": len(data["sfm"]["images"]),
            "point_count": len(data["points_sfm"]),
        },
        "cues": {
            "camera_up_sfm": [round(float(v), 6) for v in camera_up],
            "camera_up_per_frame_max_deviation_degrees": round(
                float(cues["camera"]["max_deviation_degrees"]), 3
            ),
            "wall_manhattan_up_sfm": [round(float(v), 6) for v in wall_up],
            "wall_planes_used": cues["walls"]["planes_used"],
            "wall_normal_angles_degrees": [
                round(float(v), 3) for v in cues["walls"]["wall_normal_angles_degrees"]
            ],
            "horizontal_plane_up_sfm": (
                [round(float(v), 6) for v in horizontal_up]
                if horizontal_up is not None
                else None
            ),
            "horizontal_plane_points": cues["horizontal"]["inlier_count"],
            "horizontal_plane_angle_to_camera_degrees": (
                round(float(cues["horizontal"]["angle_to_hint_degrees"]), 3)
                if horizontal_up is not None
                else None
            ),
            "combined_up_sfm": [round(float(v), 6) for v in up],
            "combined_up_angle_to_camera_degrees": round(
                float(geometry.axis_angle_degrees(up, camera_up)), 3
            ),
            "pairwise_axis_angles_degrees": {
                "camera_vs_walls": round(
                    geometry.axis_angle_degrees(camera_up, wall_up), 3
                ),
                "camera_vs_horizontal": (
                    round(geometry.axis_angle_degrees(camera_up, horizontal_up), 3)
                    if horizontal_up is not None
                    else None
                ),
                "walls_vs_horizontal": (
                    round(geometry.axis_angle_degrees(wall_up, horizontal_up), 3)
                    if horizontal_up is not None
                    else None
                ),
            },
            "floor": {
                "supported": False,
                "reason": (
                    "the sparse solve is wall-only; the #400 strict floor label "
                    "found one point and the largest below-camera plane is a "
                    "wall, so no floor plane is fitted"
                ),
            },
        },
        "path": {
            "singular_values": [round(float(v), 6) for v in path["singular_values"]],
            "planarity_rms_m": round(float(path["planarity_rms"]), 6),
            "flatness_ratio": round(float(path["flatness_ratio"]), 8),
            "note": (
                "the 20 centres are nearly collinear; the path plane is "
                "ill-conditioned, so the cross-path roll is not recoverable "
                "from the path alone"
            ),
        },
        "roll": {
            "buggy_bridge": {
                "up_room": [round(float(v), 6) for v in buggy["up_room"]],
                "axis_angle_from_room_y_degrees": round(
                    float(buggy["axis_angle_degrees"]), 3
                ),
                "angle_from_up_to_room_y_degrees": round(
                    float(buggy["angle_from_up_to_room_y_degrees"]), 3
                ),
                "signed_roll_about_path_degrees": round(
                    float(buggy["signed_roll_about_path_degrees"]), 3
                ),
                "camera_up_only_axis_angle_from_room_y_degrees": round(
                    float(buggy_camera["axis_angle_degrees"]), 3
                ),
                "cause": (
                    "VGGT camera centres were built with -R @ t instead of "
                    "-R.T @ t; the target path is bent and the centre-only "
                    "similarity rolls the room"
                ),
            },
            "convention_fixed": {
                "up_room": [round(float(v), 6) for v in fixed["up_room"]],
                "axis_angle_from_room_y_degrees": round(
                    float(fixed["axis_angle_degrees"]), 3
                ),
                "angle_from_up_to_room_y_degrees": round(
                    float(fixed["angle_from_up_to_room_y_degrees"]), 3
                ),
                "signed_roll_about_path_degrees": round(
                    float(fixed["signed_roll_about_path_degrees"]), 3
                ),
                "camera_up_only_axis_angle_from_room_y_degrees": round(
                    float(fixed_camera["axis_angle_degrees"]), 3
                ),
                "similarity_rms_m": round(float(corrected["similarity_rms_m"]), 6),
                "cause": (
                    "residual near-collinear gauge freedom: the corrected path "
                    "is still almost a line"
                ),
            },
            "gravity_correction": {
                "angle_degrees": round(float(correction_degrees), 3),
                "rotation": [
                    [round(float(value), 9) for value in row] for row in alignment
                ],
                "second_cue": (
                    "the Manhattan wall vertical and the overhang normal agree "
                    "with the camera up within the pairwise angles above"
                ),
            },
        },
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "cathedral_up.json", payload)
    print(
        "CATHEDRAL_UP "
        f"camera_walls={payload['cues']['pairwise_axis_angles_degrees']['camera_vs_walls']}deg "
        f"camera_horizontal={payload['cues']['pairwise_axis_angles_degrees']['camera_vs_horizontal']}deg "
        f"roll_buggy={payload['roll']['buggy_bridge']['axis_angle_from_room_y_degrees']}deg "
        f"roll_fixed={payload['roll']['convention_fixed']['axis_angle_from_room_y_degrees']}deg "
        f"gravity={payload['roll']['gravity_correction']['angle_degrees']}deg"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
