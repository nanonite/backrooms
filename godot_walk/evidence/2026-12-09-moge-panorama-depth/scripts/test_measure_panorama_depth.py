"""Unit tests for the panorama cross-section geometry (no GPU, no torch)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import panorama_geometry as mpd


def test_erp_directions_axes_and_unit_norm():
    directions = mpd.erp_directions(5, 3)
    assert directions.shape == (3, 5, 3)
    assert np.allclose(np.linalg.norm(directions, axis=-1), 1.0)
    # top row is near +Z, bottom row near -Z
    assert directions[0, 0, 2] > 0.8
    assert directions[-1, 0, 2] < -0.8
    # u=0.5 -> theta=pi -> -X
    middle_column = directions[1, 2]
    assert middle_column[0] == pytest.approx(-1.0, abs=1e-6)


def test_elevation_degrees_spans_hemispheres():
    elevation = mpd.elevation_degrees(256)
    assert elevation[0] == pytest.approx(89.65, abs=0.1)
    assert elevation[-1] == pytest.approx(-89.65, abs=0.1)
    assert abs(elevation[128]) < 0.5


def _floor_plane_depth(width, height, floor_units=2.0):
    directions = mpd.erp_directions(width, height)
    elevation = mpd.elevation_degrees(height)
    with np.errstate(divide="ignore", invalid="ignore"):
        floor_depth = floor_units / -directions[..., 2]
    depth = np.where(directions[..., 2] < 0, floor_depth, np.inf)
    valid = np.isfinite(depth) & (elevation[:, None] < -10.0)
    return depth, valid, elevation


def test_estimate_floor_height_recovers_known_plane():
    depth, valid, elevation = _floor_plane_depth(64, 32, floor_units=2.0)
    points = mpd.points_from_depth(depth, mpd.erp_directions(64, 32))
    result = mpd.estimate_floor_height_units(points, valid, elevation)
    assert result["floor_height_units"] == pytest.approx(2.0, abs=1e-6)
    assert result["pixel_count"] > 100


def test_axis_widths_finds_narrow_axis_of_a_corridor():
    centres = np.arange(0.0, 360.0, 2.0) + 1.0
    radii = np.full_like(centres, 1.5)
    # corridor runs along x: looking along +-x the ray is long
    wrapped = (centres + 180.0) % 360.0 - 180.0
    radii[np.abs(wrapped) < 3.0] = 8.0
    widths = mpd.axis_widths(centres, radii)
    summary = mpd.summarise_widths(widths)
    assert summary["width_min_m"] == pytest.approx(3.0, abs=0.05)
    assert summary["argmin_axis_deg"] % 180 == pytest.approx(0.0, abs=1.0)


def test_window_median_requires_enough_bins():
    centres = np.array([0.0])
    radii = np.array([1.0])
    assert mpd._window_median(centres, radii, -15.0, 15.0, min_bins=5) is None


def test_summarise_widths_rejects_empty():
    with pytest.raises(ValueError):
        mpd.summarise_widths([])


def test_upward_geometry_fraction():
    elevation = np.array([-30.0, 0.0, 70.0, 80.0])
    depth = np.array([[1.0], [2.0], [np.inf], [4.0]])
    valid = np.isfinite(depth) & np.array([[True], [True], [True], [False]])
    result = mpd.upward_geometry(depth, valid, elevation, min_up_deg=60.0)
    assert result["total_pixels"] == 2
    assert result["valid_pixels"] == 0
    assert result["valid_fraction"] == 0.0


def test_compare_with_vggt_ratio_and_band():
    bands = {
        "waist": {"width_min_m": 3.0, "width_median_m": 3.2},
        "upper": {"width_min_m": 1.4, "width_median_m": 1.5},
    }
    vggt = {
        "width": {"per_frame_width_metres": [3.5]},
        "width_bands": {
            "waist": {"median_width_metres": 3.5},
            "upper": {"median_width_metres": 1.4},
        },
    }
    comparison = mpd.compare_with_vggt(bands, vggt)
    assert comparison["ratio_moge_min_to_station0"] == pytest.approx(3.0 / 3.5)
    assert comparison["within_25_percent_band"] is True
    assert comparison["vggt_upper_over_waist"] == pytest.approx(0.4)


def _box_canyon_depth(width=128, height=64, half_x=2.5, half_y=1.5, floor=1.6):
    directions = mpd.erp_directions(width, height)
    dx, dy, dz = directions[..., 0], directions[..., 1], directions[..., 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        candidates = np.stack(
            [
                np.where(dx > 1e-6, half_x / dx, np.inf),
                np.where(dx < -1e-6, -half_x / dx, np.inf),
                np.where(dy > 1e-6, half_y / dy, np.inf),
                np.where(dy < -1e-6, -half_y / dy, np.inf),
                np.where(dz < -1e-6, floor / -dz, np.inf),
            ],
            axis=-1,
        )
    depth = candidates.min(axis=-1)
    sky = depth > 50.0
    depth = np.where(sky, np.inf, depth)
    mask = np.isfinite(depth)
    return depth, mask


def test_measure_recovers_box_cross_section():
    depth, mask = _box_canyon_depth()
    vggt = [
        {
            "width": {"per_frame_width_metres": [3.5]},
            "width_bands": {
                "waist": {"median_width_metres": 3.5},
                "upper": {"median_width_metres": 1.4},
            },
        }
    ]
    record = mpd.measure(depth, mask, vggt)
    scale = record["scale"]
    assert scale["floor_height_units"] == pytest.approx(1.6, abs=0.03)
    assert scale["metres_per_unit"] == pytest.approx(1.0, abs=0.02)
    assert record["bands"]["waist"]["width_min_m"] == pytest.approx(3.0, abs=0.15)
    assert record["bands"]["waist"]["argmin_axis_deg"] % 180 == pytest.approx(
        0.0, abs=2.0
    )
    assert record["bands"]["upper"]["width_min_m"] == pytest.approx(3.0, abs=0.15)
    assert record["stats"]["infinite_count"] > 0
    assert 0.0 < record["upward"]["valid_fraction"] < 1.0
    assert record["comparison_376"]["within_25_percent_band"] is True


def test_measure_rejects_floorless_panorama():
    depth = np.full((32, 64), 2.0, dtype=np.float32)
    mask = np.zeros_like(depth, dtype=bool)
    with pytest.raises(ValueError):
        mpd.measure(depth, mask, [])
