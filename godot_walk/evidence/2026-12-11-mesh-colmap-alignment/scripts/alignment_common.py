#!/usr/bin/env python3
"""Shared loading/geometry helpers for the #398 loft-alignment experiment.

Everything here is read-only over the #396 solve and the #397 evidence.  The
only derived products are JSON receipts and the candidate specs written by
``fit_loft.py``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pycolmap

EVIDENCE = Path(__file__).resolve().parents[1]
ROOT = EVIDENCE.parents[2]
PROVENANCE = EVIDENCE / "provenance"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/mesh-colmap-alignment")
FUSION_EVIDENCE = ROOT / "godot_walk/evidence/2026-12-11-fusion-followup"
MATCHED_SOURCE = ROOT / "godot_walk/evidence/2026-12-10-matched-source-fusion"

for path in (FUSION_EVIDENCE / "scripts", MATCHED_SOURCE / "scripts"):
    if str(path) not in sys.path:
        sys.path.append(str(path))

import fusion_match as match
import generate_cathedral_colmap_spec as colmap_spec

SPARSE = RUNTIME.parent / "matched-source-fusion/derived/work/colmap_cathedral_A/sparse"
MODEL = SPARSE / "0"
BASE_SPEC = MATCHED_SOURCE / "rooms/cathedral-loft/geometry_spec_unique_colmap.json"
BASE_MESH = (
    RUNTIME.parent / "matched-source-fusion/derived/fields/cathedral_colmap_mesh.json"
)
SFM = MATCHED_SOURCE / "provenance/sfm_cathedral_A.json"
BRIDGE = MATCHED_SOURCE / "provenance/bridge_cathedral_colmap.json"
DECLARED_EYE_HEIGHT_M = match.common.DECLARED_EYE_HEIGHT_M
#: A point is compared only inside this longitudinal band of the loft.
ARC_MARGIN_M = 0.4
#: Bootstrap wall band relative to the current profile half-width.
WALL_RATIO_MIN = 0.75
WALL_RATIO_MAX = 1.0
WALL_OUTSIDE_M = 0.8


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text())


def write_json(path: Path, payload: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def similarity() -> tuple[float, np.ndarray, np.ndarray, float]:
    """The #396 SFM -> room similarity, re-fit exactly as #397 did."""
    sfm = read_json(SFM)
    bridge = read_json(BRIDGE)
    source = np.array([image["centre_sfm"] for image in sfm["images"]])
    target = np.array(
        [
            [
                camera["centre_godot"][0],
                camera["centre_godot"][1] - DECLARED_EYE_HEIGHT_M,
                camera["centre_godot"][2],
            ]
            for camera in bridge["cameras"]
        ]
    )
    return colmap_spec.umeyama_3d(source, target)


def reconstruction() -> pycolmap.Reconstruction:
    if not MODEL.is_dir():
        raise RuntimeError(f"no COLMAP model under {MODEL}")
    return pycolmap.Reconstruction(str(MODEL))


def cloud_in_room(rec: pycolmap.Reconstruction) -> tuple[np.ndarray, np.ndarray]:
    """COLMAP points mapped into the room frame; returns (points, point_ids)."""
    scale, rotation, translation, _ = similarity()
    point_ids = np.array(list(rec.points3D.keys()))
    source = np.array([rec.points3D[int(key)].xyz for key in point_ids])
    return scale * (source @ rotation.T) + translation, point_ids


def path_geometry(spec: dict) -> dict[str, np.ndarray]:
    stations = spec["stations"]
    return {
        "positions": np.array([[s["position"][0], s["position"][1]] for s in stations]),
        "arc": np.array([float(s["arc_length_m"]) for s in stations]),
        "heading": np.array([float(s["heading_radians"]) for s in stations]),
        "waist": np.array([float(s["waist_width_m"]) for s in stations]),
        "upper": np.array([float(s["upper_width_m"]) for s in stations]),
        "height": np.array([float(s["authored_wall_height_m"]) for s in stations]),
    }


def nearest_segment(
    points: np.ndarray, positions: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Nearest polyline segment index and parameter for each 2-D point."""
    count = len(points)
    best_index = np.zeros(count, dtype=np.int64)
    best_t = np.zeros(count)
    best_distance = np.full(count, np.inf)
    for index in range(len(positions) - 1):
        first, second = positions[index], positions[index + 1]
        delta = second - first
        denominator = float(np.dot(delta, delta))
        if denominator <= 0.0:
            continue
        t = np.clip(((points - first) @ delta) / denominator, 0.0, 1.0)
        closest = first + t[:, None] * delta
        distance = np.linalg.norm(points - closest, axis=1)
        better = distance < best_distance
        best_index[better] = index
        best_t[better] = t[better]
        best_distance[better] = distance[better]
    return best_index, best_t


def local_coordinates(points: np.ndarray, spec: dict) -> dict[str, np.ndarray]:
    """Project room-frame points into (arc, lateral, height) along the path."""
    path = path_geometry(spec)
    index, t = nearest_segment(points[:, [0, 2]], path["positions"])
    first = path["positions"][index]
    second = path["positions"][index + 1]
    closest = first + t[:, None] * (second - first)
    heading = path["heading"][index] * (1.0 - t) + path["heading"][index + 1] * t
    right = np.stack([np.cos(heading), -np.sin(heading)], axis=1)
    lateral = np.einsum("ij,ij->i", points[:, [0, 2]] - closest, right)
    return {
        "segment": index,
        "t": t,
        "arc": path["arc"][index] + t * (path["arc"][index + 1] - path["arc"][index]),
        "lateral": lateral,
        "height": points[:, 1],
        "distance_to_path": np.linalg.norm(points[:, [0, 2]] - closest, axis=1),
    }


def profile_half_width(
    height: np.ndarray | float,
    waist: np.ndarray | float,
    upper: np.ndarray | float,
    total_height: np.ndarray | float,
    loft: dict,
) -> np.ndarray:
    """Vectorised mirror of ``loft_mesh.gd::_wall_half_width``."""
    height = np.asarray(height, dtype=np.float64)
    waist = np.asarray(waist, dtype=np.float64)
    upper = np.asarray(upper, dtype=np.float64)
    total_height = np.asarray(total_height, dtype=np.float64)
    half_waist = np.maximum(waist, 0.35) / 2.0
    upper_cap = np.maximum(half_waist - 0.05, 0.12)
    half_upper = np.clip(upper / 2.0, 0.12, upper_cap)
    lip = float(loft["rim_lip_m"])
    waist_top = np.minimum(
        float(loft["waist_top_m"]), np.maximum(total_height - 0.2, 0.6)
    )
    shoulder = np.minimum(
        float(loft["upper_shoulder_m"]),
        np.maximum(total_height - 0.1, waist_top + 0.1),
    )
    upper_middle = (shoulder + total_height) / 2.0
    result = np.where(height <= waist_top, half_waist, 0.0)
    slope = (height - waist_top) / np.maximum(shoulder - waist_top, 1e-9)
    result = np.where(
        (height > waist_top) & (height <= shoulder),
        half_waist + (half_upper - half_waist) * slope,
        result,
    )
    mid = (height - shoulder) / np.maximum(upper_middle - shoulder, 1e-9)
    result = np.where(
        (height > shoulder) & (height <= upper_middle),
        half_upper + lip * 0.5 * mid,
        result,
    )
    top = (height - upper_middle) / np.maximum(total_height - upper_middle, 1e-9)
    result = np.where(
        height > upper_middle,
        half_upper + lip * 0.5 + lip * 0.5 * top,
        result,
    )
    return result


def mesh_triangle_soup(spec: dict) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Build the replica loft and return vertices + per-surface triangles."""
    import loft_model

    model = loft_model.build_triangles(spec)
    return model["positions"], model["triangles"]


def station_blocks(count: int) -> list[list[int]]:
    """Contiguous hold-out blocks used by every fit/evaluation arm."""
    return [[4, 5], [10, 11]]


def held_out_stations(count: int) -> np.ndarray:
    flags = np.zeros(count, dtype=bool)
    for block in station_blocks(count):
        flags[np.asarray(block)] = True
    return flags
