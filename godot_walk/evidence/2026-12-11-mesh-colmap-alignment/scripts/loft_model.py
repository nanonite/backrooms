#!/usr/bin/env python3
"""Exact Python replica of the #383 loft sweep + #395 UV-independent geometry.

The Godot builder in
``godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/loft_mesh.gd``
is the only authority.  This module re-states its *geometry* (ring profile
sampling, Catmull-Rom sweep, bounded strata displacement, end extension) so a
fit can be posed in Python without launching Godot for every evaluation.  UVs
and vertex colours are deliberately not reproduced; the fit and the plan-error
metric only need positions and triangle topology.

``build_triangles(spec)`` returns a triangle soup per surface name that matches
the dumped mesh's positions to within floating-point noise (checked by
``test_loft_model.py`` against the committed ``cathedral_colmap_mesh.json``).
"""

from __future__ import annotations

import math

import numpy as np

RING_VERTEX_COUNT = 25
RING_SEGMENT_COUNT = RING_VERTEX_COUNT - 1
FLOOR_INTERIOR_VERTICES = 3
WALL_VERTICES_PER_SIDE = 11


def _smoothstep(edge_zero: float, edge_one: float, value: float) -> float:
    span = max(edge_one - edge_zero, 1e-9)
    t = min(max((value - edge_zero) / span, 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def _hash_unit(x: int, y: int, seed: int) -> float:
    value = (x * 374761393 + y * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    value = (value ^ (value >> 13)) & 0xFFFFFFFF
    value = (value * 1274126177) & 0xFFFFFFFF
    value = (value ^ (value >> 16)) & 0xFFFFFFFF
    return float(value & 0xFFFF) / 65535.0


def _value_noise(x: float, y: float, seed: int) -> float:
    ix = math.floor(x)
    iy = math.floor(y)
    fx = x - ix
    fy = y - iy
    sx = fx * fx * (3.0 - 2.0 * fx)
    sy = fy * fy * (3.0 - 2.0 * fy)
    top = (
        _hash_unit(ix, iy, seed)
        + (_hash_unit(ix + 1, iy, seed) - _hash_unit(ix, iy, seed)) * sx
    )
    bottom = (
        _hash_unit(ix, iy + 1, seed)
        + (_hash_unit(ix + 1, iy + 1, seed) - _hash_unit(ix, iy + 1, seed)) * sx
    )
    return (top + (bottom - top) * sy) * 2.0 - 1.0


def ledge_profile(base: float) -> float:
    if base < 0.70:
        return _smoothstep(0.0, 0.70, base)
    if base < 0.86:
        return 1.0 - 2.0 * _smoothstep(0.70, 0.86, base)
    return -1.0 + _smoothstep(0.86, 1.0, base)


def strata_offset(u: float, y: float, strata: dict) -> float:
    seed = int(strata["seed"])
    spacing = max(float(strata["layer_spacing_m"]), 1e-6)
    phase = _value_noise(
        u * float(strata["phase_frequency_u"]), 0.0, seed + 17
    ) * float(strata["phase_amplitude_m"])
    layer_t = (y + phase) / spacing
    layer = ledge_profile(layer_t - math.floor(layer_t))
    grain = _value_noise(
        u * float(strata["grain_frequency_u"]),
        y * float(strata["grain_frequency_v"]),
        seed + 31,
    )
    fine = _value_noise(
        u * float(strata["fine_frequency_u"]),
        y * float(strata["fine_frequency_v"]),
        seed + 43,
    )
    return (
        layer * float(strata["layer_amplitude_m"])
        + grain * float(strata["grain_amplitude_m"])
        + fine * float(strata["fine_amplitude_m"])
    )


def _end_fade(u: float, fraction: float) -> float:
    width = min(max(fraction, 1e-6), 0.5)
    return _smoothstep(0.0, width, u) * _smoothstep(0.0, width, 1.0 - u)


def _displace_point(x: float, y: float, u: float, strata: dict) -> float:
    """Return the displaced lateral coordinate (y is unchanged)."""
    if y <= 0.0:
        return x
    fade = _smoothstep(0.0, float(strata["floor_blend_m"]), y)
    fade *= _end_fade(u, float(strata["end_fade_fraction"]))
    if fade <= 0.0:
        return x
    bound = max(float(strata["applied_offset_bound_m"]), 1e-6)
    width_scale = min(
        max(
            float(strata["width_scale_fraction"]) * abs(x) / bound,
            float(strata["width_scale_minimum"]),
        ),
        1.0,
    )
    offset = strata_offset(u, y, strata) * width_scale * fade
    return x + (1.0 if x > 0.0 else -1.0 if x < 0.0 else 0.0) * offset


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
) -> dict:
    half_waist = max(waist_width, 0.35) / 2.0
    upper_cap = max(half_waist - 0.05, 0.12)
    half_upper = min(max(upper_width / 2.0, 0.12), upper_cap)
    lip = float(loft["rim_lip_m"])
    waist_top = min(float(loft["waist_top_m"]), max(height - 0.2, 0.6))
    shoulder = min(float(loft["upper_shoulder_m"]), max(height - 0.1, waist_top + 0.1))
    subdivision = loft["subdivision"]
    lower_segments = max(int(subdivision["lower_segments"]), 1)
    shoulder_segments = max(int(subdivision["waist_to_shoulder_segments"]), 1)
    rim_segments = max(int(subdivision["shoulder_to_rim_segments"]), 1)
    heights = [waist_top * step / lower_segments for step in range(lower_segments + 1)]
    for step in range(1, shoulder_segments + 1):
        heights.append(waist_top + (shoulder - waist_top) * step / shoulder_segments)
    for step in range(1, rim_segments + 1):
        heights.append(shoulder + (height - shoulder) * step / rim_segments)
    widths = [
        wall_half_width(value, half_waist, half_upper, lip, height, waist_top, shoulder)
        for value in heights
    ]
    points = [
        (-widths[step], heights[step]) for step in range(len(heights) - 1, -1, -1)
    ]
    points.append((-half_waist * 0.5, 0.0))
    points.append((0.0, 0.0))
    points.append((half_waist * 0.5, 0.0))
    points.extend((widths[step], heights[step]) for step in range(len(heights)))
    surfaces = []
    for segment in range(len(points) - 1):
        first, second = points[segment], points[segment + 1]
        if first[1] <= 0.0 and second[1] <= 0.0:
            surfaces.append("floor")
        else:
            surfaces.append(
                "lower" if (first[1] + second[1]) / 2.0 <= waist_top + 1e-6 else "upper"
            )
    if len(points) != RING_VERTEX_COUNT:
        raise ValueError(f"ring profile produced {len(points)} vertices")
    return {
        "points": np.array(points, dtype=np.float64),
        "surfaces": surfaces,
        "heights": heights,
    }


def _catmull_rom_weights(t: float) -> np.ndarray:
    squared = t * t
    cubed = squared * t
    return np.array(
        [
            -0.5 * t + squared - 0.5 * cubed,
            1.0 - 2.5 * squared + 1.5 * cubed,
            0.5 * t + 2.0 * squared - 1.5 * cubed,
            -0.5 * squared + 0.5 * cubed,
        ]
    )


def sample_rings(stations: list[dict], loft: dict) -> list[dict]:
    positions = [np.array([s["position"][0], 0.0, s["position"][1]]) for s in stations]
    waists = [float(s["waist_width_m"]) for s in stations]
    uppers = [float(s["upper_width_m"]) for s in stations]
    heights = [float(s["authored_wall_height_m"]) for s in stations]
    subdivisions = max(int(loft["samples_per_station_interval"]), 1)
    count = len(stations)

    def blend_scalar(values, index, weights, minimum):
        first, second = values[index], values[index + 1]
        before = first * 2.0 - second if index == 0 else values[index - 1]
        after = second * 2.0 - first if index + 2 >= count else values[index + 2]
        return max(
            float(np.dot(np.array([before, first, second, after]), weights)), minimum
        )

    sampled_positions, sampled_waists, sampled_uppers, sampled_heights = [], [], [], []
    for index in range(count - 1):
        first, second = positions[index], positions[index + 1]
        before = first * 2.0 - second if index == 0 else positions[index - 1]
        after = second * 2.0 - first if index + 2 >= count else positions[index + 2]
        for step in range(subdivisions):
            weights = _catmull_rom_weights(step / subdivisions)
            sampled_positions.append(
                np.dot(weights, np.stack([before, first, second, after]))
            )
            sampled_waists.append(blend_scalar(waists, index, weights, 0.35))
            sampled_uppers.append(blend_scalar(uppers, index, weights, 0.3))
            sampled_heights.append(blend_scalar(heights, index, weights, 1.0))
    sampled_positions.append(positions[-1])
    sampled_waists.append(waists[-1])
    sampled_uppers.append(uppers[-1])
    sampled_heights.append(heights[-1])

    path_length = (
        sum(
            float(np.linalg.norm(sampled_positions[i] - sampled_positions[i - 1]))
            for i in range(1, len(sampled_positions))
        )
        or 1.0
    )
    strata = loft["strata"]
    rings = []
    arc = 0.0
    for index, position in enumerate(sampled_positions):
        if index > 0:
            arc += float(np.linalg.norm(position - sampled_positions[index - 1]))
        before = sampled_positions[max(index - 1, 0)]
        after = sampled_positions[min(index + 1, len(sampled_positions) - 1)]
        delta = after - before
        heading = (
            math.atan2(delta[0], delta[2]) if np.linalg.norm(delta) > 1e-6 else 0.0
        )
        right = np.array([math.cos(heading), 0.0, -math.sin(heading)])
        profile = ring_profile(
            sampled_waists[index], sampled_uppers[index], sampled_heights[index], loft
        )
        u = min(max(arc / path_length, 0.0), 1.0)
        local = np.array(
            [
                [
                    _displace_point(float(point[0]), float(point[1]), u, strata),
                    float(point[1]),
                ]
                for point in profile["points"]
            ]
        )
        points = np.stack(
            [
                position + right * offset[0] + np.array([0.0, offset[1], 0.0])
                for offset in local
            ]
        )
        rings.append(
            {
                "index": index,
                "position": position,
                "heading": heading,
                "points": points,
                "surfaces": profile["surfaces"],
                "arc": arc,
                "height": sampled_heights[index],
            }
        )
    return rings


def extend_ends(rings: list[dict], loft: dict) -> list[dict]:
    overlap = float(loft["end_overlap_m"])

    def offset_ring(source: dict, position: np.ndarray, arc: float) -> dict:
        heading = float(source["heading"])
        right = np.array([math.cos(heading), 0.0, -math.sin(heading)])
        local = source["points"] - source["position"]
        local_x = local @ right
        points = np.stack(
            [
                position + right * x + np.array([0.0, y, 0.0])
                for x, y in zip(local_x, local[:, 1])
            ]
        )
        return {
            "index": -1,
            "position": position,
            "heading": heading,
            "points": points,
            "surfaces": source["surfaces"],
            "arc": arc,
            "height": source["height"],
        }

    first, second = rings[0], rings[1]
    start = offset_ring(
        first,
        first["position"]
        + (first["position"] - second["position"])
        / np.linalg.norm(first["position"] - second["position"])
        * overlap,
        float(first["arc"]) - overlap,
    )
    last, before = rings[-1], rings[-2]
    end = offset_ring(
        last,
        last["position"]
        + (last["position"] - before["position"])
        / np.linalg.norm(last["position"] - before["position"])
        * overlap,
        float(last["arc"]) + overlap,
    )
    return [start, *rings, end]


def build_triangles(spec: dict) -> dict[str, np.ndarray]:
    """Return {'positions': (N,3), 'triangles': {surface: (M,3) indices}}."""
    stations = spec["stations"]
    loft = spec["loft"]
    rings = extend_ends(sample_rings(stations, loft), loft)
    positions: list[np.ndarray] = []
    triangles: dict[str, list[list[int]]] = {"floor": [], "lower": [], "upper": []}
    offset = 0
    for interval in range(len(rings) - 1):
        first, second = rings[interval], rings[interval + 1]
        for segment in range(RING_SEGMENT_COUNT):
            surface = first["surfaces"][segment]
            quad = np.stack(
                [
                    first["points"][segment],
                    first["points"][segment + 1],
                    second["points"][segment + 1],
                    second["points"][segment],
                ]
            )
            base = offset
            positions.append(quad)
            # Two triangles per quad, matching _add_quad's split.
            triangles[surface].append([base, base + 1, base + 2])
            triangles[surface].append([base, base + 2, base + 3])
            offset += 4
    positions_array = np.concatenate(positions, axis=0)
    return {
        "positions": positions_array,
        "triangles": {
            name: np.array(faces, dtype=np.int64) for name, faces in triangles.items()
        },
    }
