#!/usr/bin/env python3
"""Project the Godot room catalogue onto a Luanti node lattice (#409 P2).

Reads ``godot_walk/room_catalog/catalog.json`` read-only, projects every module
footprint onto the pilot cell size (20 m for Level 0, 16 m for Levels
84/96/167), classifies each module as ``fit``, ``overflow`` or
``missing_socket`` and emits ``pilot_map.json`` for the read-only Luanti probe
mod.

No catalogue file is written. Nothing here renders or changes a room.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

# Cell sizes named by #408 section 7 (backroomtest level_segsize, nodes).
CELL_SIZE_M = {"level_0": 20, "level_84_96_167": 16}
PILOT_CELL_M = 20
PILOT_GRID = 3  # 3 x 3 cells, a bounded lattice
PILOT_SEED = 409
SOCKET_CLEAR_M = 2.0  # level_doorway_2m_v1 clear width
CLEARANCE_M = 0.0  # cells are exactly one module; no slack budget

STANDALONE_PREFIXES = ("operator_accepted_standalone_room",)
LAYOUT_ELIGIBLE = "operator_pair_tested_layout_eligible"


def footprint_bbox(points: list[list[float]]) -> tuple[float, float, float, float]:
    xs = [float(p[0]) for p in points]
    zs = [float(p[1]) for p in points]
    return min(xs), max(xs), min(zs), max(zs)


def point_to_segment_distance(
    point: tuple[float, float], start: tuple[float, float], end: tuple[float, float]
) -> float:
    px, pz = point
    ax, az = start
    bx, bz = end
    dx, dz = bx - ax, bz - az
    length_squared = dx * dx + dz * dz
    if length_squared == 0.0:
        return math.hypot(px - ax, pz - az)
    t = max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / length_squared))
    return math.hypot(px - (ax + t * dx), pz - (az + t * dz))


def distance_to_polygon_edge(
    point: tuple[float, float], points: list[list[float]]
) -> float:
    best = math.inf
    for index, start in enumerate(points):
        end = points[(index + 1) % len(points)]
        best = min(
            best,
            point_to_segment_distance(
                point,
                (float(start[0]), float(start[1])),
                (float(end[0]), float(end[1])),
            ),
        )
    return best


def polygon_area(points: list[list[float]]) -> float:
    area = 0.0
    for index, point in enumerate(points):
        nxt = points[(index + 1) % len(points)]
        area += float(point[0]) * float(nxt[1]) - float(nxt[0]) * float(point[1])
    return abs(area) / 2.0


def classify(module: dict, cell_m: int) -> dict:
    points = module.get("placement_footprint_xz") or []
    record = {
        "id": module["id"],
        "variant_status": module.get("variant_status"),
        "footprint_points": len(points),
    }
    if len(points) < 3:
        record.update(
            status="overflow",
            reason="footprint_missing",
            footprint_bbox_m=None,
            cell_m=cell_m,
        )
        return record

    x0, x1, z0, z1 = footprint_bbox(points)
    span_x, span_z = x1 - x0, z1 - z0
    record.update(
        footprint_bbox_m=[round(x0, 3), round(x1, 3), round(z0, 3), round(z1, 3)],
        footprint_span_m=[round(span_x, 3), round(span_z, 3)],
        footprint_area_m2=round(polygon_area(points), 3),
        cell_m=cell_m,
        clearance_m=[round(cell_m - span_x, 3), round(cell_m - span_z, 3)],
        fits_span=(span_x <= cell_m - CLEARANCE_M and span_z <= cell_m - CLEARANCE_M),
    )

    sockets = module.get("sockets") or []
    record["socket_ids"] = [socket["id"] for socket in sockets]
    record["socket_clear_widths_m"] = [
        socket.get("clear_size_m", [None])[0] for socket in sockets
    ]

    edge_tolerance_m = 0.06  # catalogue jamb/authoring tolerance
    socket_findings = []
    for socket in sockets:
        center = socket.get("local_floor_center") or [0.0, 0.0, 0.0]
        edge_distance = distance_to_polygon_edge(
            (float(center[0]), float(center[2])), points
        )
        socket_findings.append(
            {
                "id": socket["id"],
                "center_m": [round(float(value), 3) for value in center],
                "outward_normal": socket.get("outward_normal"),
                "clear_width_m": socket.get("clear_size_m", [None])[0],
                "test_status": socket.get("test_status"),
                "distance_to_footprint_edge_m": round(edge_distance, 4),
                "on_cell_edge": edge_distance <= edge_tolerance_m,
            }
        )
    record["sockets"] = socket_findings
    record["sockets_on_edge"] = (
        all(item["on_cell_edge"] for item in socket_findings)
        if socket_findings
        else None
    )

    if not record["fits_span"]:
        record.pop("fits_span")
        record["status"] = "overflow"
        record["reason"] = "footprint_exceeds_cell"
        return record
    record.pop("fits_span")
    if not sockets:
        record["status"] = "missing_socket"
        record["reason"] = "no_socket_declared"
        return record
    if not record["sockets_on_edge"]:
        record["status"] = "overflow"
        record["reason"] = "socket_not_on_footprint_edge"
        return record
    clear_widths = [
        item["clear_width_m"] for item in socket_findings if item["clear_width_m"]
    ]
    record["socket_clear_fits_cell"] = (
        all(width <= cell_m for width in clear_widths) if clear_widths else None
    )
    if not record["socket_clear_fits_cell"]:
        record["status"] = "overflow"
        record["reason"] = "socket_clear_width_exceeds_cell"
        return record
    record["status"] = "fit"
    record["reason"] = "footprint_and_socket_within_cell"
    return record


def eligibility(status: str | None) -> str:
    if status == LAYOUT_ELIGIBLE:
        return "layout_eligible"
    if status and status.startswith(STANDALONE_PREFIXES):
        return "accepted_standalone"
    return "not_layout_eligible"


def choose_cell_module(cells: list[dict], cell_index: int, seed: int) -> dict | None:
    """Deterministic, sorted-key selection so Lua and Python agree."""
    pool = sorted(
        (cell for cell in cells if cell["eligibility"] == "layout_eligible"),
        key=lambda cell: cell["id"],
    )
    if not pool:
        return None
    digest = hashlib.sha256(f"{seed}:{cell_index}".encode()).digest()
    pick = pool[int.from_bytes(digest[:4], "big") % len(pool)]
    return pick


def build_pilot_map(modules: list[dict], cell_m: int, seed: int, grid: int) -> dict:
    cells = []
    for module in modules:
        record = classify(module, cell_m)
        record["eligibility"] = eligibility(module.get("variant_status"))
        cells.append(record)

    lattice = []
    for row in range(grid):
        for col in range(grid):
            index = row * grid + col
            chosen = choose_cell_module(cells, index, seed)
            lattice.append(
                {
                    "cell": index,
                    "row": row,
                    "col": col,
                    "origin_node": [col * cell_m, 0, row * cell_m],
                    "size_m": [cell_m, 4, cell_m],
                    "module_id": chosen["id"] if chosen else None,
                    "module_sockets": chosen["socket_ids"] if chosen else [],
                    "biome_role": "backrooms_level0_main",
                }
            )

    counts: dict[str, int] = {}
    for record in cells:
        counts[record["status"]] = counts.get(record["status"], 0) + 1
    eligibility_counts: dict[str, int] = {}
    for record in cells:
        eligibility_counts[record["eligibility"]] = (
            eligibility_counts.get(record["eligibility"], 0) + 1
        )

    return {
        "schema": "luanti-pilot-map/1",
        "issue": 409,
        "source_catalog": "godot_walk/room_catalog/catalog.json",
        "source_catalog_catalog_version": None,
        "cell_size_m": cell_m,
        "cell_size_m_by_level": CELL_SIZE_M,
        "seed": seed,
        "grid": [grid, grid],
        "selection_rule": "sha256(seed:cell_index) over sorted layout_eligible ids",
        "counts": counts,
        "eligibility_counts": eligibility_counts,
        "modules": sorted(cells, key=lambda record: record["id"]),
        "lattice": lattice,
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--catalog",
        type=Path,
        default=Path("godot_walk/room_catalog/catalog.json"),
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cell-m", type=int, default=PILOT_CELL_M)
    parser.add_argument("--seed", type=int, default=PILOT_SEED)
    parser.add_argument("--grid", type=int, default=PILOT_GRID)
    args = parser.parse_args()

    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    pilot = build_pilot_map(catalog["modules"], args.cell_m, args.seed, args.grid)
    pilot["source_catalog_catalog_version"] = catalog.get("catalog_version")
    pilot["source_catalog_sha256"] = sha256_file(args.catalog)
    pilot["catalog_registration_accepted"] = catalog.get("registration_accepted")
    pilot["catalog_scale_calibrated"] = catalog.get("scale_calibrated")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(pilot, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "out": str(args.out),
                "counts": pilot["counts"],
                "eligibility_counts": pilot["eligibility_counts"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
