#!/usr/bin/env python3
"""Bake per-vertex ambient occlusion for the #381 canyon loft.

The bake is offline: it traces the committed 2 882-triangle loft shell with
cosine-weighted Monte Carlo hemisphere samples (Physically Based Rendering 4th
ed. §2.1 estimator, §2.3 inversion sampling) and stores one linear RGB
multiplier per loft grid vertex.  The multiplier combines

* ambient occlusion from the visible fraction of the inward hemisphere,
* a warm top-light term from a 60 degree sky cone and a high sun direction,
* a gentle height/normal "topness" falloff.

The output ``ao_bake.json`` is consumed by
``slot-canyon-vertex-ao-v1/room.gd`` through ``loft_mesh.gd``; the room sets
``vertex_color_use_as_albedo`` on the unshaded nearest-filtered swatches, so the
bake is a pure albedo multiplier and adds no geometry.  ``--check`` rebuilds the
bake and compares it byte-for-byte.  Nothing here downloads a model or runs a
renderer.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
ROOM = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-vertex-ao-v1"
)
GEOMETRY = (
    ROOT
    / "godot_walk/evidence/2026-12-09-canyon-vertex-ao/provenance"
    / "bake_geometry.json"
)
OUTPUT = ROOM / "ao_bake.json"

DEFAULT_SEED = 381
DEFAULT_AO_SAMPLES = 96
DEFAULT_SKY_SAMPLES = 24
DEFAULT_SUN_SAMPLES = 5
OCCLUSION_FLOOR = 0.30
AMBIENT_FLOOR = 0.74
AMBIENT_GAIN = 0.82
SUN_GAIN = 0.14
SUN_DIRECTION = np.array([0.28, 0.90, 0.34], dtype=np.float64)
SUN_COLOUR = np.array([1.0, 0.82, 0.60], dtype=np.float64)
SUN_EXPONENT = 1.2
SKY_CONE_DEGREES = 60.0
SUN_CONE_DEGREES = 6.0
WARM_BASE = 0.05
WARM_TOP = 0.09
RAY_ORIGIN_OFFSET_M = 0.002
MAX_RAY_DISTANCE_M = 60.0
WALL_HEIGHT_M = 4.40198517
RAY_CHUNK = 128
DET_EPSILON = 1e-12
BARY_EPSILON = 1e-9


def parse(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geometry", type=Path, default=GEOMETRY)
    parser.add_argument("--out", type=Path, default=OUTPUT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--ao-samples", type=int, default=DEFAULT_AO_SAMPLES)
    parser.add_argument("--sky-samples", type=int, default=DEFAULT_SKY_SAMPLES)
    parser.add_argument("--sun-samples", type=int, default=DEFAULT_SUN_SAMPLES)
    parser.add_argument("--check", action="store_true")
    return parser.parse_args(arguments)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_geometry(geometry: dict) -> None:
    vertices = geometry.get("vertices") or []
    triangles = geometry.get("triangles") or []
    if int(geometry.get("vertex_count", -1)) != len(vertices):
        raise SystemExit("bake geometry vertex count disagrees with the vertex list")
    if int(geometry.get("triangle_count", -1)) != len(triangles):
        raise SystemExit(
            "bake geometry triangle count disagrees with the triangle list"
        )
    ids = [int(vertex["id"]) for vertex in vertices]
    if ids != list(range(len(vertices))):
        raise SystemExit("bake geometry vertex ids are not a dense 0..n-1 range")
    for triangle in triangles:
        if len(triangle) != 3 or any(
            index < 0 or index >= len(vertices) for index in triangle
        ):
            raise SystemExit("bake geometry contains an out-of-range triangle")
    if len(triangles) != 2882:
        raise SystemExit("the bake is not running on the 2 882-triangle mesh")


def unit_rows(values: np.ndarray) -> np.ndarray:
    lengths = np.linalg.norm(values, axis=-1, keepdims=True)
    lengths = np.where(lengths < 1e-12, 1.0, lengths)
    return values / lengths


def basis_vectors(normals: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    helper = np.where(
        np.abs(normals[:, 1:2]) < 0.9,
        np.array([[0.0, 1.0, 0.0]]),
        np.array([[1.0, 0.0, 0.0]]),
    )
    tangents = unit_rows(np.cross(helper, normals))
    bitangents = np.cross(normals, tangents)
    return tangents, bitangents


def cosine_hemisphere_directions(
    normals: np.ndarray, samples: int, rng: np.random.Generator
) -> np.ndarray:
    count = normals.shape[0]
    first = rng.random((count, samples))
    second = rng.random((count, samples))
    radius = np.sqrt(first)
    angle = 2.0 * math.pi * second
    local = np.stack(
        [
            radius * np.cos(angle),
            radius * np.sin(angle),
            np.sqrt(np.maximum(0.0, 1.0 - first)),
        ],
        axis=-1,
    )
    tangents, bitangents = basis_vectors(normals)
    return unit_rows(
        local[..., 0:1] * tangents[:, None, :]
        + local[..., 1:2] * bitangents[:, None, :]
        + local[..., 2:3] * normals[:, None, :]
    )


def cone_directions(
    axis: np.ndarray,
    half_angle_degrees: float,
    count: int,
    samples: int,
    rng: np.random.Generator,
) -> np.ndarray:
    cosine_limit = math.cos(math.radians(half_angle_degrees))
    first = rng.random((count, samples))
    second = rng.random((count, samples))
    cosine = 1.0 - first * (1.0 - cosine_limit)
    sine = np.sqrt(np.maximum(0.0, 1.0 - cosine * cosine))
    angle = 2.0 * math.pi * second
    local = np.stack([sine * np.cos(angle), cosine, sine * np.sin(angle)], axis=-1)
    axis = unit_rows(np.asarray(axis, dtype=np.float64).reshape(1, 3))
    helper = np.array([[1.0, 0.0, 0.0]])
    if abs(float(axis[0, 1])) > 0.9:
        helper = np.array([[0.0, 0.0, 1.0]])
    tangent = unit_rows(np.cross(helper, axis))
    bitangent = np.cross(axis, tangent)
    return unit_rows(
        local[..., 0:1] * tangent[:, None, :]
        + local[..., 1:2] * axis[:, None, :]
        + local[..., 2:3] * bitangent[:, None, :]
    )


class Occluder:
    """Two-sided Möller-Trumbore ray caster over the committed triangle shell."""

    def __init__(self, vertices: np.ndarray, triangles: np.ndarray) -> None:
        self.first = vertices[triangles[:, 0]]
        self.edge_one = vertices[triangles[:, 1]] - self.first
        self.edge_two = vertices[triangles[:, 2]] - self.first

    def hit(
        self, origins: np.ndarray, directions: np.ndarray, max_distance: float
    ) -> np.ndarray:
        rays = origins.shape[0]
        result = np.zeros(rays, dtype=bool)
        for start in range(0, rays, RAY_CHUNK):
            stop = min(start + RAY_CHUNK, rays)
            result[start:stop] = self._chunk_hit(
                origins[start:stop], directions[start:stop], max_distance
            )
        return result

    def _chunk_hit(
        self, origins: np.ndarray, directions: np.ndarray, max_distance: float
    ) -> np.ndarray:
        direction = directions[:, None, :]
        origin = origins[:, None, :]
        pvec = np.cross(direction, self.edge_two[None, :, :])
        determinant = np.sum(self.edge_one[None, :, :] * pvec, axis=2)
        usable = np.abs(determinant) > DET_EPSILON
        inverse = np.where(usable, 1.0 / np.where(usable, determinant, 1.0), 0.0)
        tvec = origin - self.first[None, :, :]
        bary_u = np.sum(tvec * pvec, axis=2) * inverse
        qvec = np.cross(tvec, self.edge_one[None, :, :])
        bary_v = np.sum(direction * qvec, axis=2) * inverse
        distance = np.sum(self.edge_two[None, :, :] * qvec, axis=2) * inverse
        hit = (
            usable
            & (bary_u >= -BARY_EPSILON)
            & (bary_v >= -BARY_EPSILON)
            & (bary_u + bary_v <= 1.0 + BARY_EPSILON)
            & (distance > RAY_ORIGIN_OFFSET_M)
            & (distance < max_distance)
        )
        return np.any(hit, axis=1)


def visible_fraction(
    occluder: Occluder, origins: np.ndarray, directions: np.ndarray
) -> np.ndarray:
    count, samples = directions.shape[:2]
    flat_origins = np.repeat(origins, samples, axis=0)
    flat_directions = directions.reshape(-1, 3)
    blocked = occluder.hit(flat_origins, flat_directions, MAX_RAY_DISTANCE_M)
    return 1.0 - blocked.reshape(count, samples).mean(axis=1)


def warm_top_falloff(normals: np.ndarray, heights: np.ndarray) -> np.ndarray:
    height_fraction = np.clip(heights / WALL_HEIGHT_M, 0.0, 1.0)
    topness = np.clip(
        0.65 * height_fraction + 0.35 * np.maximum(normals[:, 1], 0.0), 0.0, 1.0
    )
    return topness


def colour_from_terms(
    ao: np.ndarray,
    sky: np.ndarray,
    sun_visibility: np.ndarray,
    normals: np.ndarray,
    heights: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    topness = warm_top_falloff(normals, heights)
    light = 0.60 * ao + 0.25 * sky + 0.15 * topness
    ambient_gain = AMBIENT_FLOOR + AMBIENT_GAIN * light
    sun_facing = np.maximum(
        np.sum(normals * unit_rows(SUN_DIRECTION.reshape(1, 3)), axis=1), 0.0
    )
    sun_term = (
        SUN_GAIN
        * np.power(sun_facing * sun_visibility, SUN_EXPONENT)[:, None]
        * SUN_COLOUR[None, :]
    )
    warm = WARM_BASE + WARM_TOP * topness
    tint = np.stack([1.0 + 0.55 * warm, 1.0 + 0.10 * warm, 1.0 - 0.75 * warm], axis=1)
    base = ambient_gain[:, None] * tint + sun_term
    return np.clip(base, 0.0, 4.0), topness, light


def bake(
    geometry: dict, seed: int, ao_samples: int, sky_samples: int, sun_samples: int
) -> dict:
    validate_geometry(geometry)
    vertices = geometry["vertices"]
    points = np.array([vertex["position"] for vertex in vertices], dtype=np.float64)
    normals = unit_rows(
        np.array([vertex["normal"] for vertex in vertices], dtype=np.float64)
    )
    triangles = np.array(geometry["triangles"], dtype=np.int64)
    occluder = Occluder(points, triangles)

    rng = np.random.Generator(np.random.PCG64(seed))
    origins = points + normals * RAY_ORIGIN_OFFSET_M
    ao_directions = cosine_hemisphere_directions(normals, ao_samples, rng)
    ao = visible_fraction(occluder, origins, ao_directions)
    sky_directions = cone_directions(
        np.array([0.0, 1.0, 0.0]), SKY_CONE_DEGREES, len(points), sky_samples, rng
    )
    sky = visible_fraction(occluder, origins, sky_directions)
    sun_directions = cone_directions(
        SUN_DIRECTION, SUN_CONE_DEGREES, len(points), sun_samples, rng
    )
    sun_visibility = visible_fraction(occluder, origins, sun_directions)
    colours, topness, light = colour_from_terms(
        ao, sky, sun_visibility, normals, points[:, 1]
    )

    records: list[dict] = []
    for index, vertex in enumerate(vertices):
        record = {
            "id": int(vertex["id"]),
            "ao": round(float(ao[index]), 6),
            "sky": round(float(sky[index]), 6),
            "sun": round(float(sun_visibility[index]), 6),
            "topness": round(float(topness[index]), 6),
            "height_m": round(float(points[index, 1]), 6),
            "normal_y": round(float(normals[index, 1]), 6),
            "colour": [round(float(channel), 6) for channel in colours[index]],
        }
        records.append(record)

    luminance = 0.2126 * colours[:, 0] + 0.7152 * colours[:, 1] + 0.0722 * colours[:, 2]
    warm_index = colours[:, 0] - colours[:, 2]
    order = np.argsort(topness)
    low_count = max(1, len(order) // 10)
    low = order[:low_count]
    high = order[-low_count:]
    stats = {
        "ao_min": round(float(ao.min()), 6),
        "ao_max": round(float(ao.max()), 6),
        "ao_mean": round(float(ao.mean()), 6),
        "ao_stddev": round(float(ao.std()), 6),
        "sky_mean": round(float(sky.mean()), 6),
        "sun_mean": round(float(sun_visibility.mean()), 6),
        "colour_min": round(float(colours.min()), 6),
        "colour_max": round(float(colours.max()), 6),
        "colour_mean": round(float(colours.mean()), 6),
        "luminance_min": round(float(luminance.min()), 6),
        "luminance_max": round(float(luminance.max()), 6),
        "luminance_mean": round(float(luminance.mean()), 6),
        "warm_top_delta": round(
            float(warm_index[high].mean() - warm_index[low].mean()), 6
        ),
        "topness_mean": round(float(topness.mean()), 6),
        "light_mean": round(float(light.mean()), 6),
        "occluded_vertex_fraction": round(float((ao < 0.6).mean()), 6),
    }
    return {
        "schema_version": 1,
        "issue": 381,
        "candidate": "slot-canyon-vertex-ao-v1",
        "geometry": str(GEOMETRY.relative_to(ROOT)),
        "geometry_sha256": sha256(GEOMETRY),
        "geometry_spec_sha256": geometry.get("geometry_spec_sha256", ""),
        "method": (
            "cosine-weighted Monte Carlo hemisphere sampling against the committed "
            "2 882-triangle loft; 96 AO samples + 24 sky-cone samples + 5 sun-cone "
            "samples per vertex, PCG64 seed 381"
        ),
        "reference": (
            "Physically Based Rendering 4th ed. §2.1 Monte Carlo estimator, §2.3 "
            "sampling by inversion, §6.5 triangle meshes, §10.1-10.3 texture "
            "sampling/filtering"
        ),
        "seed": seed,
        "ao_samples_per_vertex": ao_samples,
        "sky_samples_per_vertex": sky_samples,
        "sun_samples_per_vertex": sun_samples,
        "occlusion_floor": OCCLUSION_FLOOR,
        "ambient_floor": AMBIENT_FLOOR,
        "ambient_gain": AMBIENT_GAIN,
        "sun_gain": SUN_GAIN,
        "sun_direction_toward_light": [float(value) for value in SUN_DIRECTION],
        "sun_colour": [float(value) for value in SUN_COLOUR],
        "sky_cone_degrees": SKY_CONE_DEGREES,
        "sun_cone_degrees": SUN_CONE_DEGREES,
        "ray_origin_offset_m": RAY_ORIGIN_OFFSET_M,
        "max_ray_distance_m": MAX_RAY_DISTANCE_M,
        "colour_space": "linear multiplier: unshaded swatch albedo x vertex colour",
        "vertex_count": len(records),
        "vertices": records,
        "stats": stats,
    }


def serialise(receipt: dict) -> bytes:
    return (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode("utf-8")


def main() -> int:
    arguments = parse()
    geometry = load_json(arguments.geometry)
    receipt = bake(
        geometry,
        arguments.seed,
        arguments.ao_samples,
        arguments.sky_samples,
        arguments.sun_samples,
    )
    payload = serialise(receipt)
    if arguments.check:
        if not arguments.out.is_file():
            print(f"MISSING {arguments.out}")
            return 1
        if arguments.out.read_bytes() != payload:
            print(f"MISMATCH {arguments.out}")
            return 1
        print(f"MATCH {hashlib.sha256(payload).hexdigest()}")
        return 0
    arguments.out.parent.mkdir(parents=True, exist_ok=True)
    arguments.out.write_bytes(payload)
    stats = receipt["stats"]
    print(
        f"Wrote {arguments.out.relative_to(ROOT)}: "
        f"vertices={receipt['vertex_count']} "
        f"ao {stats['ao_min']}..{stats['ao_max']} mean {stats['ao_mean']} "
        f"colour {stats['colour_min']}..{stats['colour_max']} mean {stats['colour_mean']} "
        f"warm_top_delta={stats['warm_top_delta']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
