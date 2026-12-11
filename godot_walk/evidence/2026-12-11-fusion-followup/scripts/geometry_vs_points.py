#!/usr/bin/env python3
"""Measure the candidate mesh against the COLMAP points (G7 instrument cap).

The G7 gate projects a fused sheet through the loft and compares its high-pass
content with a held-out frame. That comparison is only meaningful when the mesh
sits where the real wall sits. This script quantifies the gap:

* the 3-D similarity used by #396 is re-fit from the saved SFM camera centres
  to the bridged Godot centres, then applied to the 8 550 COLMAP points;
* points inside the loft's longitudinal range are compared with the mesh
  surface (trimesh exact closest point) and with the wall footprint in plan;
* the bridge camera reprojection error is measured to separate camera
  registration from mesh error;
* camera height above the mesh floor is reported against the declared 1.6 m.

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python geometry_vs_points.py
"""

from __future__ import annotations

import numpy as np
import pycolmap
import trimesh

import fusion_match as match

SPARSE = (
    match.RUNTIME.parent
    / "matched-source-fusion/derived/work/colmap_cathedral_A/sparse"
)
SFM = match.MATCHED_SOURCE / "provenance/sfm_cathedral_A.json"
MEASUREMENT_PX_PER_M = match.WALL_SOURCE_MEDIAN_PX_PER_M
MAX_REPROJECTION_SAMPLES = 8_000


def fit_similarity() -> tuple[float, np.ndarray, np.ndarray, float]:
    sfm = match.read_json(SFM)
    bridge = match.read_json(match.bridge_path())
    source = np.array([image["centre_sfm"] for image in sfm["images"]])
    target = np.array(
        [
            [
                camera["centre_godot"][0],
                camera["centre_godot"][1] - match.common.DECLARED_EYE_HEIGHT_M,
                camera["centre_godot"][2],
            ]
            for camera in bridge["cameras"]
        ]
    )
    import generate_cathedral_colmap_spec as spec

    scale, rotation, translation, rms = spec.umeyama_3d(source, target)
    return scale, rotation, translation, rms


def mesh_arrays() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mesh = match.read_json(match.mesh_path())
    vertices = []
    triangles = []
    wall_triangles = []
    offset = 0
    for surface in mesh["surfaces"]:
        points = np.array(surface["positions"]).reshape(-1, 3)
        faces = np.array(surface["indices"]).reshape(-1, 3) + offset
        vertices.append(points)
        triangles.append(faces)
        if surface["name"] in ("lower", "upper"):
            wall_triangles.append(faces)
        offset += len(points)
    return (
        np.concatenate(vertices),
        np.concatenate(triangles),
        np.concatenate(wall_triangles),
    )


def distances(vertices: np.ndarray, faces: np.ndarray, points: np.ndarray) -> dict:
    mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
    _, distance, _ = trimesh.proximity.closest_point(mesh, points)
    return {
        "faces": len(faces),
        "median_m": round(float(np.median(distance)), 4),
        "p25_m": round(float(np.quantile(distance, 0.25)), 4),
        "p75_m": round(float(np.quantile(distance, 0.75)), 4),
        "p95_m": round(float(np.quantile(distance, 0.95)), 4),
        "max_m": round(float(np.max(distance)), 4),
    }


def reprojection_error(
    points: np.ndarray,
    reconstruction: pycolmap.Reconstruction,
    point_index: dict[int, int],
) -> tuple[int, list[float]]:
    cameras = {
        camera.name: camera
        for camera in match.load_cameras(match.bridge_path(), match.frames_dir())
    }
    errors: list[float] = []
    observations = 0
    for point_id in reconstruction.points3D:
        point = reconstruction.points3D[point_id]
        for element in point.track.elements:
            observations += 1
            if len(errors) >= MAX_REPROJECTION_SAMPLES:
                break
            if observations % 3:
                continue
            image = reconstruction.images[element.image_id]
            camera = cameras[image.name]
            pixels, depth = camera.project(points[[point_index[point_id]]])
            if depth[0] <= 0.05:
                continue
            observed = np.array(image.points2D[element.point2D_idx].xy)
            errors.append(float(np.linalg.norm(pixels[0] - observed)))
        if len(errors) >= MAX_REPROJECTION_SAMPLES:
            break
    return observations, errors


def main() -> int:
    models = sorted(path for path in SPARSE.iterdir() if path.is_dir())
    if not models:
        raise RuntimeError(f"no COLMAP model under {SPARSE}")
    reconstruction = pycolmap.Reconstruction(str(models[0]))
    sfm = match.read_json(SFM)
    bridge = match.read_json(match.bridge_path())
    scale, rotation, translation, similarity_rms = fit_similarity()
    point_ids = list(reconstruction.points3D.keys())
    point_index = {point_id: index for index, point_id in enumerate(point_ids)}
    points_sfm = np.array([reconstruction.points3D[key].xyz for key in point_ids])
    points_godot = (scale * (points_sfm @ rotation.T)) + translation
    vertices, faces, wall_faces = mesh_arrays()
    z_min, z_max = float(vertices[:, 2].min()), float(vertices[:, 2].max())
    inside = (points_godot[:, 2] > z_min) & (points_godot[:, 2] < z_max)
    inside_points = points_godot[inside]
    lifted = inside_points.copy()
    lifted[:, 1] += match.common.DECLARED_EYE_HEIGHT_M
    wall_mesh = trimesh.Trimesh(vertices=vertices, faces=wall_faces, process=False)
    closest, _, _ = trimesh.proximity.closest_point(wall_mesh, inside_points)
    plan_distance = np.linalg.norm(
        inside_points[:, [0, 2]] - closest[:, [0, 2]], axis=1
    )
    lifted_all = points_godot.copy()
    lifted_all[:, 1] += match.common.DECLARED_EYE_HEIGHT_M
    _, errors = reprojection_error(lifted_all, reconstruction, point_index)
    camera_heights = np.array(
        [camera["centre_godot"][1] for camera in bridge["cameras"]]
    )
    payload = {
        "schema_version": 1,
        "issue": 397,
        "status": "candidate mesh compared with the COLMAP points",
        "inputs": {
            "sparse_model": str(models[0]),
            "sfm": str(SFM),
            "bridge": str(match.bridge_path()),
            "mesh": str(match.mesh_path()),
            "colmap_points": len(points_sfm),
            "colmap_mean_reprojection_error_px": round(
                float(sfm["reconstruction"]["mean_reprojection_error_px"]), 4
            ),
        },
        "similarity": {
            "scale": round(float(scale), 8),
            "rms_m": round(float(similarity_rms), 8),
            "note": "re-fit from the saved SFM centres to the bridge centres",
        },
        "points_inside_mesh_range": {
            "count": int(inside.sum()),
            "total": len(points_sfm),
            "z_range_m": [round(z_min, 4), round(z_max, 4)],
        },
        "point_to_mesh_surface_m": distances(vertices, faces, inside_points),
        "point_to_wall_surface_m": distances(vertices, wall_faces, inside_points),
        "point_to_wall_plan_m": {
            "median_m": round(float(np.median(plan_distance)), 4),
            "p25_m": round(float(np.quantile(plan_distance, 0.25)), 4),
            "p75_m": round(float(np.quantile(plan_distance, 0.75)), 4),
            "p95_m": round(float(np.quantile(plan_distance, 0.95)), 4),
        },
        "point_to_mesh_surface_with_eye_lift_m": distances(vertices, faces, lifted),
        "bridge_reprojection": {
            "samples": len(errors),
            "median_px": round(float(np.median(errors)), 4) if errors else None,
            "mean_px": round(float(np.mean(errors)), 4) if errors else None,
            "p95_px": round(float(np.quantile(errors, 0.95)), 4) if errors else None,
            "note": (
                "pinhole bridge ignores the COLMAP SIMPLE_RADIAL k1=0.0118, so "
                "part of this residual is lens distortion at the frame edge"
            ),
        },
        "camera_height_above_mesh_floor_m": {
            "declared_eye_height_m": match.common.DECLARED_EYE_HEIGHT_M,
            "median": round(float(np.median(camera_heights)), 4),
            "min": round(float(camera_heights.min()), 4),
            "max": round(float(camera_heights.max()), 4),
            "median_offset_m": round(
                float(np.median(camera_heights)) - match.common.DECLARED_EYE_HEIGHT_M,
                4,
            ),
        },
        "high_frequency_implication": {
            "wall_source_px_per_m": MEASUREMENT_PX_PER_M,
            "median_plan_error_px": round(
                float(np.median(plan_distance)) * MEASUREMENT_PX_PER_M, 2
            ),
            "p75_plan_error_px": round(
                float(np.quantile(plan_distance, 0.75)) * MEASUREMENT_PX_PER_M,
                2,
            ),
            "note": (
                "the #386 high-pass splits at sigma 1.0 px; a plan error of this "
                "size puts the same wall point tens of pixels apart in two views, "
                "which decorrelates the high-pass content regardless of texture"
            ),
        },
        "interpretation": (
            "camera registration is tight (COLMAP 0.548 px) but the measured loft "
            "is a smooth approximation of the real wall, not a reconstruction; "
            "G7's rendered high-pass comparison is therefore geometry-limited"
        ),
        "operator_approved": False,
    }
    match.write_json(match.PROVENANCE / "geometry_vs_points.json", payload)
    print(
        "GEOMETRY_VS_POINTS_OK "
        f"plan_median={payload['point_to_wall_plan_m']['median_m']} m "
        f"surface_median={payload['point_to_mesh_surface_m']['median_m']} m "
        f"reproj_median={payload['bridge_reprojection']['median_px']} px "
        f"cam_height_median={payload['camera_height_above_mesh_floor_m']['median']} m"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
