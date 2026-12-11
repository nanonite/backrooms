#!/usr/bin/env python3
"""Deterministic float64 model of the #379-#385 loft ring grid (issue 395).

The GDScript loft builder sweeps one 25-vertex measured ring over 60 path
samples and displaces the wall vertices with the horizontal-layer field.  This
module repeats that sweep in Python at double precision so the spec generator
can declare the exact UV spans the builder will compute, and so the density
analysis can be checked without opening Godot.

It is a *model*, not the renderer: the committed GDScript remains the source of
truth, and ``test_unique_uv_layout.py`` asserts the model matches the dumped
mesh to a tight tolerance.
"""

from __future__ import annotations

import itertools
import json
import math
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
V2_ROOM = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-v2"
)

RING_VERTEX_COUNT = 25
RING_SEGMENT_COUNT = 24
FLOOR_INTERIOR_VERTICES = 3
WALL_VERTICES_PER_SIDE = 11
LEFT_WALL_LAST_VERTEX = 10
RIGHT_WALL_FIRST_VERTEX = 14
LEFT_SEGMENTS = range(10)
FLOOR_SEGMENTS = range(10, 14)
RIGHT_SEGMENTS = range(14, 24)
LEFT_COLUMNS = range(11)
RIGHT_COLUMNS = range(14, 25)
FLOOR_COLUMNS = range(10, 15)


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def smoothstep(edge_zero: float, edge_one: float, value: float) -> float:
    span = max(edge_one - edge_zero, 1e-9)
    t = min(max((value - edge_zero) / span, 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def hash_unit(x: int, y: int, seed: int) -> float:
    value = (x * 374761393 + y * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    value = (value ^ (value >> 13)) & 0xFFFFFFFF
    value = (value * 1274126177) & 0xFFFFFFFF
    value = (value ^ (value >> 16)) & 0xFFFFFFFF
    return float(value & 0xFFFF) / 65535.0


def value_noise(x: float, y: float, seed: int) -> float:
    ix = math.floor(x)
    iy = math.floor(y)
    fx = x - ix
    fy = y - iy
    sx = fx * fx * (3.0 - 2.0 * fx)
    sy = fy * fy * (3.0 - 2.0 * fy)
    top = (
        hash_unit(ix, iy, seed)
        + (hash_unit(ix + 1, iy, seed) - hash_unit(ix, iy, seed)) * sx
    )
    bottom = (
        hash_unit(ix, iy + 1, seed)
        + (hash_unit(ix + 1, iy + 1, seed) - hash_unit(ix, iy + 1, seed)) * sx
    )
    return (top + (bottom - top) * sy) * 2.0 - 1.0


def ledge_profile(base: float) -> float:
    if base < 0.70:
        return smoothstep(0.0, 0.70, base)
    if base < 0.86:
        return 1.0 - 2.0 * smoothstep(0.70, 0.86, base)
    return -1.0 + smoothstep(0.86, 1.0, base)


def strata_offset(u: float, y: float, strata: dict) -> float:
    seed = int(strata["seed"])
    spacing = max(float(strata["layer_spacing_m"]), 1e-9)
    phase = value_noise(u * float(strata["phase_frequency_u"]), 0.0, seed + 17) * float(
        strata["phase_amplitude_m"]
    )
    layer_t = (y + phase) / spacing
    layer = ledge_profile(layer_t - math.floor(layer_t))
    grain = value_noise(
        u * float(strata["grain_frequency_u"]),
        y * float(strata["grain_frequency_v"]),
        seed + 31,
    )
    fine = value_noise(
        u * float(strata["fine_frequency_u"]),
        y * float(strata["fine_frequency_v"]),
        seed + 43,
    )
    return (
        layer * float(strata["layer_amplitude_m"])
        + grain * float(strata["grain_amplitude_m"])
        + fine * float(strata["fine_amplitude_m"])
    )


def wall_half_width(
    value: float,
    half_waist: float,
    half_upper: float,
    lip: float,
    height: float,
    waist_top: float,
    shoulder: float,
) -> float:
    upper_middle = (shoulder + height) / 2.0
    if value <= waist_top:
        return half_waist
    if value <= shoulder:
        return half_waist + (half_upper - half_waist) * (value - waist_top) / max(
            shoulder - waist_top, 1e-6
        )
    if value <= upper_middle:
        return half_upper + lip * 0.5 * (value - shoulder) / max(
            upper_middle - shoulder, 1e-6
        )
    return (
        half_upper
        + lip * 0.5
        + lip * 0.5 * (value - upper_middle) / max(height - upper_middle, 1e-6)
    )


def ring_profile(
    waist_width: float, upper_width: float, height: float, loft: dict
) -> list[tuple[float, float]]:
    half_waist = max(waist_width, 0.35) / 2.0
    upper_cap = max(half_waist - 0.05, 0.12)
    half_upper = min(max(upper_width / 2.0, 0.12), upper_cap)
    lip = float(loft["rim_lip_m"])
    waist_top = min(float(loft["waist_top_m"]), max(height - 0.2, 0.6))
    shoulder = min(float(loft["upper_shoulder_m"]), max(height - 0.1, waist_top + 0.1))
    subdivision = loft["subdivision"]
    lower = max(int(subdivision["lower_segments"]), 1)
    between = max(int(subdivision["waist_to_shoulder_segments"]), 1)
    rim = max(int(subdivision["shoulder_to_rim_segments"]), 1)
    heights: list[float] = []
    for step in range(lower + 1):
        heights.append(waist_top * step / lower)
    for step in range(1, between + 1):
        heights.append(waist_top + (shoulder - waist_top) * step / between)
    for step in range(1, rim + 1):
        heights.append(shoulder + (height - shoulder) * step / rim)
    widths = [
        wall_half_width(value, half_waist, half_upper, lip, height, waist_top, shoulder)
        for value in heights
    ]
    points: list[tuple[float, float]] = []
    for step in range(len(heights) - 1, -1, -1):
        points.append((-widths[step], heights[step]))
    points.append((-half_waist * 0.5, 0.0))
    points.append((0.0, 0.0))
    points.append((half_waist * 0.5, 0.0))
    for step in range(len(heights)):
        points.append((widths[step], heights[step]))
    return points


def catmull_rom_weights(t: float) -> tuple[float, float, float, float]:
    squared = t * t
    cubed = squared * t
    return (
        -0.5 * t + squared - 0.5 * cubed,
        1.0 - 2.5 * squared + 1.5 * cubed,
        0.5 * t + 2.0 * squared - 1.5 * cubed,
        -0.5 * squared + 0.5 * cubed,
    )


def blend_scalar(
    stations: list[dict], index: int, key: str, weights: Iterable[float], minimum: float
) -> float:
    count = len(stations)
    weights = tuple(weights)
    first = float(stations[index][key])
    second = float(stations[index + 1][key])
    before = first * 2.0 - second if index == 0 else float(stations[index - 1][key])
    after = (
        second * 2.0 - first if index + 2 >= count else float(stations[index + 2][key])
    )
    value = (
        before * weights[0]
        + first * weights[1]
        + second * weights[2]
        + after * weights[3]
    )
    return max(value, minimum)


def station_position(stations: list[dict], index: int) -> tuple[float, float]:
    position = stations[index]["position"]
    return float(position[0]), float(position[1])


def displace(point: tuple[float, float], u: float, strata: dict) -> tuple[float, float]:
    if point[1] <= 0.0:
        return point
    fade = smoothstep(0.0, float(strata["floor_blend_m"]), point[1])
    width = min(max(float(strata["end_fade_fraction"]), 1e-6), 0.5)
    fade *= smoothstep(0.0, width, u) * smoothstep(0.0, width, 1.0 - u)
    if fade <= 0.0:
        return point
    bound = max(float(strata["applied_offset_bound_m"]), 1e-6)
    scale = min(
        max(
            float(strata["width_scale_fraction"]) * abs(point[0]) / bound,
            float(strata["width_scale_minimum"]),
        ),
        1.0,
    )
    offset = strata_offset(u, point[1], strata) * scale * fade
    sign = 1.0 if point[0] > 0.0 else -1.0
    return point[0] + sign * offset, point[1]


def sample_rings(stations: list[dict], loft: dict) -> list[dict]:
    positions: list[tuple[float, float]] = []
    waists: list[float] = []
    uppers: list[float] = []
    heights: list[float] = []
    subdivisions = max(int(loft["samples_per_station_interval"]), 1)
    count = len(stations)
    for index in range(count - 1):
        first = station_position(stations, index)
        second = station_position(stations, index + 1)
        before = (
            (first[0] * 2.0 - second[0], first[1] * 2.0 - second[1])
            if index == 0
            else station_position(stations, index - 1)
        )
        after = (
            (second[0] * 2.0 - first[0], second[1] * 2.0 - first[1])
            if index + 2 >= count
            else station_position(stations, index + 2)
        )
        for step in range(subdivisions):
            weights = catmull_rom_weights(step / subdivisions)
            positions.append(
                (
                    before[0] * weights[0]
                    + first[0] * weights[1]
                    + second[0] * weights[2]
                    + after[0] * weights[3],
                    before[1] * weights[0]
                    + first[1] * weights[1]
                    + second[1] * weights[2]
                    + after[1] * weights[3],
                )
            )
            waists.append(blend_scalar(stations, index, "waist_width_m", weights, 0.35))
            uppers.append(blend_scalar(stations, index, "upper_width_m", weights, 0.3))
            heights.append(
                blend_scalar(stations, index, "authored_wall_height_m", weights, 1.0)
            )
    positions.append(station_position(stations, count - 1))
    waists.append(float(stations[count - 1]["waist_width_m"]))
    uppers.append(float(stations[count - 1]["upper_width_m"]))
    heights.append(float(stations[count - 1]["authored_wall_height_m"]))

    path_length = sum(
        math.dist(positions[i], positions[i - 1]) for i in range(1, len(positions))
    )
    path_length = path_length if path_length > 0.0 else 1.0
    strata = loft["strata"]
    rings: list[dict] = []
    arc = 0.0
    for index in range(len(positions)):
        if index > 0:
            arc += math.dist(positions[index], positions[index - 1])
        before = positions[max(index - 1, 0)]
        after = positions[min(index + 1, len(positions) - 1)]
        dx = after[0] - before[0]
        dz = after[1] - before[1]
        heading = math.atan2(dx, dz) if math.hypot(dx, dz) > 1e-6 else 0.0
        right = (math.cos(heading), -math.sin(heading))
        base = ring_profile(waists[index], uppers[index], heights[index], loft)
        u = min(max(arc / path_length, 0.0), 1.0)
        local = [displace(point, u, strata) for point in base]
        points = [
            (
                positions[index][0] + right[0] * point[0],
                point[1],
                positions[index][1] + right[1] * point[0],
            )
            for point in local
        ]
        rings.append(
            {
                "position": (positions[index][0], 0.0, positions[index][1]),
                "heading": heading,
                "local": local,
                "points": points,
                "arc": arc,
                "height": heights[index],
            }
        )
    return rings


def offset_ring(source: dict, position: tuple[float, float, float], arc: float) -> dict:
    heading = source["heading"]
    right = (math.cos(heading), -math.sin(heading))
    local = source["local"]
    points = [
        (position[0] + right[0] * point[0], point[1], position[2] + right[1] * point[0])
        for point in local
    ]
    return {
        "position": position,
        "heading": heading,
        "local": local,
        "points": points,
        "arc": arc,
        "height": source["height"],
        "index": -1,
    }


def extend_ends(rings: list[dict], loft: dict) -> list[dict]:
    overlap = float(loft["end_overlap_m"])
    first, second = rings[0], rings[1]
    delta = (
        first["position"][0] - second["position"][0],
        0.0,
        first["position"][2] - second["position"][2],
    )
    length = math.sqrt(sum(value * value for value in delta)) or 1.0
    start = offset_ring(
        first,
        (
            first["position"][0] + delta[0] / length * overlap,
            first["position"][1],
            first["position"][2] + delta[2] / length * overlap,
        ),
        first["arc"] - overlap,
    )
    last, before = rings[-1], rings[-2]
    delta = (
        last["position"][0] - before["position"][0],
        0.0,
        last["position"][2] - before["position"][2],
    )
    length = math.sqrt(sum(value * value for value in delta)) or 1.0
    end = offset_ring(
        last,
        (
            last["position"][0] + delta[0] / length * overlap,
            last["position"][1],
            last["position"][2] + delta[2] / length * overlap,
        ),
        last["arc"] + overlap,
    )
    return [start] + rings + [end]


def surface_labels(ring: dict, loft: dict) -> list[str]:
    waist_top = float(loft["waist_top_m"])
    labels: list[str] = []
    for segment in range(RING_SEGMENT_COUNT):
        first = ring["local"][segment]
        second = ring["local"][segment + 1]
        if first[1] <= 0.0 and second[1] <= 0.0:
            labels.append("floor")
            continue
        midpoint = (first[1] + second[1]) / 2.0
        labels.append("lower" if midpoint <= waist_top + 1e-6 else "upper")
    return labels


def section_cumulative(ring: dict, columns: range) -> dict[int, float]:
    indices = list(columns)
    cumulative = {indices[0]: 0.0}
    total = 0.0
    for first, second in itertools.pairwise(indices):
        total += math.dist(ring["local"][first], ring["local"][second])
        cumulative[second] = total
    return cumulative


def unique_uv_model(spec: dict) -> dict:
    """Return the unique two-sided UV tables, spans and per-face densities."""
    loft = spec["loft"]
    rings = extend_ends(sample_rings(spec["stations"], loft), loft)
    uv = loft["uv"]
    floor_cross = float(uv["floor_cross_section_m"])
    wall_height = float(uv["wall_section_height_m"])

    column_arc: dict[int, list[float]] = {}
    for vertex in range(RING_VERTEX_COUNT):
        accum = [0.0]
        for index in range(1, len(rings)):
            accum.append(
                accum[-1]
                + math.dist(
                    rings[index - 1]["points"][vertex], rings[index]["points"][vertex]
                )
            )
        column_arc[vertex] = accum

    left_span = max(column_arc[vertex][-1] for vertex in LEFT_COLUMNS)
    right_span = max(column_arc[vertex][-1] for vertex in RIGHT_COLUMNS)
    floor_span = max(column_arc[vertex][-1] for vertex in FLOOR_COLUMNS)

    left_v: list[dict[int, float]] = []
    right_v: list[dict[int, float]] = []
    left_v_span = 0.0
    right_v_span = 0.0
    for ring in rings:
        cumulative = section_cumulative(ring, range(LEFT_WALL_LAST_VERTEX, -1, -1))
        left_v.append(cumulative)
        left_v_span = max(left_v_span, cumulative[0])
        cumulative = section_cumulative(ring, RIGHT_COLUMNS)
        right_v.append(cumulative)
        right_v_span = max(right_v_span, cumulative[24])

    left_uv: list[dict[int, tuple[float, float]]] = []
    right_uv: list[dict[int, tuple[float, float]]] = []
    floor_uv: list[dict[int, tuple[float, float]]] = []
    for index, ring in enumerate(rings):
        left_uv.append(
            {
                vertex: (
                    0.5
                    * (
                        column_arc[vertex][index]
                        + 0.5 * (left_span - column_arc[vertex][-1])
                    )
                    / left_span,
                    left_v[index][vertex] / left_v_span,
                )
                for vertex in LEFT_COLUMNS
            }
        )
        right_uv.append(
            {
                vertex: (
                    0.5
                    + 0.5
                    * (
                        column_arc[vertex][index]
                        + 0.5 * (right_span - column_arc[vertex][-1])
                    )
                    / right_span,
                    right_v[index][vertex] / right_v_span,
                )
                for vertex in RIGHT_COLUMNS
            }
        )
        floor_uv.append(
            {
                vertex: (
                    (
                        column_arc[vertex][index]
                        + 0.5 * (floor_span - column_arc[vertex][-1])
                    )
                    / floor_span,
                    (ring["local"][vertex][0] + floor_cross * 0.5) / floor_cross,
                )
                for vertex in FLOOR_COLUMNS
            }
        )

    labels = surface_labels(rings[0], loft)
    density = face_density(rings, labels, left_uv, right_uv, floor_uv)
    return {
        "rings": rings,
        "labels": labels,
        "left_span_m": left_span,
        "right_span_m": right_span,
        "floor_span_m": floor_span,
        "left_section_span_m": left_v_span,
        "right_section_span_m": right_v_span,
        "wall_height_m": wall_height,
        "floor_cross_section_m": floor_cross,
        "density": density,
    }


def _triangle_area_3d(first, second, third) -> float:
    ab = (second[0] - first[0], second[1] - first[1], second[2] - first[2])
    ac = (third[0] - first[0], third[1] - first[1], third[2] - first[2])
    cross = (
        ab[1] * ac[2] - ab[2] * ac[1],
        ab[2] * ac[0] - ab[0] * ac[2],
        ab[0] * ac[1] - ab[1] * ac[0],
    )
    return 0.5 * math.sqrt(sum(value * value for value in cross))


def _triangle_area_uv(first, second, third) -> float:
    ab = (second[0] - first[0], second[1] - first[1])
    ac = (third[0] - first[0], third[1] - first[1])
    return 0.5 * abs(ab[0] * ac[1] - ab[1] * ac[0])


def _stats(values: list[float]) -> dict:
    ordered = sorted(values)
    count = len(ordered)
    return {
        "count": count,
        "min": ordered[0],
        "p05": ordered[int(count * 0.05)],
        "median": ordered[count // 2],
        "p95": ordered[int(count * 0.95)],
        "max": ordered[-1],
        "ratio": ordered[-1] / max(ordered[0], 1e-9),
    }


def face_density(
    rings: list[dict],
    labels: list[str],
    left_uv: list[dict[int, tuple[float, float]]],
    right_uv: list[dict[int, tuple[float, float]]],
    floor_uv: list[dict[int, tuple[float, float]]],
    wall_sheet_px: tuple[int, int] = (4608, 512),
    floor_sheet_px: tuple[int, int] = (2048, 448),
) -> dict:
    """Per-quad texel density split by surface (two triangles per quad)."""
    samples: dict[str, list[float]] = {"lower": [], "upper": [], "floor": []}
    for index in range(len(rings) - 1):
        for segment in range(RING_SEGMENT_COUNT):
            surface = labels[segment]
            corners = (
                (rings[index]["points"][segment], rings[index]["points"][segment + 1]),
                (
                    rings[index + 1]["points"][segment + 1],
                    rings[index + 1]["points"][segment],
                ),
            )
            first, second = segment, segment + 1
            if surface == "floor":
                uv = (
                    floor_uv[index][first],
                    floor_uv[index][second],
                    floor_uv[index + 1][second],
                    floor_uv[index + 1][first],
                )
                pixels = floor_sheet_px
            elif segment <= 9:
                uv = (
                    left_uv[index][first],
                    left_uv[index][second],
                    left_uv[index + 1][second],
                    left_uv[index + 1][first],
                )
                pixels = wall_sheet_px
            else:
                uv = (
                    right_uv[index][first],
                    right_uv[index][second],
                    right_uv[index + 1][second],
                    right_uv[index + 1][first],
                )
                pixels = wall_sheet_px
            a3 = _triangle_area_3d(
                corners[0][0], corners[0][1], corners[1][0]
            ) + _triangle_area_3d(corners[0][0], corners[1][0], corners[1][1])
            auv = _triangle_area_uv(uv[0], uv[1], uv[2]) + _triangle_area_uv(
                uv[0], uv[2], uv[3]
            )
            if a3 <= 0.0:
                continue
            samples[surface].append(math.sqrt(auv * pixels[0] * pixels[1] / a3))
    return {surface: _stats(values) for surface, values in samples.items() if values}
