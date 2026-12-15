#!/usr/bin/env python3
"""Generate the deterministic Luanti maze plan for issue #412.

Reads ``godot_walk/room_catalog/catalog.json`` read-only and reuses the #409
catalogue bridge (``project_catalog.classify``) to classify all modules on a
20 m cell.  The plan places:

* the #410 0.5 m voxelised measured rooms (Cathedral and Hall v2) in bays
  attached to a 4 x 4 grid of 20 m catalogue cells;
* every catalogue module that classifies as ``fit`` (9 modules, repeated so
  the 16-cell grid is a connected socket graph);
* every ``missing_socket`` module (7 modules) in portal-only Level 1 exhibit
  vaults, because it has no socket to connect with;
* none of the 3 ``overflow`` modules in 20 m cells (recorded with reasons).

The 4 x 4 grid is tiled with socket masks so every internal edge either has a
matched socket pair (a doorway/door) or solid wall on both sides, all outer
boundary sockets point only at the two measured-room attachment cells, and the
socket graph is connected.  All geometry is specified on a 0.5 m sub-voxel
lattice.  Nothing outside the runtime/evidence output paths is written.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from collections import deque
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = Path(__file__).resolve().parents[4]
BRIDGE_DIR = REPO_ROOT / "godot_walk/evidence/2026-12-14-luanti-pilot/scripts"
sys.path.insert(0, str(BRIDGE_DIR))
sys.path.insert(0, str(SCRIPT_DIR))

import project_catalog as bridge

CATALOG_PATH = REPO_ROOT / "godot_walk/room_catalog/catalog.json"
CELL_M = 20
GRID_COLS = 4
GRID_ROWS = 4
LATTICE_M = 0.5
WALL_HEIGHT_M = 4.0
DOORWAY_WIDTH_M = 2.0
DOORWAY_HEIGHT_M = 3.0
LIGHT_HEIGHT_M = 3.5

# Sides around the cell, clockwise from north (-z).
SIDES = ("north", "east", "south", "west")
SIDE_VECTOR = {
    "north": (0, -1),
    "east": (1, 0),
    "south": (0, 1),
    "west": (-1, 0),
}
OPPOSITE = {"north": "south", "south": "north", "east": "west", "west": "east"}
NORMAL_TO_SIDE = {
    (0, -1): "north",
    (1, 0): "east",
    (0, 1): "south",
    (-1, 0): "west",
}

# The two grid cells whose south socket attaches to a measured-room bay.
ATTACHMENT_CELLS = {(1, 3): "hall_v2", (3, 3): "cathedral"}

# Measured room bays: origin in plan metres and local node offset.  Scene node
# r spans plan [r-1, r], so global plan = bay_origin + offset + local_mesh_m.
MEASURED_BAYS = {
    "cathedral": {
        "module_id": "cathedral_05m",
        "scene_path": "cathedral_05m.json",
        "bay_col": 3,
        "bay_row": 4,
        "bay_cells": [[3, 4]],
        "bay_origin_m": [60.0, 0.0, 80.0],
        "offset_nodes": [10, 0, 3],
        "attach_cell": [3, 3],
        "attach_side": "north",
        "pad_probe_local_m": [1.5, 11.5],
        "spawn_view": "spawn_up_corridor",
    },
    "hall_v2": {
        "module_id": "hall_v2_05m",
        "scene_path": "hall_v2_05m.json",
        "bay_col": 1,
        "bay_row": 4,
        "bay_cells": [[1, 4], [1, 5]],
        "bay_origin_m": [20.0, 0.0, 80.0],
        "offset_nodes": [8, 0, 8],
        "attach_cell": [1, 3],
        "attach_side": "north",
        "pad_probe_local_m": [2.5, 21.0],
        "spawn_view": "spawn_up_hall",
    },
}

# Level 1 annex (portal-only missing-socket exhibits + connecting gallery).
LEVEL1_GALLERY = {
    "origin_plan_m": [100.0, 0.0, 0.0],
    "width_m": 10.0,
    "length_m": 64.0,
}
LEVEL1_VAULT_GRID = {
    "origin_plan_m": [130.0, 0.0, 0.0],
    "cols": 3,
    "rows": 3,
}

# Shell material palette indices in the 6x6x6 palette shared with #410.
PALETTE = {
    "floor": 85,  # warm carpet brown
    "wall": 164,  # backroom yellow
    "ceiling": 172,  # off-white ceiling
    "gallery_floor": 86,
    "gallery_wall": 140,
    "portal_room_accent": 122,
}


def seeded_digest(seed: int, key: str) -> bytes:
    return hashlib.sha256(f"{seed}:{key}".encode()).digest()


def seeded_item_label(item) -> str:
    if isinstance(item, dict) and "module_id" in item:
        return str(item["module_id"])
    if isinstance(item, (list, tuple)):
        return "|".join(str(part) for part in item)
    return str(item)


def seeded_order(items: list, seed: int, key: str) -> list:
    return sorted(
        items, key=lambda item: seeded_digest(seed, f"{key}:{seeded_item_label(item)}")
    )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def base_socket_sides(module: dict) -> set[str]:
    sides = set()
    for socket in module.get("sockets") or []:
        normal = socket.get("outward_normal") or [0.0, 0.0, 0.0]
        key = (round(float(normal[0])), round(float(normal[2])))
        if key not in NORMAL_TO_SIDE:
            center = socket.get("local_floor_center") or [0, 0, 0]
            points = module.get("placement_footprint_xz") or []
            xs = [float(p[0]) for p in points]
            zs = [float(p[1]) for p in points]
            if center[0] <= min(xs) + 0.06:
                key = (-1, 0)
            elif center[0] >= max(xs) - 0.06:
                key = (1, 0)
            elif center[2] <= min(zs) + 0.06:
                key = (0, -1)
            else:
                key = (0, 1)
        sides.add(NORMAL_TO_SIDE[key])
    return sides


def rotate_side(side: str, rotation: int) -> str:
    return SIDES[(SIDES.index(side) + rotation) % 4]


def rotated_sides(sides: set[str], rotation: int) -> set[str]:
    return {rotate_side(side, rotation) for side in sides}


def side_mask(sides: set[str]) -> int:
    mask = 0
    for side in sides:
        mask |= 1 << SIDES.index(side)
    return mask


def mask_sides(mask: int) -> set[str]:
    return {SIDES[index] for index in range(4) if mask & (1 << index)}


def socket_shape(sides: set[str]) -> str:
    if len(sides) == 1:
        return "leaf"
    if len(sides) == 2:
        ordered = sorted(sides, key=SIDES.index)
        if OPPOSITE[ordered[0]] == ordered[1]:
            return "straight"
        raise ValueError(f"adjacent two-socket shape unsupported: {sides}")
    if len(sides) == 3:
        return "tee"
    raise ValueError(f"unsupported socket sides {sides}")


def required_mask_variants() -> dict[str, set[int]]:
    """All mask patterns each socket shape supports under rotation."""
    variants = {"leaf": set(), "straight": set(), "tee": set()}
    for side in SIDES:
        variants["leaf"].add(side_mask({side}))
    for sides in ({"north", "south"}, {"east", "west"}):
        variants["straight"].add(side_mask(sides))
    for missing in SIDES:
        variants["tee"].add(side_mask(set(SIDES) - {missing}))
    return variants


def find_mask_tiling(seed: int) -> list[list[int]]:
    """Find a deterministic 4x4 socket-mask tiling (backtracking)."""
    # 5 leaves, 5 tees (three_way + 4 repeats) and 6 straights: 5x1 +
    # 5x3 + 6x2 = 32 sockets, i.e. 15 internal tree edges + 2 south sockets
    # for the measured-room bays.  Every fit module appears at least once.
    counts = {"leaf": 5, "straight": 6, "tee": 5}
    variants = required_mask_variants()
    # Deterministic seeded variant order per shape.
    ordered = {
        shape: sorted(
            variants[shape],
            key=lambda mask: seeded_digest(seed, f"mask:{shape}:{mask}"),
        )
        for shape in variants
    }

    def boundary_requirement(col: int, row: int, side: str) -> bool | None:
        if side == "north" and row == 0:
            return False
        if side == "south" and row == GRID_ROWS - 1:
            return (col, row) in ATTACHMENT_CELLS
        if side == "west" and col == 0:
            return False
        if side == "east" and col == GRID_COLS - 1:
            return False
        return None

    grid = [[None for _ in range(GRID_COLS)] for _ in range(GRID_ROWS)]
    remaining = dict(counts)

    def cell_options(index: int) -> list[tuple[str, int, set[str]]]:
        col = index % GRID_COLS
        row = index // GRID_COLS
        options = []
        shape_order = sorted(
            ("leaf", "straight", "tee"),
            key=lambda shape: seeded_digest(seed, f"shapeorder:{shape}:{index}"),
        )
        for shape in shape_order:
            if remaining[shape] <= 0:
                continue
            for mask in ordered[shape]:
                sides = mask_sides(mask)
                ok = True
                for side in SIDES:
                    req = boundary_requirement(col, row, side)
                    if req is False and side in sides:
                        ok = False
                        break
                    if req is True and side not in sides:
                        ok = False
                        break
                if not ok:
                    continue
                if col > 0:
                    left = grid[row][col - 1]
                    if ("east" in left) != ("west" in sides):
                        ok = False
                if row > 0:
                    up = grid[row - 1][col]
                    if ("south" in up) != ("north" in sides):
                        ok = False
                if ok:
                    options.append((shape, mask, sides))
        # Deterministic ordering among valid options.
        options.sort(
            key=lambda item: seeded_digest(seed, f"tile:{index}:{item[0]}:{item[1]}")
        )
        return options

    def connected() -> bool:
        start = (0, 0)
        seen = {start}
        queue = deque([start])
        while queue:
            col, row = queue.popleft()
            sides = grid[row][col]
            for side in sides:
                dc, dr = SIDE_VECTOR[side]
                nc, nr = col + dc, row + dr
                if 0 <= nc < GRID_COLS and 0 <= nr < GRID_ROWS and (nc, nr) not in seen:
                    seen.add((nc, nr))
                    queue.append((nc, nr))
        return len(seen) == GRID_COLS * GRID_ROWS

    def solve(index: int) -> bool:
        if index == GRID_COLS * GRID_ROWS:
            return connected()
        if not any(remaining[s] > 0 for s in remaining):
            return False
        col = index % GRID_COLS
        row = index // GRID_COLS
        for shape, mask, sides in cell_options(index):
            grid[row][col] = sides
            remaining[shape] -= 1
            if solve(index + 1):
                return True
            remaining[shape] += 1
            grid[row][col] = None
        return False

    if not solve(0):
        raise RuntimeError("no connected socket tiling found for this seed")
    return [
        [side_mask(grid[row][col]) for col in range(GRID_COLS)]
        for row in range(GRID_ROWS)
    ]


def build_catalog_classification(catalog: dict) -> dict:
    records = []
    for module in sorted(catalog["modules"], key=lambda item: item["id"]):
        record = bridge.classify(module, CELL_M)
        module_sides = sorted(base_socket_sides(module), key=SIDES.index)
        record["outward_sides"] = module_sides
        record["eligibility"] = bridge.eligibility(module.get("variant_status"))
        records.append((module, record))
    counts: dict[str, int] = {}
    for _, record in records:
        counts[record["status"]] = counts.get(record["status"], 0) + 1
    return {"modules": records, "counts": counts}


def assign_rooms(
    seed: int, classification: dict, tiling: list[list[int]]
) -> list[dict]:
    fit_modules = [
        (module, record)
        for module, record in classification["modules"]
        if record["status"] == "fit"
    ]
    by_shape: dict[str, list[dict]] = {"leaf": [], "straight": [], "tee": []}
    for module, record in fit_modules:
        shape = socket_shape(set(record["outward_sides"]))
        by_shape[shape].append(
            {
                "module_id": module["id"],
                "base_sides": set(record["outward_sides"]),
                "footprint_span_m": record.get("footprint_span_m"),
                "socket_ids": record.get("socket_ids", []),
            }
        )
    for modules_of_shape in by_shape.values():
        modules_of_shape.sort(key=lambda item: item["module_id"])

    # Shape counts required by the tiling.
    shape_cells: dict[str, list[tuple[int, int]]] = {
        "leaf": [],
        "straight": [],
        "tee": [],
    }
    for row in range(GRID_ROWS):
        for col in range(GRID_COLS):
            sides = mask_sides(tiling[row][col])
            shape_cells[socket_shape(sides)].append((col, row))

    # Leaves: all 3 leaf modules once, then repeat deterministically.
    leaf_base = seeded_order(list(by_shape["leaf"]), seed, "leaf_assignment")
    leaf_extra = seeded_order(list(by_shape["leaf"]), seed, "leaf_extra")
    leaf_pool = []
    while len(leaf_pool) < len(shape_cells["leaf"]):
        for item in leaf_base + leaf_extra:
            if len(leaf_pool) >= len(shape_cells["leaf"]):
                break
            leaf_pool.append(item)

    # Tees: every tee cell uses the one three_way module.
    tee_pool = by_shape["tee"]
    if len(tee_pool) != 1:
        raise RuntimeError("expected exactly one tee module")

    # Straights: all 5 once, then repeat deterministically to fill 10 cells.
    straight_base = seeded_order(list(by_shape["straight"]), seed, "straight_base")
    straight_extra = seeded_order(list(by_shape["straight"]), seed, "straight_extra")
    straight_pool = []
    index = 0
    while len(straight_pool) < len(shape_cells["straight"]):
        straight_pool.append(straight_base[index % len(straight_base)])
        index += 1
        if index >= len(straight_base):
            straight_pool.extend(straight_extra)
            break
    straight_pool = straight_pool[: len(shape_cells["straight"])]

    pools = {
        "leaf": leaf_pool[: len(shape_cells["leaf"])],
        "tee": [tee_pool[0]] * len(shape_cells["tee"]),
        "straight": straight_pool[: len(shape_cells["straight"])],
    }
    rooms = []
    for shape in ("leaf", "straight", "tee"):
        cells = sorted(
            shape_cells[shape],
            key=lambda cell: seeded_digest(seed, f"cell:{shape}:{cell}"),
        )
        for cell, module_info in zip(cells, pools[shape], strict=True):
            col, row = cell
            target_mask = tiling[row][col]
            rotation = None
            for candidate in range(4):
                if (
                    side_mask(rotated_sides(module_info["base_sides"], candidate))
                    == target_mask
                ):
                    rotation = candidate
                    break
            if rotation is None:
                raise RuntimeError(
                    f"no rotation for {module_info['module_id']} on {cell}"
                )
            # Multiple rotations can give the same mask for symmetric straights;
            # seeded choice among them is deterministic.
            rotations = [
                candidate
                for candidate in range(4)
                if side_mask(rotated_sides(module_info["base_sides"], candidate))
                == target_mask
            ]
            rotation = seeded_order(
                rotations, seed, f"rot:{module_info['module_id']}:{cell}"
            )[0]
            sides = sorted(
                rotated_sides(module_info["base_sides"], rotation), key=SIDES.index
            )
            rooms.append(
                {
                    "id": f"cell_{col}_{row}_{module_info['module_id']}",
                    "kind": "catalogue_shell",
                    "level": 0,
                    "module_id": module_info["module_id"],
                    "cell": [col, row],
                    "origin_plan_m": [col * CELL_M, 0.0, row * CELL_M],
                    "rotation_deg": rotation * 90,
                    "sockets": sides,
                    "socket_ids": module_info["socket_ids"],
                    "socket_shape": shape,
                    "footprint_span_m": module_info["footprint_span_m"],
                    "palette": {
                        "floor": PALETTE["floor"],
                        "wall": PALETTE["wall"],
                        "ceiling": PALETTE["ceiling"],
                    },
                }
            )
    return rooms


def load_scene_occupancy(scene: dict) -> tuple[set[tuple[int, int, int]], list[int]]:
    masks = []
    for pattern in scene["patterns"]:
        if pattern.get("full"):
            masks.append(255)
            continue
        mask = 0
        for bit in range(8):
            lx, ly, lz = bit % 2, (bit // 2) % 2, (bit // 4) % 2
            sx0, sy0, sz0 = lx * 0.5 - 0.5, ly * 0.5 - 0.5, lz * 0.5 - 0.5
            covered = False
            for box in pattern["boxes"]:
                if (
                    box[0] <= sx0 + 1e-6
                    and box[3] >= sx0 + 0.5 - 1e-6
                    and box[1] <= sy0 + 1e-6
                    and box[4] >= sy0 + 0.5 - 1e-6
                    and box[2] <= sz0 + 1e-6
                    and box[5] >= sz0 + 0.5 - 1e-6
                ):
                    covered = True
                    break
            if covered:
                mask |= 1 << bit
        masks.append(mask)
    occupancy = set()
    for nx, ny, nz, pattern_id, _color in scene["nodes"]:
        mask = masks[pattern_id]
        for bit in range(8):
            if mask >> bit & 1:
                lx, ly, lz = bit % 2, (bit // 2) % 2, (bit // 4) % 2
                occupancy.add((2 * (nx - 1) + lx, 2 * (ny - 1) + ly, 2 * (nz - 1) + lz))
    return occupancy, masks


def measured_room_pad(
    scene: dict,
    bay: dict,
    probe_local_m: list[float],
    node_size: tuple[int, int] = (2, 2),
) -> tuple[list[int], list[int], list[float]]:
    """Find a free node portal pad near the probe point in a measured room."""
    occupancy, _ = load_scene_occupancy(scene)
    origin_x, _, origin_z = bay["bay_origin_m"]
    off_x, _, off_z = bay["offset_nodes"]
    shift_x = origin_x + off_x
    shift_z = origin_z + off_z

    def column_ok_local(local_x_m: float, local_z_m: float) -> bool:
        ix = math.floor(local_x_m * 2.0 + 1e-9)
        iz = math.floor(local_z_m * 2.0 + 1e-9)
        body = all((ix, iy, iz) not in occupancy for iy in range(5))
        floor = (ix, -1, iz) in occupancy or (ix, -2, iz) in occupancy
        return body and floor

    target_x, target_z = probe_local_m
    target_global_x = shift_x + target_x
    target_global_z = shift_z + target_z
    target_rx = round(target_global_x)
    target_rz = round(target_global_z)
    best = None
    size_x, size_z = node_size
    for dx in range(-12, 13):
        for dz in range(-12, 13):
            rx = target_rx + dx
            rz = target_rz + dz
            ok = True
            for node_x in range(rx, rx + size_x):
                for node_z in range(rz, rz + size_z):
                    local_node_x = node_x - shift_x
                    local_node_z = node_z - shift_z
                    for sx in range(2):
                        for sz in range(2):
                            lx = local_node_x - 1.0 + sx * 0.5 + 0.25
                            lz = local_node_z - 1.0 + sz * 0.5 + 0.25
                            if not column_ok_local(lx, lz):
                                ok = False
                                break
                        if not ok:
                            break
                    if not ok:
                        break
                if not ok:
                    break
            if ok:
                center_x = rx + (size_x - 2) / 2.0
                center_z = rz + (size_z - 2) / 2.0
                distance = (center_x - target_global_x) ** 2 + (
                    center_z - target_global_z
                ) ** 2
                if best is None or distance < best[0]:
                    best = (distance, rx, rz, center_x, center_z)
    if best is None:
        if node_size != (1, 1):
            return measured_room_pad(scene, bay, probe_local_m, (1, 1))
        raise RuntimeError("no free portal pad found in measured room")
    _, rx, rz, center_x, center_z = best
    exit_local_x = center_x + 0.9 - shift_x
    exit_local_z = center_z + 1.6 - shift_z
    if not column_ok_local(exit_local_x, exit_local_z):
        center_x -= 1.8
    return [int(rx), int(rz)], [size_x, size_z], [center_x, center_z]


def measured_room_record(key: str, bay: dict, scene: dict) -> tuple[dict, dict]:
    occupancy, _ = load_scene_occupancy(scene)
    pad_nodes, pad_size, pad_center_xz = measured_room_pad(
        scene, bay, bay["pad_probe_local_m"]
    )
    origin_x, _, origin_z = bay["bay_origin_m"]
    off_x, _, off_z = bay["offset_nodes"]
    shift_x, shift_z = origin_x + off_x, origin_z + off_z
    room_id = f"{key}#0"
    room = {
        "id": room_id,
        "kind": "measured_voxel",
        "level": 0,
        "module_id": bay["module_id"],
        "bay_cells": bay["bay_cells"],
        "origin_plan_m": bay["bay_origin_m"],
        "offset_nodes": bay["offset_nodes"],
        "scene": bay["scene_path"],
        "sockets": [bay["attach_side"]],
        "palette_source": "scene.json param2 colours (#410 6x6x6 palette)",
        "portal_pieces": [],
    }
    if key == "cathedral":
        # Connect north bay boundary (z=80) to interior; carve the measured
        # room's open end plus a short 3 m clear corridor at x 69..71.
        room["corridors"] = [
            {
                "id": "cathedral_north_corridor",
                "carve_boxes_m": [[69.0, 0.0, 79.5, 71.0, 3.0, 90.0]],
                "add_boxes_m": [
                    [69.0, -0.5, 80.0, 71.0, 0.0, 90.0],
                    [68.5, 0.0, 80.0, 69.0, 3.0, 84.0],
                    [71.0, 0.0, 80.0, 71.5, 3.0, 84.0],
                    [69.0, 3.0, 80.0, 71.0, 3.5, 84.0],
                ],
            }
        ]
    else:
        room["corridors"] = [
            {
                "id": "hall_v2_north_corridor",
                "carve_boxes_m": [[29.0, 0.0, 79.5, 31.0, 3.0, 92.0]],
                "add_boxes_m": [
                    [29.0, -0.5, 80.0, 31.0, 0.0, 92.0],
                    [28.5, 0.0, 80.0, 29.0, 3.0, 85.0],
                    [31.0, 0.0, 80.0, 31.5, 3.0, 85.0],
                    [29.0, 3.0, 80.0, 31.0, 3.5, 85.0],
                ],
            }
        ]
    private = {
        "pad_nodes": pad_nodes,
        "pad_size": pad_size,
        "pad_center_xz": pad_center_xz,
        "shift_x": shift_x,
        "shift_z": shift_z,
        "occupancy": occupancy,
    }
    return room, private


def vault_rooms(seed: int, classification: dict) -> tuple[list[dict], list[dict]]:
    missing = [
        (module, record)
        for module, record in classification["modules"]
        if record["status"] == "missing_socket"
    ]
    missing.sort(key=lambda item: item[0]["id"])
    # Deterministic permutation of the 3x3 vault cells, taking the first 7.
    cells = [
        (col, row)
        for row in range(LEVEL1_VAULT_GRID["rows"])
        for col in range(LEVEL1_VAULT_GRID["cols"])
    ]
    ordered_cells = seeded_order(cells, seed, "vault_cells")[: len(missing)]
    ordered_missing = seeded_order(list(missing), seed, "vault_modules")
    origin_x, _, origin_z = LEVEL1_VAULT_GRID["origin_plan_m"]
    rooms = []
    handling = []
    for index, ((module, record), (col, row)) in enumerate(
        zip(ordered_missing, ordered_cells, strict=True)
    ):
        span = record.get("footprint_span_m") or [8.0, 8.0]
        max_x = min(float(span[0]), CELL_M - 4.0)
        max_z = min(float(span[1]), CELL_M - 4.0)
        width = max(6.0, round(max_x * 2) / 2.0)
        depth = max(6.0, round(max_z * 2) / 2.0)
        x0 = origin_x + col * CELL_M + (CELL_M - width) / 2.0
        z0 = origin_z + row * CELL_M + (CELL_M - depth) / 2.0
        vault_id = f"vault_{index}_{module['id']}"
        accent = 60 + (
            int.from_bytes(
                seeded_digest(seed, f"vault_color:{module['id']}")[:2], "big"
            )
            % 120
        )
        rooms.append(
            {
                "id": vault_id,
                "kind": "catalogue_vault",
                "level": 1,
                "module_id": module["id"],
                "cell": [col, row],
                "origin_plan_m": [
                    origin_x + col * CELL_M,
                    0.0,
                    origin_z + row * CELL_M,
                ],
                "footprint_plan_m": [x0, z0, x0 + width, z0 + depth],
                "footprint_span_m": span,
                "sockets": [],
                "palette": {
                    "floor": PALETTE["floor"],
                    "wall": accent,
                    "ceiling": PALETTE["ceiling"],
                },
            }
        )
        handling.append(
            {
                "id": module["id"],
                "status": record["status"],
                "reason": record["reason"],
                "handling": "portal_only_level1_vault",
                "vault_room_id": vault_id,
                "socket_declared": False,
            }
        )
    return rooms, handling


def build_edges(seed: int, rooms: list[dict]) -> tuple[list[dict], list[str]]:
    cell_rooms = {
        tuple(room["cell"]): room for room in rooms if room["kind"] == "catalogue_shell"
    }
    measured_by_attach = {}
    for room in rooms:
        if room["kind"] == "measured_voxel":
            for bay in MEASURED_BAYS.values():
                if bay["module_id"] == room["module_id"]:
                    measured_by_attach[tuple(bay["attach_cell"])] = (
                        room,
                        bay["attach_side"],
                    )
    edges = []
    for row in range(GRID_ROWS):
        for col in range(GRID_COLS):
            room = cell_rooms[(col, row)]
            sides = set(room["sockets"])
            for side in ("east", "south"):
                if side not in sides:
                    continue
                dc, dr = SIDE_VECTOR[side]
                nc, nr = col + dc, row + dr
                if side == "south" and row == GRID_ROWS - 1:
                    if (col, row) not in measured_by_attach:
                        continue
                    other_room, other_side = measured_by_attach[(col, row)]
                    other_id = other_room["id"]
                else:
                    other_room = cell_rooms.get((nc, nr))
                    if other_room is None:
                        continue
                    other_side = OPPOSITE[side]
                    if other_side not in other_room["sockets"]:
                        raise RuntimeError(
                            f"socket mismatch between {room['id']} and {other_room['id']}"
                        )
                    other_id = other_room["id"]
                center_x, center_z = doorway_center(col, row, side)
                axis = "x" if side in ("north", "south") else "z"
                edge_id = f"edge_{len(edges):02d}"
                edges.append(
                    {
                        "id": edge_id,
                        "a_room": room["id"],
                        "a_side": side,
                        "b_room": other_id,
                        "b_side": other_side,
                        "doorway_center_plan": [center_x, 0.0, center_z],
                        "axis": axis,
                        "width_m": DOORWAY_WIDTH_M,
                        "height_m": DOORWAY_HEIGHT_M,
                    }
                )
    return edges, []


def doorway_center(col: int, row: int, side: str) -> tuple[float, float]:
    if side == "north":
        return col * CELL_M + CELL_M / 2.0, row * CELL_M
    if side == "south":
        return col * CELL_M + CELL_M / 2.0, (row + 1) * CELL_M
    if side == "west":
        return col * CELL_M, row * CELL_M + CELL_M / 2.0
    return (col + 1) * CELL_M, row * CELL_M + CELL_M / 2.0


def add_doors(seed: int, edges: list[dict], room_count: int) -> list[dict]:
    door_count = min(8, max(4, len(edges) // 3))
    ordered = sorted(
        edges, key=lambda edge: seeded_digest(seed, f"door_pick:{edge['id']}")
    )[:door_count]
    doors = []
    for index, edge in enumerate(sorted(ordered, key=lambda edge: edge["id"])):
        door = {
            "id": f"door_{index}",
            "edge_id": edge["id"],
            "center_plan": edge["doorway_center_plan"],
            "axis": edge["axis"],
            "width_m": edge["width_m"],
            "height_m": edge["height_m"],
            "style": "a" if index % 2 == 0 else "b",
            "open_direction": 1 if index % 2 == 0 else -1,
        }
        edge["door"] = door["id"]
        doors.append(door)
    return doors


def shell_palette_for_fit(module_id: str, seed: int) -> dict:
    return {
        "floor": PALETTE["floor"],
        "wall": PALETTE["wall"],
        "ceiling": PALETTE["ceiling"],
    }


def view_position_plan(room: dict, local_m: list[float]) -> list[float]:
    origin = room["origin_plan_m"]
    offset = room["offset_nodes"]
    return [
        round(origin[0] + offset[0] + local_m[0], 4),
        round(local_m[1], 4),
        round(origin[2] + offset[2] + local_m[2], 4),
    ]


def build_playable(
    seed: int, rooms: list[dict], edges: list[dict], doors: list[dict], scenes: dict
) -> dict:
    by_id = {room["id"]: room for room in rooms}
    measured = {
        key: next(
            room
            for room in rooms
            if room["kind"] == "measured_voxel"
            and room["module_id"] == bay["module_id"]
        )
        for key, bay in MEASURED_BAYS.items()
    }
    # Spawn inside the measured Cathedral at its #410 spawn pose.
    cathedral_scene = scenes["cathedral"]
    spawn_view = next(
        v for v in cathedral_scene["views"] if v["id"] == "spawn_up_corridor"
    )
    spawn_pos = view_position_plan(measured["cathedral"], spawn_view["camera_m"])
    spawn_pos[1] = 0.02
    spawn_target = view_position_plan(measured["cathedral"], spawn_view["target_m"])
    spawn_target[1] = spawn_view["target_m"][1]

    # Catalogue shell room view: choose a leaf cell room on level 0.
    leaf_rooms = sorted(
        [room for room in rooms if room.get("socket_shape") == "leaf"],
        key=lambda room: room["id"],
    )
    first_leaf = leaf_rooms[0]
    second_leaf = leaf_rooms[1]
    third_leaf = leaf_rooms[2]

    # Pads (each 2x2 nodes).  Helper to express pad center in plan metres.
    pads = []
    pad_by_id = {}

    def add_pad(
        pad_id: str,
        kind: str,
        level: int,
        center_xz: list[float],
        exit_xz: list[float],
        room_id: str,
        node_origin: list[int] | None = None,
        node_size: list[int] | None = None,
        **extra,
    ) -> dict:
        pad_size = node_size or [2, 2]
        if node_origin is None:
            # 2x2 node pad centred on (cx, cz): nodes R=cx,cx+1 span
            # plan [cx-1, cx+1].
            node_origin = [round(center_xz[0]), round(center_xz[1])]
            center_plan = [float(node_origin[0]), float(node_origin[1])]
        else:
            center_plan = [
                node_origin[0] + (pad_size[0] - 2) / 2.0,
                node_origin[1] + (pad_size[1] - 2) / 2.0,
            ]
        pad = {
            "id": pad_id,
            "kind": kind,
            "level": level,
            "center_plan_m": [round(center_plan[0], 3), round(center_plan[1], 3)],
            "exit_plan_m": [round(exit_xz[0], 3), round(exit_xz[1], 3)],
            "node_origin": [int(node_origin[0]), int(node_origin[1])],
            "node_size": [int(pad_size[0]), int(pad_size[1])],
            "room_id": room_id,
            **extra,
        }
        pads.append(pad)
        pad_by_id[pad_id] = pad
        return pad

    # Gallery shell plan.
    gallery_x0, _, gallery_z0 = LEVEL1_GALLERY["origin_plan_m"]
    gallery_w = LEVEL1_GALLERY["width_m"]
    gallery_l = LEVEL1_GALLERY["length_m"]
    gallery_center_x = gallery_x0 + gallery_w / 2.0
    gallery_room = {
        "id": "level1_gallery#0",
        "kind": "gallery",
        "level": 1,
        "module_id": None,
        "origin_plan_m": [gallery_x0, 0.0, gallery_z0],
        "rect_plan_m": [
            gallery_x0,
            gallery_z0,
            gallery_x0 + gallery_w,
            gallery_z0 + gallery_l,
        ],
        "palette": {
            "floor": PALETTE["gallery_floor"],
            "wall": PALETTE["gallery_wall"],
            "ceiling": PALETTE["ceiling"],
        },
    }
    rooms.append(gallery_room)

    # Level 1 vault rooms already in rooms; attach pads at their footprint centre.
    exhibit_pad_ids = []
    for index, room in enumerate(
        sorted(
            [r for r in rooms if r["kind"] == "catalogue_vault"],
            key=lambda r: r["id"],
        )
    ):
        x0, z0, x1, z1 = room["footprint_plan_m"]
        cx, cz = round((x0 + x1) / 2.0), round((z0 + z1) / 2.0)
        # Place exit 1.6 m north of centre inside the vault.
        vault_pad_id = f"pad_vault_{index}"
        gallery_pad_id = f"pad_gallery_{index}"
        add_pad(
            vault_pad_id,
            "pair",
            level=1,
            center_xz=[cx, cz],
            exit_xz=[cx, cz - 1.8],
            room_id=room["id"],
            linked_pad=gallery_pad_id,
        )
        gz = 11.0 + index * 7.0
        add_pad(
            gallery_pad_id,
            "pair",
            level=1,
            center_xz=[gallery_center_x, gz],
            exit_xz=[gallery_center_x, gz - 1.8],
            room_id="level1_gallery#0",
            linked_pad=vault_pad_id,
        )
        exhibit_pad_ids.append((gallery_pad_id, vault_pad_id, room["id"]))

    # Level transition pad in a level-0 leaf room <-> gallery entry pad.
    entry_leaf = second_leaf
    ex, _, ez = entry_leaf["origin_plan_m"]
    leaf_pad_x = round(ex + CELL_M / 2.0)
    leaf_pad_z = round(ez + CELL_M / 2.0)
    add_pad(
        "pad_level0_next",
        "next",
        level=0,
        center_xz=[leaf_pad_x, leaf_pad_z],
        exit_xz=[leaf_pad_x + 0.0, leaf_pad_z - 2.0],
        room_id=entry_leaf["id"],
        linked_pad="pad_level1_entry",
    )
    add_pad(
        "pad_level1_entry",
        "next",
        level=1,
        center_xz=[gallery_center_x, 3.0],
        exit_xz=[gallery_center_x, 4.6],
        room_id="level1_gallery#0",
        linked_pad="pad_level0_next",
    )

    # Same-level pair between the measured Cathedral and Hall pads.
    cathedral_pad_nodes, cathedral_pad_size, cathedral_pad_xz = measured_room_pad(
        cathedral_scene,
        MEASURED_BAYS["cathedral"],
        MEASURED_BAYS["cathedral"]["pad_probe_local_m"],
    )
    hall_pad_nodes, hall_pad_size, hall_pad_xz = measured_room_pad(
        scenes["hall_v2"],
        MEASURED_BAYS["hall_v2"],
        MEASURED_BAYS["hall_v2"]["pad_probe_local_m"],
    )
    add_pad(
        "pad_cathedral_pair",
        "pair",
        level=0,
        center_xz=cathedral_pad_xz,
        exit_xz=[cathedral_pad_xz[0] + 0.6, cathedral_pad_xz[1] - 1.6],
        room_id=measured["cathedral"]["id"],
        linked_pad="pad_hall_pair",
        node_origin=cathedral_pad_nodes,
        node_size=cathedral_pad_size,
    )
    add_pad(
        "pad_hall_pair",
        "pair",
        level=0,
        center_xz=hall_pad_xz,
        exit_xz=[hall_pad_xz[0] - 1.4, hall_pad_xz[1] - 1.6],
        room_id=measured["hall_v2"]["id"],
        linked_pad="pad_cathedral_pair",
        node_origin=hall_pad_nodes,
        node_size=hall_pad_size,
    )

    # Random-level portal pad in the third leaf room, deterministic destination list.
    random_leaf = third_leaf
    rx0, _, rz0 = random_leaf["origin_plan_m"]
    random_pad_x = round(rx0 + CELL_M / 2.0)
    random_pad_z = round(rz0 + CELL_M / 2.0)
    random_destinations = [
        "pad_level1_entry",
        "pad_cathedral_pair",
        "pad_hall_pair",
        "pad_vault_0",
    ]
    random_sequence = [
        random_destinations[
            int.from_bytes(seeded_digest(seed, f"random_portal:{i}")[:4], "big")
            % len(random_destinations)
        ]
        for i in range(16)
    ]
    add_pad(
        "pad_level0_random",
        "random",
        level=0,
        center_xz=[random_pad_x, random_pad_z],
        exit_xz=[random_pad_x + 0.0, random_pad_z - 2.0],
        room_id=random_leaf["id"],
        destinations=random_destinations,
    )

    # Views: measured rooms, a closed/open animated door pair, gallery, vault.
    hall_scene = scenes["hall_v2"]
    hall_view = next(v for v in hall_scene["views"] if v["id"] == "spawn_up_hall")
    hall_pos = view_position_plan(measured["hall_v2"], hall_view["camera_m"])
    hall_target = view_position_plan(measured["hall_v2"], hall_view["target_m"])

    # Door view: pick first door whose edge touches a catalogue shell cell.
    door_view = None
    for door in doors:
        edge = next(e for e in edges if e["id"] == door["edge_id"])
        room_a = by_id[edge["a_room"]]
        if room_a["kind"] != "catalogue_shell":
            continue
        cx, _, cz = door["center_plan"]
        # Stand 5m back from the door inside one of the two cells.
        axis = door["axis"]
        if axis == "x":
            pos = [cx, 0.02, cz - 5.0]
            target = [cx, 1.4, cz]
        else:
            pos = [cx - 5.0, 0.02, cz]
            target = [cx, 1.4, cz]
        # Ensure the position stays inside the cell grid bounds.
        pos[0] = min(max(pos[0], 0.8), GRID_COLS * CELL_M - 0.8)
        pos[2] = min(max(pos[2], 0.8), GRID_ROWS * CELL_M - 0.8)
        door_view = {
            "id": "door_closed",
            "door_id": door["id"],
            "far_position_plan": pos,
            "near_position_plan": [cx, 0.02, cz - 1.6]
            if axis == "x"
            else [cx - 1.6, 0.02, cz],
            "target_plan": target,
        }
        break
    if door_view is None:
        raise RuntimeError("no catalogue cell door found for tour view")

    grid_view_room = first_leaf
    gx0, _, gz0 = grid_view_room["origin_plan_m"]
    # stand near a corner of the cell looking diagonally across it
    grid_view = {
        "id": "maze_room",
        "position_plan": [gx0 + 4.0, 0.02, gz0 + 4.0],
        "target_plan": [gx0 + 16.0, 1.5, gz0 + 16.0],
    }

    views = [
        {
            "id": "cathedral_spawn",
            "position_plan": spawn_pos,
            "target_plan": spawn_target,
        },
        door_view,
        {"id": "hall_v2", "position_plan": hall_pos, "target_plan": hall_target},
        grid_view,
        {
            "id": "level1_gallery",
            "position_plan": [gallery_center_x, 0.02, 5.0],
            "target_plan": [gallery_center_x, 1.4, 30.0],
        },
        {
            "id": "level1_vault",
            "position_plan": pad_by_id[exhibit_pad_ids[0][1]]["center_plan_m"] + [0.02]
            if False
            else [
                pad_by_id[exhibit_pad_ids[0][1]]["center_plan_m"][0],
                0.02,
                pad_by_id[exhibit_pad_ids[0][1]]["center_plan_m"][1] - 2.4,
            ],
            "target_plan": [
                pad_by_id[exhibit_pad_ids[0][1]]["center_plan_m"][0],
                1.4,
                pad_by_id[exhibit_pad_ids[0][1]]["center_plan_m"][1] + 4.0,
            ],
        },
    ]

    # Level metadata.
    levels = [
        {
            "index": 0,
            "id": "level0_main",
            "label": "Level 0 - catalogue cell maze + measured rooms",
            "anchor_plan_m": [0.0, 0.0, 0.0],
        },
        {
            "index": 1,
            "id": "level1_annex",
            "label": "Level 1 - portal annex (missing-socket vaults)",
            "anchor_plan_m": [100.0, 0.0, 0.0],
        },
    ]

    return {
        "spawn": {
            "level": 0,
            "position_plan": [round(v, 3) for v in spawn_pos],
            "look_target_plan": [round(v, 3) for v in spawn_target],
        },
        "levels": levels,
        "pads": pads,
        "random_sequence": random_sequence,
        "views": views,
        "portal_pairs": [
            {
                "id": "cathedral_hall_pair",
                "kind": "pair",
                "a": "pad_cathedral_pair",
                "b": "pad_hall_pair",
            },
            {
                "id": "level0_level1_next",
                "kind": "next",
                "a": "pad_level0_next",
                "b": "pad_level1_entry",
            },
        ]
        + [
            {
                "id": f"gallery_vault_{index}",
                "kind": "pair",
                "a": gallery_id,
                "b": vault_id,
            }
            for index, (gallery_id, vault_id, _room_id) in enumerate(exhibit_pad_ids)
        ],
        "random_pad": "pad_level0_random",
    }


def generate_plan(
    catalog_path: Path,
    measured_mods_dir: Path,
    seed: int,
) -> dict:
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    classification = build_catalog_classification(catalog)
    tiling = find_mask_tiling(seed)
    rooms = assign_rooms(seed, classification, tiling)

    scenes = {}
    for key, bay in MEASURED_BAYS.items():
        scene_path = measured_mods_dir / bay["module_id"] / "scene.json"
        if not scene_path.exists():
            raise FileNotFoundError(
                f"missing #410 measured scene {scene_path}; run the #410 pipeline first"
            )
        scenes[key] = json.loads(scene_path.read_text(encoding="utf-8"))
        room, _private = measured_room_record(key, bay, scenes[key])
        rooms.append(room)

    vaults, missing_handling = vault_rooms(seed, classification)
    rooms.extend(vaults)

    edges, edge_warnings = build_edges(seed, rooms)
    doors = add_doors(seed, edges, len(rooms))
    playable = build_playable(seed, rooms, edges, doors, scenes)

    overflow_handling = []
    fit_handling = []
    for module, record in classification["modules"]:
        if record["status"] == "fit":
            fit_handling.append(
                {
                    "id": module["id"],
                    "status": "fit",
                    "outward_sides": record["outward_sides"],
                    "socket_ids": record.get("socket_ids", []),
                    "handling": "socket_connected_grid_or_cell_shell",
                }
            )
        elif record["status"] == "overflow":
            overflow_handling.append(
                {
                    "id": module["id"],
                    "status": "overflow",
                    "reason": record["reason"],
                    "footprint_span_m": record.get("footprint_span_m"),
                    "handling": "not_placed_overflow_20m_cell",
                }
            )

    catalogue = {
        "counts": classification["counts"],
        "modules": [
            {
                "id": module["id"],
                "status": record["status"],
                "reason": record.get("reason"),
                "eligibility": record["eligibility"],
                "footprint_span_m": record.get("footprint_span_m"),
                "outward_sides": record["outward_sides"],
                "socket_ids": record.get("socket_ids", []),
            }
            for module, record in classification["modules"]
        ],
    }

    measured_room_count = sum(1 for room in rooms if room["kind"] == "measured_voxel")
    shell_room_count = sum(1 for room in rooms if room["kind"] == "catalogue_shell")
    vault_room_count = sum(1 for room in rooms if room["kind"] == "catalogue_vault")
    plan = {
        "schema": "luanti-maze-plan/1",
        "issue": 412,
        "seed": seed,
        "lattice_m": LATTICE_M,
        "cell_size_m": CELL_M,
        "grid": [GRID_COLS, GRID_ROWS],
        "source_catalog": str(catalog_path.relative_to(REPO_ROOT)),
        "source_catalog_sha256": sha256_file(catalog_path),
        "source_catalog_version": catalog.get("catalog_version"),
        "catalog_registration_accepted": catalog.get("registration_accepted"),
        "catalog_scale_calibrated": catalog.get("scale_calibrated"),
        "selection_rule": "sha256(seed:key) deterministic ordering + backtracking socket tiling",
        "catalogue_bridge": catalogue,
        "socket_handling": {
            "fit": fit_handling,
            "missing_socket": missing_handling,
            "overflow": overflow_handling,
            "notes": [
                "7 missing-socket modules fit a 20 m cell but declare no socket; they are placed in Level 1 portal-only vaults reachable only through paired portal pads.",
                "3 overflow modules do not fit a 20 m cell or have a socket off the footprint edge; they are not rescaled (scale_calibrated=false) and not placed in the maze.",
                "Measured Cathedral and Hall v2 are larger than the catalogue fits; they occupy dedicated bays attached to the 4x4 grid south edge.",
            ],
        },
        "rooms": rooms,
        "edges": edges,
        "doors": doors,
        "edge_warnings": edge_warnings,
        **playable,
        "view_manifest": [view["id"] for view in playable["views"]],
        "counts": {
            "cells_measured": 1 + 1,  # cathedral cell + hall 2-cell bay counted below
            "rooms_measured": measured_room_count,
            "rooms_catalogue_fit_shells": shell_room_count,
            "rooms_catalogue_missing_socket_vaults": vault_room_count,
            "rooms_total_excluding_gallery": measured_room_count
            + shell_room_count
            + vault_room_count,
            "rooms_gallery": 1,
            "edges": len(edges),
            "doors": len(doors),
            "portal_pads": len(playable["pads"]),
            "missing_socket_modules": len(missing_handling),
            "overflow_modules": len(overflow_handling),
            "fit_modules": len(fit_handling),
        },
        "tiling_masks": tiling,
    }
    return plan


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=CATALOG_PATH)
    parser.add_argument(
        "--measured-mods",
        type=Path,
        default=Path("/mnt/sharedOs/backrooms-track-a-runtime/luanti/mods"),
    )
    parser.add_argument("--seed", type=int, default=412)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    started = time.perf_counter()
    plan = generate_plan(args.catalog, args.measured_mods, args.seed)
    generation_ms = round((time.perf_counter() - started) * 1000.0, 3)
    encoded = json.dumps(plan, indent=2, sort_keys=True) + "\n"
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(encoded, encoding="utf-8")
    plan_sha = hashlib.sha256(encoded.encode("utf-8")).hexdigest()
    summary = {
        "out": str(args.out),
        "bytes": len(encoded),
        "sha256": plan_sha,
        "seed": args.seed,
        "counts": plan["counts"],
        "catalogue_counts": plan["catalogue_bridge"]["counts"],
        "generation_ms": generation_ms,
    }
    print(json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
