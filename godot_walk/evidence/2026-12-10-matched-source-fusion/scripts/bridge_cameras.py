#!/usr/bin/env python3
"""Bridge VGGT camera poses onto a loft path (same source, declared mapping).

Both arms use the same rule:

* the measured camera centres define the normalised arc fraction of every
  frame;
* the loft spec defines the walkable path at those fractions;
* the camera sits at the declared 1.6 m eye height over the path point;
* yaw is rotated to the local path tangent, preserving VGGT pitch and roll.

This is a declared bridge, not a metric registration.  Its residual (how far
the smoothed/authors path sits from the measured centre) is recorded per frame
so the report cannot hide the mismatch.  The footage and the mesh remain the
same physical place, which is what #394 could not test.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import fusion_common as common
import numpy as np

ANTELOPE_V3_SPEC = common.ANTELOPE_V3_ROOM / "geometry_spec.json"
ANTELOPE_IMAGES_A = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/vggt-measure-openworld/samples/A/chrono"
)
ANTELOPE_IMAGES_B = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/vggt-measure-openworld/samples/B/chrono"
)
ANTELOPE_EXPORT_A = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/vggt-measure-openworld/samples/A/export"
)
ANTELOPE_EXPORT_B = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/vggt-measure-openworld/samples/B/export"
)


def cumulative_fractions(points: np.ndarray) -> np.ndarray:
    steps = np.linalg.norm(np.diff(points, axis=0), axis=1)
    cumulative = np.concatenate([[0.0], np.cumsum(steps)])
    return cumulative / max(float(cumulative[-1]), 1e-9)


def path_lookup(stations: list[dict]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    points = np.array(
        [
            [float(station["position"][0]), float(station["position"][1])]
            for station in stations
        ]
    )
    arc = np.array([float(station["arc_length_m"]) for station in stations])
    headings = np.array([float(station["heading_radians"]) for station in stations])
    return points, arc, headings


def sample_path(
    points: np.ndarray, arc: np.ndarray, headings: np.ndarray, fraction: float
) -> tuple[np.ndarray, float]:
    target = fraction * float(arc[-1])
    index = int(np.clip(np.searchsorted(arc, target) - 1, 0, len(arc) - 2))
    span = max(float(arc[index + 1] - arc[index]), 1e-9)
    ratio = float(np.clip((target - arc[index]) / span, 0.0, 1.0))
    position = points[index] + ratio * (points[index + 1] - points[index])
    heading = float(headings[index] + ratio * (headings[index + 1] - headings[index]))
    return position, heading


def alignment(
    world_rotation: np.ndarray,
    scale: float,
    origin: np.ndarray,
    centre_units: np.ndarray,
) -> np.ndarray:
    return scale * (world_rotation @ (centre_units - origin))


def bridge_one(
    spec: dict, measurement: dict, export_dir: Path, images_dir: Path, label: str
) -> dict:
    common.ensure_runtime()
    geometry = np.load(export_dir / "vggt_geometry.npz")
    extrinsics = geometry["extrinsics"].astype(np.float64)
    intrinsics = geometry["intrinsics"].astype(np.float64)
    names = [str(name) for name in geometry["names"]]
    up = np.median(
        np.array([camera["up"] for camera in measurement["cameras"]], dtype=np.float64),
        axis=0,
    )
    world_rotation = common.rotation_from_up(up)
    scale = float(measurement["scale"]["metres_per_unit"])
    centres_units = np.array(
        [camera["centre_units"] for camera in measurement["cameras"]], dtype=np.float64
    )
    origin = centres_units[0]
    centres = np.array(
        [alignment(world_rotation, scale, origin, centre) for centre in centres_units]
    )
    fractions = cumulative_fractions(centres[:, [0, 2]])
    points, arc, headings = path_lookup(spec["stations"])

    import cv2

    records = []
    for index, name in enumerate(names):
        image = cv2.imread(str(images_dir / name), cv2.IMREAD_COLOR)
        if image is None:
            raise FileNotFoundError(images_dir / name)
        height, width = image.shape[:2]
        path_position, path_heading = sample_path(
            points, arc, headings, fractions[index]
        )
        rotation_world_to_camera = extrinsics[index][:, :3]
        rotation_camera_to_world_units = rotation_world_to_camera.T
        rotation_camera_to_world = world_rotation @ rotation_camera_to_world_units
        forward = rotation_camera_to_world[:, 2]
        forward_angle = math.atan2(float(forward[0]), float(forward[2]))
        delta = path_heading - forward_angle
        rotation_camera_to_world = (
            common.rotation_matrix_y(delta) @ rotation_camera_to_world
        )
        centre = np.array(
            [
                float(path_position[0]),
                common.DECLARED_EYE_HEIGHT_M,
                float(path_position[1]),
            ]
        )
        residual = float(np.linalg.norm(centres[index, [0, 2]] - path_position))
        camera_matrix = intrinsics[index]
        pixel_scale = max(width, height) / 518.0
        records.append(
            {
                "name": name,
                "source_index": int(name.split("idx")[-1].split(".")[0])
                if "idx" in name
                else index,
                "arc_fraction": round(float(fractions[index]), 6),
                "centre_godot": [round(float(value), 6) for value in centre],
                "measured_centre_godot": [
                    round(float(centres[index, 0]), 6),
                    round(float(centres[index, 2]), 6),
                ],
                "rotation_cam_to_world_godot": [
                    [round(float(value), 8) for value in row]
                    for row in rotation_camera_to_world
                ],
                "focal_px": round(float(camera_matrix[0, 0] * pixel_scale), 4),
                "width": int(width),
                "height": int(height),
                "bridge_residual_m": round(residual, 6),
            }
        )
    residuals = np.array([record["bridge_residual_m"] for record in records])
    return {
        "schema_version": 1,
        "issue": 396,
        "label": label,
        "spec_stations": len(spec["stations"]),
        "path_length_m": round(float(arc[-1]), 4),
        "eye_height_m": common.DECLARED_EYE_HEIGHT_M,
        "bridge": "declared arc-fraction mapping + local-tangent yaw; VGGT pitch/roll kept",
        "residual_m": {
            "mean": round(float(residuals.mean()), 6),
            "median": round(float(np.median(residuals)), 6),
            "max": round(float(residuals.max()), 6),
        },
        "cameras": records,
    }


def main() -> int:
    common.ensure_runtime()
    cathedral_spec = common.read_json(
        common.EVIDENCE / "rooms/cathedral-loft/geometry_spec_unique.json"
    )
    cathedral_measurement = common.read_json(common.DERIVED / "measurement/A.json")
    cathedral_b = bridge_one(
        cathedral_spec,
        cathedral_measurement,
        common.DERIVED / "samples/A/export",
        common.DERIVED / "samples/A/chrono",
        "cathedral_A",
    )
    common.write_json(common.PROVENANCE / "bridge_cathedral_A.json", cathedral_b)

    cathedral_measurement_b = common.read_json(common.DERIVED / "measurement/B.json")
    cathedral_holdout = bridge_one(
        cathedral_spec,
        cathedral_measurement_b,
        common.DERIVED / "samples/B/export",
        common.DERIVED / "samples/B/chrono",
        "cathedral_B",
    )
    common.write_json(common.PROVENANCE / "bridge_cathedral_B.json", cathedral_holdout)

    antelope_spec = common.read_json(ANTELOPE_V3_SPEC)
    antelope_measurement = common.read_json(
        common.ANTELOPE_MEASUREMENT / "measurement/A.json"
    )
    antelope_a = bridge_one(
        antelope_spec,
        antelope_measurement,
        ANTELOPE_EXPORT_A,
        ANTELOPE_IMAGES_A,
        "antelope_A",
    )
    common.write_json(common.PROVENANCE / "bridge_antelope_A.json", antelope_a)

    antelope_measurement_b = common.read_json(
        common.ANTELOPE_MEASUREMENT / "measurement/B.json"
    )
    antelope_b = bridge_one(
        antelope_spec,
        antelope_measurement_b,
        ANTELOPE_EXPORT_B,
        ANTELOPE_IMAGES_B,
        "antelope_B",
    )
    common.write_json(common.PROVENANCE / "bridge_antelope_B.json", antelope_b)

    print(
        json.dumps(
            {
                "cathedral_A": cathedral_b["residual_m"],
                "cathedral_B": cathedral_holdout["residual_m"],
                "antelope_A": antelope_a["residual_m"],
                "antelope_B": antelope_b["residual_m"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
