#!/usr/bin/env python3
"""What a level camera sees of each surface (the #396 coverage question).

The projection arm uses the solved camera pitch, because that is what filmed the
frames.  This receipt answers the separate geometric question: hold each camera
at its solved position and yaw but level the optical axis, then count the mesh
area visible in any frame.  Ceiling is reported as absent for both open slots.
"""

from __future__ import annotations

import sys
from pathlib import Path

import fusion_common as common
import numpy as np

sys.path.insert(0, str(common.FALLBACK_SCRIPTS))
import project_fuse as projection

TASKS = {
    "cathedral": (
        common.DERIVED / "fields/cathedral_colmap_mesh.json",
        common.PROVENANCE / "bridge_cathedral_colmap.json",
        common.DERIVED / "samples/A/chrono",
    ),
    "antelope_loft_v2": (
        common.DERIVED / "fields/antelope_v3_mesh.json",
        common.PROVENANCE / "bridge_antelope_A.json",
        Path(
            "/mnt/sharedOs/backrooms-track-a-runtime/vggt-measure-openworld/samples/A/chrono"
        ),
    ),
}


def load_cameras(bridge_path: Path, frames_dir: Path) -> list[common.Camera]:
    document = common.read_json(bridge_path)
    cameras = []
    for record in document["cameras"]:
        cameras.append(
            common.Camera(
                name=record["name"],
                rotation_cam_to_world=np.array(record["rotation_cam_to_world_godot"]),
                centre_world=np.array(record["centre_godot"]),
                focal_px=float(record["focal_px"]),
                cx=float(record["width"]) / 2.0,
                cy=float(record["height"]) / 2.0,
                width=int(record["width"]),
                height=int(record["height"]),
            )
        )
    return cameras


def level(camera: common.Camera) -> common.Camera:
    rotation = camera.rotation_cam_to_world
    right = rotation[:, 0]
    down = rotation[:, 1]
    forward = rotation[:, 2]
    forward_level = np.array([forward[0], 0.0, forward[2]])
    if np.linalg.norm(forward_level) < 1e-9:
        forward_level = np.array([0.0, 0.0, 1.0])
    forward_level /= np.linalg.norm(forward_level)
    right_level = np.cross(down, forward_level)
    if np.linalg.norm(right_level) < 1e-9:
        right_level = right
    right_level /= np.linalg.norm(right_level)
    down_level = np.cross(forward_level, right_level)
    return common.Camera(
        name=camera.name,
        rotation_cam_to_world=np.stack(
            [right_level, down_level, forward_level], axis=1
        ),
        centre_world=camera.centre_world.copy(),
        focal_px=camera.focal_px,
        cx=camera.cx,
        cy=camera.cy,
        width=camera.width,
        height=camera.height,
    )


def main() -> int:
    common.ensure_runtime()
    payload = {"schema_version": 1, "issue": 396, "arms": {}}
    for label, (mesh_path, bridge_path, frames_dir) in TASKS.items():
        mesh = common.read_json(mesh_path)
        surfaces = mesh["surfaces"]
        cameras = [level(camera) for camera in load_cameras(bridge_path, frames_dir)]
        all_triangles = projection.TriangleSet(surfaces, ("floor", "lower", "upper"))
        depths = {
            camera.name: projection.rasterize_depth(all_triangles.triangles, camera)
            for camera in cameras
        }
        wall = projection.TriangleSet(surfaces, ("lower", "upper"))
        floor = projection.TriangleSet(surfaces, ("floor",))
        wall_candidates = projection.triangle_candidates(wall, cameras, depths)
        floor_candidates = projection.triangle_candidates(floor, cameras, depths)
        heights = wall.centroids[:, 1]
        band_low = heights <= 1.5
        band_high = heights > 1.5
        wall_area = wall.areas
        floor_area = floor.areas
        visible_wall = np.array([bool(entries) for entries in wall_candidates])
        visible_floor = np.array([bool(entries) for entries in floor_candidates])
        payload["arms"][label] = {
            "mesh": str(mesh_path),
            "cameras": len(cameras),
            "eye_height_m": common.DECLARED_EYE_HEIGHT_M,
            "wall": {
                "area_visible_fraction": round(
                    float(wall_area[visible_wall].sum() / wall_area.sum()), 6
                ),
                "lower_band_le_1_5m_fraction": round(
                    float(
                        wall_area[band_low & visible_wall].sum()
                        / wall_area[band_low].sum()
                    ),
                    6,
                ),
                "upper_band_gt_1_5m_fraction": round(
                    float(
                        wall_area[band_high & visible_wall].sum()
                        / wall_area[band_high].sum()
                    ),
                    6,
                ),
                "faces": len(wall.triangles),
                "faces_visible": int(visible_wall.sum()),
            },
            "floor": {
                "area_visible_fraction": round(
                    float(floor_area[visible_floor].sum() / floor_area.sum()), 6
                ),
                "faces": len(floor.triangles),
                "faces_visible": int(visible_floor.sum()),
            },
            "ceiling": {
                "present": False,
                "note": "open-sky slot; no ceiling surface exists to see",
            },
            "convention": "solved position and yaw, optical axis levelled; actual projection keeps the solved pitch",
        }
    common.write_json(common.PROVENANCE / "coverage_level_camera.json", payload)
    for label, entry in payload["arms"].items():
        print(
            f"{label}: wall={entry['wall']['area_visible_fraction']:.3f} "
            f"lower={entry['wall']['lower_band_le_1_5m_fraction']:.3f} "
            f"upper={entry['wall']['upper_band_gt_1_5m_fraction']:.3f} "
            f"floor={entry['floor']['area_visible_fraction']:.3f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
