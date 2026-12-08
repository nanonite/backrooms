#!/usr/bin/env python3
"""Tests for the Blender-route cleanup decision (#375).

The Blender add-on applies these masks; the evidence run reads the counts back.
These tests pin the properties the report relies on:

* the crop-only variant is exactly :func:`splat_cleanup.compute_keep_mask`;
* the floater stage keeps a dense surface and drops an isolated speck;
* the floater threshold is an explicit voxel and count, not a percentile;
* per-stage counts are disjoint and sum to the number removed;
* the node translation is ``M * (kept - source)`` in world metres.

Run with: python3 -m pytest scripts/splat_pipeline/tests/test_blender_splat_cleanup.py -v
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

PIPELINE_DIR = Path(__file__).resolve().parent.parent
ADDON_DIR = PIPELINE_DIR.parent / "blender_splat_cleanup_addon"
sys.path.insert(0, str(PIPELINE_DIR))
sys.path.insert(0, str(ADDON_DIR))

import decision as cleanup
import splat_cleanup

ROOM_MIN = (-5.0, -0.9, -5.0)
ROOM_MAX = (5.0, 1.5, 5.0)


def surface_grid(count: int = 20, spacing: float = 0.05) -> np.ndarray:
    """A flat patch of splats on the floor, dense at any 0.20 m voxel."""
    axis = np.arange(count, dtype=np.float64) * spacing
    x, z = np.meshgrid(axis, axis)
    return np.column_stack([x.ravel(), np.full(x.size, 0.0), z.ravel()])


def settings(**overrides) -> cleanup.CleanupSettings:
    values = {
        "margin_m": 0.5,
        "max_extent_m": 0.30,
        "min_opacity": 0.0,
        "drop_floaters": True,
        "floater_cell_m": 0.20,
        "floater_min_splats": 3,
    }
    values.update(overrides)
    return cleanup.CleanupSettings(**values)


def test_crop_only_matches_pipeline_cleanup() -> None:
    rng = np.random.default_rng(7)
    positions = rng.uniform(low=[-8.0, -2.0, -8.0], high=[8.0, 2.0, 8.0], size=(500, 3))
    alpha = rng.uniform(0.05, 1.0, size=500)
    extent = rng.uniform(0.01, 0.6, size=500)
    mask = cleanup.compute_cleanup_mask(
        positions, alpha, extent, ROOM_MIN, ROOM_MAX, settings(drop_floaters=False)
    )
    params = splat_cleanup.CleanupParams.from_room(ROOM_MIN, ROOM_MAX, margin_m=0.5, max_extent_m=0.30)
    expected, expected_removed = splat_cleanup.compute_keep_mask(
        positions, splat_cleanup.sigmoid_opacity(np.log(alpha / (1.0 - alpha))), extent, params
    )
    assert np.array_equal(mask.keep, expected)
    for stage in splat_cleanup.STAGES:
        assert mask.removed[stage] == expected_removed[stage]
    assert mask.removed[cleanup.STAGE_FLOATER] == 0


def test_floater_stage_drops_isolated_speck_keeps_surface() -> None:
    surface = surface_grid()
    speck = np.array([[-4.0, 0.1, 4.0]])
    positions = np.vstack([surface, speck])
    alpha = np.full(len(positions), 0.9)
    extent = np.full(len(positions), 0.05)
    mask = cleanup.compute_cleanup_mask(
        positions, alpha, extent, ROOM_MIN, ROOM_MAX, settings()
    )
    assert mask.keep[:-1].all()
    assert not mask.keep[-1]
    assert mask.removed[cleanup.STAGE_FLOATER] == 1


def test_floater_stage_is_disabled_by_flag() -> None:
    surface = surface_grid()
    speck = np.array([[-4.0, 0.1, 4.0]])
    positions = np.vstack([surface, speck])
    alpha = np.full(len(positions), 0.9)
    extent = np.full(len(positions), 0.05)
    mask = cleanup.compute_cleanup_mask(
        positions, alpha, extent, ROOM_MIN, ROOM_MAX, settings(drop_floaters=False)
    )
    assert mask.keep.all()


def test_floater_threshold_is_explicit_not_percentile() -> None:
    surface = surface_grid()
    positions = np.vstack([surface, [[4.0, 0.1, 4.0]], [[4.05, 0.1, 4.05]]])
    alpha = np.full(len(positions), 0.9)
    extent = np.full(len(positions), 0.05)
    strict = cleanup.compute_cleanup_mask(
        positions, alpha, extent, ROOM_MIN, ROOM_MAX, settings(floater_min_splats=4)
    )
    loose = cleanup.compute_cleanup_mask(
        positions, alpha, extent, ROOM_MIN, ROOM_MAX, settings(floater_min_splats=2)
    )
    # The surface voxels hold many splats, so both thresholds keep them.
    assert strict.keep[:-2].all() and loose.keep[:-2].all()
    # The two specks share a voxel: at 4 they fail, at 2 they pass.
    assert not strict.keep[-2:].any()
    assert loose.keep[-2:].all()


def test_counts_are_disjoint_and_sum_to_removed() -> None:
    positions = np.array(
        [
            [0.0, 0.0, 0.0],  # kept
            [0.0, 0.0, 0.05],  # kept
            [0.0, 0.0, 0.10],  # kept
            [20.0, 0.0, 0.0],  # outside the crop
            [0.0, 0.0, 0.0],  # inside, huge extent
        ]
    )
    alpha = np.array([0.9, 0.9, 0.9, 0.9, 0.9])
    extent = np.array([0.05, 0.05, 0.05, 0.05, 1.0])
    mask = cleanup.compute_cleanup_mask(
        positions, alpha, extent, ROOM_MIN, ROOM_MAX, settings()
    )
    assert mask.removed["bounds"] == 1
    assert mask.removed["extent"] == 1
    assert sum(mask.removed.values()) == mask.source_count - mask.kept_count


def test_node_translation_maps_centroid_delta_through_the_rotation() -> None:
    rotation = np.array([[0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0]])
    source = np.array([0.1, 0.2, 0.3])
    kept = np.array([0.2, 0.0, 0.1])
    translation = cleanup.node_translation_world(rotation, 5.0, kept, source)
    expected = 5.0 * (rotation @ (kept - source))
    assert np.allclose(translation, expected)


def test_zero_delta_means_zero_translation() -> None:
    basis = np.eye(3)
    centroid = np.array([1.0, 2.0, 3.0])
    assert np.allclose(
        cleanup.node_translation_world(basis, 5.0, centroid, centroid), np.zeros(3)
    )


def test_settings_reject_negative_parameters() -> None:
    with pytest.raises(ValueError):
        cleanup.CleanupSettings(margin_m=-1.0)
    with pytest.raises(ValueError):
        cleanup.CleanupSettings(floater_cell_m=0.0)
    with pytest.raises(ValueError):
        cleanup.CleanupSettings(floater_min_splats=0)


def test_empty_cloud_is_handled() -> None:
    mask = cleanup.voxel_floater_mask(np.zeros((0, 3)))
    assert mask.shape == (0,)
