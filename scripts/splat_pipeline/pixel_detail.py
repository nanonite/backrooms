"""Seeded procedural pixel-art detail for the measured-loft surface sheets.

The measured loft rooms (#383 hall, #385 canyon) sample photographic swatch
sheets at a *source* density of 40-125 px/m, then stretch a crop over a
metre-scale UV run.  The shipped sheet is therefore larger than the source
detail it holds: the canyon wall sheet is 108.8 px/m while the rock crop it was
built from is 42.5 px/m.  A PSX target (``pixel_size 3``, ``color_levels 24``)
does not need that gap interpolated; it is where procedural pixel-art marks
belong.

This module adds a deterministic, UV-keyed high-frequency layer to an existing
sheet:

* the *low-frequency colour* stays the source swatch (the layer is zero-mean, so
  the sheet's mean luminance and chroma are preserved to rounding);
* the *high-frequency marks* are drawn in texel space, at sizes declared in
  metres and converted using the sheet's own texel density per surface;
* the masks that place them come from the source structure itself - luminance
  bands and their gradients, local cavity (blur-minus-luminance), the vertical
  height run of a wall sheet, and optionally a per-height ambient-occlusion
  ladder read from an ``ao_bake.json``;
* the detail tones are quantised to a small pixel-art palette and the composite
  is ordered-dithered (4x4 Bayer) to the compositor's ``color_levels``.

Every random value is a hash of ``(seed, layer, x, y)`` computed in 64-bit
integer arithmetic, so the same seed and the same input produce the same bytes
regardless of drawing order, thread count or accumulator state.  No RNG stream
object is used and no transcendental function is called on the numeric path,
which keeps the output stable across numpy builds.

Only synthetic detail is produced here: no source frame, no model, no new
photograph is involved.  The caller writes new sheet files; nothing in this
module touches a library room or a frozen file.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np

SCHEMA_VERSION = 1

#: The project PSX compositor settings the palette stage is matched to.
COMPOSITOR_PIXEL_SIZE = 3
COMPOSITOR_COLOR_LEVELS = 24

_MASK64 = (1 << 64) - 1
_HASH_A = 0x9E3779B97F4A7C15
_HASH_B = 0xC2B2AE3D27D4EB4F
_HASH_C = 0x165667B19E3779F9
_HASH_D = 0x27D4EB2F165667C5
_MUL1 = 0xBF58476D1CE4E5B9
_MUL2 = 0x94D049BB133111EB
_UNIT_SCALE = 1.0 / 9007199254740992.0

#: Repeated structural motifs, indexed by layer so they cannot collide.
_LAYER_TICK = 2
_LAYER_GRIT = 3
_LAYER_STAIN = 4
_LAYER_STREAK = 5
_LAYER_EDGE = 6
_LAYER_CRACK = 7
_LAYER_SEAM = 8

_LUMINANCE = np.array([0.2126, 0.7152, 0.0722], dtype=np.float64)


def _bayer_matrix(size: int) -> np.ndarray:
    """Return an ``size x size`` Bayer threshold matrix in ``[0, 1)``."""
    if size not in (2, 4, 8):
        raise ValueError(f"unsupported dither size {size}; use 2, 4 or 8")
    matrix = np.zeros((1, 1), dtype=np.int64)
    while matrix.shape[0] < size:
        matrix = np.block(
            [
                [4 * matrix, 4 * matrix + 2],
                [4 * matrix + 3, 4 * matrix + 1],
            ]
        )
    return (matrix.astype(np.float64) + 0.5) / float(matrix.size)


@dataclass(frozen=True)
class TexelGrid:
    """A sheet's texel grid and the world span each axis covers."""

    width: int
    height: int
    u_span_m: float
    v_span_m: float

    def __post_init__(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValueError("texel grid must be positive")
        if self.u_span_m <= 0.0 or self.v_span_m <= 0.0:
            raise ValueError("texel grid spans must be positive")

    @property
    def px_per_m_u(self) -> float:
        return self.width / self.u_span_m

    @property
    def px_per_m_v(self) -> float:
        return self.height / self.v_span_m

    def as_dict(self) -> dict[str, Any]:
        return {
            "width": self.width,
            "height": self.height,
            "u_span_m": round(self.u_span_m, 4),
            "v_span_m": round(self.v_span_m, 4),
            "px_per_m_u": round(self.px_per_m_u, 3),
            "px_per_m_v": round(self.px_per_m_v, 3),
            "texel_mm_u": round(1000.0 / self.px_per_m_u, 2),
            "texel_mm_v": round(1000.0 / self.px_per_m_v, 2),
        }


@dataclass(frozen=True)
class SurfaceRecipe:
    """One material recipe: which marks, how big, how strong, what tone."""

    name: str
    family: str
    band_axis: str
    v_is_height: bool
    grit_amplitude: float
    grit_cell_px: float
    tick_amplitude: float
    tick_length_m: float
    tick_density: float
    crack_count: int
    crack_length_m: float
    crack_amplitude: float
    seam_spacing_m: float
    seam_amplitude: float
    seam_horizontal_v: float
    stain_amplitude: float
    stain_cell_m: float
    streak_amplitude: float
    edge_wear_amplitude: float
    ao_strength: float
    tint: tuple[float, float, float]
    detail_levels: int = 6
    final_levels: int = 0
    dither_size: int = 4
    pixel_block: int = COMPOSITOR_PIXEL_SIZE
    min_channel: float = 1.0 / COMPOSITOR_COLOR_LEVELS

    def __post_init__(self) -> None:
        if self.band_axis not in ("horizontal", "vertical"):
            raise ValueError(f"{self.name}: band_axis must be horizontal or vertical")
        if len(self.tint) != 3:
            raise ValueError(f"{self.name}: tint must have three channels")
        for name in (
            "grit_amplitude",
            "tick_amplitude",
            "crack_amplitude",
            "seam_amplitude",
            "stain_amplitude",
            "streak_amplitude",
            "edge_wear_amplitude",
        ):
            if getattr(self, name) < 0.0:
                raise ValueError(f"{self.name}: {name} must not be negative")
        if not 0.0 <= self.ao_strength <= 1.0:
            raise ValueError(f"{self.name}: ao_strength must be in [0, 1]")
        if self.final_levels > 1 and self.min_channel <= 0.0:
            raise ValueError(f"{self.name}: min_channel must be positive")
        if self.pixel_block < 1:
            raise ValueError(f"{self.name}: pixel_block must be at least one texel")

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["tint"] = [round(value, 4) for value in self.tint]
        return data


#: Built-in recipes.  Sizes are metres so they survive a change of sheet size;
#: amplitudes are absolute sRGB units applied multiplicatively.
MATERIAL_RECIPES: dict[str, SurfaceRecipe] = {
    "sandstone_wall": SurfaceRecipe(
        name="sandstone_wall",
        family="sandstone",
        band_axis="horizontal",
        v_is_height=True,
        grit_amplitude=0.018,
        grit_cell_px=1.6,
        tick_amplitude=0.160,
        tick_length_m=0.45,
        tick_density=0.30,
        crack_count=4,
        crack_length_m=2.20,
        crack_amplitude=0.280,
        seam_spacing_m=0.0,
        seam_amplitude=0.0,
        seam_horizontal_v=-1.0,
        stain_amplitude=0.080,
        stain_cell_m=0.55,
        streak_amplitude=0.050,
        edge_wear_amplitude=0.100,
        ao_strength=0.55,
        tint=(1.00, 0.90, 0.74),
    ),
    "sandstone_floor": SurfaceRecipe(
        name="sandstone_floor",
        family="sandstone",
        band_axis="horizontal",
        v_is_height=False,
        grit_amplitude=0.022,
        grit_cell_px=1.4,
        tick_amplitude=0.090,
        tick_length_m=0.80,
        tick_density=0.36,
        crack_count=3,
        crack_length_m=1.80,
        crack_amplitude=0.220,
        seam_spacing_m=0.0,
        seam_amplitude=0.0,
        seam_horizontal_v=-1.0,
        stain_amplitude=0.080,
        stain_cell_m=0.80,
        streak_amplitude=0.0,
        edge_wear_amplitude=0.050,
        ao_strength=0.25,
        tint=(1.00, 0.92, 0.78),
    ),
    "concrete_wall": SurfaceRecipe(
        name="concrete_wall",
        family="concrete",
        band_axis="vertical",
        v_is_height=True,
        grit_amplitude=0.014,
        grit_cell_px=1.5,
        tick_amplitude=0.090,
        tick_length_m=0.20,
        tick_density=0.26,
        crack_count=5,
        crack_length_m=1.80,
        crack_amplitude=0.240,
        seam_spacing_m=0.0,
        seam_amplitude=0.0,
        seam_horizontal_v=0.60,
        stain_amplitude=0.060,
        stain_cell_m=0.90,
        streak_amplitude=0.055,
        edge_wear_amplitude=0.070,
        ao_strength=0.0,
        tint=(0.94, 0.97, 1.00),
    ),
    "concrete_floor": SurfaceRecipe(
        name="concrete_floor",
        family="concrete",
        band_axis="horizontal",
        v_is_height=False,
        grit_amplitude=0.018,
        grit_cell_px=1.3,
        tick_amplitude=0.0,
        tick_length_m=0.30,
        tick_density=0.0,
        crack_count=6,
        crack_length_m=2.60,
        crack_amplitude=0.260,
        seam_spacing_m=6.00,
        seam_amplitude=0.100,
        seam_horizontal_v=-1.0,
        stain_amplitude=0.070,
        stain_cell_m=1.60,
        streak_amplitude=0.0,
        edge_wear_amplitude=0.040,
        ao_strength=0.0,
        tint=(0.96, 0.98, 1.00),
    ),
    "concrete_ceiling": SurfaceRecipe(
        name="concrete_ceiling",
        family="concrete",
        band_axis="vertical",
        v_is_height=False,
        grit_amplitude=0.012,
        grit_cell_px=1.4,
        tick_amplitude=0.0,
        tick_length_m=0.12,
        tick_density=0.0,
        crack_count=3,
        crack_length_m=1.40,
        crack_amplitude=0.180,
        seam_spacing_m=0.0,
        seam_amplitude=0.0,
        seam_horizontal_v=-1.0,
        stain_amplitude=0.050,
        stain_cell_m=1.20,
        streak_amplitude=0.050,
        edge_wear_amplitude=0.040,
        ao_strength=0.0,
        tint=(0.96, 0.98, 1.00),
    ),
}


# --------------------------------------------------------------------------
# deterministic integer hashing


def _hash64(seed: int, layer: int, x: Any, y: Any) -> np.ndarray:
    """SplitMix64-style hash of a coordinate and a (seed, layer) pair."""
    xa = np.asarray(x, dtype=np.uint64)
    ya = np.asarray(y, dtype=np.uint64)
    base = ((int(seed) * _HASH_A) & _MASK64) ^ ((int(layer) * _HASH_B) & _MASK64)
    with np.errstate(over="ignore"):
        value = np.uint64(base) + xa * np.uint64(_HASH_C) + ya * np.uint64(_HASH_D)
        value = value ^ (value >> np.uint64(30))
        value = value * np.uint64(_MUL1)
        value = value ^ (value >> np.uint64(27))
        value = value * np.uint64(_MUL2)
        value = value ^ (value >> np.uint64(31))
    return value


def _unit(seed: int, layer: int, x: Any, y: Any) -> np.ndarray:
    """Uniform ``[0, 1)`` value from the integer hash."""
    return (_hash64(seed, layer, x, y) >> np.uint64(11)).astype(
        np.float64
    ) * _UNIT_SCALE


def _unit_scalar(seed: int, layer: int, x: int, y: int) -> float:
    return float(_unit(seed, layer, x, y))


# --------------------------------------------------------------------------
# array helpers


def _as_float_rgb(base_rgb: np.ndarray) -> np.ndarray:
    array = np.asarray(base_rgb)
    if array.ndim != 3 or array.shape[2] not in (3, 4):
        raise ValueError("base sheet must be H x W x 3 or H x W x 4")
    array = array[:, :, :3]
    if array.dtype == np.uint8:
        return array.astype(np.float64) / 255.0
    return np.clip(array.astype(np.float64), 0.0, 1.0)


def _luminance(rgb: np.ndarray) -> np.ndarray:
    return rgb @ _LUMINANCE


def _box_blur_axis(values: np.ndarray, radius: int, axis: int) -> np.ndarray:
    if radius <= 0:
        return values
    padded = np.pad(
        values,
        [(radius, radius) if i == axis else (0, 0) for i in range(values.ndim)],
        mode="edge",
    )
    cumulative = np.cumsum(padded, axis=axis)
    zeros_shape = list(cumulative.shape)
    zeros_shape[axis] = 1
    cumulative = np.concatenate([np.zeros(zeros_shape), cumulative], axis=axis)
    count = values.shape[axis]
    window = 2 * radius + 1
    upper = np.take(cumulative, np.arange(window, window + count), axis=axis)
    lower = np.take(cumulative, np.arange(0, count), axis=axis)
    return (upper - lower) / float(window)


def _blur(values: np.ndarray, radius: int) -> np.ndarray:
    return _box_blur_axis(_box_blur_axis(values, radius, 0), radius, 1)


def _normalise(values: np.ndarray, percentile: float = 95.0) -> np.ndarray:
    ceiling = float(np.percentile(values, percentile))
    if ceiling <= 1e-9:
        return np.zeros_like(values)
    return np.clip(values / ceiling, 0.0, 1.0)


def _correlation(first: np.ndarray, second: np.ndarray) -> float:
    a = first.reshape(-1).astype(np.float64)
    b = second.reshape(-1).astype(np.float64)
    a = a - a.mean()
    b = b - b.mean()
    denominator = float(np.sqrt((a * a).sum() * (b * b).sum()))
    if denominator <= 1e-12:
        return 0.0
    return float((a * b).sum() / denominator)


def _low_frequency_isotropy(gray: np.ndarray, radius: int = 8) -> float:
    """Gradient isotropy of the blurred image: the low-frequency smear only."""
    return _gradient_isotropy(_blur(gray, radius))


def _gradient_isotropy(values: np.ndarray) -> float:
    horizontal = float(np.abs(np.diff(values, axis=1)).mean())
    vertical = float(np.abs(np.diff(values, axis=0)).mean())
    if vertical <= 1e-12:
        return 0.0
    return horizontal / vertical


def _value_noise(
    grid: TexelGrid,
    cell_x: float,
    cell_y: float,
    seed: int,
    layer: int,
) -> np.ndarray:
    """Smooth value noise on a lattice measured in texels."""
    cell_x = max(float(cell_x), 1.0)
    cell_y = max(float(cell_y), 1.0)
    ys, xs = np.meshgrid(
        np.arange(grid.height, dtype=np.float64),
        np.arange(grid.width, dtype=np.float64),
        indexing="ij",
    )
    fx = xs / cell_x
    fy = ys / cell_y
    ix = np.floor(fx).astype(np.int64)
    iy = np.floor(fy).astype(np.int64)
    tx = fx - ix
    ty = fy - iy
    sx = tx * tx * (3.0 - 2.0 * tx)
    sy = ty * ty * (3.0 - 2.0 * ty)
    v00 = _unit(seed, layer, ix, iy)
    v10 = _unit(seed, layer, ix + 1, iy)
    v01 = _unit(seed, layer, ix, iy + 1)
    v11 = _unit(seed, layer, ix + 1, iy + 1)
    top = v00 + (v10 - v00) * sx
    bottom = v01 + (v11 - v01) * sx
    return top + (bottom - top) * sy


# --------------------------------------------------------------------------
# structure masks


@dataclass(frozen=True)
class StructureMasks:
    band: np.ndarray
    sign: np.ndarray
    cavity: np.ndarray
    weight: np.ndarray

    def summary(self) -> dict[str, float]:
        return {
            "band_mean": round(float(self.band.mean()), 6),
            "cavity_mean": round(float(self.cavity.mean()), 6),
            "weight_mean": round(float(self.weight.mean()), 6),
            "weight_min": round(float(self.weight.min()), 6),
            "weight_max": round(float(self.weight.max()), 6),
        }


def _structure_masks(
    luminance: np.ndarray,
    recipe: SurfaceRecipe,
    grid: TexelGrid,
    ao_profile: Sequence[tuple[float, float]] | None,
) -> StructureMasks:
    height, width = luminance.shape
    if recipe.band_axis == "horizontal":
        profile = _box_blur_axis(luminance, 2, axis=1).mean(axis=1)
        gradient = np.diff(profile, prepend=profile[0])
        band = _normalise(np.abs(gradient))
        band_full = np.broadcast_to(band[:, None], (height, width)).copy()
        sign_full = np.broadcast_to(np.sign(gradient)[:, None], (height, width)).copy()
    else:
        profile = _box_blur_axis(luminance, 2, axis=0).mean(axis=0)
        gradient = np.diff(profile, prepend=profile[0])
        band = _normalise(np.abs(gradient))
        band_full = np.broadcast_to(band[None, :], (height, width)).copy()
        sign_full = np.broadcast_to(np.sign(gradient)[None, :], (height, width)).copy()

    cavity = _normalise(np.clip(_blur(luminance, 4) - luminance, 0.0, None))

    vertical = np.linspace(0.0, 1.0, height, dtype=np.float64)[:, None]
    vertical = np.broadcast_to(vertical, (height, width)).copy()
    if recipe.v_is_height:
        weight = 1.0 - vertical
    else:
        weight = np.full((height, width), 0.55, dtype=np.float64)

    if recipe.ao_strength > 0.0 and ao_profile and recipe.v_is_height:
        heights = np.asarray([entry[0] for entry in ao_profile], dtype=np.float64)
        values = np.asarray([entry[1] for entry in ao_profile], dtype=np.float64)
        order = np.argsort(heights)
        heights = heights[order]
        values = values[order]
        row_heights = np.linspace(0.0, grid.v_span_m, height, dtype=np.float64)
        row_ao = np.interp(row_heights, heights, values)
        occlusion = 1.0 - _normalise(row_ao, percentile=98.0)
        occlusion_full = np.broadcast_to(occlusion[:, None], (height, width))
        weight = (
            weight * (1.0 - recipe.ao_strength) + occlusion_full * recipe.ao_strength
        )

    return StructureMasks(
        band=band_full,
        sign=sign_full,
        cavity=cavity,
        weight=np.clip(weight, 0.0, 1.0),
    )


# --------------------------------------------------------------------------
# motifs


def _tick_field(
    grid: TexelGrid,
    recipe: SurfaceRecipe,
    masks: StructureMasks,
    seed: int,
) -> np.ndarray:
    """Short dashes along the strata/panelling direction, on band edges."""
    if recipe.tick_amplitude <= 0.0 or recipe.tick_density <= 0.0:
        return np.zeros((grid.height, grid.width), dtype=np.float64)
    along_u = recipe.band_axis == "horizontal"
    if along_u:
        length_px = recipe.tick_length_m * grid.px_per_m_u
        along = np.arange(grid.width, dtype=np.int64)[None, :]
        across = np.arange(grid.height, dtype=np.int64)[:, None]
    else:
        length_px = recipe.tick_length_m * grid.px_per_m_v
        along = np.arange(grid.height, dtype=np.int64)[:, None]
        across = np.arange(grid.width, dtype=np.int64)[None, :]
    period = max(2, round(length_px))
    cell = along // period
    visible = _unit(seed, _LAYER_TICK, cell, across) < recipe.tick_density
    strength = 0.55 + 0.90 * _unit(seed, _LAYER_TICK + 64, cell, across)
    density = np.where(visible, strength, 0.0)
    return recipe.tick_amplitude * masks.sign * masks.band * density


def _grit_field(
    grid: TexelGrid,
    recipe: SurfaceRecipe,
    masks: StructureMasks,
    seed: int,
) -> np.ndarray:
    if recipe.grit_amplitude <= 0.0:
        return np.zeros((grid.height, grid.width), dtype=np.float64)
    cell = recipe.grit_cell_px
    noise = _value_noise(grid, cell, cell, seed, _LAYER_GRIT)
    fine = _unit(
        seed,
        _LAYER_GRIT + 64,
        np.arange(grid.width)[None, :],
        np.arange(grid.height)[:, None],
    )
    mixed = 0.6 * (noise - 0.5) + 0.4 * (fine - 0.5)
    return recipe.grit_amplitude * 2.0 * mixed * (1.0 - 0.45 * masks.cavity)


def _stain_field(
    grid: TexelGrid,
    recipe: SurfaceRecipe,
    masks: StructureMasks,
    seed: int,
) -> np.ndarray:
    if recipe.stain_amplitude <= 0.0:
        return np.zeros((grid.height, grid.width), dtype=np.float64)
    cell_u = recipe.stain_cell_m * grid.px_per_m_u
    cell_v = recipe.stain_cell_m * grid.px_per_m_v
    blobs = _value_noise(grid, cell_u, cell_v, seed, _LAYER_STAIN)
    signed = (blobs - 0.5) * 2.0
    clustered = np.where(signed > 0.25, signed, 0.0) + 0.65 * np.where(
        signed < -0.15, signed, 0.0
    )
    return (
        recipe.stain_amplitude
        * clustered
        * (0.35 + 0.65 * masks.cavity)
        * (0.40 + 0.60 * masks.weight)
    )


def _streak_field(
    grid: TexelGrid,
    recipe: SurfaceRecipe,
    masks: StructureMasks,
    seed: int,
) -> np.ndarray:
    if recipe.streak_amplitude <= 0.0:
        return np.zeros((grid.height, grid.width), dtype=np.float64)
    thin = 0.04 * grid.px_per_m_u
    long = 0.60 * grid.px_per_m_v
    streaks = _value_noise(grid, max(thin, 1.0), max(long, 1.0), seed, _LAYER_STREAK)
    signed = (streaks - 0.55) * 2.0
    falloff = (
        1.0 - masks.weight if recipe.v_is_height else np.full_like(masks.weight, 0.6)
    )
    return recipe.streak_amplitude * signed * (0.30 + 0.70 * falloff)


def _edge_field(
    grid: TexelGrid,
    recipe: SurfaceRecipe,
    masks: StructureMasks,
    seed: int,
) -> np.ndarray:
    if recipe.edge_wear_amplitude <= 0.0:
        return np.zeros((grid.height, grid.width), dtype=np.float64)
    grain = _unit(
        seed,
        _LAYER_EDGE,
        np.arange(grid.width)[None, :],
        np.arange(grid.height)[:, None],
    )
    along_band = masks.band * masks.band * (0.5 + 0.5 * grain)
    field = recipe.edge_wear_amplitude * along_band
    if recipe.v_is_height:
        rows = np.linspace(0.0, 1.0, grid.height, dtype=np.float64)[:, None]
        floor_line = np.clip(1.0 - rows / 0.03, 0.0, 1.0)
        field = field + recipe.edge_wear_amplitude * 1.2 * floor_line
    return field


def _seam_field(
    grid: TexelGrid,
    recipe: SurfaceRecipe,
    seed: int,
) -> np.ndarray:
    """Construction seams: periodic vertical joints and one horizontal rail."""
    field = np.zeros((grid.height, grid.width), dtype=np.float64)
    if recipe.seam_amplitude <= 0.0:
        return field
    spacing_px = recipe.seam_spacing_m * grid.px_per_m_u
    if spacing_px >= 2.0:
        count = int(grid.width // spacing_px)
        strong = 0.55 + 0.45 * _unit(seed, _LAYER_SEAM, np.arange(count + 1), 0)
        for index in range(count + 1):
            jitter = int(_unit_scalar(seed, _LAYER_SEAM + 32, index, 1) * 3.0) - 1
            column = round(index * spacing_px) + jitter
            if not 1 <= column < grid.width - 1:
                continue
            amplitude = recipe.seam_amplitude * float(strong[min(index, count)])
            field[:, column] -= amplitude
            field[:, column + 1] += 0.45 * amplitude
    if recipe.seam_horizontal_v >= 0.0:
        row = round(recipe.seam_horizontal_v * (grid.height - 1))
        if 1 <= row < grid.height - 1:
            field[row, :] -= recipe.seam_amplitude * 0.8
            field[row + 1, :] += 0.35 * recipe.seam_amplitude
    return field


def _crack_field(
    grid: TexelGrid,
    recipe: SurfaceRecipe,
    masks: StructureMasks,
    seed: int,
) -> np.ndarray:
    """One-texel wandering cracks with a chisel highlight on the lit side."""
    field = np.zeros((grid.height, grid.width), dtype=np.float64)
    if recipe.crack_count <= 0 or recipe.crack_amplitude <= 0.0:
        return field
    length_px = max(8, round(recipe.crack_length_m * grid.px_per_m_u))
    for index in range(recipe.crack_count):
        x = _unit_scalar(seed, _LAYER_CRACK, index, 0) * (grid.width - 1)
        y = _unit_scalar(seed, _LAYER_CRACK, index, 1) * (grid.height - 1)
        turn = (_unit_scalar(seed, _LAYER_CRACK, index, 2) - 0.5) * 0.45
        for step in range(length_px):
            if 0 <= int(y) < grid.height and 0 <= int(x) < grid.width:
                row = int(y)
                column = int(x)
                strength = recipe.crack_amplitude * float(
                    0.55 + 0.45 * _unit_scalar(seed, _LAYER_CRACK + 64, index, step)
                )
                strength *= 0.55 + 0.45 * float(masks.weight[row, column])
                field[row, column] = min(field[row, column], -strength)
                if row > 0:
                    field[row - 1, column] = max(
                        field[row - 1, column], 0.45 * strength
                    )
            turn += (_unit_scalar(seed, _LAYER_CRACK + 128, index, step) - 0.5) * 0.55
            x += 0.55 + 0.35 * turn
            y += 1.0 + 0.45 * turn
            if x < 0.0 or x >= grid.width or y >= grid.height:
                x = x % grid.width
                y = (
                    _unit_scalar(seed, _LAYER_CRACK + 192, index, step)
                    * 0.25
                    * grid.height
                )
    return field


# --------------------------------------------------------------------------
# palette


def _quantise(values: np.ndarray, levels: int, size: int = 4) -> np.ndarray:
    """Ordered-dither a signed detail field into ``2 * levels + 1`` flat tones.

    The detail marks are pixel-art tones, not smooth gradients; the 4x4 Bayer
    threshold keeps the round-off from banding inside a mark.
    """
    if levels <= 0:
        return values
    peak = float(np.abs(values).max())
    if peak <= 1e-12:
        return values
    step = peak / float(levels)
    thresholds = _bayer_matrix(size)
    tile_y = int(np.ceil(values.shape[0] / thresholds.shape[0]))
    tile_x = int(np.ceil(values.shape[1] / thresholds.shape[1]))
    tiled = np.tile(thresholds, (tile_y, tile_x))[: values.shape[0], : values.shape[1]]
    index = np.floor(values / step + tiled)
    index = np.clip(index, -float(levels), float(levels))
    return index * step


def _snap_ordered(image: np.ndarray, levels: int, size: int) -> np.ndarray:
    """Ordered-dither the composite into a ``levels``-step palette."""
    if levels <= 1:
        return image
    thresholds = _bayer_matrix(size)
    tile_y = int(np.ceil(image.shape[0] / thresholds.shape[0]))
    tile_x = int(np.ceil(image.shape[1] / thresholds.shape[1]))
    tiled = np.tile(thresholds, (tile_y, tile_x))[: image.shape[0], : image.shape[1]]
    scaled = image * float(levels)
    quantised = np.floor(scaled + tiled[..., None])
    quantised = np.clip(quantised, 1.0, float(levels - 1))
    return quantised / float(levels)


# --------------------------------------------------------------------------
# public API


@dataclass(frozen=True)
class SurfaceDetail:
    """The generated sheet plus the receipts needed to audit it."""

    image: np.ndarray
    detail: np.ndarray
    recipe: SurfaceRecipe
    grid: TexelGrid
    seed: int
    stats: dict[str, Any] = field(default_factory=dict)

    @property
    def pixel_sha256(self) -> str:
        return hashlib.sha256(np.ascontiguousarray(self.image).tobytes()).hexdigest()

    def png_bytes(self) -> bytes:
        from io import BytesIO

        from PIL import Image

        buffer = BytesIO()
        Image.fromarray(self.image, mode="RGB").save(
            buffer, format="PNG", optimize=False, compress_level=6
        )
        return buffer.getvalue()

    @property
    def png_sha256(self) -> str:
        return hashlib.sha256(self.png_bytes()).hexdigest()


def _motif_contributions(
    grid: TexelGrid,
    recipe: SurfaceRecipe,
    masks: StructureMasks,
    seed: int,
) -> dict[str, np.ndarray]:
    return {
        "strata_ticks": _tick_field(grid, recipe, masks, seed),
        "cracks": _crack_field(grid, recipe, masks, seed),
        "grit": _grit_field(grid, recipe, masks, seed),
        "panel_seams": _seam_field(grid, recipe, seed),
        "stains": _stain_field(grid, recipe, masks, seed),
        "runoff_streaks": _streak_field(grid, recipe, masks, seed),
        "edge_wear": _edge_field(grid, recipe, masks, seed),
    }


def _v_profile(values: np.ndarray, bins: int = 10) -> list[float]:
    rows = np.array_split(np.arange(values.shape[0]), bins)
    return [
        round(float(np.abs(values[chunk]).mean()), 6) for chunk in rows if chunk.size
    ]


def _structure_receipts(
    base: np.ndarray,
    image: np.ndarray,
    detail: np.ndarray,
    detail_low: np.ndarray,
    masks: StructureMasks,
) -> dict[str, Any]:
    base_luminance = _luminance(base)
    out_luminance = _luminance(image.astype(np.float64) / 255.0)
    return {
        "base_mean_luminance": round(float(base_luminance.mean()), 6),
        "output_mean_luminance": round(float(out_luminance.mean()), 6),
        "base_gradient_isotropy": round(_gradient_isotropy(base_luminance), 4),
        "output_gradient_isotropy": round(_gradient_isotropy(out_luminance), 4),
        "base_low_frequency_isotropy": round(
            _low_frequency_isotropy(base_luminance), 4
        ),
        "output_low_frequency_isotropy": round(
            _low_frequency_isotropy(out_luminance), 4
        ),
        "detail_stddev": round(float(detail_low.std()), 6),
        "detail_max_abs": round(float(np.abs(detail_low).max()), 6),
        "detail_nonzero_fraction": round(float((np.abs(detail_low) > 1e-6).mean()), 4),
        "detail_band_correlation": round(
            _correlation(np.abs(detail_low), masks.band), 4
        ),
        "detail_cavity_correlation": round(
            _correlation(np.abs(detail_low), masks.cavity), 4
        ),
        "detail_weight_correlation": round(
            _correlation(np.abs(detail_low), masks.weight), 4
        ),
        "detail_abs_by_height_decile": _v_profile(detail_low),
        "masks": masks.summary(),
    }


def _detail_resolution(
    base: np.ndarray,
    grid: TexelGrid,
    block: int,
) -> tuple[TexelGrid, np.ndarray]:
    """The coarse grid the marks are authored on, and the base at that grid.

    A PSX compositor renders at ``pixel_size`` fewer pixels per axis and
    nearest-replicates the result.  A one-texel mark on the shipped sheet is
    smaller than one compositor pixel at any normal viewing distance, so it is
    averaged away; authoring the marks on a ``block``-texel grid and
    replicating them keeps each mark a solid block that survives the compositor.
    """
    if block <= 1:
        return grid, base
    height = max(1, -(-grid.height // block))
    width = max(1, -(-grid.width // block))
    low = base[::block, ::block][:height, :width]
    return TexelGrid(
        width=width, height=height, u_span_m=grid.u_span_m, v_span_m=grid.v_span_m
    ), low


def generate(
    base_rgb: np.ndarray,
    recipe: SurfaceRecipe,
    grid: TexelGrid,
    seed: int,
    ao_profile: Sequence[tuple[float, float]] | None = None,
) -> SurfaceDetail:
    """Return the detailed sheet for ``base_rgb`` and one recipe.

    ``base_rgb`` is ``H x W x 3`` (uint8 or float).  ``ao_profile`` is an
    optional sorted ``[(height_m, ao), ...]`` ladder; it is only used when the
    recipe declares ``ao_strength > 0`` and the surface's v axis is height.
    """
    base = _as_float_rgb(base_rgb)
    if base.shape != (grid.height, grid.width, 3):
        raise ValueError(
            f"base sheet is {base.shape[1]}x{base.shape[0]}, grid is {grid.width}x{grid.height}"
        )
    block = max(1, int(recipe.pixel_block))
    detail_grid, base_low = _detail_resolution(base, grid, block)
    luminance = _luminance(base_low)
    masks = _structure_masks(luminance, recipe, detail_grid, ao_profile)
    contributions = _motif_contributions(detail_grid, recipe, masks, seed)

    total = np.zeros((detail_grid.height, detail_grid.width), dtype=np.float64)
    for field_values in contributions.values():
        total += field_values
    total -= float(total.mean())
    detail_low = _quantise(total, recipe.detail_levels, recipe.dither_size)
    detail = np.repeat(np.repeat(detail_low, block, axis=0), block, axis=1)[
        : grid.height, : grid.width
    ]

    tint = np.asarray(recipe.tint, dtype=np.float64)
    composite = base * (1.0 + detail[..., None] * tint)
    composite = np.clip(composite, recipe.min_channel, 1.0)
    if recipe.final_levels > 1:
        composite = _snap_ordered(composite, recipe.final_levels, recipe.dither_size)
        composite = np.clip(composite, recipe.min_channel, 1.0)

    image = np.floor(composite * 255.0 + 0.5).clip(0.0, 255.0).astype(np.uint8)
    stats = _structure_receipts(base, image, detail, detail_low, masks)
    stats["motif_mean_abs"] = {
        name: round(float(np.abs(values).mean()), 6)
        for name, values in contributions.items()
    }
    stats["detail_levels"] = recipe.detail_levels
    stats["final_levels"] = recipe.final_levels
    stats["dither_size"] = recipe.dither_size
    stats["pixel_block"] = block
    stats["detail_grid"] = {"width": detail_grid.width, "height": detail_grid.height}
    stats["detail_quantum"] = round(
        float(np.abs(detail).max()) / max(recipe.detail_levels, 1), 6
    )
    stats["min_channel"] = recipe.min_channel
    stats["darkest_channel_255"] = int(image.min())
    return SurfaceDetail(
        image=image, detail=detail, recipe=recipe, grid=grid, seed=seed, stats=stats
    )


def detail_density(recipe: SurfaceRecipe, grid: TexelGrid) -> dict[str, Any]:
    """Report texel density and the effective size of every metre-based motif."""
    px_u = grid.px_per_m_u
    px_v = grid.px_per_m_v
    along = px_u if recipe.band_axis == "horizontal" else px_v
    across = px_v if recipe.band_axis == "horizontal" else px_u
    motifs = {
        "strata_tick_length": (recipe.tick_length_m, along),
        "crack_length": (recipe.crack_length_m, px_u),
        "seam_spacing": (recipe.seam_spacing_m, px_u),
        "stain_cell": (recipe.stain_cell_m, min(px_u, px_v)),
        "grit_cell": (None, min(px_u, px_v)),
    }
    resolved: dict[str, Any] = {}
    clamped: list[str] = []
    for name, (metres, density) in motifs.items():
        if metres is None:
            texels = float(recipe.grit_cell_px)
            effective = texels / density
        elif metres <= 0.0:
            continue
        else:
            texels = round(metres * density, 2)
            effective = metres
            if texels < 1.0:
                clamped.append(name)
                texels = 1.0
                effective = 1.0 / density
        resolved[name] = {
            "declared_m": None if metres is None else round(metres, 4),
            "texels": round(texels, 2),
            "effective_m": round(effective, 4),
        }
    return {
        "surface": recipe.name,
        "material_family": recipe.family,
        "texel_density_px_per_m_u": round(px_u, 3),
        "texel_density_px_per_m_v": round(px_v, 3),
        "texel_anisotropy_u_over_v": round(px_u / px_v, 3),
        "motifs": resolved,
        "clamped_motifs": clamped,
        "grit_across_texels": round(float(recipe.grit_cell_px), 2),
        "grit_across_m": round(float(recipe.grit_cell_px) / across, 4),
        "pixel_block_texels": int(recipe.pixel_block),
        "pixel_block_m": round(float(recipe.pixel_block) / px_u, 4),
        "mark_px_per_m_u": round(px_u / float(recipe.pixel_block), 3),
        "mark_px_per_m_v": round(px_v / float(recipe.pixel_block), 3),
    }


def spec_document() -> dict[str, Any]:
    """The per-material spec as a JSON-able document."""
    return {
        "schema_version": SCHEMA_VERSION,
        "issue": 387,
        "compositor": {
            "pixel_size": COMPOSITOR_PIXEL_SIZE,
            "color_levels": COMPOSITOR_COLOR_LEVELS,
            "palette_stage": (
                "the detail tones are ordered-dithered 4x4 Bayer into 2*levels+1 flat "
                "tones; the composite is left continuous because the project "
                "compositor already applies the 24-level palette to the framebuffer, "
                "and pre-snapping the sheet measured 3.4/255 of dither against "
                "0.4/255 of actual detail change (see REPORT.md section 5)"
            ),
        },
        "determinism": {
            "method": "splitmix64 hash of (seed, layer, x, y); no RNG stream, no transcendental call",
            "guarantee": "same seed + same base sheet + same grid => identical RGB bytes",
        },
        "materials": {
            recipe.name: recipe.as_dict() for recipe in MATERIAL_RECIPES.values()
        },
    }


def recipes_from_spec(spec: Mapping[str, Any]) -> dict[str, SurfaceRecipe]:
    """Build the recipe registry from a spec document, rejecting drift."""
    materials = spec.get("materials")
    if not isinstance(materials, Mapping):
        raise TypeError("spec has no materials block")
    recipes: dict[str, SurfaceRecipe] = {}
    for name, values in materials.items():
        if not isinstance(values, Mapping):
            raise TypeError(f"material {name} is not an object")
        payload = dict(values)
        payload["tint"] = tuple(float(value) for value in payload["tint"])
        recipes[name] = SurfaceRecipe(**payload)
    missing = set(MATERIAL_RECIPES) - set(recipes)
    if missing:
        raise ValueError(f"spec is missing materials: {sorted(missing)}")
    return recipes


def validate_spec(spec: Mapping[str, Any]) -> None:
    """Reject a spec that does not round-trip through the built-in registry."""
    expected = spec_document()
    provided = dict(spec)
    if provided.get("schema_version") != expected["schema_version"]:
        raise ValueError("spec schema version drifted")
    recipes_from_spec(provided)
    for name, recipe in recipes_from_spec(provided).items():
        if recipe.as_dict() != MATERIAL_RECIPES[name].as_dict():
            raise ValueError(f"spec material {name} drifted from the built-in recipe")
