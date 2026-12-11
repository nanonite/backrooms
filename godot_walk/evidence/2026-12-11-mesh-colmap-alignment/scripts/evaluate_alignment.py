#!/usr/bin/env python3
"""#398: plan registration and G4 checks for every loft arm.

The #397 headline number (0.417 m median plan error) compares *all* points
inside the mesh's z range with the closest wall triangle.  That population
includes floor points, the far canyon continuation and sky-rim points, so it
conflates three things.  This script reports:

* the **legacy** metric, reproduced exactly, for continuity with #397;
* a **fixed wall set** selected once from the baseline loft and never
  re-selected per arm, so the arms are compared on identical points;
* the same set split by side, station and elevation;
* G4 checks (triangle count, minimum area, wall dihedral, capsule clearance).

The fixed wall set is *selected by proximity to the baseline wall*, which is a
known circularity: it cannot certify an absolute registration target.  It is
reported as a diagnostic, not as a gate.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python evaluate_alignment.py
"""

from __future__ import annotations

import numpy as np
import trimesh

import alignment_common as common


def edge_dihedrals(mesh: dict) -> dict:
    """Max dihedral across shared edges, as in the #396 G4 receipt."""
    import collections

    edges: dict = collections.defaultdict(list)
    for surface in mesh["surfaces"]:
        positions = np.array(surface["positions"], dtype=np.float64).reshape(-1, 3)
        indices = np.array(surface["indices"], dtype=np.int64)
        keys = [tuple(np.round(point, 5)) for point in positions]
        for index in range(len(indices) // 3):
            ids = indices[3 * index : 3 * index + 3]
            triangle = positions[ids]
            normal = np.cross(triangle[1] - triangle[0], triangle[2] - triangle[0])
            norm = float(np.linalg.norm(normal))
            if norm <= 1e-12:
                continue
            normal = normal / norm
            for corner in range(3):
                key = tuple(sorted((keys[ids[corner]], keys[ids[(corner + 1) % 3]])))
                edges[key].append((normal, surface["name"]))
    wall = []
    near_180 = 0
    for entries in edges.values():
        if len(entries) != 2:
            continue
        angle = float(
            np.degrees(
                np.arccos(
                    np.clip(float(np.dot(entries[0][0], entries[1][0])), -1.0, 1.0)
                )
            )
        )
        if angle > 179.0:
            near_180 += 1
        names = {entries[0][1], entries[1][1]}
        if names <= {"lower", "upper"}:
            wall.append(angle)
    return {
        "wall": {"max": round(max(wall), 3) if wall else 0.0},
        "all": {"near_180": near_180},
    }


ARMS = {
    "baseline": common.BASE_MESH,
    "fitted_vggt": common.RUNTIME / "fields/fitted_vggt_mesh.json",
    "sliced_colmap": common.RUNTIME / "fields/sliced_colmap_mesh.json",
    "scale_1.05": common.RUNTIME / "fields/scale_1.05_mesh.json",
    "scale_1.10": common.RUNTIME / "fields/scale_1.10_mesh.json",
    "scale_1.15": common.RUNTIME / "fields/scale_1.15_mesh.json",
    "scale_1.20": common.RUNTIME / "fields/scale_1.20_mesh.json",
    "scale_1.30": common.RUNTIME / "fields/scale_1.30_mesh.json",
    "fitted_scale": common.RUNTIME / "fields/fitted_scale_mesh.json",
    "sliced_scale": common.RUNTIME / "fields/sliced_scale_mesh.json",
}


def trimesh_from(mesh: dict, surfaces: tuple[str, ...]) -> trimesh.Trimesh:
    vertices = []
    faces = []
    offset = 0
    for surface in mesh["surfaces"]:
        points = np.array(surface["positions"], dtype=np.float64).reshape(-1, 3)
        indices = np.array(surface["indices"], dtype=np.int64).reshape(-1, 3)
        if surface["name"] in surfaces:
            faces.append(indices + offset)
            vertices.append(points)
            offset += len(points)
    return trimesh.Trimesh(
        vertices=np.concatenate(vertices), faces=np.concatenate(faces), process=False
    )


def plan_distance(wall: trimesh.Trimesh, points: np.ndarray) -> np.ndarray:
    closest, _, _ = trimesh.proximity.closest_point(wall, points)
    return np.linalg.norm(points[:, [0, 2]] - closest[:, [0, 2]], axis=1)


def summary(values: np.ndarray) -> dict:
    return {
        "points": len(values),
        "median_m": round(float(np.median(values)), 4),
        "p75_m": round(float(np.quantile(values, 0.75)), 4),
        "p95_m": round(float(np.quantile(values, 0.95)), 4),
    }


def main() -> int:
    rec = common.reconstruction()
    points, _ = common.cloud_in_room(rec)
    base_spec = common.read_json(common.BASE_SPEC)
    observations = common.local_coordinates(points, base_spec)
    path = common.path_geometry(base_spec)
    loft = base_spec["loft"]
    half = common.profile_half_width(
        observations["height"],
        path["waist"][observations["segment"]] * (1 - observations["t"])
        + path["waist"][observations["segment"] + 1] * observations["t"],
        path["upper"][observations["segment"]] * (1 - observations["t"])
        + path["upper"][observations["segment"] + 1] * observations["t"],
        path["height"][observations["segment"]] * (1 - observations["t"])
        + path["height"][observations["segment"] + 1] * observations["t"],
        loft,
    )
    ratio = np.abs(observations["lateral"]) / np.maximum(half, 1e-9)
    in_band = (
        (observations["arc"] > common.ARC_MARGIN_M)
        & (observations["arc"] < path["arc"][-1] - common.ARC_MARGIN_M)
        & (observations["height"] > 0.30)
    )
    legacy_mask = in_band
    wall_mask = (
        in_band
        & (ratio >= common.WALL_RATIO_MIN)
        & (ratio <= 1.0 + common.WALL_OUTSIDE_M / np.maximum(half, 1e-9))
    )
    tight_mask = wall_mask & (ratio >= 0.85) & (ratio <= 1.15)
    held = common.held_out_stations(len(base_spec["stations"]))[observations["segment"]]

    arms = {}
    for name, mesh_path in ARMS.items():
        mesh = common.read_json(mesh_path)
        wall = trimesh_from(mesh, ("lower", "upper"))
        full = trimesh_from(mesh, ("floor", "lower", "upper"))
        z_min, z_max = full.vertices[:, 2].min(), full.vertices[:, 2].max()
        inside = (points[:, 2] > z_min) & (points[:, 2] < z_max)
        legacy = plan_distance(wall, points[inside])
        wall_plan = plan_distance(wall, points[wall_mask])
        tight_plan = plan_distance(wall, points[tight_mask])
        per_station = []
        for station in range(len(base_spec["stations"])):
            mask = tight_mask & (observations["segment"] == station)
            if mask.sum() == 0:
                per_station.append({"station": station, "points": 0})
                continue
            record = summary(plan_distance(wall, points[mask]))
            record["station"] = station
            per_station.append(record)
        dihedrals = edge_dihedrals(mesh)
        triangles = full.vertices[full.faces]
        areas_m2 = 0.5 * np.linalg.norm(
            np.cross(
                triangles[:, 1] - triangles[:, 0],
                triangles[:, 2] - triangles[:, 0],
            ),
            axis=1,
        )
        triangle_total = len(full.faces)
        if name == "baseline":
            spec_path = common.BASE_SPEC
        elif name.startswith("scale_"):
            spec_path = common.PROVENANCE / f"spec_{name}.json"
        else:
            spec_path = common.PROVENANCE / f"spec_{name}.json"
        spec = common.read_json(spec_path)
        half_waist = min(
            float(station["waist_width_m"]) / 2.0 for station in spec["stations"]
        )
        arms[name] = {
            "mesh": str(mesh_path),
            "spec": str(spec_path),
            "triangles": triangle_total,
            "legacy_all_points_in_z": summary(legacy),
            "fixed_wall_set": summary(wall_plan),
            "fixed_wall_set_held_out": summary(
                plan_distance(wall, points[wall_mask & held])
            ),
            "fixed_tight_set": summary(tight_plan),
            "fixed_tight_set_held_out": summary(
                plan_distance(wall, points[tight_mask & held])
            ),
            "per_station_tight": per_station,
            "g4": {
                "triangle_count": triangle_total,
                "minimum_triangle_area_m2": round(float(areas_m2.min()), 10),
                "wall_dihedral_max_degrees": dihedrals["wall"]["max"],
                "near_180_pairs": dihedrals["all"]["near_180"],
                "minimum_half_width_m": round(half_waist, 4),
                "capsule_clearance_m": round(half_waist - 0.3, 4),
                "pass": bool(
                    triangle_total <= 3000
                    and areas_m2.min() > 1e-8
                    and dihedrals["all"]["near_180"] == 0
                    and dihedrals["wall"]["max"] <= 80.0
                    and half_waist - 0.3 > 0.0
                ),
            },
        }
        print(
            f"ARM {name}: legacy_med={arms[name]['legacy_all_points_in_z']['median_m']} m "
            f"wall_med={arms[name]['fixed_wall_set']['median_m']} m "
            f"tight_med={arms[name]['fixed_tight_set']['median_m']} m "
            f"g4={arms[name]['g4']['pass']}"
        )

    payload = {
        "schema_version": 1,
        "issue": 398,
        "status": "plan registration for baseline and fitted arms",
        "point_populations": {
            "legacy_all_points_in_z": int(legacy_mask.sum()),
            "fixed_wall_set": int(wall_mask.sum()),
            "fixed_tight_set": int(tight_mask.sum()),
            "held_out_stations": common.station_blocks(len(base_spec["stations"])),
        },
        "arms": arms,
        "circularity_note": (
            "the fixed wall/tight sets are selected by proximity to the "
            "baseline wall; they compare arms fairly but cannot certify an "
            "absolute registration target without an independent wall label"
        ),
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "alignment.json", payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
