#!/usr/bin/env python3
"""G4 geometry receipt for the Cathedral COLMAP loft.

Reads the dumped mesh and the spec; no VGGT points or room edits.  "No
self-fold" is checked as: no degenerate triangle, no pair of adjacent triangles
with opposite normals, and a bounded wall dihedral.  Capsule clearance is the
minimum measured half width against the 0.3 m player radius.
"""

from __future__ import annotations

import collections
import json
import math

import fusion_common as common
import numpy as np

MESH = common.DERIVED / "fields/cathedral_colmap_mesh.json"
SPEC = common.EVIDENCE / "rooms/cathedral-loft/geometry_spec_unique_colmap.json"
CAPSULE_RADIUS_M = 0.3
TRIANGLE_BUDGET = 3000
WALL_DIHEDRAL_BOUND = 80.0


def edge_dihedrals(mesh: dict) -> dict:
    edges = collections.defaultdict(list)
    for surface in mesh["surfaces"]:
        positions = np.array(surface["positions"], dtype=np.float64).reshape(-1, 3)
        indices = np.array(surface["indices"], dtype=np.int64)
        triangles = positions[indices].reshape(-1, 3, 3)
        keys = [tuple(np.round(point, 5)) for point in positions]
        for index in range(len(triangles)):
            ids = [indices[3 * index + corner] for corner in range(3)]
            normal = np.cross(
                triangles[index, 1] - triangles[index, 0],
                triangles[index, 2] - triangles[index, 0],
            )
            normal /= max(float(np.linalg.norm(normal)), 1e-12)
            for corner in range(3):
                key = tuple(sorted((keys[ids[corner]], keys[ids[(corner + 1) % 3]])))
                edges[key].append((normal, surface["name"]))
    records = {"all": [], "wall": [], "floor": []}
    for entries in edges.values():
        if len(entries) != 2:
            continue
        angle = math.degrees(
            math.acos(np.clip(float(np.dot(entries[0][0], entries[1][0])), -1.0, 1.0))
        )
        records["all"].append(angle)
        names = {entries[0][1], entries[1][1]}
        if names <= {"lower", "upper"}:
            records["wall"].append(angle)
        if names == {"floor"}:
            records["floor"].append(angle)
    return {
        name: {
            "count": len(values),
            "max": round(max(values), 3) if values else 0.0,
            "p99": round(float(np.quantile(values, 0.99)), 3) if values else 0.0,
            "over_150": int(sum(1 for value in values if value > 150.0)),
            "near_180": int(sum(1 for value in values if value > 179.0)),
        }
        for name, values in records.items()
    }


def main() -> int:
    mesh = common.read_json(MESH)
    spec = common.read_json(SPEC)
    triangles = 0
    minimum_area = float("inf")
    areas = collections.defaultdict(float)
    for surface in mesh["surfaces"]:
        positions = np.array(surface["positions"], dtype=np.float64).reshape(-1, 3)
        indices = np.array(surface["indices"], dtype=np.int64)
        tri = positions[indices].reshape(-1, 3, 3)
        area = 0.5 * np.linalg.norm(
            np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1
        )
        triangles += len(tri)
        minimum_area = min(minimum_area, float(area.min()))
        areas[surface["name"]] += float(area.sum())
    half_widths = [
        float(station["waist_width_m"]) / 2.0 for station in spec["stations"]
    ]
    dihedrals = edge_dihedrals(mesh)
    clearance = min(half_widths) - CAPSULE_RADIUS_M
    payload = {
        "schema_version": 1,
        "issue": 396,
        "mesh": str(MESH),
        "spec": str(SPEC),
        "triangle_count": triangles,
        "triangle_budget": TRIANGLE_BUDGET,
        "surface_area_m2": {name: round(value, 4) for name, value in areas.items()},
        "minimum_triangle_area_m2": round(minimum_area, 8),
        "dihedrals_degrees": dihedrals,
        "capsule": {
            "radius_m": CAPSULE_RADIUS_M,
            "minimum_half_width_m": round(min(half_widths), 4),
            "clearance_m": round(clearance, 4),
        },
        "gate_g4": {
            "triangle_budget_pass": triangles <= TRIANGLE_BUDGET,
            "no_degenerate_triangle": minimum_area > 1e-8,
            "no_inverted_adjacent_pair": dihedrals["all"]["near_180"] == 0,
            "wall_dihedral_within_bound": dihedrals["wall"]["max"]
            <= WALL_DIHEDRAL_BOUND,
            "capsule_clear": clearance > 0.0,
            "pass": bool(
                triangles <= TRIANGLE_BUDGET
                and minimum_area > 1e-8
                and dihedrals["all"]["near_180"] == 0
                and dihedrals["wall"]["max"] <= WALL_DIHEDRAL_BOUND
                and clearance > 0.0
            ),
        },
    }
    common.write_json(common.PROVENANCE / "geometry.json", payload)
    print(json.dumps(payload["gate_g4"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
