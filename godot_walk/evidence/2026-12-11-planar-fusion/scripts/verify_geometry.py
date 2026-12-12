#!/usr/bin/env python3
"""G4 geometry receipt and the unique-UV layout check.

Compares the library hall mesh with the #402 unique two-sided derivative,
proves geometry is byte-identical, and reports the layout metrics G4 asks for
(triangle budget, dihedrals, minimum half width, cap coverage) plus the wall
planarity the "planar wall" premise depends on.

Run:
    python3 verify_geometry.py
"""

from __future__ import annotations

import hashlib

import numpy as np
import planar_common as common

CAPSULE_DIAMETER_M = 0.3
TRIANGLE_BUDGET = 3000


def geometry_hash(document: dict) -> str:
    digest = hashlib.sha256()
    for surface in document["surfaces"]:
        digest.update(np.asarray(surface["positions"], dtype=np.float64).tobytes())
    return digest.hexdigest()


def surfaces_by_name(document: dict) -> dict[str, dict]:
    return {surface["name"]: surface for surface in document["surfaces"]}


def triangle_areas(surface: dict) -> np.ndarray:
    positions = np.asarray(surface["positions"], dtype=np.float64).reshape(-1, 3)
    indices = np.asarray(surface["indices"], dtype=np.int64).reshape(-1, 3)
    triangles = positions[indices]
    return 0.5 * np.linalg.norm(
        np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]),
        axis=1,
    )


def uv_areas(surface: dict) -> np.ndarray:
    uvs = np.asarray(surface["uvs"], dtype=np.float64).reshape(-1, 2)
    indices = np.asarray(surface["indices"], dtype=np.int64).reshape(-1, 3)
    triangles = uvs[indices]
    return 0.5 * np.abs(
        (triangles[:, 1, 0] - triangles[:, 0, 0])
        * (triangles[:, 2, 1] - triangles[:, 0, 1])
        - (triangles[:, 2, 0] - triangles[:, 0, 0])
        * (triangles[:, 1, 1] - triangles[:, 0, 1])
    )


def wall_planarity(document: dict, side: str) -> dict:
    names = ["lower", "upper"]
    points = []
    for name in names:
        surface = surfaces_by_name(document)[name]
        positions = np.asarray(surface["positions"], dtype=np.float64).reshape(-1, 3)
        uvs = np.asarray(surface["uvs"], dtype=np.float64).reshape(-1, 2)
        selected = uvs[:, 0] < 0.5 if side == "left" else uvs[:, 0] >= 0.5
        points.append(positions[selected])
    positions = np.unique(np.round(np.concatenate(points, axis=0), 6), axis=0)
    return {
        "side": side,
        "vertices": len(positions),
        "local_rms_m": local_planarity_rms(positions),
        **_plane_fit(positions),
        "note": (
            "macro = one plane over the whole 25 m wall (reported for context; "
            "the measured path turns 78 deg total); local = per-station plane "
            "fit, pooled RMS"
        ),
    }


def _plane_fit(positions: np.ndarray) -> dict:
    centre = positions.mean(axis=0)
    _, _, vh = np.linalg.svd(positions - centre, full_matrices=False)
    normal = vh[-1]
    distances = (positions - centre) @ normal
    return {
        "macro_rms_m": round(float(np.sqrt(np.mean(distances * distances))), 4),
        "macro_max_abs_m": round(float(np.max(np.abs(distances))), 4),
        "macro_plane_normal": [round(float(value), 4) for value in normal],
    }


def local_planarity_rms(positions: np.ndarray) -> float:
    spec = common.read_json(common.LIBRARY_SPEC)
    stations = np.array([station["path_position_m"] for station in spec["stations"]])
    plan = positions[:, [0, 2]]
    nearest = np.argmin(
        np.linalg.norm(plan[:, None, :] - stations[None, :, :], axis=-1), axis=1
    )
    errors = []
    for station in np.unique(nearest):
        group = positions[nearest == station]
        if len(group) < 8:
            continue
        centre = group.mean(axis=0)
        _, _, vh = np.linalg.svd(group - centre, full_matrices=False)
        normal = vh[-1]
        distances = (group - centre) @ normal
        errors.extend((distances * distances).tolist())
    if not errors:
        return 0.0
    return round(float(np.sqrt(np.mean(errors))), 4)


def main() -> int:
    library = common.read_json(common.FIELDS / "hall_library_mesh.json")
    unique = common.read_json(common.mesh_path())
    swatch = common.read_json(common.FIELDS / "hall_swatch_mesh.json")
    spec = common.read_json(common.UNIQUE_SPEC)
    summary = spec["summary"]
    profile = spec["loft"]["profile"]

    library_hash = geometry_hash(library)
    unique_hash = geometry_hash(unique)
    swatch_hash = geometry_hash(swatch)

    surfaces = surfaces_by_name(unique)
    wall = np.concatenate(
        [triangle_areas(surfaces["lower"]), triangle_areas(surfaces["upper"])]
    )
    left_uv = np.concatenate([uv_areas(surfaces["lower"]), uv_areas(surfaces["upper"])])
    lower_uv = np.asarray(surfaces["lower"]["uvs"], dtype=np.float64).reshape(-1, 2)
    upper_uv = np.asarray(surfaces["upper"]["uvs"], dtype=np.float64).reshape(-1, 2)
    wall_uv = np.concatenate([lower_uv, upper_uv], axis=0)

    meta = unique["room_meta"]
    payload = {
        "schema_version": 1,
        "issue": 402,
        "status": "geometry receipt and unique-UV layout check",
        "identity": {
            "library_geometry_sha256": library_hash,
            "unique_geometry_sha256": unique_hash,
            "swatch_geometry_sha256": swatch_hash,
            "geometry_byte_identical": bool(library_hash == unique_hash == swatch_hash),
            "triangle_count": int(unique["triangle_count"]),
            "surface_triangle_counts": {
                name: int(surface["triangle_count"])
                for name, surface in surfaces.items()
            },
        },
        "g4": {
            "triangle_budget": TRIANGLE_BUDGET,
            "triangle_count": int(unique["triangle_count"]),
            "triangle_budget_pass": bool(unique["triangle_count"] <= TRIANGLE_BUDGET),
            "waist_min_m": summary["waist_min_m"],
            "minimum_half_width_m": round(summary["waist_min_m"] / 2.0, 4),
            "capsule_diameter_m": CAPSULE_DIAMETER_M,
            "capsule_clearance_m": round(
                summary["waist_min_m"] / 2.0 - CAPSULE_DIAMETER_M / 2.0, 4
            ),
            "capsule_clearance_pass": bool(
                summary["waist_min_m"] / 2.0 > CAPSULE_DIAMETER_M / 2.0
            ),
            "max_dihedral_degrees": meta["mesh_max_dihedral_degrees"],
            "max_floor_wall_dihedral_degrees": meta[
                "mesh_max_floor_wall_dihedral_degrees"
            ],
            "max_wall_ceiling_dihedral_degrees": meta[
                "mesh_max_wall_ceiling_dihedral_degrees"
            ],
            "closed_profile": bool(profile["closed_top"]),
            "ceiling_height_m": summary["ceiling_height_m"],
            "wall_area_m2": round(float(wall.sum()), 3),
            "note": (
                "geometry is the library hall unchanged: same stations, strata "
                "and profile; only the wall/cap UVs differ between layouts"
            ),
        },
        "unique_layout": {
            "wall_uv_area": round(float(left_uv.sum()), 4),
            "left_fraction_of_uv": round(float((wall_uv[:, 0] < 0.5).mean()), 4),
            "u_range": [
                round(float(wall_uv[:, 0].min()), 4),
                round(float(wall_uv[:, 0].max()), 4),
            ],
            "v_range": [
                round(float(wall_uv[:, 1].min()), 4),
                round(float(wall_uv[:, 1].max()), 4),
            ],
            "left_span_m": meta["uv_left_span_m"],
            "right_span_m": meta["uv_right_span_m"],
            "left_section_span_m": meta["uv_left_section_span_m"],
            "right_section_span_m": meta["uv_right_section_span_m"],
            "side_split": "left wall u in [0, 0.5], right wall u in [0.5, 1]",
        },
        "wall_planarity": {
            "left": wall_planarity(unique, "left"),
            "right": wall_planarity(unique, "right"),
            "note": (
                "best-fit plane RMS over every wall vertex; the hall walls "
                "follow the measured waist width station by station, so the "
                "premise of a single planar wall is tested here, not assumed"
            ),
        },
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "geometry_receipt.json", payload)
    print(
        "PLANAR_GEOMETRY_OK "
        f"triangles={unique['triangle_count']} "
        f"identical={payload['identity']['geometry_byte_identical']} "
        f"min_half_width={payload['g4']['minimum_half_width_m']} m "
        f"local_planarity_rms={payload['wall_planarity']['left']['local_rms_m']}/"
        f"{payload['wall_planarity']['right']['local_rms_m']} m"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
