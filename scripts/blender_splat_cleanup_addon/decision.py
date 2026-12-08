# SPDX-License-Identifier: GPL-3.0-or-later
"""Which splats survive the Blender cleanup: the whole decision, in numpy.

Stages, applied in this order over the survivors of the previous one:

1. ``bounds``  -- world position inside the observed reconstruction bounds plus
   an explicit margin. This is the stage that removes the far-field floaters the
   original renders show outside the room.
2. ``extent``  -- largest Gaussian extent in metres below a threshold. Removes
   giant splats that sit inside the box but smear across the view.
3. ``opacity`` -- alpha at or above a threshold. Off by default: on this asset
   it removes almost nothing real and risks deleting faint surfaces.
4. ``floater`` -- density in a fixed-size world voxel. A splat whose voxel holds
   fewer than ``min_splats`` splats is an isolated speck; surfaces fill their
   voxels. Deterministic: no RNG, no percentile, every threshold an explicit
   parameter.

The first three stages are the same decision as
``scripts/splat_pipeline/splat_cleanup.py``; the pipeline's tests assert the two
implementations agree. They are kept as plain numpy here so the installed add-on
does not need the repository on ``sys.path``.

No Blender import, no file I/O, no GPU: the helpers can be tested with a few
arrays.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

STAGES = ("bounds", "extent", "opacity")
STAGE_FLOATER = "floater"
DEFAULT_FLOATER_CELL_M = 0.20
DEFAULT_FLOATER_MIN_SPLATS = 3
DEFAULT_MARGIN_M = 0.5
DEFAULT_MAX_EXTENT_M = 0.30
ALPHA_EPSILON = 1e-6


def sigmoid_opacity(opacity_log: np.ndarray) -> np.ndarray:
    """Return ``sigmoid(opacity_log)``, the 3DGS per-splat alpha."""
    return 1.0 / (1.0 + np.exp(-np.asarray(opacity_log, dtype=np.float64)))


def voxel_floater_mask(
    world_positions: np.ndarray,
    cell_m: float = DEFAULT_FLOATER_CELL_M,
    min_splats: int = DEFAULT_FLOATER_MIN_SPLATS,
) -> np.ndarray:
    """Return ``keep``: splats whose voxel holds at least ``min_splats`` splats.

    ``cell_m`` is a world-space voxel edge and ``min_splats`` an explicit count,
    so the same input always produces the same mask. The threshold is never
    derived from the cloud being filtered.
    """
    positions = np.asarray(world_positions, dtype=np.float64)
    if positions.ndim != 2 or positions.shape[1] != 3:
        raise ValueError("world_positions must have shape (N, 3)")
    if not cell_m > 0.0:
        raise ValueError("cell_m must be positive")
    if min_splats < 1:
        raise ValueError("min_splats must be at least 1")
    if positions.shape[0] == 0:
        return np.zeros(0, dtype=bool)
    cells = np.floor(positions / float(cell_m)).astype(np.int64)
    _, inverse, counts = np.unique(cells, axis=0, return_inverse=True, return_counts=True)
    return counts[inverse] >= int(min_splats)


@dataclass(frozen=True)
class CleanupSettings:
    """All explicit thresholds for one cleanup run."""

    margin_m: float = DEFAULT_MARGIN_M
    max_extent_m: float = DEFAULT_MAX_EXTENT_M
    min_opacity: float = 0.0
    drop_floaters: bool = True
    floater_cell_m: float = DEFAULT_FLOATER_CELL_M
    floater_min_splats: int = DEFAULT_FLOATER_MIN_SPLATS

    def __post_init__(self) -> None:
        if self.margin_m < 0.0:
            raise ValueError("margin_m must not be negative")
        if self.max_extent_m < 0.0:
            raise ValueError("max_extent_m must not be negative (0 disables it)")
        if not 0.0 <= self.min_opacity < 1.0:
            raise ValueError("min_opacity must be in [0, 1) (0 disables it)")
        if self.drop_floaters:
            if not self.floater_cell_m > 0.0:
                raise ValueError("floater_cell_m must be positive")
            if self.floater_min_splats < 1:
                raise ValueError("floater_min_splats must be at least 1")

    def to_json(self) -> dict[str, Any]:
        return {
            "margin_m": self.margin_m,
            "max_extent_m": self.max_extent_m,
            "min_opacity": self.min_opacity,
            "drop_floaters": self.drop_floaters,
            "floater_cell_m": self.floater_cell_m,
            "floater_min_splats": self.floater_min_splats,
        }


@dataclass(frozen=True)
class CleanupMask:
    """The kept set plus the per-stage rejection counts."""

    keep: np.ndarray
    removed: dict[str, int]

    @property
    def source_count(self) -> int:
        return int(self.keep.shape[0])

    @property
    def kept_count(self) -> int:
        return int(self.keep.sum())

    def summary(self) -> dict[str, Any]:
        return {
            "source_count": self.source_count,
            "kept_count": self.kept_count,
            "removed": dict(self.removed),
            "removed_total": self.source_count - self.kept_count,
        }


def crop_bounds(
    observed_min: tuple[float, float, float],
    observed_max: tuple[float, float, float],
    margin_m: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Return the world crop box: the observed bounds grown by ``margin_m``."""
    if margin_m < 0.0:
        raise ValueError("margin_m must not be negative")
    low = np.asarray(observed_min, dtype=np.float64) - margin_m
    high = np.asarray(observed_max, dtype=np.float64) + margin_m
    if np.any(high < low):
        raise ValueError("observed_max must not be below observed_min")
    return low, high


def compute_cleanup_mask(
    world_positions: np.ndarray,
    opacity_linear: np.ndarray,
    extent_m: np.ndarray,
    observed_min: tuple[float, float, float],
    observed_max: tuple[float, float, float],
    settings: CleanupSettings,
) -> CleanupMask:
    """Run the four stages and return the keep mask and per-stage counts."""
    positions = np.asarray(world_positions, dtype=np.float64)
    alpha = np.asarray(opacity_linear, dtype=np.float64)
    extent = np.asarray(extent_m, dtype=np.float64)
    if positions.ndim != 2 or positions.shape[1] != 3:
        raise ValueError("world_positions must have shape (N, 3)")
    count = positions.shape[0]
    if alpha.shape != (count,) or extent.shape != (count,):
        raise ValueError("opacity and extent_m must have shape (N,)")

    low, high = crop_bounds(observed_min, observed_max, settings.margin_m)
    keep = np.all((positions >= low) & (positions <= high), axis=1)
    removed: dict[str, int] = {"bounds": int(count - keep.sum())}

    if settings.max_extent_m > 0.0:
        extent_ok = extent <= settings.max_extent_m
        removed["extent"] = int((keep & ~extent_ok).sum())
        keep = keep & extent_ok
    else:
        removed["extent"] = 0

    if settings.min_opacity > 0.0:
        opacity_ok = alpha >= settings.min_opacity
        removed["opacity"] = int((keep & ~opacity_ok).sum())
        keep = keep & opacity_ok
    else:
        removed["opacity"] = 0

    removed[STAGE_FLOATER] = 0
    if settings.drop_floaters and keep.any():
        dense = voxel_floater_mask(
            positions[keep], settings.floater_cell_m, settings.floater_min_splats
        )
        floater_keep = np.zeros_like(keep)
        floater_keep[np.flatnonzero(keep)] = dense
        removed[STAGE_FLOATER] = int((keep & ~floater_keep).sum())
        keep = keep & floater_keep

    return CleanupMask(keep=np.asarray(keep, dtype=bool), removed=removed)


def node_translation_world(
    rotation: np.ndarray,
    metres_per_unit: float,
    kept_centroid_ply: np.ndarray,
    source_centroid_ply: np.ndarray,
) -> np.ndarray:
    """Return the Godot node translation that keeps the cleaned world fixed.

    ``rotation`` maps a raw PLY vector into the Godot frame; its columns are the
    manifest's ``basis_columns``.

    GDGS subtracts the mean position of the *loaded* PLY before applying the
    node transform, so ``world = M * (raw - centroid_loaded) + t_node``. The
    contract is ``world = M * (raw - centroid_source)``. With
    ``centroid_loaded = kept_centroid``, ``t_node = M * (kept - source)``.
    """
    rotation = np.asarray(rotation, dtype=np.float64)
    if rotation.shape != (3, 3):
        raise ValueError("rotation must have shape (3, 3)")
    if not metres_per_unit > 0.0:
        raise ValueError("metres_per_unit must be positive")
    delta = np.asarray(kept_centroid_ply, dtype=np.float64) - np.asarray(
        source_centroid_ply, dtype=np.float64
    )
    return float(metres_per_unit) * (rotation @ delta)
