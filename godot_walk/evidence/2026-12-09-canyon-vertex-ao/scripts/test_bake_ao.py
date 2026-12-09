#!/usr/bin/env python3
"""Focused tests for the #381 vertex-AO bake math.

These tests exercise the Monte Carlo sampling, the two-sided ray caster and the
colour mapping on small synthetic geometry, so they run in about a second.  The
full-mesh determinism check is the separate ``bake_vertex_ao.py --check`` run.
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[4]
SCRIPT = (
    ROOT / "godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts/bake_vertex_ao.py"
)


def load_module():
    spec = importlib.util.spec_from_file_location("bake_vertex_ao", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bake = load_module()


def square_plane(height: float = 0.0):
    vertices = np.array(
        [
            [-100.0, height, -100.0],
            [100.0, height, -100.0],
            [100.0, height, 100.0],
            [-100.0, height, 100.0],
        ],
        dtype=np.float64,
    )
    triangles = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int64)
    return vertices, triangles


def test_unit_rows_normalises_and_keeps_zero_vectors() -> None:
    values = np.array([[3.0, 0.0, 4.0], [0.0, 0.0, 0.0]])
    result = bake.unit_rows(values)
    assert result[0] == pytest.approx([0.6, 0.0, 0.8])
    assert np.all(result[1] == 0.0)


def test_basis_is_orthonormal_to_the_normal() -> None:
    normals = bake.unit_rows(
        np.array([[0.0, 1.0, 0.0], [0.7, -0.2, 0.68], [-1.0, 0.0, 0.0]])
    )
    tangents, bitangents = bake.basis_vectors(normals)
    for index in range(normals.shape[0]):
        normal = normals[index]
        tangent = tangents[index]
        bitangent = bitangents[index]
        assert tangent @ normal == pytest.approx(0.0, abs=1e-12)
        assert bitangent @ normal == pytest.approx(0.0, abs=1e-12)
        assert tangent @ bitangent == pytest.approx(0.0, abs=1e-12)
        assert np.linalg.norm(tangent) == pytest.approx(1.0)
        assert np.linalg.norm(bitangent) == pytest.approx(1.0)


def test_cosine_hemisphere_samples_stay_above_the_surface() -> None:
    normals = bake.unit_rows(np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0]]))
    rng = np.random.Generator(np.random.PCG64(7))
    directions = bake.cosine_hemisphere_directions(normals, 4096, rng)
    assert directions.shape == (2, 4096, 3)
    heights = np.sum(directions * normals[:, None, :], axis=2)
    assert heights.min() >= -1e-12
    assert np.allclose(np.linalg.norm(directions, axis=2), 1.0)
    # A cosine-weighted hemisphere has mean cosine 2/3.
    assert heights.mean() == pytest.approx(2.0 / 3.0, abs=0.02)


def test_cosine_hemisphere_sampling_is_seeded() -> None:
    normals = np.array([[0.0, 1.0, 0.0]])
    first = bake.cosine_hemisphere_directions(
        normals, 16, np.random.Generator(np.random.PCG64(381))
    )
    second = bake.cosine_hemisphere_directions(
        normals, 16, np.random.Generator(np.random.PCG64(381))
    )
    third = bake.cosine_hemisphere_directions(
        normals, 16, np.random.Generator(np.random.PCG64(382))
    )
    assert np.array_equal(first, second)
    assert not np.array_equal(first, third)


def test_cone_directions_respect_the_half_angle() -> None:
    axis = bake.unit_rows(np.array([[0.0, 1.0, 0.0]]))
    rng = np.random.Generator(np.random.PCG64(11))
    directions = bake.cone_directions(axis, 60.0, 1, 4096, rng)
    cosine = np.sum(directions * axis[:, None, :], axis=2)
    assert cosine.min() >= math.cos(math.radians(60.0)) - 1e-12
    assert np.allclose(np.linalg.norm(directions, axis=2), 1.0)
    assert cosine.mean() > 0.6


def test_two_sided_occluder_hits_from_both_sides() -> None:
    vertices, triangles = square_plane()
    occluder = bake.Occluder(vertices, triangles)
    origins = np.array([[0.0, 1.0, 0.0], [0.0, -1.0, 0.0], [200.0, 1.0, 0.0]])
    directions = np.array([[0.0, -1.0, 0.0], [0.0, 1.0, 0.0], [0.0, -1.0, 0.0]])
    hits = occluder.hit(origins, directions, 60.0)
    assert hits.tolist() == [True, True, False]


def test_visible_fraction_is_one_above_an_open_plane() -> None:
    vertices, triangles = square_plane()
    occluder = bake.Occluder(vertices, triangles)
    origin = np.array([[0.0, 1.0, 0.0]])
    normal = np.array([[0.0, 1.0, 0.0]])
    rng = np.random.Generator(np.random.PCG64(5))
    directions = bake.cosine_hemisphere_directions(normal, 512, rng)
    visible = bake.visible_fraction(occluder, origin, directions)
    assert visible[0] == pytest.approx(1.0)


def test_visible_fraction_is_zero_facing_the_ground() -> None:
    vertices, triangles = square_plane()
    occluder = bake.Occluder(vertices, triangles)
    origin = np.array([[0.0, 1.0, 0.0]])
    normal = np.array([[0.0, -1.0, 0.0]])
    rng = np.random.Generator(np.random.PCG64(5))
    directions = bake.cosine_hemisphere_directions(normal, 512, rng)
    visible = bake.visible_fraction(occluder, origin, directions)
    assert visible[0] < 0.01


def test_a_corner_is_more_occluded_than_open_ground() -> None:
    floor_vertices, floor_triangles = square_plane()
    floor = bake.Occluder(floor_vertices, floor_triangles)
    # A wall one metre to the +x side of the probe, spanning the probe height.
    wall_vertices = np.array(
        [
            [1.0, 0.0, -20.0],
            [1.0, 0.0, 20.0],
            [1.0, 6.0, 20.0],
            [1.0, 6.0, -20.0],
        ],
        dtype=np.float64,
    )
    wall_triangles = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int64)
    corner = bake.Occluder(wall_vertices, wall_triangles)
    rng = np.random.Generator(np.random.PCG64(9))
    point = np.array([[0.0, 0.01, 0.0]])
    open_directions = bake.cosine_hemisphere_directions(
        np.array([[0.0, 1.0, 0.0]]), 1024, rng
    )
    corner_directions = bake.cosine_hemisphere_directions(
        np.array([[1.0, 0.0, 0.0]]), 1024, rng
    )
    open_visible = bake.visible_fraction(floor, point, open_directions)[0]
    corner_visible = bake.visible_fraction(corner, point, corner_directions)[0]
    assert open_visible > 0.99
    assert corner_visible < open_visible
    assert corner_visible < 0.8


def test_colour_rises_with_visibility_and_keeps_a_soft_floor() -> None:
    normals = np.array([[0.0, 1.0, 0.0], [0.0, 1.0, 0.0]])
    heights = np.array([0.0, 4.0])
    darkness = bake.colour_from_terms(
        np.array([0.0, 0.0]),
        np.array([0.0, 0.0]),
        np.array([0.0, 0.0]),
        normals,
        heights,
    )[0]
    brightness = bake.colour_from_terms(
        np.array([1.0, 1.0]),
        np.array([1.0, 1.0]),
        np.array([1.0, 1.0]),
        normals,
        heights,
    )[0]
    assert np.all(brightness > darkness)
    soft_floor = bake.AMBIENT_FLOOR * (1.0 - 0.75 * (bake.WARM_BASE + bake.WARM_TOP))
    assert darkness.min() >= soft_floor - 1e-9
    assert darkness.max() <= brightness.max()
    assert np.isfinite(brightness).all()


def test_warm_top_light_tints_the_high_vertices() -> None:
    normals = np.array([[0.0, 1.0, 0.0], [0.0, 1.0, 0.0]])
    heights = np.array([0.0, 4.4])
    colours = bake.colour_from_terms(
        np.array([0.5, 0.5]),
        np.array([0.5, 0.5]),
        np.array([0.5, 0.5]),
        normals,
        heights,
    )[0]
    bottom_red_blue = colours[0, 0] - colours[0, 2]
    top_red_blue = colours[1, 0] - colours[1, 2]
    assert top_red_blue > bottom_red_blue
    assert colours[1, 0] > colours[1, 2]
    assert colours[0, 2] > 0.0


def test_colour_channels_are_bounded() -> None:
    rng = np.random.Generator(np.random.PCG64(3))
    normals = bake.unit_rows(rng.normal(size=(200, 3)))
    heights = rng.uniform(-1.0, 6.0, size=200)
    colours = bake.colour_from_terms(
        rng.random(200), rng.random(200), rng.random(200), normals, heights
    )[0]
    assert colours.min() > 0.0
    assert colours.max() < 2.0
    assert np.isfinite(colours).all()
