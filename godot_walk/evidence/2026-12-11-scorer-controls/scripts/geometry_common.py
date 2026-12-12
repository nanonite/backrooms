#!/usr/bin/env python3
"""Shared geometry helpers for the #400 replacement registration statistic.

The legacy 0.417 m number took every COLMAP point inside the mesh z range,
found the nearest wall triangle in 3-D and threw away the vertical component.
That admits floor points, can match the opposite wall and changes cohort with
the mesh extent.  This module builds fixed, withheld wall labels from the SFM
point cloud alone (local normals, the camera path and triangulation angle), so
the candidate mesh is scored but never used to define the population.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import numpy as np
import pycolmap
import scorer_common as common
import trimesh
from scipy.spatial import cKDTree

ROOT = common.ROOT
SPARSE = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/"
    "matched-source-fusion/derived/work/colmap_cathedral_A/sparse/0"
)
MESH = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/"
    "matched-source-fusion/derived/fields/cathedral_colmap_mesh.json"
)
SFM = (
    ROOT
    / "godot_walk/evidence/2026-12-10-matched-source-fusion/provenance/sfm_cathedral_A.json"
)
BRIDGE = (
    ROOT
    / "godot_walk/evidence/2026-12-10-matched-source-fusion/provenance/bridge_cathedral_colmap.json"
)
SPEC = (
    ROOT
    / "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_unique_colmap.json"
)
SPEC_SCRIPTS = ROOT / "godot_walk/evidence/2026-12-10-matched-source-fusion/scripts"
if str(SPEC_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SPEC_SCRIPTS))
import generate_cathedral_colmap_spec as spec_module

#: The candidate loft's longitudinal extent; labels outside it are reported
#: but not scored against the mesh.
ARC_MIN_M = 0.5
ARC_MAX_M = 13.4
#: A wall point sits this far from the camera path, with a radial local normal.
RADIUS_MIN_M = 0.6
RADIUS_MAX_M = 3.0
WALL_NORMAL_DOT = 0.6
#: Floor points need a vertical local normal and a low elevation.
FLOOR_NORMAL_DOT = 0.8
FLOOR_RADIAL_DOT = 0.25
FLOOR_ELEVATION_MAX_M = -0.5
MIN_TRIANGULATION_DEG = 1.0
#: A fixed hash split; the scored half is never used to pick thresholds.
RESERVE_HASH_MODULUS = 2
#: Bins are fixed before any score is computed.
SIDE_BINS = ("left", "right")
STATION_BINS = (0.5, 3.0, 5.5, 8.0, 10.5, 13.4)
ELEVATION_BINS = (-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0)
TRIANGULATION_BINS = (1.0, 2.0, 5.0, 10.0, 20.0, 45.0, 90.0)


def read_json(path: Path) -> dict:
    return common.read_json(path)


def reconstruction() -> pycolmap.Reconstruction:
    if not SPARSE.is_dir():
        raise RuntimeError(f"no COLMAP model under {SPARSE}")
    return pycolmap.Reconstruction(str(SPARSE))


def similarity() -> tuple[float, np.ndarray, np.ndarray, float]:
    """SFM camera centres -> bridge centres, with no eye-height offset.

    #397 fitted to ``centre_godot - 1.6`` and then lifted only the projection
    arm, so its wall-distance arm was 1.6 m below the mesh.  Fitting to the
    room centres directly removes that asymmetry; the rotation and scale are
    unchanged because a constant translation does not affect the covariance.
    """
    sfm = read_json(SFM)
    bridge = read_json(BRIDGE)
    source = np.array([image["centre_sfm"] for image in sfm["images"]])
    target = np.array([camera["centre_godot"] for camera in bridge["cameras"]])
    return spec_module.umeyama_3d(source, target)


def cloud() -> tuple[np.ndarray, list[int]]:
    rec = reconstruction()
    scale, rotation, translation, _ = similarity()
    point_ids = list(rec.points3D.keys())
    source = np.array([rec.points3D[key].xyz for key in point_ids])
    return scale * (source @ rotation.T) + translation, point_ids


def path_arrays(bridge: dict) -> dict[str, np.ndarray]:
    centres = np.array([camera["centre_godot"] for camera in bridge["cameras"]])
    segments = centres[1:] - centres[:-1]
    lengths = np.linalg.norm(segments, axis=1)
    arc = np.concatenate([[0.0], np.cumsum(lengths)])
    return {
        "centres": centres,
        "segments": segments,
        "lengths": lengths,
        "arc": arc,
        "names": [camera["name"] for camera in bridge["cameras"]],
    }


def nearest_path(points: np.ndarray, path: dict[str, np.ndarray]) -> dict:
    count = len(points)
    best_distance = np.full(count, np.inf)
    best_segment = np.zeros(count, dtype=np.int64)
    best_t = np.zeros(count)
    for index, segment in enumerate(path["segments"]):
        start = path["centres"][index]
        length_squared = float(path["lengths"][index] ** 2)
        t = np.clip(((points - start) @ segment) / length_squared, 0.0, 1.0)
        closest = start + t[:, None] * segment
        distance = np.linalg.norm(points - closest, axis=1)
        better = distance < best_distance
        best_distance[better] = distance[better]
        best_segment[better] = index
        best_t[better] = t[better]
    start = path["centres"][best_segment]
    closest = start + best_t[:, None] * path["segments"][best_segment]
    tangent = path["segments"][best_segment] / path["lengths"][best_segment, None]
    station = path["arc"][best_segment] + best_t * path["lengths"][best_segment]
    return {
        "distance": best_distance,
        "segment": best_segment,
        "t": best_t,
        "closest": closest,
        "tangent": tangent,
        "station": station,
    }


def local_normals(points: np.ndarray, neighbours: int = 20) -> np.ndarray:
    tree = cKDTree(points)
    normals = np.zeros_like(points)
    for index, point in enumerate(points):
        _, indices = tree.query(point, neighbours)
        neighbourhood = points[indices]
        centred = neighbourhood - neighbourhood.mean(axis=0)
        _, _, vectors = np.linalg.svd(centred)
        normals[index] = vectors[-1]
    return normals


def triangulation_angles(
    rec: pycolmap.Reconstruction, sfm: dict, point_ids: list[int]
) -> np.ndarray:
    centres = {image["name"]: np.array(image["centre_sfm"]) for image in sfm["images"]}
    angles = np.zeros(len(point_ids))
    for position, point_id in enumerate(point_ids):
        point = rec.points3D[point_id]
        camera_centres = [
            centres[rec.images[element.image_id].name]
            for element in point.track.elements
        ]
        best = 0.0
        for first in range(len(camera_centres)):
            for second in range(first + 1, len(camera_centres)):
                one = camera_centres[first] - point.xyz
                two = camera_centres[second] - point.xyz
                cosine = float(
                    np.dot(one, two)
                    / (np.linalg.norm(one) * np.linalg.norm(two) + 1e-12)
                )
                best = max(
                    best, float(np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0))))
                )
        angles[position] = best
    return angles


def build_labels(
    points: np.ndarray,
    point_ids: list[int],
    rec: pycolmap.Reconstruction,
    sfm: dict,
    rotation: np.ndarray,
    path: dict[str, np.ndarray],
) -> dict:
    normals = local_normals(points)
    nearest = nearest_path(points, path)
    radial = points - nearest["closest"]
    radial /= np.linalg.norm(radial, axis=1, keepdims=True) + 1e-12
    up = rotation @ np.array([0.0, 1.0, 0.0])
    up /= np.linalg.norm(up)
    lateral_axis = np.cross(nearest["tangent"], up)
    lateral_axis /= np.linalg.norm(lateral_axis, axis=1, keepdims=True) + 1e-12
    signed_lateral = np.einsum("ij,ij->i", points - nearest["closest"], lateral_axis)
    side = np.where(signed_lateral < 0.0, "left", "right")
    elevation = np.einsum("ij,j->i", points - nearest["closest"], up)
    radial_dot = np.abs(np.einsum("ij,ij->i", normals, radial))
    up_dot = np.abs(normals @ up)
    angles = triangulation_angles(rec, sfm, point_ids)
    inside_arc = (nearest["station"] > ARC_MIN_M) & (nearest["station"] < ARC_MAX_M)
    wall = (
        inside_arc
        & (nearest["distance"] > RADIUS_MIN_M)
        & (nearest["distance"] < RADIUS_MAX_M)
        & (radial_dot >= WALL_NORMAL_DOT)
        & (angles >= MIN_TRIANGULATION_DEG)
    )
    floor = (
        inside_arc
        & (up_dot >= FLOOR_NORMAL_DOT)
        & (radial_dot < FLOOR_RADIAL_DOT)
        & (elevation < FLOOR_ELEVATION_MAX_M)
        & (angles >= MIN_TRIANGULATION_DEG)
    )
    reserved = np.array(
        [
            int(hashlib.sha256(str(key).encode()).hexdigest()[:8], 16)
            % RESERVE_HASH_MODULUS
            == 0
            for key in point_ids
        ]
    )
    return {
        "normals": normals,
        "radius": nearest["distance"],
        "station": nearest["station"],
        "elevation": elevation,
        "side": side,
        "triangulation_deg": angles,
        "radial_dot": radial_dot,
        "up_dot": up_dot,
        "inside_arc": inside_arc,
        "wall": wall,
        "floor": floor,
        "reserved": reserved,
        "up": up,
        "lateral_axis": lateral_axis,
    }


def label_hash(labels: dict, point_ids: list[int]) -> str:
    rows = [
        f"{key}:{int(labels['wall'][index])}{int(labels['floor'][index])}"
        f"{int(labels['reserved'][index])}:{labels['side'][index]}"
        for index, key in enumerate(point_ids)
    ]
    return hashlib.sha256("\n".join(rows).encode()).hexdigest()


def mesh_arrays(mesh_path: Path = MESH) -> dict:
    mesh = read_json(mesh_path)
    vertices = []
    faces = []
    surface_of_face = []
    wall_faces = []
    wall_global_ids = []
    vertex_offset = 0
    face_offset = 0
    for surface in mesh["surfaces"]:
        points = np.array(surface["positions"]).reshape(-1, 3)
        indices = np.array(surface["indices"]).reshape(-1, 3) + vertex_offset
        vertices.append(points)
        faces.append(indices)
        surface_of_face.extend([surface["name"]] * len(indices))
        if surface["name"] in ("lower", "upper"):
            wall_faces.append(indices)
            wall_global_ids.extend(range(face_offset, face_offset + len(indices)))
        vertex_offset += len(points)
        face_offset += len(indices)
    face_array = np.concatenate(faces)
    return {
        "vertices": np.concatenate(vertices),
        "faces": face_array,
        "surface_of_face": np.array(surface_of_face),
        "wall_faces": np.concatenate(wall_faces),
        "wall_global_ids": np.array(wall_global_ids, dtype=np.int64),
    }


def wall_face_frame(mesh: dict, path: dict[str, np.ndarray], up: np.ndarray) -> dict:
    wall_faces = mesh["wall_faces"]
    triangles = mesh["vertices"][wall_faces]
    centroids = triangles.mean(axis=1)
    nearest = nearest_path(centroids, path)
    lateral_axis = np.cross(nearest["tangent"], up)
    lateral_axis /= np.linalg.norm(lateral_axis, axis=1, keepdims=True) + 1e-12
    signed = np.einsum("ij,ij->i", centroids - nearest["closest"], lateral_axis)
    side = np.where(signed < 0.0, "left", "right")
    normals = np.cross(
        triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    )
    normals /= np.linalg.norm(normals, axis=1, keepdims=True) + 1e-12
    toward_path = nearest["closest"] - centroids
    flip = np.einsum("ij,ij->i", normals, toward_path) < 0.0
    normals[flip] *= -1.0
    return {
        "centroids": centroids,
        "side": side,
        "normals": normals,
        "triangles": triangles,
    }


def signed_wall_bias(
    points: np.ndarray, labels: dict, mesh: dict, frame: dict, mask: np.ndarray
) -> dict:
    values = np.full(len(points), np.nan)
    for side in SIDE_BINS:
        points_side = mask & (labels["side"] == side)
        face_side = frame["side"] == side
        if not points_side.any() or not face_side.any():
            continue
        submesh = trimesh.Trimesh(
            vertices=mesh["vertices"],
            faces=mesh["wall_faces"][face_side],
            process=False,
        )
        closest, _, triangle = trimesh.proximity.closest_point(
            submesh, points[points_side]
        )
        global_face = np.nonzero(face_side)[0][triangle]
        normal = frame["normals"][global_face]
        values[points_side] = np.einsum(
            "ij,ij->i", points[points_side] - closest, normal
        )
    return {"signed_m": values}


def cast_rays(
    origins: np.ndarray, directions: np.ndarray, mesh: dict, chunk: int = 256
) -> tuple[np.ndarray, np.ndarray]:
    vertices, faces = mesh["vertices"], mesh["faces"]
    first = vertices[faces[:, 0]]
    edge_one = vertices[faces[:, 1]] - first
    edge_two = vertices[faces[:, 2]] - first
    distance = np.full(len(directions), np.inf)
    face_id = np.full(len(directions), -1, dtype=np.int64)
    for start in range(0, len(directions), chunk):
        rays = directions[start : start + chunk]
        origins_chunk = origins[start : start + chunk]
        pvec = np.cross(rays[:, None, :], edge_two[None, :, :])
        det = np.einsum("rfk,fk->rf", pvec, edge_one)
        valid = np.abs(det) > 1e-10
        inverse = np.where(valid, 1.0 / np.where(valid, det, 1.0), 0.0)
        tvec = origins_chunk[:, None, :] - first[None, :, :]
        u = np.einsum("rfk,rfk->rf", tvec, pvec) * inverse
        qvec = np.cross(tvec, edge_one[None, :, :])
        v = np.einsum("rfk,rfk->rf", rays[:, None, :], qvec) * inverse
        t = np.einsum("rfk,fk->rf", qvec, edge_two) * inverse
        valid &= (
            (u >= -1e-7)
            & (u <= 1.0 + 1e-7)
            & (v >= -1e-7)
            & (u + v <= 1.0 + 1e-7)
            & (t > 0.05)
        )
        t = np.where(valid, t, np.inf)
        best = np.argmin(t, axis=1)
        best_distance = t[np.arange(len(t)), best]
        distance[start : start + chunk] = best_distance
        face_id[start : start + chunk] = np.where(np.isfinite(best_distance), best, -1)
    return distance, face_id


def camera_bridge(camera: dict) -> dict:
    return {
        "centre": np.array(camera["centre_godot"]),
        "rotation": np.array(camera["rotation_cam_to_world_godot"]),
        "focal": float(camera["focal_px"]),
        "width": int(camera["width"]),
        "height": int(camera["height"]),
    }


def project_bridge(camera: dict, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    offset = points - camera["centre"]
    camera_points = offset @ camera["rotation"]
    depth = camera_points[..., 2]
    safe = np.where(np.abs(depth) < 1e-9, 1e-9, depth)
    pixels = np.stack(
        [
            camera["focal"] * camera_points[..., 0] / safe + camera["width"] / 2.0,
            camera["focal"] * camera_points[..., 1] / safe + camera["height"] / 2.0,
        ],
        axis=-1,
    )
    return pixels, depth


def ray_direction(camera: dict, normalized: np.ndarray) -> np.ndarray:
    direction = camera["rotation"] @ np.array([normalized[0], normalized[1], 1.0])
    return direction / np.linalg.norm(direction)


__all__ = [
    "ARC_MAX_M",
    "ARC_MIN_M",
    "BRIDGE",
    "ELEVATION_BINS",
    "MESH",
    "SFM",
    "SIDE_BINS",
    "SPARSE",
    "STATION_BINS",
    "TRIANGULATION_BINS",
    "build_labels",
    "camera_bridge",
    "cast_rays",
    "cloud",
    "label_hash",
    "local_normals",
    "mesh_arrays",
    "nearest_path",
    "path_arrays",
    "project_bridge",
    "ray_direction",
    "read_json",
    "reconstruction",
    "signed_wall_bias",
    "similarity",
    "triangulation_angles",
    "wall_face_frame",
]
