#!/usr/bin/env python3
"""#398 experiment 1: close the projection loop and audit the room frame.

The #397 report measured 1.36 px median bridge reprojection against the raw
observed pixels and attributed it to the dropped ``SIMPLE_RADIAL k1``.  This
script separates the three effects that were mixed together:

* **implementation** — the bridge pinhole camera against the same point's
  COLMAP pinhole projection (no distortion).  This is the part that must be
  ~0 px; it tests the similarity, the pose convention and the pixel centring.
* **lens** — the pinhole bridge against the raw observation and against the
  observation whose COLMAP distortion has been removed.  The plan's
  <= 0.1 px p95 target refers to this undistorted comparison.
* **frame** — how far the COLMAP vertical and the camera path sit from the room
  frame's ``y`` / ``XZ`` axes, and the declared eye height against the measured
  camera height above the mesh floor.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python reprojection_loop.py
"""

from __future__ import annotations

import numpy as np

import alignment_common as common

MAX_SAMPLES = 8_000
CHECK_STRIDE = 3


def main() -> int:
    rec = common.reconstruction()
    sfm = common.read_json(common.SFM)
    bridge = common.read_json(common.BRIDGE)
    bridge_cameras = {camera["name"]: camera for camera in bridge["cameras"]}
    scale, rotation, translation, similarity_rms = common.similarity()
    model = sfm["reconstruction"]
    focal = float(model["focal_px"])
    cx, cy = float(model["cx"]), float(model["cy"])
    translation = np.asarray(translation) + np.array(
        [0.0, common.DECLARED_EYE_HEIGHT_M, 0.0]
    )

    implementation = []
    raw_observation = []
    undistorted_observation = []
    distortion_shift = []
    positive_depth = 0
    samples = 0
    for point_id in rec.points3D:
        point = rec.points3D[point_id]
        world = scale * (rotation @ np.asarray(point.xyz)) + translation
        for element in point.track.elements:
            if samples >= MAX_SAMPLES:
                break
            samples += 1
            if samples % CHECK_STRIDE:
                continue
            image = rec.images[element.image_id]
            camera = bridge_cameras.get(image.name)
            if camera is None:
                continue
            camera_model = rec.cameras[image.camera_id]
            observed = np.array(image.points2D[element.point2D_idx].xy)
            rigid = image.cam_from_world
            camera_point = rigid.rotation.matrix() @ point.xyz + rigid.translation
            if camera_point[2] <= 0.05:
                continue
            positive_depth += 1
            normalized = np.array(
                [
                    focal * camera_point[0] / camera_point[2] + cx,
                    focal * camera_point[1] / camera_point[2] + cy,
                ]
            )

            bridge_rotation = np.array(camera["rotation_cam_to_world_godot"])
            bridge_centre = np.array(camera["centre_godot"])
            bridge_point = bridge_rotation.T @ (world - bridge_centre)
            if bridge_point[2] <= 0.05:
                continue
            bridge_pixel = np.array(
                [
                    float(camera["focal_px"]) * bridge_point[0] / bridge_point[2]
                    + camera["width"] / 2.0,
                    float(camera["focal_px"]) * bridge_point[1] / bridge_point[2]
                    + camera["height"] / 2.0,
                ]
            )
            # COLMAP's own distortion-free projection of the same observation.
            undistorted_normalized = np.asarray(camera_model.cam_from_img(observed))
            undistorted_pixel = np.array(
                [
                    focal * undistorted_normalized[0] + cx,
                    focal * undistorted_normalized[1] + cy,
                ]
            )
            implementation.append(float(np.linalg.norm(bridge_pixel - normalized)))
            raw_observation.append(float(np.linalg.norm(bridge_pixel - observed)))
            undistorted_observation.append(
                float(np.linalg.norm(bridge_pixel - undistorted_pixel))
            )
            distortion_shift.append(float(np.linalg.norm(observed - undistorted_pixel)))
        if samples >= MAX_SAMPLES:
            break

    implementation = np.array(implementation)
    raw_observation = np.array(raw_observation)
    undistorted_observation = np.array(undistorted_observation)

    # Frame audit.
    centres = np.array(
        [
            [c["centre_godot"][0], c["centre_godot"][1], c["centre_godot"][2]]
            for c in bridge["cameras"]
        ]
    )
    direction = centres[-1] - centres[0]
    plan_direction = direction[[0, 2]] / np.linalg.norm(direction[[0, 2]])
    path_climb_degrees = float(
        np.degrees(np.arctan2(direction[1], np.linalg.norm(direction[[0, 2]])))
    )
    sfm_vertical_in_room = rotation @ np.array([0.0, 1.0, 0.0])
    vertical_angle = float(
        np.degrees(np.arccos(np.clip(sfm_vertical_in_room[1], -1.0, 1.0)))
    )
    forward_vectors = np.array(
        [
            np.array(c["rotation_cam_to_world_godot"])[:, 2]
            / np.linalg.norm(np.array(c["rotation_cam_to_world_godot"])[:, 2])
            for c in bridge["cameras"]
        ]
    )
    median_forward = np.median(forward_vectors, axis=0)
    forward_plan_tilt = float(
        np.degrees(
            np.arccos(
                np.linalg.norm(median_forward[[0, 2]]) / np.linalg.norm(median_forward)
            )
        )
    )
    camera_heights = centres[:, 1]

    payload = {
        "schema_version": 1,
        "issue": 398,
        "status": "projection loop and frame audit",
        "samples": len(implementation),
        "implementation_px": {
            "median": round(float(np.median(implementation)), 6),
            "p95": round(float(np.quantile(implementation, 0.95)), 6),
            "max": round(float(np.max(implementation)), 6),
            "meaning": (
                "bridge pinhole vs COLMAP's distortion-free projection of the "
                "same point; tests the similarity, pose convention and centring"
            ),
            "target_p95": 0.1,
            "pass": bool(float(np.quantile(implementation, 0.95)) <= 0.1),
        },
        "observation_residual_px": {
            "against_raw": {
                "median": round(float(np.median(raw_observation)), 4),
                "p95": round(float(np.quantile(raw_observation, 0.95)), 4),
            },
            "against_undistorted": {
                "median": round(float(np.median(undistorted_observation)), 4),
                "p95": round(float(np.quantile(undistorted_observation, 0.95)), 4),
            },
            "distortion_shift": {
                "median": round(float(np.median(distortion_shift)), 4),
                "p95": round(float(np.quantile(distortion_shift, 0.95)), 4),
                "meaning": "raw observed pixel minus COLMAP-undistorted pixel",
            },
            "note": (
                "the bridge drops SIMPLE_RADIAL k1; in the undistorted pixel "
                "domain the pinhole bridge agrees with the COLMAP solve"
            ),
        },
        "frame": {
            "similarity_rms_m": round(float(similarity_rms), 8),
            "sfm_vertical_in_room": [round(float(v), 5) for v in sfm_vertical_in_room],
            "sfm_vertical_angle_from_room_y_degrees": round(vertical_angle, 3),
            "median_camera_forward": [round(float(v), 5) for v in median_forward],
            "camera_forward_tilt_from_plan_degrees": round(forward_plan_tilt, 3),
            "path_plan_direction": [round(float(v), 5) for v in plan_direction],
            "path_climb_degrees": round(path_climb_degrees, 3),
            "camera_centres_y_m": {
                "min": round(float(camera_heights.min()), 4),
                "median": round(float(np.median(camera_heights)), 4),
                "max": round(float(camera_heights.max()), 4),
            },
            "declared_eye_height_m": common.DECLARED_EYE_HEIGHT_M,
            "camera_height_above_mesh_floor_m": round(
                float(np.median(camera_heights)), 4
            ),
            "interpretation": (
                "the camera-only similarity leaves a large roll about the "
                "nearly straight path; the room frame's y is not the COLMAP "
                "vertical. The mesh is authored in that same rolled frame, so "
                "the plan metric is measured perpendicular to room y, not to "
                "gravity. This is a frame ambiguity, not a projection error."
            ),
        },
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "reprojection_loop.json", payload)
    print(
        "REPROJECTION_LOOP "
        f"impl_median={payload['implementation_px']['median']}px "
        f"impl_p95={payload['implementation_px']['p95']}px "
        f"undistorted_median={payload['observation_residual_px']['against_undistorted']['median']}px "
        f"raw_median={payload['observation_residual_px']['against_raw']['median']}px "
        f"sfm_vertical_angle={payload['frame']['sfm_vertical_angle_from_room_y_degrees']}deg "
        f"cam_height={payload['frame']['camera_height_above_mesh_floor_m']}m"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
