#!/usr/bin/env python3
"""Bridge the perspective-only SfM poses into the loft's Godot frame.

The bridge is declared, not measured: the clip is a different canyon from the
loft's source panorama, so no physical correspondence between the 3D points and
the loft triangle exists. What is fitted is a similarity that maps the camera
trajectory onto the loft's own path:

* horizontal scale and yaw: a 2-D Umeyama fit of the camera centres (projected
  onto the plane normal to the mean camera up vector) to the loft station path
  sampled at the same normalised arc fraction;
* vertical: every camera centre is placed at the plan's declared 1.6 m eye
  height (#392 §2.1), which removes SfM vertical drift rather than pretending it
  is a measurement;
* orientation: the same rotation is applied to each camera's rotation, so the
  perspective remains a pinhole camera.

The receipt records the anchor, the residual, and the fact that this is a
cross-canyon transplant. It is not a metric registration.

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python bridge_poses.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture_common as common


def loft_path(spec: dict) -> tuple[np.ndarray, np.ndarray]:
    stations = spec["stations"]
    points = np.array(
        [[float(s["position"][0]), float(s["position"][1])] for s in stations]
    )
    arcs = np.array([float(s["arc_length_m"]) for s in stations])
    return points, arcs


def resample_path(
    points: np.ndarray, arcs: np.ndarray, distances: np.ndarray
) -> np.ndarray:
    result = np.zeros((len(distances), 2))
    for index, distance in enumerate(distances):
        clamped = float(np.clip(distance, arcs[0], arcs[-1]))
        upper = int(np.searchsorted(arcs, clamped, side="right"))
        upper = min(max(upper, 1), len(arcs) - 1)
        lower = upper - 1
        span = max(float(arcs[upper] - arcs[lower]), 1e-9)
        ratio = (clamped - float(arcs[lower])) / span
        result[index] = points[lower] * (1.0 - ratio) + points[upper] * ratio
    return result


def cumulative_horizontal(centres: np.ndarray, up: np.ndarray) -> np.ndarray:
    projected = centres - np.outer(centres @ up, up)
    steps = np.linalg.norm(np.diff(projected, axis=0), axis=1)
    return np.concatenate([[0.0], np.cumsum(steps)])


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)
    sfm = common.read_json(common.PROVENANCE / "sfm.json")
    spec = common.read_json(common.BASE_ROOM / "geometry_spec.json")
    images = sfm["images"]
    centres = np.array([image["centre_sfm"] for image in images], dtype=np.float64)
    rotations = [
        np.array(image["rotation_cam_to_world_sfm"], dtype=np.float64)
        for image in images
    ]

    # Mean camera up in the SfM world; the image y axis points down, so world up
    # is -y_cam.
    up = np.mean(
        [rotation @ np.array([0.0, -1.0, 0.0]) for rotation in rotations], axis=0
    )
    up = common.unit(up)
    horizontal = centres - np.outer(centres @ up, up)
    forward = common.unit(horizontal[-1] - horizontal[0])
    e1 = common.unit(forward - up * float(forward @ up))
    e2 = np.cross(up, e1)
    e2 = common.unit(e2)
    coordinates = np.stack([horizontal @ e1, horizontal @ e2], axis=1)

    distances_sfm = cumulative_horizontal(centres, up)
    fractions = distances_sfm / max(float(distances_sfm[-1]), 1e-9)
    points, arcs = loft_path(spec)
    path_length = float(arcs[-1])
    target_xz = resample_path(points, arcs, fractions * path_length)
    target_2d = np.stack([target_xz[:, 0], -target_xz[:, 1]], axis=1)

    free_scale, _, _, free_rms = common.umeyama_2d(coordinates, target_2d)
    if free_scale <= 0.0:
        raise RuntimeError("bridge similarity fitted a non-positive scale")
    # The declared anchor is the loft path length: force the scale so the
    # solved camera path spans the loft's own 20.18 m arc. Fit only yaw and
    # translation at that scale and keep the free fit as a diagnostic.
    scale = float(path_length / max(float(distances_sfm[-1]), 1e-9))
    source_mean = coordinates.mean(axis=0)
    target_mean = target_2d.mean(axis=0)
    covariance = (
        (target_2d - target_mean).T @ (coordinates - source_mean) / len(coordinates)
    )
    u, _, vt = np.linalg.svd(covariance)
    correction = np.eye(2)
    if np.linalg.det(u) * np.linalg.det(vt) < 0.0:
        correction[-1, -1] = -1.0
    rotation2 = u @ correction @ vt
    translation2 = target_mean - scale * (rotation2 @ source_mean)
    rms = float(
        np.sqrt(
            np.mean(
                np.sum(
                    (target_2d - (scale * (coordinates @ rotation2.T) + translation2))
                    ** 2,
                    axis=1,
                )
            )
        )
    )
    basis = np.column_stack([e1, e2, up])
    destination = np.column_stack(
        [
            np.array([rotation2[0, 0], 0.0, -rotation2[1, 0]]),
            np.array([rotation2[0, 1], 0.0, -rotation2[1, 1]]),
            np.array([0.0, 1.0, 0.0]),
        ]
    )
    # D maps the source basis coordinates to Godot; B^T maps SfM world vectors
    # into that basis. Applying D alone would treat the SfM world axes as if
    # they were the basis vectors.
    rotation_sim = destination @ basis.T
    translation = np.array(
        [translation2[0], common.DECLARED_EYE_HEIGHT_M, -translation2[1]]
    )

    cameras = []
    heading_errors = []
    raw_heading_errors = []
    yaw_offsets = []
    for index, image in enumerate(images):
        centre = np.array(
            [target_xz[index][0], common.DECLARED_EYE_HEIGHT_M, target_xz[index][1]]
        )
        tangent = (
            target_xz[min(index + 1, len(target_xz) - 1)] - target_xz[max(index - 1, 0)]
        )
        tangent_3d = common.unit(np.array([tangent[0], 0.0, tangent[1]]))
        rotation_raw = rotation_sim @ rotations[index]
        raw_forward = rotation_raw @ np.array([0.0, 0.0, 1.0])
        raw_flat = common.unit(np.array([raw_forward[0], 0.0, raw_forward[2]]))
        raw_angle = float(
            np.degrees(np.arccos(np.clip(float(raw_flat @ tangent_3d), -1.0, 1.0)))
        )
        raw_heading_errors.append(raw_angle)
        # Declared yaw convention: keep the SfM pitch and roll but point each
        # station along the loft path tangent. The source pans are meaningful
        # for the filmed canyon, not for a different mesh.
        path_heading = float(np.arctan2(tangent_3d[0], tangent_3d[2]))
        camera_heading = float(np.arctan2(raw_flat[0], raw_flat[2]))
        delta = path_heading - camera_heading
        delta = float((delta + np.pi) % (2.0 * np.pi) - np.pi)
        yaw_offsets.append(delta)
        rotation_world = common.rotation_matrix_y(delta) @ rotation_raw
        camera_forward_world = rotation_world @ np.array([0.0, 0.0, 1.0])
        camera_up_world = rotation_world @ np.array([0.0, -1.0, 0.0])
        flat_forward = common.unit(
            np.array([camera_forward_world[0], 0.0, camera_forward_world[2]])
        )
        angle = float(
            np.degrees(np.arccos(np.clip(float(flat_forward @ tangent_3d), -1.0, 1.0)))
        )
        heading_errors.append(angle)
        cameras.append(
            {
                "name": image["name"],
                "centre_godot": centre.tolist(),
                "rotation_cam_to_world_godot": rotation_world.tolist(),
                "camera_forward_godot": camera_forward_world.tolist(),
                "camera_up_godot": camera_up_world.tolist(),
                "path_heading_error_degrees": round(angle, 3),
                "raw_path_heading_error_degrees": round(raw_angle, 3),
                "applied_yaw_degrees": round(float(np.degrees(delta)), 3),
                "source_centre_sfm": image["centre_sfm"],
            }
        )

    residual = target_2d - (scale * (coordinates @ rotation2.T) + translation2)
    residual_3d = np.stack(
        [residual[:, 0], np.zeros(len(residual)), -residual[:, 1]], axis=1
    )
    residuals_m = np.linalg.norm(residual_3d, axis=1)
    scale_relative = rms / max(path_length, 1e-9)
    payload = {
        "schema_version": 1,
        "issue": 394,
        "status": "declared cross-canyon trajectory bridge; not a metric registration",
        "declared_anchor": {
            "path_length_m": path_length,
            "path_start_xz": points[0].tolist(),
            "path_end_xz": points[-1].tolist(),
            "eye_height_m": common.DECLARED_EYE_HEIGHT_M,
            "arc_mapping": (
                "each camera is placed at the same normalised horizontal distance "
                "along its own solved path as along the loft station path"
            ),
            "note": (
                "the clip is Cathedral Gorge, the loft is from the Antelope Canyon "
                "source; the bridge tests projection mechanics, not fidelity of "
                "the filmed geometry to this mesh"
            ),
        },
        "similarity": {
            "source_world_up_sfm": up.tolist(),
            "horizontal_basis_e1": e1.tolist(),
            "horizontal_basis_e2": e2.tolist(),
            "scale_m_per_sfm_unit": round(scale, 6),
            "free_fit_scale_m_per_sfm_unit": round(free_scale, 6),
            "free_fit_rms_residual_m": round(free_rms, 4),
            "scale_policy": "forced to loft path length / solved path length",
            "rotation_2d": rotation2.tolist(),
            "rotation_sim_godot_from_sfm": rotation_sim.tolist(),
            "translation_godot": translation.tolist(),
            "vertical_policy": "constant declared eye height, source vertical drift discarded",
        },
        "fit": {
            "camera_count": len(cameras),
            "rms_residual_m": round(float(rms), 4),
            "max_residual_m": round(float(residuals_m.max()), 4),
            "median_residual_m": round(float(np.median(residuals_m)), 4),
            "scale_relative_uncertainty": round(float(scale_relative), 6),
            "declared_metric_uncertainty_fraction": 0.13,
            "combined_uncertainty_fraction": round(float(max(scale_relative, 0.13)), 6),
            "heading_error_degrees": {
                "mean": round(float(np.mean(heading_errors)), 3),
                "median": round(float(np.median(heading_errors)), 3),
                "max": round(float(np.max(heading_errors)), 3),
            },
            "raw_heading_error_degrees_before_yaw_alignment": {
                "mean": round(float(np.mean(raw_heading_errors)), 3),
                "median": round(float(np.median(raw_heading_errors)), 3),
                "max": round(float(np.max(raw_heading_errors)), 3),
            },
            "applied_yaw_degrees": {
                "min": round(float(np.degrees(min(yaw_offsets))), 3),
                "max": round(float(np.degrees(max(yaw_offsets))), 3),
                "median": round(float(np.degrees(np.median(yaw_offsets))), 3),
            },
            "orientation_policy": (
                "SfM rotation (pitch/roll) kept; yaw per station set so the optical "
                "axis follows the loft path tangent. This is a declared bridge "
                "convention, not a measured camera orientation."
            ),
            "note": (
                "the declared 0.13 is the #376 metric uncertainty of the loft "
                "measurement, not a property of this clip; the trajectory-shape "
                "residual is the honest bridge error"
            ),
        },
        "cameras": cameras,
        "scale_calibrated": False,
        "operator_approved": False,
    }
    if options.check:
        existing = common.read_json(common.PROVENANCE / "bridge.json")
        if existing != payload:
            print("DRIFT bridge.json")
            return 1
        print("MATCH bridge.json")
        return 0
    common.write_json(common.PROVENANCE / "bridge.json", payload)
    print(
        f"BRIDGE_OK scale={scale:.4f} m/unit rms={rms:.4f} m "
        f"heading_med={np.median(heading_errors):.2f} deg"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
