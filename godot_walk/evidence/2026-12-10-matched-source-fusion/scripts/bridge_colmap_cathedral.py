#!/usr/bin/env python3
"""COLMAP camera poses in the Cathedral loft's metric frame.

The 3-D similarity is the same one written into
``geometry_spec_unique_colmap.json``; centres are lifted to the declared 1.6 m
eye height and rotations are left as solved (no yaw override), so the cameras
and the mesh share a point-to-point frame.
"""

from __future__ import annotations

import fusion_common as common
import generate_cathedral_colmap_spec as colmap_spec
import numpy as np

SFM = common.PROVENANCE / "sfm_cathedral_A.json"
MEASUREMENT_A = common.DERIVED / "measurement/A.json"
FRAMES = common.DERIVED / "samples/A/chrono"


def main() -> int:
    sfm = common.read_json(SFM)
    measurement = common.read_json(MEASUREMENT_A)
    up = np.median(
        np.array([camera["up"] for camera in measurement["cameras"]], dtype=np.float64),
        axis=0,
    )
    world_rotation = common.rotation_from_up(up)
    vggt_scale = float(measurement["scale"]["metres_per_unit"])
    centres_units = np.array(
        [camera["centre_units"] for camera in measurement["cameras"]], dtype=np.float64
    )
    target = vggt_scale * (centres_units - centres_units[0]) @ world_rotation.T
    source = np.array(
        [image["centre_sfm"] for image in sfm["images"]], dtype=np.float64
    )
    scale, rotation, translation, rms = colmap_spec.umeyama_3d(source, target)
    model = sfm["reconstruction"]
    records = []
    residuals = []
    for index, image in enumerate(sfm["images"]):
        centre = scale * (rotation @ np.array(image["centre_sfm"])) + translation
        centre[1] += common.DECLARED_EYE_HEIGHT_M
        rotation_camera_to_world = rotation @ np.array(
            image["rotation_cam_to_world_sfm"]
        )
        residuals.append(
            float(
                np.linalg.norm(
                    scale * (rotation @ np.array(image["centre_sfm"]))
                    + translation
                    - target[index]
                )
            )
        )
        records.append(
            {
                "name": image["name"],
                "centre_godot": [round(float(value), 6) for value in centre],
                "rotation_cam_to_world_godot": [
                    [round(float(value), 8) for value in row]
                    for row in rotation_camera_to_world
                ],
                "focal_px": round(float(model["focal_px"]), 4),
                "width": int(model["width"]),
                "height": int(model["height"]),
                "bridge_residual_m": round(residuals[-1], 6),
            }
        )
    payload = {
        "schema_version": 1,
        "issue": 396,
        "label": "cathedral_colmap_A",
        "source": str(SFM),
        "eye_height_m": common.DECLARED_EYE_HEIGHT_M,
        "similarity": {
            "scale": round(scale, 8),
            "rms_m": round(rms, 6),
            "max_m": round(float(np.max(residuals)), 6),
        },
        "bridge": "COLMAP poses transformed by the VGGT similarity; no yaw override",
        "cameras": records,
    }
    common.write_json(common.PROVENANCE / "bridge_cathedral_colmap.json", payload)
    print(f"BRIDGE_COLMAP cameras={len(records)} rms={rms:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
