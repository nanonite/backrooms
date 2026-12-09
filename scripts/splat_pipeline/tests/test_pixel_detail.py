"""Tests for the seeded procedural pixel-art detail layer (issue 387)."""

from __future__ import annotations

import numpy as np
import pixel_detail as detail
import pytest


def _base(
    width: int = 192, height: int = 96, band_row: int | None = None
) -> np.ndarray:
    """A synthetic sheet: soft vertical gradient plus an optional hard band."""
    rows = np.linspace(0.30, 0.55, height)[:, None, None]
    columns = np.linspace(0.0, 1.0, width)[None, :, None]
    rgb = rows * (1.0 - 0.15 * columns) + 0.02 * columns
    rgb = np.repeat(rgb, 3, axis=2)
    if band_row is not None:
        rgb[band_row - 3 : band_row + 3] *= 0.55
    return np.clip(rgb * 255.0, 0.0, 255.0).astype(np.uint8)


def _grid(width: int = 192, height: int = 96) -> detail.TexelGrid:
    return detail.TexelGrid(width=width, height=height, u_span_m=8.0, v_span_m=4.0)


def test_same_seed_same_bytes() -> None:
    recipe = detail.MATERIAL_RECIPES["sandstone_wall"]
    first = detail.generate(_base(), recipe, _grid(), seed=387)
    second = detail.generate(_base(), recipe, _grid(), seed=387)
    assert first.image.tobytes() == second.image.tobytes()
    assert first.png_bytes() == second.png_bytes()
    assert first.pixel_sha256 == second.pixel_sha256


def test_different_seed_changes_bytes() -> None:
    recipe = detail.MATERIAL_RECIPES["sandstone_wall"]
    first = detail.generate(_base(), recipe, _grid(), seed=387)
    second = detail.generate(_base(), recipe, _grid(), seed=388)
    assert first.pixel_sha256 != second.pixel_sha256


def test_output_shape_and_no_pure_black() -> None:
    recipe = detail.MATERIAL_RECIPES["concrete_wall"]
    result = detail.generate(_base(), recipe, _grid(), seed=1)
    assert result.image.shape == (96, 192, 3)
    assert result.image.dtype == np.uint8
    assert int(result.image.min()) > 0
    assert result.stats["darkest_channel_255"] > 0


def test_detail_is_zero_mean_and_preserves_luminance() -> None:
    recipe = detail.MATERIAL_RECIPES["sandstone_floor"]
    result = detail.generate(_base(), recipe, _grid(), seed=2)
    # ordered dithering is unbiased per texel, not per small sample
    assert abs(float(result.detail.mean())) < 1e-3
    shift = abs(
        result.stats["output_mean_luminance"] - result.stats["base_mean_luminance"]
    )
    assert shift < 0.01


def test_detail_follows_a_source_luminance_band() -> None:
    band_row = 60
    recipe = detail.MATERIAL_RECIPES["sandstone_wall"]
    banded = detail.generate(_base(band_row=band_row), recipe, _grid(), seed=3)
    assert banded.stats["detail_band_correlation"] > 0.10
    # the tick motif sits on the band *edge*, where the row gradient peaks
    edge_energy = float(np.abs(banded.detail[band_row - 3]).mean())
    away_energy = float(np.abs(banded.detail[band_row + 20]).mean())
    assert edge_energy > away_energy
    assert edge_energy > 0.0


def test_ao_ladder_bias_adds_detail_low_on_the_wall() -> None:
    recipe = detail.MATERIAL_RECIPES["sandstone_wall"]
    flat = detail.generate(_base(), recipe, _grid(), seed=4)
    occluded = detail.generate(
        _base(),
        recipe,
        _grid(),
        seed=4,
        ao_profile=[(0.0, 0.05), (4.0, 0.95)],
    )
    flat_deciles = flat.stats["detail_abs_by_height_decile"]
    occluded_deciles = occluded.stats["detail_abs_by_height_decile"]
    assert occluded_deciles[0] > flat_deciles[0]
    low_gain = occluded_deciles[0] / flat_deciles[0]
    high_gain = occluded_deciles[-1] / flat_deciles[-1]
    assert low_gain > high_gain


def test_detail_is_a_flat_pixel_art_palette() -> None:
    recipe = detail.MATERIAL_RECIPES["sandstone_wall"]
    result = detail.generate(_base(), recipe, _grid(), seed=5)
    tones = np.unique(result.detail)
    assert 0 < tones.size <= 2 * recipe.detail_levels + 1
    steps = np.diff(tones)
    if steps.size:
        assert float(steps.min()) > 0.0


def test_marks_are_authored_on_the_compositor_block() -> None:
    recipe = detail.MATERIAL_RECIPES["sandstone_wall"]
    block = recipe.pixel_block
    result = detail.generate(_base(), recipe, _grid(), seed=6)
    field = result.detail
    assert field.shape[0] % block == 0 or field.shape[0] > 0
    rows = field[: field.shape[0] - field.shape[0] % block, :]
    blocks = rows.reshape(rows.shape[0] // block, block, -1)
    assert np.allclose(blocks, blocks[:, :1, :])
    columns = field[:, : field.shape[1] - field.shape[1] % block]
    blocks = columns.reshape(-1, columns.shape[1] // block, block)
    assert np.allclose(blocks, blocks[:, :, :1])


def test_spec_round_trip_and_drift_rejection() -> None:
    spec = detail.spec_document()
    detail.validate_spec(spec)
    recipes = detail.recipes_from_spec(spec)
    assert set(recipes) == set(detail.MATERIAL_RECIPES)
    drifted = detail.spec_document()
    drifted["materials"]["sandstone_wall"]["tick_amplitude"] += 0.01
    with pytest.raises(ValueError, match="drifted"):
        detail.validate_spec(drifted)


def test_recipe_validation_rejects_bad_values() -> None:
    with pytest.raises(ValueError, match="band_axis"):
        detail.SurfaceRecipe(
            **{
                **detail.MATERIAL_RECIPES["sandstone_wall"].as_dict(),
                "tick_amplitude": 0.0,
                "band_axis": "diagonal",
            }
        )
    with pytest.raises(ValueError, match="negative"):
        detail.SurfaceRecipe(
            **{
                **detail.MATERIAL_RECIPES["sandstone_wall"].as_dict(),
                "crack_amplitude": -0.1,
            }
        )


def test_detail_density_reports_clamped_motifs() -> None:
    grid = detail.TexelGrid(width=10, height=40, u_span_m=100.0, v_span_m=10.0)
    report = detail.detail_density(detail.MATERIAL_RECIPES["concrete_wall"], grid)
    assert report["texel_density_px_per_m_u"] == pytest.approx(0.1)
    assert "strata_tick_length" in report["clamped_motifs"]
    assert report["pixel_block_texels"] == 3


def test_compositor_palette_dither_survives_a_three_pixel_block() -> None:
    """A 24-level ordered-dithered composite averages back to continuous tone."""
    rng = np.random.default_rng(7)
    image = rng.random((64, 64, 3)) * 0.4 + 0.25
    snapped = detail._snap_ordered(image, detail.COMPOSITOR_COLOR_LEVELS, 4)

    def block_mean(values: np.ndarray) -> np.ndarray:
        height = values.shape[0] // 3 * 3
        width = values.shape[1] // 3 * 3
        reshaped = values[:height, :width].reshape(height // 3, 3, width // 3, 3, 3)
        return reshaped.mean(axis=(1, 3))

    error = np.abs(block_mean(snapped) - block_mean(image)).mean()
    assert error < 2.0 / 255.0
    assert float(snapped.min()) >= 1.0 / detail.COMPOSITOR_COLOR_LEVELS
