#!/usr/bin/env python3
"""Measure the exported Cathedral loft OBJ for the Luanti collider limit (#409 P3).

Reads the runtime OBJ (read-only), separates the floor surface from the walls,
and reports the numbers the Luanti AABB collider cannot represent:

* one axis-aligned box around the whole mesh, as Luanti entities and node
  meshes can only collide with an AABB / nodeboxes;
* the measured floor height over the walkable corridor, sampled on a grid;
* the residual a walker sees when the AABB floor is used instead
  (``measured_floor_y - aabb_min_y``), per sample and in aggregate.

Writes a JSON metrics file. No repository file is modified.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

UP_NORMAL_Y = 0.75  # separates walkable floor faces from walls/rims
SAMPLE_GRID_M = 0.25
FLOOR_BAND_M = 0.35  # accepts the measured floor shelf, rejects the rim lip


def parse_obj(
    path: Path,
) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    return parse_obj_text(path.read_text(encoding="utf-8"))


def parse_obj_text(
    text: str,
) -> tuple[list[tuple[float, float, float]], list[tuple[int, int, int]]]:
    vertices: list[tuple[float, float, float]] = []
    faces: list[tuple[int, int, int]] = []
    for line in text.splitlines():
        if line.startswith("v "):
            _, x, y, z = line.split()[:4]
            vertices.append((float(x), float(y), float(z)))
        elif line.startswith("f "):
            corners = line.split()[1:]
            indices = [int(corner.split("/")[0]) - 1 for corner in corners]
            for offset in range(1, len(indices) - 1):
                faces.append((indices[0], indices[offset], indices[offset + 1]))
    return vertices, faces


def triangle_normal(
    a: tuple[float, float, float],
    b: tuple[float, float, float],
    c: tuple[float, float, float],
) -> tuple[float, float, float]:
    ab = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    ac = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    nx = ab[1] * ac[2] - ab[2] * ac[1]
    ny = ab[2] * ac[0] - ab[0] * ac[2]
    nz = ab[0] * ac[1] - ab[1] * ac[0]
    length = math.sqrt(nx * nx + ny * ny + nz * nz)
    if length == 0.0:
        return (0.0, 0.0, 0.0)
    return (nx / length, ny / length, nz / length)


def ray_down(vertices, faces, x: float, z: float, y_max: float) -> float | None:
    """Height of the first floor hit straight down from y_max at (x, z)."""
    best: float | None = None
    for first, second, third in faces:
        a, b, c = vertices[first], vertices[second], vertices[third]
        normal = triangle_normal(a, b, c)
        if normal[1] < UP_NORMAL_Y:
            continue
        denominator = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2])
        if denominator == 0.0:
            continue
        l1 = ((b[2] - c[2]) * (x - c[0]) + (c[0] - b[0]) * (z - c[2])) / denominator
        l2 = ((c[2] - a[2]) * (x - c[0]) + (a[0] - c[0]) * (z - c[2])) / denominator
        l3 = 1.0 - l1 - l2
        if l1 < -1e-6 or l2 < -1e-6 or l3 < -1e-6:
            continue
        y = l1 * a[1] + l2 * b[1] + l3 * c[1]
        if y > y_max:
            continue
        if best is None or y > best:
            best = y
    return best


def summarise(values: list[float]) -> dict:
    if not values:
        return {"samples": 0}
    ordered = sorted(values)
    mean = sum(ordered) / len(ordered)
    variance = sum((value - mean) ** 2 for value in ordered) / len(ordered)
    return {
        "samples": len(ordered),
        "min": round(ordered[0], 4),
        "p50": round(ordered[len(ordered) // 2], 4),
        "p95": round(ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))], 4),
        "max": round(ordered[-1], 4),
        "mean": round(mean, 4),
        "std": round(math.sqrt(variance), 4),
    }


def slice_plane(vertices, faces, height: float) -> list[tuple[float, float]]:
    """Intersection segments of the mesh with the horizontal plane y = height."""
    points: list[tuple[float, float]] = []
    for first, second, third in faces:
        triangle = [vertices[first], vertices[second], vertices[third]]
        crossings: list[tuple[float, float]] = []
        for index in range(3):
            a = triangle[index]
            b = triangle[(index + 1) % 3]
            da = a[1] - height
            db = b[1] - height
            if da * db > 0.0:
                continue
            if abs(da) < 1e-9:
                crossings.append((a[0], a[2]))
                continue
            if abs(db) < 1e-9:
                continue
            t = -da / (db - da)
            crossings.append((a[0] + t * (b[0] - a[0]), a[2] + t * (b[2] - a[2])))
        points.extend(crossings)
    return points


def section_summary(points: list[tuple[float, float]], bin_m: float = 0.5) -> dict:
    """Width of the sliced section per longitudinal z bin, as interior spans."""
    if not points:
        return {"bins": 0}
    zs = [point[1] for point in points]
    z_min, z_max = min(zs), max(zs)
    widths: list[float] = []
    z = z_min
    while z < z_max:
        xs = sorted(point[0] for point in points if z <= point[1] < z + bin_m)
        if len(xs) >= 2:
            # Walls come in left/right pairs; the widest interior span is the
            # measured clear width at this station.
            widths.append(xs[-1] - xs[0])
        z += bin_m
    if not widths:
        return {"bins": 0}
    widths.sort()
    return {
        "bins": len(widths),
        "clear_width_m": {
            "min": round(widths[0], 4),
            "p50": round(widths[len(widths) // 2], 4),
            "max": round(widths[-1], 4),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--obj", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--sample-grid-m", type=float, default=SAMPLE_GRID_M)
    args = parser.parse_args()

    vertices, faces = parse_obj(args.obj)
    xs = [vertex[0] for vertex in vertices]
    ys = [vertex[1] for vertex in vertices]
    zs = [vertex[2] for vertex in vertices]
    aabb_min = (round(min(xs), 4), round(min(ys), 4), round(min(zs), 4))
    aabb_max = (round(max(xs), 4), round(max(ys), 4), round(max(zs), 4))

    floor_faces = 0
    floor_area = 0.0
    for first, second, third in faces:
        a, b, c = vertices[first], vertices[second], vertices[third]
        if triangle_normal(a, b, c)[1] >= UP_NORMAL_Y:
            floor_faces += 1
            ab = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
            ac = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
            cx = ab[1] * ac[2] - ab[2] * ac[1]
            cy = ab[2] * ac[0] - ab[0] * ac[2]
            cz = ab[0] * ac[1] - ab[1] * ac[0]
            floor_area += math.sqrt(cx * cx + cy * cy + cz * cz) / 2.0

    # Sample a grid inside the AABB footprint; keep only columns with a floor hit
    # inside the floor band, which is the walkable corridor.
    heights: list[float] = []
    residuals: list[float] = []
    missed = 0
    step = args.sample_grid_m
    x = aabb_min[0] + step / 2.0
    while x < aabb_max[0]:
        z = aabb_min[2] + step / 2.0
        while z < aabb_max[2]:
            height = ray_down(vertices, faces, x, z, aabb_max[1] + 0.1)
            if height is None or height > aabb_min[1] + FLOOR_BAND_M:
                missed += 1
            else:
                heights.append(height)
                residuals.append(height - aabb_min[1])
            z += step
        x += step

    metrics = {
        "obj": str(args.obj),
        "triangle_count": len(faces),
        "vertex_count": len(vertices),
        "aabb_min_m": list(aabb_min),
        "aabb_max_m": list(aabb_max),
        "aabb_size_m": [
            round(aabb_max[0] - aabb_min[0], 4),
            round(aabb_max[1] - aabb_min[1], 4),
            round(aabb_max[2] - aabb_min[2], 4),
        ],
        "floor_triangle_count": floor_faces,
        "floor_area_m2": round(floor_area, 4),
        "floor_height_m": summarise(heights),
        "aabb_floor_residual_m": summarise(residuals),
        "sampled_columns_without_floor": missed,
        "sample_grid_m": step,
        "sections": {},
        "aabb_lateral_overhang_m": {},
        "walkable_floor_claim": False,
        "note": (
            "The floor residual is the vertical gap between the measured floor and the "
            "single AABB floor a Luanti entity collider has. The lateral overhang is the "
            "distance from the AABB side to the measured wall at that height: a player can "
            "stand inside rock up to that depth. These are collider limits, not "
            "registration results."
        ),
    }
    for height in (0.3, 1.1, 2.0):
        section = section_summary(slice_plane(vertices, faces, height))
        metrics["sections"][f"y_{height:.1f}"] = section
        clear_min = section.get("clear_width_m", {}).get("min")
        if clear_min:
            overhang = (metrics["aabb_size_m"][0] - clear_min) / 2.0
            metrics["aabb_lateral_overhang_m"][f"y_{height:.1f}"] = round(overhang, 4)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(metrics, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "triangles": metrics["triangle_count"],
                "aabb_size_m": metrics["aabb_size_m"],
                "floor_residual_m": metrics["aabb_floor_residual_m"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
