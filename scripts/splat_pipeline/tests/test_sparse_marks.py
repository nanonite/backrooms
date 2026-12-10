"""Tests for the sparse connected strata-cluster layer (issue 393)."""

from __future__ import annotations

import numpy as np
import pixel_detail
import pytest
import sparse_marks as marks


def _base(width: int = 192, height: int = 96) -> np.ndarray:
    """A synthetic wall sheet with two horizontal strata bands."""
    rows = np.linspace(0.34, 0.56, height)[:, None, None]
    columns = np.linspace(0.0, 1.0, width)[None, :, None]
    rgb = rows * (1.0 - 0.12 * columns) + 0.02 * columns
    rgb = np.repeat(rgb, 3, axis=2)
    for band_row in (30, 70):
        rgb[band_row - 2 : band_row + 2] *= 0.72
    return np.clip(rgb * 255.0, 0.0, 255.0).astype(np.uint8)


def _grid(width: int = 192, height: int = 96) -> pixel_detail.TexelGrid:
    return pixel_detail.TexelGrid(
        width=width, height=height, u_span_m=8.0, v_span_m=4.0
    )


def _config(**changes):
    payload = {
        "name": "test",
        "seed": 393,
        "min_distance_cells": 5,
        "band_threshold": 0.5,
        "band_center_chance": 0.9,
        "cavity_center_chance": 0.02,
        "cavity_threshold": 0.8,
        "length_cells": (3, 6),
        "thick_chance": 0.0,
        "amplitude": 0.2,
    }
    payload.update(changes)
    return marks.SparseMarkConfig(**payload)


def test_same_seed_same_bytes() -> None:
    first = marks.generate(_base(), _grid(), _config())
    second = marks.generate(_base(), _grid(), _config())
    assert first.image.tobytes() == second.image.tobytes()
    assert first.png_bytes() == second.png_bytes()
    assert first.pixel_sha256 == second.pixel_sha256


def test_different_seed_changes_bytes() -> None:
    first = marks.generate(_base(), _grid(), _config())
    second = marks.generate(_base(), _grid(), _config(seed=394))
    assert first.pixel_sha256 != second.pixel_sha256


def test_output_shape_and_headroom() -> None:
    result = marks.generate(_base(), _grid(), _config())
    assert result.image.shape == (96, 192, 3)
    assert result.image.dtype == np.uint8
    assert int(result.image.min()) >= 14
    assert result.stats["darkest_channel_255"] >= 14


def test_marks_are_authored_on_the_compositor_block() -> None:
    result = marks.generate(_base(), _grid(), _config())
    block = result.config.pixel_block
    low = result.detail_low
    full = result.detail
    for row in range(0, full.shape[0] - block + 1, block):
        for column in range(0, full.shape[1] - block + 1, block):
            assert np.allclose(
                full[row : row + block, column : column + block],
                low[row // block, column // block],
            )
    assert np.allclose(full[::block, ::block], low)


def test_clusters_are_connected_and_at_least_two_cells() -> None:
    result = marks.generate(_base(), _grid(), _config())
    assert result.clusters
    for cluster in result.clusters:
        assert len(cluster.cells) >= 2
        assert len(set(cluster.cells)) == len(cluster.cells)
        cell_set = set(cluster.cells)
        # every cell is four-connected to another cell of the same cluster
        connected = sum(
            1
            for x, y in cluster.cells
            if any(
                (x + dx, y + dy) in cell_set
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
            )
        )
        assert connected == len(cluster.cells)


def test_centres_respect_the_minimum_distance() -> None:
    grid = _grid()
    config = _config(min_distance_cells=5)
    result = marks.generate(_base(), grid, config)
    positions = [(cluster.x, cluster.y) for cluster in result.clusters]
    for index, (x, y) in enumerate(positions):
        for other_x, other_y in positions[index + 1 :]:
            dx = abs(x - other_x)
            dx = min(dx, grid.width - dx)
            dy = abs(y - other_y)
            assert dx * dx + dy * dy >= config.min_distance_cells**2


def test_marks_are_longer_along_the_band_than_across_it() -> None:
    result = marks.generate(_base(), _grid(), _config())
    lengths = [cluster.length_cells for cluster in result.clusters]
    assert max(lengths) > result.config.thickness_cells
    assert result.stats["cluster_lengths_cells"]["mean"] > 2.0


def test_marks_follow_the_source_bands() -> None:
    result = marks.generate(_base(), _grid(), _config())
    assert result.stats["covered_band_mean"] > result.stats["global_band_mean"]
    assert result.stats["covered_band_mean"] / result.stats["global_band_mean"] > 1.5


def test_detail_budget_match_converges() -> None:
    base = _base()
    grid = _grid()
    result, history = marks.match_detail_budget(
        base, grid, _config(), target_mean_abs_rgb_diff=1.0, tolerance=0.02
    )
    measured = float(result.stats["mean_abs_rgb_diff_255"])
    assert abs(measured - 1.0) <= 0.02 * 1.0
    assert history[-1]["mean_abs_rgb_diff"] == pytest.approx(measured, abs=0.01)


def test_detail_field_is_a_flat_pixel_art_ramp() -> None:
    result = marks.generate(_base(), _grid(), _config(detail_levels=4))
    values = np.unique(np.round(result.detail_low, 6))
    assert values.size <= 2 * 4 + 1
    assert values.size >= 2


def test_spec_round_trip_and_drift_rejection() -> None:
    spec = marks.spec_document()
    marks.validate_spec(spec)
    drifted = dict(spec)
    drifted["marks"] = dict(spec["marks"])
    drifted["marks"]["band_threshold"] = 0.99
    with pytest.raises(ValueError):
        marks.validate_spec(drifted)


def test_config_validation_rejects_bad_values() -> None:
    with pytest.raises(ValueError):
        _config(length_cells=(1, 4))
    with pytest.raises(ValueError):
        _config(min_distance_cells=0)
    with pytest.raises(ValueError):
        _config(tone_levels=())
    with pytest.raises(ValueError):
        _config(mask_recipe="not_a_material")


def test_palette_toggle_is_sixteen_entries_and_deterministic() -> None:
    result = marks.generate(_base(), _grid(), _config())
    composite = marks.composite_sheet(_base(), result)
    first, receipt = marks.apply_surface_palette(composite, 16, 393)
    second, _ = marks.apply_surface_palette(composite, 16, 393)
    assert np.array_equal(first, second)
    assert receipt["entries"] == 16
    assert receipt["distinct_output_colours"] <= 16
    assert sum(receipt["index_histogram"]) == first.shape[0] * first.shape[1]


def test_framebuffer_toggle_lands_on_five_bit_levels() -> None:
    result = marks.generate(_base(), _grid(), _config())
    composite = marks.composite_sheet(_base(), result)
    first, receipt = marks.apply_framebuffer_555(composite, True, 3)
    second, _ = marks.apply_framebuffer_555(composite, True, 3)
    assert np.array_equal(first, second)
    assert receipt["levels_per_channel"] == 32
    values = np.round(first * 255.0).astype(np.int64)
    assert np.all(values % 8 == 4)


def test_density_reports_compositor_pixels() -> None:
    grid = _grid()
    density = marks.cluster_density(_config(), grid)
    assert density["pixel_block_texels"] == 3
    assert density["mark_thickness_compositor_px_at_2_5_m"] > 1.0
    assert (
        density["mark_length_compositor_px_at_2_5_m"][0]
        < density["mark_length_compositor_px_at_2_5_m"][1]
    )
