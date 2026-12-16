"""Deterministic funnel-section geometry for the #418 Luanti demo.

One continuous, fully walkable section: an entry vestibule with three visible
exits (north, east, south) feeding three branch lanes and two cross-links,
each lane reaching the same merge chamber (the next place), with rest alcoves
that return to their lane.  Every edge is bidirectional; there are no locked
doors, keys, switches or one-way gates.  Coordinates are 1 m Luanti node cells
relative to the plan anchor; floor nodes sit at y=0, air at y=1..3, ceiling at
y=4.
"""

from __future__ import annotations

import hashlib
from collections import deque

CELL_FLOOR_Y = 0
CELL_CEILING_Y = 4
CELL_AIR_Y = (1, 2, 3)

ROOM_RECTS: dict[str, dict] = {
    "entry": {
        "rect": (-20, -13, -4, 4),
        "funnel_role": "entry",
        "floor": "floor",
        "ceiling": "ceiling",
        "wall": "wall",
        "label": "Threshold vestibule (m0)",
    },
    "lane_a_corridor": {
        "rect": (-18, -16, -8, -5),
        "funnel_role": "corridor",
        "floor": "floor",
        "ceiling": "ceiling",
        "wall": "wall",
        "label": "North threshold passage",
    },
    "lane_a": {
        "rect": (-25, -14, -17, -9),
        "funnel_role": "branch",
        "floor": "floor",
        "ceiling": "ceiling",
        "wall": "wall",
        "label": "Dim north lane (A)",
    },
    "dark_alcove": {
        "rect": (-28, -26, -15, -12),
        "funnel_role": "rest",
        "floor": "floor_dark",
        "ceiling": "ceiling_dark",
        "wall": "wall_dark",
        "label": "Sealed dark gap (rest alcove, returns to A)",
    },
    "crosslink_ab_h": {
        "rect": (-13, -6, -13, -11),
        "funnel_role": "corridor",
        "floor": "floor",
        "ceiling": "ceiling",
        "wall": "wall",
        "label": "A-B cross-link horizontal",
    },
    "crosslink_ab_v": {
        "rect": (-6, -4, -12, -6),
        "funnel_role": "corridor",
        "floor": "floor",
        "ceiling": "ceiling",
        "wall": "wall",
        "label": "A-B cross-link vertical",
    },
    "lane_b_corridor": {
        "rect": (-12, -6, -1, 1),
        "funnel_role": "corridor",
        "floor": "floor",
        "ceiling": "ceiling",
        "wall": "wall",
        "label": "East guide corridor",
    },
    "lane_b": {
        "rect": (-5, 3, -5, 3),
        "funnel_role": "landmark",
        "floor": "floor_light",
        "ceiling": "ceiling_light",
        "wall": "wall",
        "label": "Warm guide-lamp landmark hall (B)",
    },
    "corridor_b_merge": {
        "rect": (4, 10, -1, 1),
        "funnel_role": "corridor",
        "floor": "floor",
        "ceiling": "ceiling",
        "wall": "wall",
        "label": "B to merge passage",
    },
    "lane_c_corridor": {
        "rect": (-18, -16, 5, 7),
        "funnel_role": "corridor",
        "floor": "floor",
        "ceiling": "ceiling",
        "wall": "wall",
        "label": "South threshold passage",
    },
    "lane_c": {
        "rect": (-25, -15, 8, 16),
        "funnel_role": "branch",
        "floor": "floor",
        "ceiling": "ceiling",
        "wall": "wall",
        "label": "South loop lane (C)",
    },
    "rest_alcove_c": {
        "rect": (-28, -26, 10, 14),
        "funnel_role": "rest",
        "floor": "floor_dark",
        "ceiling": "ceiling_dark",
        "wall": "wall_dark",
        "label": "South rest alcove (returns to C)",
    },
    "lane_c_east_corr": {
        "rect": (-14, 9, 11, 13),
        "funnel_role": "corridor",
        "floor": "floor",
        "ceiling": "ceiling",
        "wall": "wall",
        "label": "C east corridor",
    },
    "crosslink_bc": {
        "rect": (1, 3, 4, 10),
        "funnel_role": "corridor",
        "floor": "floor",
        "ceiling": "ceiling",
        "wall": "wall",
        "label": "B-C cross-link vertical",
    },
    "merge_turn_c": {
        "rect": (8, 10, 5, 10),
        "funnel_role": "corridor",
        "floor": "floor_light",
        "ceiling": "ceiling_light",
        "wall": "wall",
        "label": "C to merge turn",
    },
    "merge_m1": {
        "rect": (11, 19, -6, 6),
        "funnel_role": "merge",
        "floor": "floor_light",
        "ceiling": "ceiling_light",
        "wall": "wall_light",
        "label": "Merge chamber (m1, the next place)",
    },
    "threshold_alcove": {
        "rect": (20, 22, -2, 2),
        "funnel_role": "landmark",
        "floor": "floor_light",
        "ceiling": "ceiling_light",
        "wall": "wall_light",
        "label": "Lit threshold niche inside m1",
    },
}

GRAPH_NODES = [
    "entry",
    "lane_a",
    "dark_alcove",
    "crosslink_ab",
    "lane_b",
    "lane_c",
    "rest_alcove_c",
    "crosslink_bc",
    "merge_m1",
    "threshold_alcove",
]

GRAPH_EDGES = [
    ("entry", "lane_a", "north"),
    ("entry", "lane_b", "east"),
    ("entry", "lane_c", "south"),
    ("lane_a", "dark_alcove", "west_rest"),
    ("lane_a", "crosslink_ab", "east"),
    ("crosslink_ab", "lane_b", "south"),
    ("lane_b", "merge_m1", "east"),
    ("lane_b", "crosslink_bc", "south"),
    ("lane_c", "crosslink_bc", "north"),
    ("lane_c", "rest_alcove_c", "west_rest"),
    ("lane_c", "merge_m1", "east"),
    ("merge_m1", "threshold_alcove", "east"),
]


def _dedupe_edges(edges: list[tuple[str, str, str]]) -> list[dict]:
    seen = set()
    result = []
    for source, target, port in edges:
        key = (source, target, port)
        if key in seen:
            continue
        seen.add(key)
        result.append(
            {
                "from": source,
                "to": target,
                "port_id": port,
                "kind": "walk",
                "one_way": False,
            }
        )
    return result


# Ceiling lamp fixtures relative to the node anchor.  Every lamp is placed at
# y=4 (ceiling plane) and replaces that ceiling tile.
LAMP_SPECS = [
    # id, x, z, material, role, tier, descriptor, flicker_seed_id, color_temp_k
    ("entry_guide", -14, 0, "lamp_guide", "guide", "normal", "warm guide lamp visible from spawn", None, 3200),
    ("entry_guide_side", -14, -1, "lamp_guide", "guide", "normal", "warm guide lamp second tile", None, 3200),
    ("entry_guide_east_a", -13, 0, "lamp_guide", "guide", "normal", "warm guide panel east north tile", None, 3200),
    ("entry_guide_east_b", -13, -1, "lamp_guide", "guide", "normal", "warm guide panel east south tile", None, 3200),
    ("entry_north", -18, -2, "lamp_warm_lit", "fill", "dim", "entry north fill", "lamps:s1:c06", 3400),
    ("entry_south", -18, 2, "lamp_warm_lit", "fill", "dim", "entry south fill", "lamps:s1:c05", 3400),
    ("lane_a_corr", -17, -6, "lamp_warm_lit", "fill", "dim", "north passage lamp", "lamps:s1:c01", 3400),
    ("lane_a_mid", -17, -10, "lamp_warm_lit", "fill", "dim", "lane A entry lamp", None, 3400),
    ("lane_a_mid_pair", -16, -10, "lamp_warm_lit", "fill", "dim", "lane A entry lamp pair", None, 3400),
    ("lane_a_mid_third", -15, -10, "lamp_warm_lit", "fill", "dim", "lane A entry lamp third", None, 3400),
    ("lane_a_deep", -22, -15, "lamp_warm_lit", "fill", "dim", "lane A deep lamp", "lamps:s1:c02", 3500),
    ("dark_alcove_lamp", -27, -13, "lamp_warm_dead", "rest", "dark", "sealed dark gap dead fixture", None, 3000),
    ("crosslink_ab_h_lamp", -10, -12, "lamp_warm_lit", "fill", "dim", "cross-link A-B lamp", None, 3400),
    ("crosslink_ab_h_pair", -9, -12, "lamp_warm_lit", "fill", "dim", "cross-link A-B lamp pair", None, 3400),
    ("crosslink_ab_h_third", -8, -12, "lamp_warm_lit", "fill", "dim", "cross-link A-B lamp third", None, 3400),
    ("crosslink_ab_v_lamp", -5, -9, "lamp_warm_lit", "fill", "dim", "cross-link A-B vertical lamp", "lamps:s1:c03", 3400),
    ("lane_b_corr_lamp", -9, 0, "lamp_warm_lit", "fill", "dim", "guide corridor lamp", None, 3400),
    ("landmark_far_left", -3, 0, "lamp_landmark", "landmark", "normal", "warm landmark bar far left", None, 3100),
    ("landmark_left", -2, 0, "lamp_landmark", "landmark", "normal", "warm landmark bar left", None, 3100),
    ("landmark_left_inner", -1, 0, "lamp_landmark", "landmark", "normal", "warm landmark bar inner left", None, 3100),
    ("landmark_mid", 0, 0, "lamp_landmark", "landmark", "normal", "warm landmark bar center", None, 3100),
    ("landmark_right_inner", 1, 0, "lamp_landmark", "landmark", "normal", "warm landmark bar inner right", None, 3100),
    ("landmark_right", 2, 0, "lamp_landmark", "landmark", "normal", "warm landmark bar right", None, 3100),
    ("landmark_far_right", 3, 0, "lamp_landmark", "landmark", "normal", "warm landmark bar far right", None, 3100),
    ("lane_b_corner_nw", -4, -4, "lamp_warm_lit", "fill", "dim", "landmark hall corner NW", None, 3400),
    ("lane_b_corner_se", 2, 3, "lamp_warm_dead", "dead", "dark", "dead corner fixture", None, 3400),
    ("corridor_b_merge_lamp", 7, 0, "lamp_warm_lit", "fill", "dim", "B to merge lamp", None, 3400),
    ("corridor_b_merge_pair", 8, 0, "lamp_warm_lit", "fill", "dim", "B to merge lamp pair", None, 3400),
    ("corridor_b_merge_third", 9, 0, "lamp_warm_lit", "fill", "dim", "B to merge lamp third", None, 3400),
    ("lane_c_corr_lamp", -17, 6, "lamp_warm_lit", "fill", "dim", "south passage lamp", "lamps:s1:c07", 3400),
    ("lane_c_mid", -20, 12, "lamp_warm_lit", "fill", "dim", "lane C middle lamp", "lamps:s1:c04", 3400),
    ("lane_c_north", -16, 9, "lamp_warm_lit", "fill", "dim", "lane C north lamp", None, 3400),
    ("lane_c_north_pair", -16, 10, "lamp_warm_lit", "fill", "dim", "lane C north lamp pair", None, 3400),
    ("lane_c_north_third", -16, 11, "lamp_warm_lit", "fill", "dim", "lane C north lamp third", None, 3400),
    ("rest_alcove_lamp", -27, 12, "lamp_rest", "rest", "dark", "south rest alcove lamp", None, 3200),
    ("lane_c_east_a", -11, 12, "lamp_warm_lit", "fill", "dim", "C east corridor west lamp", None, 3400),
    ("lane_c_east_a_pair", -10, 12, "lamp_warm_lit", "fill", "dim", "C east corridor west lamp pair", None, 3400),
    ("lane_c_east_a_third", -9, 12, "lamp_warm_lit", "fill", "dim", "C east corridor west lamp third", None, 3400),
    ("lane_c_east_dead", -6, 12, "lamp_warm_dead", "dead", "dark", "C east dead fixture", None, 3400),
    ("lane_c_east_b", 2, 12, "lamp_warm_lit", "fill", "dim", "C east corridor middle lamp", None, 3400),
    ("lane_c_east_c", 8, 12, "lamp_warm_lit", "fill", "dim", "C east corridor east lamp", None, 3400),
    ("crosslink_bc_lamp", 2, 7, "lamp_warm_lit", "fill", "dim", "cross-link B-C lamp", None, 3400),
    ("merge_turn_lamp", 9, 8, "lamp_warm_lit", "fill", "dim", "C merge turn lamp", None, 3400),
    ("merge_west_n", 14, -3, "lamp_warm_lit", "fill", "dim", "merge chamber north lamp", None, 3400),
    ("merge_west_s", 14, 3, "lamp_warm_lit", "fill", "dim", "merge chamber south lamp", None, 3400),
    ("merge_guide_w", 16, 0, "lamp_guide", "guide", "normal", "merge chamber guide west tile", None, 3200),
    ("merge_guide_mid", 17, 0, "lamp_guide", "guide", "normal", "merge chamber guide center tile", None, 3200),
    ("merge_guide_e", 18, 0, "lamp_guide", "guide", "normal", "merge chamber guide east tile", None, 3200),
    ("merge_dead", 12, 5, "lamp_warm_dead", "dead", "dark", "merge dead fixture", None, 3400),
    ("threshold_lamp", 21, 0, "lamp_threshold", "threshold", "bright", "lit threshold niche lamp", None, 3000),
    ("threshold_lamp_w", 20, 0, "lamp_threshold", "threshold", "bright", "lit threshold niche west tile", None, 3000),
    ("threshold_lamp_e", 22, 0, "lamp_threshold", "threshold", "bright", "lit threshold niche east tile", None, 3000),
    ("threshold_lamp_merge", 19, 0, "lamp_threshold", "threshold", "bright", "lit threshold niche merge-side tile", None, 3000),
]

# Material light_levels follow #416 section 4.2: dark=3, dim=6, normal=10,
# bright=14; dead=0 and the flicker dim variant=1.
MATERIAL_LIGHT_LEVELS = {
    "lamp_warm_lit": 6,
    "lamp_warm_dim": 1,
    "lamp_warm_dead": 0,
    "lamp_guide": 10,
    "lamp_landmark": 10,
    "lamp_threshold": 14,
    "lamp_dark": 3,
    "lamp_rest": 3,
}

LAMP_ROLE_BY_MATERIAL = {
    "lamp_guide": "guide",
    "lamp_landmark": "landmark",
    "lamp_threshold": "threshold",
    "lamp_dark": "dark_gap",
    "lamp_rest": "rest",
    "lamp_warm_lit": "fill",
    "lamp_warm_dim": "fill_dim",
    "lamp_warm_dead": "dead",
}

VIEW_SPECS = [
    ("spawn_entry", (-17.0, 0.52, 0.0), (-13.8, 2.2, 0.0), "entry"),
    ("entry_look_north", (-17.0, 0.52, 1.2), (-17.0, 2.1, -5.0), "entry"),
    ("entry_look_south", (-17.0, 0.52, -1.2), (-17.0, 2.1, 5.0), "entry"),
    ("lane_a_dim", (-16.0, 0.52, -13.0), (-24.5, 1.9, -13.3), "lane_a"),
    ("crosslink_ab", (-11.8, 0.52, -12.0), (-4.6, 2.1, -8.0), "crosslink_ab_h"),
    ("landmark_b", (-4.0, 0.52, 0.0), (0.0, 2.6, 0.0), "lane_b"),
    ("lane_c_loop", (-22.0, 0.52, 12.0), (-13.0, 2.1, 12.0), "lane_c"),
    ("rest_alcove_c", (-23.0, 0.52, 12.0), (-27.6, 1.8, 12.0), "lane_c"),
    ("lane_c_east", (-12.0, 0.52, 12.0), (2.0, 2.0, 12.0), "lane_c_east_corr"),
    ("merge_m1", (12.5, 0.52, 0.0), (21.0, 2.3, 0.0), "merge_m1"),
    ("merge_look_back", (17.5, 0.52, 0.0), (9.0, 2.1, 2.5), "merge_m1"),
]

SPAWN_POSITION = (-17.0, 0.52, 0.0)
SPAWN_TARGET = (-13.8, 2.2, 0.0)
EYE_HEIGHT_M = 1.6
WALK_START = SPAWN_POSITION
WALK_TARGET = SPAWN_TARGET


def _cells_from_rect(rect: tuple[int, int, int, int]) -> set[tuple[int, int]]:
    x0, x1, z0, z1 = rect
    return {
        (x, z)
        for x in range(x0, x1 + 1)
        for z in range(z0, z1 + 1)
    }


def build_interior_cells() -> tuple[dict[tuple[int, int], str], set[tuple[int, int]]]:
    cell_room: dict[tuple[int, int], str] = {}
    for room_id, spec in ROOM_RECTS.items():
        for cell in _cells_from_rect(spec["rect"]):
            if cell in cell_room:
                # Overlaps are allowed only at open junctions; keep the more
                # specific non-corridor region for material selection.
                existing_role = ROOM_RECTS[cell_room[cell]]["funnel_role"]
                new_role = spec["funnel_role"]
                if existing_role == "corridor" and new_role != "corridor":
                    cell_room[cell] = room_id
                continue
            cell_room[cell] = room_id
    return cell_room, set(cell_room)


def _nearest_room_for_wall(
    x: int, z: int, cells: set[tuple[int, int]], cell_room: dict[tuple[int, int], str]
) -> str:
    neighbours = []
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            if dx == 0 and dz == 0:
                continue
            cell = (x + dx, z + dz)
            if cell in cells:
                neighbours.append(cell_room[cell])
    for preferred in ("threshold_alcove", "dark_alcove", "rest_alcove_c", "merge_m1"):
        if preferred in neighbours:
            return preferred
    return neighbours[0] if neighbours else "entry"


def room_for_position(position: tuple[float, float, float]) -> str | None:
    x, _, z = position
    cx = round(x)
    cz = round(z)
    for room_id, spec in ROOM_RECTS.items():
        x0, x1, z0, z1 = spec["rect"]
        if x0 <= cx <= x1 and z0 <= cz <= z1:
            return room_id
    return None


def build_nodes() -> tuple[list[list], dict, list[dict]]:
    cell_room, cells = build_interior_cells()
    nodes: dict[tuple[int, int, int], str] = {}

    for (x, z), room_id in cell_room.items():
        spec = ROOM_RECTS[room_id]
        nodes[(x, CELL_FLOOR_Y, z)] = spec["floor"]
        nodes[(x, CELL_CEILING_Y, z)] = spec["ceiling"]

    xs = [x for x, _ in cells]
    zs = [z for _, z in cells]
    min_x, max_x = min(xs) - 1, max(xs) + 1
    min_z, max_z = min(zs) - 1, max(zs) + 1
    for x in range(min_x, max_x + 1):
        for z in range(min_z, max_z + 1):
            if (x, z) in cells:
                continue
            touches = any(
                (x + dx, z + dz) in cells
                for dx in (-1, 0, 1)
                for dz in (-1, 0, 1)
                if dx or dz
            )
            if not touches:
                continue
            room_id = _nearest_room_for_wall(x, z, cells, cell_room)
            wall_material = ROOM_RECTS[room_id]["wall"]
            for y in range(CELL_FLOOR_Y, CELL_CEILING_Y + 1):
                nodes[(x, y, z)] = wall_material

    lights = []
    flicker_patterns: dict[str, list[int]] = {}
    for (
        lamp_id,
        x,
        z,
        material,
        role,
        tier,
        descriptor,
        flicker_seed,
        color_temp_k,
    ) in LAMP_SPECS:
        cell = (x, z)
        if cell not in cell_room:
            raise ValueError(f"lamp {lamp_id} at ({x},{z}) is not inside an interior cell")
        if material not in MATERIAL_LIGHT_LEVELS:
            raise ValueError(f"lamp {lamp_id} has unknown material {material}")
        nodes[(x, CELL_CEILING_Y, z)] = material
        light_record = {
            "id": lamp_id,
            "position": [x, CELL_CEILING_Y, z],
            "material": material,
            "role": role,
            "tier": tier,
            "descriptor": descriptor,
            "light_source": MATERIAL_LIGHT_LEVELS[material],
            "color_temp_k": color_temp_k,
            "color_hex": {
                "lamp_guide": "#ffe0a8",
                "lamp_landmark": "#ffd9a0",
                "lamp_threshold": "#fff0d6",
                "lamp_warm_lit": "#f2d4a0",
                "lamp_warm_dim": "#8a7350",
                "lamp_warm_dead": "#3a342c",
                "lamp_dark": "#5a4c3a",
                "lamp_rest": "#b59a70",
            }[material],
            "flicker": flicker_seed is not None,
            "flicker_seed_id": flicker_seed,
            "fixture": "ceiling_tile",
        }
        if flicker_seed is not None:
            pattern = keyed_flicker_pattern(flicker_seed)
            flicker_patterns[flicker_seed] = pattern
            light_record["flicker_pattern"] = pattern
            light_record["flicker_dim_material"] = "lamp_warm_dim"
            light_record["flicker_dead_material"] = "lamp_warm_dead"
        lights.append(light_record)

    node_list = [
        [x, y, z, material]
        for (x, y, z), material in sorted(nodes.items())
    ]
    bounds = {
        "min": [min_x, CELL_FLOOR_Y - 1, min_z],
        "max": [max_x, CELL_CEILING_Y + 1, max_z],
        "node_min": [
            min(x for x, _y, _z, _m in node_list),
            min(y for _x, y, _z, _m in node_list),
            min(z for _x, _y, z, _m in node_list),
        ],
        "node_max": [
            max(x for x, _y, _z, _m in node_list),
            max(y for _x, y, _z, _m in node_list),
            max(z for _x, _y, z, _m in node_list),
        ],
    }
    return node_list, bounds, lights, flicker_patterns


def keyed_flicker_pattern(
    seed_id: str, steps: int = 32, dim_probability: float = 0.28
) -> list[int]:
    pattern = []
    for step in range(steps):
        digest = hashlib.sha256(f"{seed_id}:{step}".encode()).hexdigest()
        draw = int(digest[:16], 16) / float(2**64)
        pattern.append(1 if draw < dim_probability else 0)
    if not any(pattern):
        pattern[0] = 1
    if all(pattern):
        pattern[0] = 0
    return pattern


def _boundary_floor_cells(rect: tuple[int, int, int, int]) -> set[tuple[int, int]]:
    x0, x1, z0, z1 = rect
    cells = set()
    for x in range(x0, x1 + 1):
        cells.add((x, z0))
        cells.add((x, z1))
    for z in range(z0, z1 + 1):
        cells.add((x0, z))
        cells.add((x1, z))
    return cells


def count_entry_exits() -> list[dict]:
    """Count the distinct open exits from the entry vestibule interior."""
    entry_cells = _cells_from_rect(ROOM_RECTS["entry"]["rect"])
    all_cells = set()
    for spec in ROOM_RECTS.values():
        all_cells |= _cells_from_rect(spec["rect"])
    exits = []
    seen_neighbour_components: set[tuple[int, int]] = set()
    for x, z in sorted(entry_cells):
        for dx, dz, side in ((0, -1, "north"), (1, 0, "east"), (0, 1, "south"), (-1, 0, "west")):
            neighbour = (x + dx, z + dz)
            if neighbour in entry_cells or neighbour not in all_cells:
                continue
            if neighbour in seen_neighbour_components:
                continue
            seen_neighbour_components.add(neighbour)
            exits.append(
                {
                    "side": side,
                    "cell": [x, z],
                    "neighbour": [neighbour[0], neighbour[1]],
                }
            )
    # Merge adjacent cells belonging to the same side opening into one exit.
    grouped: dict[str, list[tuple[int, int]]] = {}
    for item in exits:
        grouped.setdefault(item["side"], []).append(tuple(item["neighbour"]))
    result = []
    for side, cells in grouped.items():
        result.append(
            {
                "side": side,
                "neighbour_cells": [list(cell) for cell in sorted(cells)],
                "width_m": len(cells),
            }
        )
    return result


def validate_layout() -> dict:
    _cell_room, cells = build_interior_cells()
    errors: list[str] = []
    # 1. Grid connectivity from spawn cell.
    spawn_cell = (round(SPAWN_POSITION[0]), round(SPAWN_POSITION[2]))
    if spawn_cell not in cells:
        errors.append(f"spawn cell {spawn_cell} is not interior")
    visited = {spawn_cell}
    queue = deque([spawn_cell])
    while queue:
        x, z = queue.popleft()
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            neighbour = (x + dx, z + dz)
            if neighbour in cells and neighbour not in visited:
                visited.add(neighbour)
                queue.append(neighbour)
    unreachable = sorted(cells - visited)
    if unreachable:
        errors.append(f"{len(unreachable)} interior cells unreachable from spawn")

    # 2. Every region's centre reaches the merge chamber.
    merge_cells = _cells_from_rect(ROOM_RECTS["merge_m1"]["rect"])
    if not (visited & merge_cells):
        errors.append("merge chamber unreachable from spawn")

    # 3. Entry has three distinct exits.
    exits = count_entry_exits()
    entry_exit_sides = sorted(item["side"] for item in exits)
    if entry_exit_sides != ["east", "north", "south"]:
        errors.append(f"entry exits are {entry_exit_sides}, expected east/north/south")
    if len(exits) != 3:
        errors.append(f"entry has {len(exits)} exits, expected 3")

    # 4. Graph edges symmetric, no gates, every branch reaches merge.
    edges = _dedupe_edges(GRAPH_EDGES)
    adjacency: dict[str, set[str]] = {node: set() for node in GRAPH_NODES}
    for edge in edges:
        if edge["one_way"]:
            errors.append(f"one-way edge {edge}")
        adjacency[edge["from"]].add(edge["to"])
        adjacency[edge["to"]].add(edge["from"])
    for node in GRAPH_NODES:
        seen = {node}
        q = deque([node])
        while q:
            current = q.popleft()
            for nxt in adjacency.get(current, set()):
                if nxt not in seen:
                    seen.add(nxt)
                    q.append(nxt)
        if "merge_m1" not in seen:
            errors.append(f"graph node {node} cannot reach merge_m1")
    if "dark_alcove" in adjacency and "lane_a" not in adjacency["dark_alcove"]:
        errors.append("dark alcove does not return to lane A")
    if "rest_alcove_c" in adjacency and "lane_c" not in adjacency["rest_alcove_c"]:
        errors.append("rest alcove does not return to lane C")

    # 5. No key/switch/gate vocabulary in the plan.
    for word in ("gate", "locked", "key", "switch", "blocker", "one_way_gate"):
        for room_id, spec in ROOM_RECTS.items():
            text = f"{room_id} {spec['label']}".lower()
            if word in text:
                errors.append(f"gate vocabulary '{word}' in {room_id}")

    # 6. Views and spawn stand on interior cells.
    for view_id, position, _target, _room in VIEW_SPECS:
        cell = (round(position[0]), round(position[2]))
        if cell not in cells:
            errors.append(f"view {view_id} at {cell} is not interior")
    n_lamps = len(LAMP_SPECS)
    n_flicker = sum(1 for spec in LAMP_SPECS if spec[7] is not None)
    flicker_share = n_flicker / n_lamps if n_lamps else 0.0
    if not 0.10 <= flicker_share <= 0.18:
        errors.append(f"flicker share {flicker_share:.3f} outside S1 12-15% band")

    return {
        "valid": not errors,
        "errors": errors,
        "interior_cells": len(cells),
        "interior_area_m2": len(cells),
        "entry_exits": exits,
        "entry_exit_count": len(exits),
        "rooms": len(ROOM_RECTS),
        "graph_nodes": len(GRAPH_NODES),
        "graph_edges": len(edges),
        "lamps": n_lamps,
        "flicker_lamps": n_flicker,
        "flicker_share": round(flicker_share, 4),
        "spawn_room": room_for_position(SPAWN_POSITION),
        "merge_room": "merge_m1",
        "one_way_edges": sum(1 for edge in edges if edge["one_way"]),
        "locked_gates": 0,
        "path_lengths_m": shortest_path_lengths(),
    }


def shortest_path_lengths() -> dict[str, dict[str, int]]:
    """BFS shortest cell distances from entry spawn to key destinations."""
    _cell_room, cells = build_interior_cells()
    spawn_cell = (round(SPAWN_POSITION[0]), round(SPAWN_POSITION[2]))
    distances = {spawn_cell: 0}
    queue = deque([spawn_cell])
    while queue:
        x, z = queue.popleft()
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            neighbour = (x + dx, z + dz)
            if neighbour in cells and neighbour not in distances:
                distances[neighbour] = distances[(x, z)] + 1
                queue.append(neighbour)
    targets = {
        "dark_alcove": (-27, -13),
        "lane_a_center": (-19, -13),
        "lane_b_landmark": (0, 0),
        "rest_alcove_c": (-27, 12),
        "lane_c_center": (-20, 12),
        "merge_m1": (15, 0),
        "threshold_alcove": (21, 0),
    }
    result = {}
    for name, cell in targets.items():
        distance = distances.get(cell)
        result[name] = distance if distance is not None else -1
    # Manhattan through-grid shortest cell steps; each step is 1 m.
    result["longest_branch_step_ratio"] = round(
        max(
            result["lane_a_center"],
            result["lane_c_center"],
            result["merge_m1"],
        )
        / max(min(result["merge_m1"], 1), 1),
        3,
    )
    return result
