#!/usr/bin/env python3
"""#401: gravity cues on a curved-path clip (Beelitz hospital drone, 84-99 s).

The centre-only similarity that broke Cathedral on a near-collinear path is
tested on a visually curved drone orbit.  The clip is a different scene, a
different camera (gimbal-stabilised drone) and has no VGGT bridge, so the cues
are estimated directly in the COLMAP frame:

* **camera up** -- the gimbal's up axis, per frame, with its spread;
* **ground plane** -- the largest plane in the sparse cloud, with a split-half
  stability check;
* **path plane** -- the best-fit plane of the camera centres, reported as the
  centre-only geometry's implied up.

The result is a negative control for "a visually curved path constrains roll":
the path is curved in plan but still nearly collinear in 3-D, so its plane
normal is a poor up cue; the gimbal up and the ground plane agree and are used.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import numpy as np
import pycolmap

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gravity_common as common
import gravity_geometry as geometry

SEED = 7
GROUND_THRESHOLD_M = 0.15
GROUND_ITERATIONS = 8000
CLIP = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/resolution-ladder/peertube/"
    "beelitz-hospital-drone.mp4"
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_model() -> dict:
    reconstruction = pycolmap.Reconstruction(str(common.BEELERTZ_MODEL))
    images = sorted(reconstruction.images.values(), key=lambda item: item.name)
    centres = np.array([image.projection_center() for image in images])
    points = np.array([point.xyz for point in reconstruction.points3D.values()])
    ups = np.array(
        [
            image.cam_from_world.rotation.matrix().T @ np.array([0.0, -1.0, 0.0])
            for image in images
        ]
    )
    mean_up = ups.mean(axis=0)
    mean_up = mean_up / np.linalg.norm(mean_up)
    spread = float(np.degrees(np.arccos(np.clip(ups @ mean_up, -1.0, 1.0))).max())
    return {
        "reconstruction": reconstruction,
        "images": images,
        "centres": centres,
        "points": points,
        "ups": ups,
        "mean_up": mean_up,
        "up_spread_degrees": spread,
    }


def turn_receipt(centres: np.ndarray) -> dict:
    steps = np.diff(centres, axis=0)
    steps = steps / np.linalg.norm(steps, axis=1, keepdims=True)
    turns = np.degrees(
        np.arccos(np.clip(np.einsum("ij,ij->i", steps[:-1], steps[1:]), -1.0, 1.0))
    )
    return {
        "step_count": len(turns),
        "total_absolute_turn_degrees": round(float(turns.sum()), 3),
        "net_turn_degrees": round(
            float(np.degrees(np.arccos(np.clip(steps[0] @ steps[-1], -1.0, 1.0)))),
            3,
        ),
        "per_step_turn_degrees": [round(float(value), 2) for value in turns],
    }


def ground_receipt(points: np.ndarray, rng: np.random.Generator) -> dict:
    plane = geometry.ransac_plane(points, GROUND_THRESHOLD_M, GROUND_ITERATIONS, rng)
    inliers = plane["inliers"]
    selected = points[inliers]
    split = {}
    for axis, name in ((0, "x"), (2, "z")):
        median = float(np.median(selected[:, axis]))
        first = selected[selected[:, axis] <= median]
        second = selected[selected[:, axis] > median]
        if len(first) < 50 or len(second) < 50:
            continue
        refit_first = geometry.refine_plane(
            first, plane["normal"], plane["offset"], GROUND_THRESHOLD_M
        )
        refit_second = geometry.refine_plane(
            second, plane["normal"], plane["offset"], GROUND_THRESHOLD_M
        )
        split[name] = {
            "first_points": len(first),
            "second_points": len(second),
            "normal_angle_degrees": round(
                float(
                    geometry.axis_angle_degrees(
                        refit_first["normal"], refit_second["normal"]
                    )
                ),
                3,
            ),
        }
    return {
        "normal": plane["normal"],
        "offset": float(plane["offset"]),
        "inlier_count": int(plane["inlier_count"]),
        "median_residual_m": round(float(plane["median_residual"]), 4),
        "extent": plane["extent"],
        "split_half": split,
    }


def main() -> int:
    model = load_model()
    rng = np.random.default_rng(SEED)
    camera_up = model["mean_up"]
    ground = ground_receipt(model["points"], rng)
    if float(ground["normal"] @ camera_up) < 0.0:
        ground["normal"] = -ground["normal"]
    path = geometry.path_plane(model["centres"])
    path_up = path["normal"]
    if float(path_up @ camera_up) < 0.0:
        path_up = -path_up

    ground_angle = geometry.axis_angle_degrees(ground["normal"], camera_up)
    path_angle = geometry.axis_angle_degrees(path_up, camera_up)
    rotation = geometry.rotation_between(path_up, camera_up)
    payload = {
        "schema_version": 1,
        "issue": 401,
        "status": "curved-path clip gravity cues (Beelitz 84-99 s)",
        "input": {
            "clip": str(CLIP),
            "clip_sha256": sha256(CLIP),
            "window_seconds": list(common.FRAME_WINDOW),
            "frame_count": len(model["images"]),
            "point_count": len(model["points"]),
            "model": str(common.BEELERTZ_MODEL),
            "model_sha256": {
                name: sha256(common.BEELERTZ_MODEL / name)
                for name in ("cameras.bin", "images.bin", "points3D.bin")
            },
            "licence": "CC BY 4.0 (beelitz-hospital-drone.mp4, Peertube)",
        },
        "cues": {
            "camera_up_sfm": [round(float(value), 6) for value in camera_up],
            "camera_up_spread_degrees": round(float(model["up_spread_degrees"]), 3),
            "ground_plane_normal": [
                round(float(value), 6) for value in ground["normal"]
            ],
            "ground_plane_points": ground["inlier_count"],
            "ground_plane_median_residual_m": ground["median_residual_m"],
            "ground_plane_extent": [
                round(float(value), 3) for value in ground["extent"]
            ],
            "ground_plane_split_half": ground["split_half"],
            "ground_plane_angle_to_camera_degrees": round(float(ground_angle), 3),
        },
        "path": {
            "plane_normal": [round(float(value), 6) for value in path_up],
            "singular_values": [
                round(float(value), 6) for value in path["singular_values"]
            ],
            "planarity_rms_m": round(float(path["planarity_rms"]), 4),
            "flatness_ratio": round(float(path["flatness_ratio"]), 5),
            "angle_to_camera_up_degrees": round(float(path_angle), 3),
            **turn_receipt(model["centres"]),
            "interpretation": (
                "visually curved in plan but nearly collinear in 3-D "
                "(flatness ratio ~0.02), so the path plane is not a reliable "
                "gravity cue"
            ),
        },
        "roll": {
            "before_path_up_angle_degrees": round(float(path_angle), 3),
            "after_camera_up_angle_degrees": 0.0,
            "ground_check_angle_degrees": round(float(ground_angle), 3),
            "correction_rotation": [
                [round(float(value), 9) for value in row] for row in rotation
            ],
            "correction_angle_degrees": round(
                float(geometry.rotation_angle_degrees(rotation)), 3
            ),
        },
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "curved_clip.json", payload)
    print(
        "CURVED_CLIP "
        f"cam_spread={payload['cues']['camera_up_spread_degrees']}deg "
        f"ground_cam={payload['cues']['ground_plane_angle_to_camera_degrees']}deg "
        f"path_cam={payload['path']['angle_to_camera_up_degrees']}deg "
        f"net_turn={payload['path']['net_turn_degrees']}deg"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
