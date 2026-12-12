#!/usr/bin/env python3
"""Shared paths, cameras and mesh helpers for the #402 planar-fusion run.

The candidate mesh is the library hall loft rebuilt from the same #383 VGGT
measurement with the #395 unique two-sided UV layout.  Everything downstream
(projection, density matching, fusion, G7) reuses the #394/#396/#397 code path
unchanged; this module only supplies the hall's cameras, frames and mesh.

Source is 1280 x 720 (720p), frames 3045-3219 at 30 fps.  VGGT cameras come
from the #383 export; the model-space intrinsics are mapped back to the full
1280 x 720 frame with the VGGT square-pad convention recorded in
``original_coords`` and ``vggt_scene_geometry``.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-11-planar-fusion"
PROVENANCE = EVIDENCE / "provenance"
CROPS = EVIDENCE / "crops"
ROOM = EVIDENCE / "rooms/industrial-hall-unique"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/planar-fusion")
DERIVED = RUNTIME / "derived"
FIELDS = DERIVED / "fields"

LIBRARY_SOURCE = ROOT / "godot_walk/source_library/sources/video-ccf9722164a0bdc8"
LIBRARY_ROOM = LIBRARY_SOURCE / "rooms/industrial-hall-loft-v1"
LIBRARY_SPEC = LIBRARY_ROOM / "geometry_spec.json"
LIBRARY_TEXTURES = LIBRARY_ROOM / "textures"
UNIQUE_SPEC = ROOM / "geometry_spec_unique.json"
SWATCH_SPEC = ROOM / "geometry_spec_swatch.json"

MEASUREMENT = (
    ROOT / "godot_walk/evidence/2026-12-09-measured-loft-generalize/measurement/A.json"
)
VGGT_EXPORT = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/measured-loft-generalize/samples/A/export"
)
FRAMES = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/measured-loft-generalize/samples/A/chrono"
)

#: VGGT model resolution and the square-pad crop recorded in original_coords.
VGGT_MODEL_RESOLUTION = 518
VGGT_SQUARE_PAD = 1024
FRAME_WIDTH = 1280
FRAME_HEIGHT = 720
#: The #383 declared 1.6 m eye-height anchor, used only as the scale note.
DECLARED_EYE_HEIGHT_M = 1.6

FUSION_SCRIPTS = ROOT / "godot_walk/evidence/2026-12-11-fusion-followup/scripts"
FALLBACK_SCRIPTS = (
    ROOT / "godot_walk/evidence/2026-12-10-capture-to-texture-fallback/scripts"
)
for script_dir in (str(FUSION_SCRIPTS), str(FALLBACK_SCRIPTS)):
    if script_dir not in sys.path:
        sys.path.append(script_dir)

import fusion_match as match
import project_fuse as projection

base = match.common.base


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text())


def write_json(path: Path, payload: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def mesh_path() -> Path:
    return FIELDS / "hall_unique_mesh.json"


def mesh_document() -> dict:
    return read_json(mesh_path())


def surface_assets() -> dict[str, projection.TriangleSet]:
    """Wall, floor, ceiling and all-hall triangle sets from the unique mesh."""
    surfaces = mesh_document()["surfaces"]
    return {
        "wall": projection.TriangleSet(surfaces, ("lower", "upper")),
        "floor": projection.TriangleSet(surfaces, ("floor",)),
        "ceiling": projection.TriangleSet(surfaces, ("ceiling",)),
        "all": projection.TriangleSet(surfaces, ("floor", "lower", "upper", "ceiling")),
    }


def vggt_arrays() -> dict:
    geometry = np.load(VGGT_EXPORT / "vggt_geometry.npz")
    return {
        "extrinsics": np.asarray(geometry["extrinsics"], dtype=np.float64),
        "intrinsics": np.asarray(geometry["intrinsics"], dtype=np.float64),
        "names": [str(name) for name in geometry["names"]],
        "points": np.asarray(geometry["points"], dtype=np.float64),
    }


def camera_model_to_frame(intrinsics: np.ndarray) -> tuple[float, float, float]:
    """Model-space 518 intrinsics to the full 1280 x 720 frame."""
    scale = (VGGT_SQUARE_PAD / VGGT_MODEL_RESOLUTION) * (FRAME_WIDTH / VGGT_SQUARE_PAD)
    focal = float(np.mean([intrinsics[0, 0], intrinsics[1, 1]])) * scale
    return focal, FRAME_WIDTH / 2.0, FRAME_HEIGHT / 2.0


def frame_drops_metres(measurement: dict) -> np.ndarray:
    drops = np.asarray(measurement["scale"]["per_frame_drops_units"], dtype=np.float64)
    metres_per_unit = float(measurement["scale"]["metres_per_unit"])
    return drops * metres_per_unit


def godot_axes(extrinsic: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Camera right/down/forward axes in the mesh frame (Godot Y up)."""
    rotation = np.asarray(extrinsic[:3, :3], dtype=np.float64)
    right = rotation.T @ np.array([1.0, 0.0, 0.0])
    up = rotation.T @ np.array([0.0, -1.0, 0.0])
    forward = rotation.T @ np.array([0.0, 0.0, 1.0])
    mirror = np.array([1.0, -1.0, 1.0])
    return mirror * right, -mirror * up, mirror * forward


def load_cameras() -> list[base.Camera]:
    arrays = vggt_arrays()
    measurement = read_json(MEASUREMENT)
    drops = frame_drops_metres(measurement)
    metres_per_unit = float(measurement["scale"]["metres_per_unit"])
    names = arrays["names"]
    bright = []
    for name in names:
        image = base.load_rgb(FRAMES / name)
        bright.append(float(np.median(base.luminance(image))))
    target = float(np.median(bright))
    cameras: list[base.Camera] = []
    for index, name in enumerate(names):
        extrinsic = arrays["extrinsics"][index]
        focal, cx, cy = camera_model_to_frame(arrays["intrinsics"][index])
        right, down, forward = godot_axes(extrinsic)
        rotation = np.stack([right, down, forward], axis=1)
        # The #383 measurement and this room share one frame: centres are
        # -R t and world axes are R v (the shipped VGGT convention; #401 shows
        # this is a transposed extrinsic convention, but the mesh and the
        # point cloud were both fitted in it, so texturing stays self-consistent).
        centre_units = -extrinsic[:3, :3] @ extrinsic[:3, 3]
        centre = np.array(
            [
                centre_units[0] * metres_per_unit,
                drops[index],
                centre_units[2] * metres_per_unit,
            ]
        )
        gain = 1.0 if bright[index] <= 0 else target / bright[index]
        cameras.append(
            base.Camera(
                name=name,
                rotation_cam_to_world=rotation,
                centre_world=centre,
                focal_px=focal,
                cx=cx,
                cy=cy,
                width=FRAME_WIDTH,
                height=FRAME_HEIGHT,
                gain=float(np.clip(gain, 0.75, 1.35)),
                k1=0.0,
            )
        )
    return cameras


def frame_images(cameras: list[base.Camera]) -> dict[str, np.ndarray]:
    return {
        camera.name: base.load_rgb(FRAMES / camera.name).astype(np.float64)
        * camera.gain
        for camera in cameras
    }


def fallback_sheets() -> dict[str, np.ndarray]:
    return {
        "floor": base.load_rgb(LIBRARY_TEXTURES / "floor_sheet.png").astype(np.float64),
        "ceiling": base.load_rgb(LIBRARY_TEXTURES / "ceiling_sheet.png").astype(
            np.float64
        ),
        "wall": base.load_rgb(LIBRARY_TEXTURES / "wall_section_sheet.png").astype(
            np.float64
        ),
    }


def unique_wall_fallback() -> np.ndarray:
    sheet = fallback_sheets()["wall"]
    return np.concatenate([sheet, sheet], axis=1)


def depths(
    cameras: list[base.Camera], triangles: projection.TriangleSet
) -> dict[str, np.ndarray]:
    return {
        camera.name: projection.rasterize_depth(triangles.triangles, camera)
        for camera in cameras
    }


def mesh_vertices() -> np.ndarray:
    document = mesh_document()
    chunks = []
    for surface in document["surfaces"]:
        positions = np.asarray(surface["positions"], dtype=np.float64).reshape(-1, 3)
        chunks.append(positions)
    return np.concatenate(chunks, axis=0)


SHIPPED_SCRIPTS = ROOT / "godot_walk/scripts"
if str(SHIPPED_SCRIPTS) not in sys.path:
    sys.path.append(str(SHIPPED_SCRIPTS))


def measurement_points(stride: int = 3) -> dict:
    """Dense points in the shipped #383 measurement frame.

    Uses the same helper and the same (shipped) camera convention the loft was
    fitted to: X_world = R cam - R t.  Each frame's points are mapped into the
    mesh frame (Godot Y up, floor at y = 0) with that frame's measured
    camera-to-floor drop.
    """
    import vggt_scene_geometry as geometry_helpers

    geometry = np.load(VGGT_EXPORT / "vggt_geometry.npz")
    dense = np.load(VGGT_EXPORT / "vggt_dense.npz")
    depth = np.asarray(dense["depth"], dtype=np.float64)
    original_coords = np.asarray(dense["original_coords"], dtype=np.float64)
    points = geometry_helpers.unproject_dense(
        depth,
        np.asarray(geometry["extrinsics"], dtype=np.float64),
        np.asarray(geometry["intrinsics"], dtype=np.float64),
        original_coords,
        stride=stride,
    )
    measurement = read_json(MEASUREMENT)
    drops = frame_drops_metres(measurement)
    camera_y = np.asarray(
        [camera["centre_metres"][1] for camera in measurement["cameras"]],
        dtype=np.float64,
    )
    metres = float(measurement["scale"]["metres_per_unit"])
    godot = points.points * metres * np.array([1.0, -1.0, 1.0])[None, :]
    # Put each frame's camera at its own height above the flat mesh floor: the
    # camera y is the measured drop, so world Y maps with drop + C_y.
    godot[:, 1] += (drops + camera_y)[points.frame_index]
    return {"points": godot, "frame_index": points.frame_index}


def _closest_on_triangles(points: np.ndarray, triangles: np.ndarray) -> np.ndarray:
    """Exact closest distance from each point to its candidate triangles.

    ``points`` is (P, 3), ``triangles`` is (P, K, 3, 3): the K triangles that
    the caller selected per point.  Returns (P,) minimum distances.
    """
    a = triangles[:, :, 0, :]
    b = triangles[:, :, 1, :]
    c = triangles[:, :, 2, :]
    p = points[:, None, :]
    ab = b - a
    ac = c - a
    ap = p - a
    d1 = np.sum(ab * ap, axis=-1)
    d2 = np.sum(ac * ap, axis=-1)
    bp = p - b
    d3 = np.sum(ab * bp, axis=-1)
    d4 = np.sum(ac * bp, axis=-1)
    cp = p - c
    d5 = np.sum(ab * cp, axis=-1)
    d6 = np.sum(ac * cp, axis=-1)
    vc = d1 * d4 - d3 * d2
    vb = d5 * d2 - d1 * d6
    va = d3 * d6 - d5 * d4
    denom = va + vb + vc
    denominator = np.where(np.abs(denom) < 1e-12, 1e-12, denom)
    v = vb / denominator
    w = vc / denominator
    closest = a + ab * v[..., None] + ac * w[..., None]
    with np.errstate(invalid="ignore", divide="ignore"):
        edge_ab = np.where(np.abs(d1 - d3) < 1e-12, 1e-12, d1 - d3)
        edge_ac = np.where(np.abs(d2 - d6) < 1e-12, 1e-12, d2 - d6)
        edge_bc = np.where(
            np.abs((d4 - d3) + (d5 - d6)) < 1e-12,
            1e-12,
            (d4 - d3) + (d5 - d6),
        )
    closest = np.where(((d1 <= 0) & (d2 <= 0))[..., None], a, closest)
    closest = np.where(((d3 >= 0) & (d4 <= d3))[..., None], b, closest)
    closest = np.where(
        ((vc <= 0) & (d1 >= 0) & (d3 <= 0))[..., None],
        a + ab * (d1 / edge_ab)[..., None],
        closest,
    )
    closest = np.where(((d6 >= 0) & (d5 <= d6))[..., None], c, closest)
    closest = np.where(
        ((vb <= 0) & (d2 >= 0) & (d6 <= 0))[..., None],
        a + ac * (d2 / edge_ac)[..., None],
        closest,
    )
    closest = np.where(
        ((va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0))[..., None],
        b + (c - b) * ((d4 - d3) / edge_bc)[..., None],
        closest,
    )
    return np.min(np.linalg.norm(p - closest, axis=-1), axis=1)


def point_to_mesh_distances(
    points: np.ndarray, triangles: projection.TriangleSet, neighbours: int = 32
) -> np.ndarray:
    """Nearest-distance from points to a triangle soup via a centroid KD-tree."""
    from scipy.spatial import cKDTree

    soup = np.asarray(triangles.triangles)
    centroids = soup.mean(axis=1)
    tree = cKDTree(centroids)
    count = min(neighbours, len(soup))
    _, indices = tree.query(points, k=count)
    candidate = soup[indices]
    return _closest_on_triangles(points, candidate)
