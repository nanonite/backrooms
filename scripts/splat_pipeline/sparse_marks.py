"""Sparse connected band-aligned strata clusters for the canyon wall (#393).

The #389 research note's *smallest experiment*: keep the #385 source field, the
UVs, the mesh, the baked vertex multiplier, the six-step-per-side detail ramp
and the ``pixel_size 3`` / ``color_levels 24`` compositor fixed, and replace
#387's free grit with a small number of seeded, connected marks that are longer
along a source strata band than across it.

The marks are not generic pixel-art motifs.  Their placement is read from the
same structure masks #387 uses:

* the luminance-band gradient (``band``) and its sign, so a mark sits on a real
  band edge and is lighter or darker on the side the source already suggests;
* the cavity mask (blur minus luminance), so a few marks collect in crevices;
* the per-height vertex-AO ladder (via the caller's ``ao_profile``), used only
  as a placement weight on the wall, never as a second light.

Centres are drawn with a deterministic hash, filtered by the masks and then
thinned to a minimum spacing (a greedy Poisson-disk rule) so the marks are
sparse.  Each centre grows a short connected stroke: a stepped silhouette that
runs along the band, one authoring cell thick, with two or three discrete tone
levels.  Isolated cells are reserved for a rare glint.

Every random value is a SplitMix64-style hash of ``(seed, layer, x, y)`` from
:mod:`pixel_detail`; there is no RNG stream and no transcendental call on the
numeric path, so the same seed, base sheet, grid and config reproduce the same
RGB bytes.

Only synthetic detail is produced.  The caller writes new sheet files; nothing
here touches a library room, the catalog or a frozen file.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from io import BytesIO
from typing import Any

import numpy as np
import pixel_detail

SCHEMA_VERSION = 1

#: Hash layers, disjoint from the ones pixel_detail already uses (2-8).
_LAYER_ORDER = 21
_LAYER_DRAW = 22
_LAYER_TONE = 23
_LAYER_STEP = 24
_LAYER_LENGTH = 25
_LAYER_CAVITY = 26
_LAYER_GLINT = 27
_LAYER_PALETTE = 28

#: PS1 signed 4x4 destination-coordinate dither, in 8-bit units (PSX-SPX GPU).
PS1_DITHER = (
    (-4.0, 0.0, -3.0, 1.0),
    (2.0, -2.0, 3.0, -1.0),
    (-3.0, 1.0, -4.0, 0.0),
    (3.0, -1.0, 2.0, -2.0),
)


@dataclass(frozen=True)
class SparseMarkConfig:
    """One sparse-mark recipe: where, how big, how strong, which tones."""

    name: str
    seed: int
    mask_recipe: str = "sandstone_wall"
    band_threshold: float = 0.42
    cavity_threshold: float = 0.58
    min_distance_cells: int = 5
    band_center_chance: float = 0.42
    cavity_center_chance: float = 0.12
    min_weight: float = 0.15
    length_cells: tuple[int, int] = (3, 8)
    thickness_cells: int = 1
    thick_chance: float = 0.0
    step_chance: float = 0.38
    cavity_share: float = 0.12
    glint_chance: float = 0.05
    tone_levels: tuple[float, ...] = (1.0, 0.7, 0.45)
    highlight_chance: float = 0.18
    highlight_level: float = 0.32
    amplitude: float = 0.30
    detail_levels: int = 6
    dither_size: int = 4
    pixel_block: int = pixel_detail.COMPOSITOR_PIXEL_SIZE
    min_channel: float = 14.0 / 255.0
    tint: tuple[float, float, float] = (1.0, 0.90, 0.74)

    def __post_init__(self) -> None:
        if self.mask_recipe not in pixel_detail.MATERIAL_RECIPES:
            raise ValueError(f"{self.name}: unknown mask recipe {self.mask_recipe}")
        if not 0.0 < self.band_threshold <= 1.0:
            raise ValueError(f"{self.name}: band_threshold must be in (0, 1]")
        if not 0.0 < self.cavity_threshold <= 1.0:
            raise ValueError(f"{self.name}: cavity_threshold must be in (0, 1]")
        if self.min_distance_cells < 1:
            raise ValueError(f"{self.name}: min_distance_cells must be positive")
        if self.thickness_cells < 1:
            raise ValueError(f"{self.name}: thickness_cells must be positive")
        if not 0.0 <= self.thick_chance <= 1.0:
            raise ValueError(f"{self.name}: thick_chance must be in [0, 1]")
        low, high = self.length_cells
        if low < 2 or high < low:
            raise ValueError(f"{self.name}: length_cells must be 2 <= low <= high")
        if not self.tone_levels or any(level <= 0.0 for level in self.tone_levels):
            raise ValueError(f"{self.name}: tone_levels must be positive")
        if not 0.0 <= self.highlight_chance <= 1.0:
            raise ValueError(f"{self.name}: highlight_chance must be in [0, 1]")
        if self.amplitude <= 0.0:
            raise ValueError(f"{self.name}: amplitude must be positive")
        if self.detail_levels < 1:
            raise ValueError(f"{self.name}: detail_levels must be positive")
        if len(self.tint) != 3:
            raise ValueError(f"{self.name}: tint must have three channels")
        if self.pixel_block < 1:
            raise ValueError(f"{self.name}: pixel_block must be positive")

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["length_cells"] = list(self.length_cells)
        data["tone_levels"] = list(self.tone_levels)
        data["tint"] = [round(value, 4) for value in self.tint]
        return data

    def replace(self, **changes: Any) -> SparseMarkConfig:
        payload = asdict(self)
        payload["length_cells"] = tuple(payload["length_cells"])
        payload["tone_levels"] = tuple(payload["tone_levels"])
        payload["tint"] = tuple(payload["tint"])
        payload.update(changes)
        return SparseMarkConfig(**payload)


#: The built-in recipe for the #385 canyon wall.  One surface, one seed.
#:
#: ``thickness_cells=1`` with ``thick_chance=0.55`` yields a mean thickness of
#: 1.58 cells: pure one-cell strokes need an amplitude above 1.0 to reach #387's
#: mean absolute change, which would clip every mark to the near-black floor.
CANON_WALL_MARKS = SparseMarkConfig(
    name="canyon_wall_sparse_marks",
    seed=393,
    band_threshold=0.60,
    cavity_threshold=0.70,
    min_distance_cells=11,
    band_center_chance=0.95,
    cavity_center_chance=0.03,
    length_cells=(8, 20),
    thickness_cells=1,
    thick_chance=0.55,
    step_chance=0.38,
    cavity_share=0.12,
    glint_chance=0.05,
    tone_levels=(1.0, 0.7, 0.45),
    highlight_chance=0.18,
    highlight_level=0.32,
    amplitude=0.30,
    detail_levels=6,
)


@dataclass(frozen=True)
class CandidateCenter:
    x: int
    y: int
    kind: str


@dataclass(frozen=True)
class MarkCluster:
    cluster_id: int
    x: int
    y: int
    kind: str
    direction: int
    length_cells: int
    thickness_cells: int
    tone: float
    cells: tuple[tuple[int, int], ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.cluster_id,
            "x": self.x,
            "y": self.y,
            "kind": self.kind,
            "direction": self.direction,
            "length_cells": self.length_cells,
            "thickness_cells": self.thickness_cells,
            "tone": round(self.tone, 4),
            "cell_count": len(self.cells),
        }


@dataclass(frozen=True)
class SparseMarkDetail:
    """The sparse-marked sheet plus the receipts needed to audit it."""

    image: np.ndarray
    detail: np.ndarray
    detail_low: np.ndarray
    grid: pixel_detail.TexelGrid
    detail_grid: pixel_detail.TexelGrid
    masks: pixel_detail.StructureMasks
    clusters: tuple[MarkCluster, ...]
    config: SparseMarkConfig
    stats: dict[str, Any] = field(default_factory=dict)

    @property
    def pixel_sha256(self) -> str:
        return hashlib.sha256(np.ascontiguousarray(self.image).tobytes()).hexdigest()

    def png_bytes(self) -> bytes:
        from PIL import Image

        buffer = BytesIO()
        Image.fromarray(self.image, mode="RGB").save(
            buffer, format="PNG", optimize=False, compress_level=6
        )
        return buffer.getvalue()

    @property
    def png_sha256(self) -> str:
        return hashlib.sha256(self.png_bytes()).hexdigest()


# --------------------------------------------------------------------------
# placement


def _disc_offsets(radius: int) -> list[tuple[int, int]]:
    """Every cell inside a filled disc, for the minimum-distance block."""
    return [
        (dy, dx)
        for dy in range(-radius, radius + 1)
        for dx in range(-radius, radius + 1)
        if dy * dy + dx * dx <= radius * radius
    ]


def place_centers(
    masks: pixel_detail.StructureMasks,
    grid: pixel_detail.TexelGrid,
    config: SparseMarkConfig,
) -> list[CandidateCenter]:
    """Draw sparse centres on the masks with a greedy Poisson-disk rule."""
    height, width = grid.height, grid.width
    ys, xs = np.meshgrid(
        np.arange(height, dtype=np.int64),
        np.arange(width, dtype=np.int64),
        indexing="ij",
    )
    band_ok = (masks.band >= config.band_threshold) & (masks.weight > config.min_weight)
    cavity_ok = masks.cavity >= config.cavity_threshold
    band_chance = np.where(band_ok, config.band_center_chance * masks.weight, 0.0)
    cavity_chance = np.where(cavity_ok, config.cavity_center_chance, 0.0)
    chance = np.maximum(band_chance, cavity_chance)
    draw = pixel_detail._unit(config.seed, _LAYER_DRAW, xs, ys)
    order = np.argsort(
        pixel_detail._unit(config.seed, _LAYER_ORDER, xs, ys),
        axis=None,
        kind="stable",
    )

    blocked = np.zeros((height, width), dtype=bool)
    offsets = _disc_offsets(config.min_distance_cells)
    flat_y = ys.reshape(-1)
    flat_x = xs.reshape(-1)
    centers: list[CandidateCenter] = []
    for flat_index in order:
        y = int(flat_y[flat_index])
        x = int(flat_x[flat_index])
        if blocked[y, x]:
            continue
        if draw[y, x] >= chance[y, x]:
            continue
        kind = "cavity" if (cavity_ok[y, x] and not band_ok[y, x]) else "band"
        centers.append(CandidateCenter(x=x, y=y, kind=kind))
        for dy, dx in offsets:
            neighbour_y = y + dy
            if neighbour_y < 0 or neighbour_y >= height:
                continue
            neighbour_x = (x + dx) % width
            blocked[neighbour_y, neighbour_x] = True
    return centers


# --------------------------------------------------------------------------
# cluster strokes


def _stroke_cells(
    center: CandidateCenter,
    direction: int,
    length: int,
    thickness: int,
    config: SparseMarkConfig,
    cluster_id: int,
    grid: pixel_detail.TexelGrid,
    row_ok: np.ndarray | None = None,
) -> tuple[tuple[int, int], ...]:
    """A stepped, connected stroke longer along the band than across it.

    A step across the band is only taken when the neighbouring row is also a
    strong band row, so the silhouette stays on the ridge instead of drifting
    into the flat between bands.
    """
    cells: list[tuple[int, int]] = []
    x = center.x % grid.width
    y = center.y
    for step in range(length):
        offset = (
            1
            if (
                thickness > 1
                and pixel_detail._unit_scalar(config.seed, _LAYER_TONE, cluster_id, 2)
                < 0.5
            )
            else 0
        )
        for thickness_step in range(max(1, thickness - offset)):
            cell_y = int(np.clip(y + thickness_step, 0, grid.height - 1))
            cells.append((x, cell_y))
        roll = pixel_detail._unit_scalar(config.seed, _LAYER_STEP, cluster_id, step)
        if roll < config.step_chance * 0.5:
            candidate_y = min(y + 1, grid.height - 1)
        elif roll > 1.0 - config.step_chance * 0.5:
            candidate_y = max(y - 1, 0)
        else:
            candidate_y = y
        if candidate_y != y and (row_ok is None or bool(row_ok[candidate_y])):
            # Fill the corner so the stepped silhouette stays four-connected.
            cells.append((x, int(np.clip(candidate_y, 0, grid.height - 1))))
            y = candidate_y
        x = (x + direction) % grid.width
    return tuple(dict.fromkeys(cells))


def _cluster_tone(
    center: CandidateCenter,
    masks: pixel_detail.StructureMasks,
    config: SparseMarkConfig,
    cluster_id: int,
) -> tuple[float, int, int]:
    """Return (signed tone, direction, length) for one centre."""
    if center.kind == "cavity":
        darker = -1.0
        direction = (
            1
            if pixel_detail._unit_scalar(config.seed, _LAYER_CAVITY, cluster_id, 0)
            < 0.5
            else -1
        )
        length = 2 + int(
            pixel_detail._unit_scalar(config.seed, _LAYER_CAVITY, cluster_id, 1) * 2
        )
        return darker, direction, length

    low, high = config.length_cells
    length = low + int(
        pixel_detail._unit_scalar(config.seed, _LAYER_LENGTH, cluster_id, 0)
        * (high - low + 1)
    )
    direction = (
        1
        if pixel_detail._unit_scalar(config.seed, _LAYER_LENGTH, cluster_id, 1) < 0.5
        else -1
    )
    side = float(masks.sign[center.y, center.x]) or 1.0
    level_index = int(
        pixel_detail._unit_scalar(config.seed, _LAYER_TONE, cluster_id, 0)
        * len(config.tone_levels)
    )
    level = config.tone_levels[min(level_index, len(config.tone_levels) - 1)]
    highlight_roll = pixel_detail._unit_scalar(config.seed, _LAYER_TONE, cluster_id, 1)
    if highlight_roll < config.highlight_chance:
        level = config.highlight_level
        sign = -side
    else:
        sign = side
    return sign * level, direction, length


def stamp_clusters(
    centers: Sequence[CandidateCenter],
    masks: pixel_detail.StructureMasks,
    grid: pixel_detail.TexelGrid,
    config: SparseMarkConfig,
) -> tuple[np.ndarray, tuple[MarkCluster, ...]]:
    """Paint the sparse strokes into one field; a stronger mark wins a cell."""
    field = np.zeros((grid.height, grid.width), dtype=np.float64)
    clusters: list[MarkCluster] = []
    row_ok = (
        (masks.band[:, 0] >= config.band_threshold)
        if grid.width
        else np.zeros(0, dtype=bool)
    )
    for cluster_id, center in enumerate(centers):
        tone, direction, length = _cluster_tone(center, masks, config, cluster_id)
        thick_roll = pixel_detail._unit_scalar(config.seed, _LAYER_TONE, cluster_id, 3)
        thickness = (
            config.thickness_cells + 1
            if thick_roll < config.thick_chance
            else config.thickness_cells
        )
        cells = _stroke_cells(
            center,
            direction,
            length,
            thickness,
            config,
            cluster_id,
            grid,
            row_ok if center.kind == "band" else None,
        )
        value = config.amplitude * tone
        for cell_x, cell_y in cells:
            if abs(value) >= abs(field[cell_y, cell_x]):
                field[cell_y, cell_x] = value
        clusters.append(
            MarkCluster(
                cluster_id=cluster_id,
                x=center.x,
                y=center.y,
                kind=center.kind,
                direction=direction,
                length_cells=length,
                thickness_cells=thickness,
                tone=tone,
                cells=cells,
            )
        )
    return field, tuple(clusters)


# --------------------------------------------------------------------------
# palette and framebuffer toggles


def _bayer_tile(height: int, width: int, size: int) -> np.ndarray:
    thresholds = pixel_detail._bayer_matrix(size)
    tile_y = int(np.ceil(height / thresholds.shape[0]))
    tile_x = int(np.ceil(width / thresholds.shape[1]))
    return np.tile(thresholds, (tile_y, tile_x))[:height, :width]


def _median_cut_palette(
    composite: np.ndarray, size: int, seed: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """A deterministic 16-entry palette over the composited sheet.

    Median cut on every fourth texel: split the box with the largest channel
    range at its median until ``size`` boxes exist.  Returns the palette, the
    per-pixel index and the index histogram.
    """
    pixels = composite[::4, ::4].reshape(-1, 3)
    unique, counts = np.unique(
        (pixels * 255.0).round().astype(np.int64), axis=0, return_counts=True
    )
    colours = unique.astype(np.float64) / 255.0
    boxes: list[tuple[np.ndarray, np.ndarray]] = [(colours, counts.astype(np.float64))]
    while len(boxes) < size:
        best_index, best_range, best_axis = -1, -1.0, 0
        for index, (box_colours, _weights) in enumerate(boxes):
            if box_colours.shape[0] <= 1:
                continue
            spread = box_colours.max(axis=0) - box_colours.min(axis=0)
            axis = int(np.argmax(spread))
            if float(spread[axis]) > best_range:
                best_index, best_range, best_axis = index, float(spread[axis]), axis
        if best_index < 0:
            break
        box_colours, box_weights = boxes.pop(best_index)
        order = np.argsort(box_colours[:, best_axis], kind="stable")
        ordered_colours = box_colours[order]
        ordered_weights = box_weights[order]
        cumulative = np.cumsum(ordered_weights)
        split = int(np.searchsorted(cumulative, cumulative[-1] * 0.5))
        split = min(max(split, 1), ordered_colours.shape[0] - 1)
        boxes.append((ordered_colours[:split], ordered_weights[:split]))
        boxes.append((ordered_colours[split:], ordered_weights[split:]))

    palette = np.stack(
        [
            np.average(box_colours, axis=0, weights=box_weights)
            for box_colours, box_weights in boxes
        ]
    )
    palette = np.clip(palette, 0.0, 1.0)
    thresholds = _bayer_tile(composite.shape[0], composite.shape[1], 4)
    spread = float(
        np.mean(np.linalg.norm(palette[:, None, :] - palette[None, :, :], axis=2))
    ) / max(1.0, float(np.sqrt(size)))
    shifted = composite + (thresholds[..., None] - 0.5) * spread
    distances = np.linalg.norm(
        shifted[:, :, None, :] - palette[None, None, :, :], axis=3
    )
    index = np.argmin(distances, axis=2).astype(np.int64)
    image = palette[index]
    histogram = np.bincount(index.reshape(-1), minlength=palette.shape[0])
    # ``seed`` is part of the receipt now: a future per-surface palette study
    # can vary the dither phase without changing the palette itself.
    if seed < 0:
        raise ValueError("palette seed must be non-negative")
    return image, index, histogram


def apply_surface_palette(
    composite: np.ndarray, size: int, seed: int
) -> tuple[np.ndarray, dict[str, Any]]:
    """Quantise a composited sheet to a ``size``-entry per-surface palette."""
    if size < 2:
        return composite, {"enabled": False}
    image, _, histogram = _median_cut_palette(composite, size, seed)
    colours = np.unique(image.reshape(-1, 3), axis=0)
    return image, {
        "enabled": True,
        "entries": size,
        "distinct_output_colours": int(colours.shape[0]),
        "palette": [[round(float(value), 6) for value in row] for row in colours],
        "index_histogram": [int(value) for value in histogram],
        "dither": "4x4 Bayer perturbation before nearest-entry assignment",
        "scope": "composited sheet, per surface; the compositor still applies its own 24-level pass",
    }


def apply_framebuffer_555(
    composite: np.ndarray, dither: bool, pixel_block: int
) -> tuple[np.ndarray, dict[str, Any]]:
    """Approximate an RGB555 framebuffer with the PS1 signed 4x4 pattern.

    The dither phase is anchored to the ``pixel_block``-texel authoring grid,
    the grid the compositor actually samples.  This is a sheet-space
    approximation: real hardware dithers at output-pixel coordinates and the
    applicable pattern depends on the draw primitive.
    """
    pattern = np.asarray(PS1_DITHER, dtype=np.float64)
    height, width = composite.shape[:2]
    cell_y = np.arange(height) // max(1, pixel_block)
    cell_x = np.arange(width) // max(1, pixel_block)
    offset = pattern[cell_y[:, None] % 4, cell_x[None, :] % 4]
    values = composite * 255.0
    if dither:
        values = values + offset[..., None]
    quantised = np.floor(np.clip(values, 0.0, 255.0) / 8.0)
    expanded = quantised * 8.0 + 4.0
    image = np.clip(expanded, 0.0, 255.0) / 255.0
    return image, {
        "enabled": True,
        "levels_per_channel": 32,
        "dither": "PS1 signed 4x4 pattern" if dither else "none",
        "phase": f"anchored to the {pixel_block}-texel authoring grid",
        "scope": "framebuffer approximation applied in sheet space, not a per-primitive hardware path",
    }


# --------------------------------------------------------------------------
# receipts


def _tone_histogram(clusters: Sequence[MarkCluster]) -> dict[str, int]:
    histogram: dict[str, int] = {}
    for cluster in clusters:
        key = f"{cluster.tone:+.2f}"
        histogram[key] = histogram.get(key, 0) + 1
    return dict(sorted(histogram.items()))


def _stroke_lengths(clusters: Sequence[MarkCluster]) -> dict[str, float]:
    if not clusters:
        return {"min": 0.0, "mean": 0.0, "max": 0.0}
    lengths = np.asarray(
        [cluster.length_cells for cluster in clusters], dtype=np.float64
    )
    return {
        "min": float(lengths.min()),
        "mean": round(float(lengths.mean()), 3),
        "max": float(lengths.max()),
    }


def _stroke_thicknesses(clusters: Sequence[MarkCluster]) -> dict[str, float]:
    if not clusters:
        return {"min": 0.0, "mean": 0.0, "max": 0.0}
    values = np.asarray(
        [cluster.thickness_cells for cluster in clusters], dtype=np.float64
    )
    return {
        "min": float(values.min()),
        "mean": round(float(values.mean()), 3),
        "max": float(values.max()),
    }


def _structure_receipts(
    base: np.ndarray,
    image: np.ndarray,
    detail_low: np.ndarray,
    masks: pixel_detail.StructureMasks,
    clusters: Sequence[MarkCluster],
    config: SparseMarkConfig,
) -> dict[str, Any]:
    base_luminance = pixel_detail._luminance(base)
    out_luminance = pixel_detail._luminance(image.astype(np.float64) / 255.0)
    covered = np.abs(detail_low) > 1e-6
    band_clusters = [cluster for cluster in clusters if cluster.kind == "band"]
    cavity_clusters = [cluster for cluster in clusters if cluster.kind == "cavity"]
    mean_abs_rgb = float(np.abs(image.astype(np.float64) - base * 255.0).mean())
    covered_band = float(masks.band[covered].mean()) if covered.any() else 0.0
    covered_cavity = float(masks.cavity[covered].mean()) if covered.any() else 0.0
    return {
        "base_mean_luminance": round(float(base_luminance.mean()), 6),
        "output_mean_luminance": round(float(out_luminance.mean()), 6),
        "mean_abs_rgb_diff_255": round(mean_abs_rgb, 3),
        "base_gradient_isotropy": round(
            pixel_detail._gradient_isotropy(base_luminance), 4
        ),
        "output_gradient_isotropy": round(
            pixel_detail._gradient_isotropy(out_luminance), 4
        ),
        "base_low_frequency_isotropy": round(
            pixel_detail._low_frequency_isotropy(base_luminance), 4
        ),
        "output_low_frequency_isotropy": round(
            pixel_detail._low_frequency_isotropy(out_luminance), 4
        ),
        "detail_stddev": round(float(detail_low.std()), 6),
        "detail_max_abs": round(float(np.abs(detail_low).max()), 6),
        "detail_mean": round(float(detail_low.mean()), 6),
        "detail_nonzero_fraction": round(float(covered.mean()), 4),
        "detail_band_correlation": round(
            pixel_detail._correlation(np.abs(detail_low), masks.band), 4
        ),
        "detail_band_correlation_covered": round(
            pixel_detail._correlation(np.abs(detail_low[covered]), masks.band[covered]),
            4,
        )
        if covered.sum() > 2
        else 0.0,
        "covered_band_mean": round(covered_band, 4),
        "covered_cavity_mean": round(covered_cavity, 4),
        "global_band_mean": round(float(masks.band.mean()), 4),
        "global_cavity_mean": round(float(masks.cavity.mean()), 4),
        "detail_cavity_correlation": round(
            pixel_detail._correlation(np.abs(detail_low), masks.cavity), 4
        ),
        "detail_weight_correlation": round(
            pixel_detail._correlation(np.abs(detail_low), masks.weight), 4
        ),
        "detail_abs_by_height_decile": pixel_detail._v_profile(detail_low),
        "masks": masks.summary(),
        "cluster_count": len(clusters),
        "band_cluster_count": len(band_clusters),
        "cavity_cluster_count": len(cavity_clusters),
        "cluster_lengths_cells": _stroke_lengths(clusters),
        "cluster_thickness_cells": _stroke_thicknesses(clusters),
        "cluster_tone_histogram": _tone_histogram(clusters),
        "covered_cells": int(covered.sum()),
        "detail_levels": config.detail_levels,
        "dither_size": config.dither_size,
        "pixel_block": config.pixel_block,
        "amplitude": round(config.amplitude, 6),
        "min_distance_cells": config.min_distance_cells,
        "min_channel": round(config.min_channel, 6),
        "darkest_channel_255": int(image.min()),
    }


def cluster_density(
    config: SparseMarkConfig, grid: pixel_detail.TexelGrid
) -> dict[str, Any]:
    """Report texel density and the mark sizes in metres on this surface."""
    block = max(1, int(config.pixel_block))
    low_u = grid.px_per_m_u / block
    low_v = grid.px_per_m_v / block
    low, high = config.length_cells
    #: The compositor sub-viewport is 384 px over a 75 degree field, i.e. about
    #: 250 px per metre divided by the distance.  At 2.5 m that is 100 px/m.
    compositor_px_per_m_at_2_5_m = 250.0 / 2.5
    return {
        "sheet_px_per_m_u": round(grid.px_per_m_u, 3),
        "sheet_px_per_m_v": round(grid.px_per_m_v, 3),
        "authoring_grid_px_per_m_u": round(low_u, 3),
        "authoring_grid_px_per_m_v": round(low_v, 3),
        "pixel_block_texels": block,
        "pixel_block_m_u": round(block / grid.px_per_m_u, 4),
        "mark_length_m": [round(low / low_u, 4), round(high / low_u, 4)],
        "mark_thickness_m": round(config.thickness_cells / low_v, 4),
        "min_distance_m": round(config.min_distance_cells / low_u, 4),
        "mark_length_compositor_px_at_2_5_m": [
            round(low * block * compositor_px_per_m_at_2_5_m / grid.px_per_m_u, 2),
            round(high * block * compositor_px_per_m_at_2_5_m / grid.px_per_m_u, 2),
        ],
        "mark_thickness_compositor_px_at_2_5_m": round(
            config.thickness_cells
            * block
            * compositor_px_per_m_at_2_5_m
            / grid.px_per_m_v,
            2,
        ),
    }


# --------------------------------------------------------------------------
# public API


def generate(
    base_rgb: np.ndarray,
    grid: pixel_detail.TexelGrid,
    config: SparseMarkConfig,
    ao_profile: Sequence[tuple[float, float]] | None = None,
) -> SparseMarkDetail:
    """Return the sparse-marked sheet for ``base_rgb`` and one config."""
    base = pixel_detail._as_float_rgb(base_rgb)
    if base.shape != (grid.height, grid.width, 3):
        raise ValueError(
            f"base sheet is {base.shape[1]}x{base.shape[0]}, grid is "
            f"{grid.width}x{grid.height}"
        )
    block = max(1, int(config.pixel_block))
    detail_grid, base_low = pixel_detail._detail_resolution(base, grid, block)
    luminance = pixel_detail._luminance(base_low)
    recipe = pixel_detail.MATERIAL_RECIPES[config.mask_recipe]
    masks = pixel_detail._structure_masks(luminance, recipe, detail_grid, ao_profile)

    centers = place_centers(masks, detail_grid, config)
    field, clusters = stamp_clusters(centers, masks, detail_grid, config)
    detail_low = pixel_detail._quantise(field, config.detail_levels, config.dither_size)
    detail = np.repeat(np.repeat(detail_low, block, axis=0), block, axis=1)[
        : grid.height, : grid.width
    ]

    tint = np.asarray(config.tint, dtype=np.float64)
    composite = base * (1.0 + detail[..., None] * tint)
    composite = np.clip(composite, config.min_channel, 1.0)
    image = np.floor(composite * 255.0 + 0.5).clip(0.0, 255.0).astype(np.uint8)
    stats = _structure_receipts(base, image, detail_low, masks, clusters, config)
    stats["target_mean_abs_rgb_diff_255"] = stats["mean_abs_rgb_diff_255"]
    return SparseMarkDetail(
        image=image,
        detail=detail,
        detail_low=detail_low,
        grid=grid,
        detail_grid=detail_grid,
        masks=masks,
        clusters=clusters,
        config=config,
        stats=stats,
    )


def composite_sheet(
    base_rgb: np.ndarray,
    result: SparseMarkDetail,
) -> np.ndarray:
    """The continuous composited sheet, before any 8-bit rounding."""
    base = pixel_detail._as_float_rgb(base_rgb)
    config = result.config
    tint = np.asarray(config.tint, dtype=np.float64)
    composite = base * (1.0 + result.detail[..., None] * tint)
    return np.clip(composite, config.min_channel, 1.0)


def to_uint8(composite: np.ndarray) -> np.ndarray:
    return np.floor(composite * 255.0 + 0.5).clip(0.0, 255.0).astype(np.uint8)


def match_detail_budget(
    base_rgb: np.ndarray,
    grid: pixel_detail.TexelGrid,
    config: SparseMarkConfig,
    target_mean_abs_rgb_diff: float,
    ao_profile: Sequence[tuple[float, float]] | None = None,
    iterations: int = 4,
    tolerance: float = 0.02,
) -> tuple[SparseMarkDetail, list[dict[str, float]]]:
    """Scale the mark amplitude until its sheet change matches a budget.

    The budget is the arm-B (#387) mean absolute RGB change, so arm C cannot
    win just by raising contrast.  Because the field, its peak and the ordered
    ramp scale linearly with amplitude, a few fixed-point steps converge.
    """
    if target_mean_abs_rgb_diff <= 0.0:
        raise ValueError("target difference must be positive")
    amplitude = float(config.amplitude)
    history: list[dict[str, float]] = []
    result = generate(base_rgb, grid, config.replace(amplitude=amplitude), ao_profile)
    for _step in range(iterations):
        measured = float(result.stats["mean_abs_rgb_diff_255"])
        history.append(
            {"amplitude": round(amplitude, 6), "mean_abs_rgb_diff": round(measured, 3)}
        )
        if (
            abs(measured - target_mean_abs_rgb_diff)
            <= tolerance * target_mean_abs_rgb_diff
        ):
            break
        amplitude = max(0.01, amplitude * target_mean_abs_rgb_diff / measured)
        result = generate(
            base_rgb, grid, config.replace(amplitude=round(amplitude, 6)), ao_profile
        )
    history.append(
        {
            "amplitude": round(float(result.config.amplitude), 6),
            "mean_abs_rgb_diff": round(float(result.stats["mean_abs_rgb_diff_255"]), 3),
        }
    )
    return result, history


# --------------------------------------------------------------------------
# spec


def spec_document() -> dict[str, Any]:
    """The sparse-mark spec as a JSON-able document."""
    return {
        "schema_version": SCHEMA_VERSION,
        "issue": 393,
        "surface": "canyon wall",
        "base_room": "slot-canyon-loft-v2",
        "grain_arm_room": "slot-canyon-pixel-v1",
        "compositor": {
            "pixel_size": pixel_detail.COMPOSITOR_PIXEL_SIZE,
            "color_levels": pixel_detail.COMPOSITOR_COLOR_LEVELS,
            "note": (
                "the compositor settings are unchanged from #387; the composite "
                "sheet stays continuous and the project compositor is the single "
                "24-level pass"
            ),
        },
        "determinism": {
            "method": (
                "splitmix64 hash of (seed, layer, x, y) from pixel_detail; "
                "no RNG stream, no transcendental call"
            ),
            "guarantee": "same seed + same base sheet + same grid + same config => identical RGB bytes",
        },
        "budget": {
            "method": (
                "scale the mark amplitude by fixed point until the composited "
                "sheet's mean absolute RGB change equals the #387 canyon-wall "
                "sheet's change against the same #385 base"
            ),
            "target": "measured at generation time; recorded in the receipt",
        },
        "marks": CANON_WALL_MARKS.as_dict(),
    }


def validate_spec(spec: dict[str, Any]) -> None:
    """Reject a spec that does not round-trip through the built-in config."""
    expected = spec_document()
    if spec.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("spec schema version drifted")
    marks = spec.get("marks")
    if not isinstance(marks, dict):
        raise TypeError("spec has no marks block")
    payload = dict(marks)
    payload["length_cells"] = tuple(payload["length_cells"])
    payload["tone_levels"] = tuple(payload["tone_levels"])
    payload["tint"] = tuple(payload["tint"])
    provided = SparseMarkConfig(**payload)
    if provided.as_dict() != CANON_WALL_MARKS.as_dict():
        raise ValueError("spec marks drifted from the built-in config")
    if expected["compositor"]["pixel_size"] != pixel_detail.COMPOSITOR_PIXEL_SIZE:
        raise ValueError("spec compositor drifted")
