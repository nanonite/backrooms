"""Build and sample the 3D palette-mapping LUT for the #417 aesthetic profile.

Grid order is r-major: index = (r * size^2 + g * size + b) * 3 in sRGB 0..1,
matching a simple slice-major 3D texture read by the Godot prototype shader.
"""

from __future__ import annotations

import numpy as np
from aesthetic_oklab import (
    oklab_to_srgb,
    srgb_to_oklab,
)


def canonical_grid_stats(size: int = 9) -> dict[str, float]:
    axis = np.linspace(0.0, 1.0, size)
    r, g, b = np.meshgrid(axis, axis, axis, indexing="ij")
    rgb = np.stack((r, g, b), axis=-1).reshape(-1, 3)
    lab = srgb_to_oklab(rgb)
    chroma = np.hypot(lab[:, 1], lab[:, 2])
    return {
        "mean_chroma": float(chroma.mean()),
        "median_chroma": float(np.median(chroma)),
        "mean_a": float(lab[:, 1].mean()),
        "mean_b": float(lab[:, 2].mean()),
    }


def grade_rgb01(rgb01: np.ndarray, tone: dict, grade: dict) -> np.ndarray:
    """Apply the analytical OKLab grade (same math the LUT bakes)."""
    rgb01 = np.asarray(rgb01, dtype=np.float64)
    lab = srgb_to_oklab(rgb01)
    lightness = np.interp(
        lab[..., 0], tone["input_anchors"], tone["output_anchors"]
    )
    a = lab[..., 1] * grade["chroma_gain"] + grade["bias_a"]
    b = lab[..., 2] * grade["chroma_gain"] + grade["bias_b"]
    graded = np.stack((lightness, a, b), axis=-1)
    return oklab_to_srgb(graded)


def build_lut(size: int, tone: dict, grade: dict) -> dict:
    axis = np.linspace(0.0, 1.0, size)
    r, g, b = np.meshgrid(axis, axis, axis, indexing="ij")
    rgb = np.stack((r, g, b), axis=-1).reshape(-1, 3)
    graded = grade_rgb01(rgb, tone, grade)
    values = [round(float(value), 5) for value in graded.reshape(-1)]
    return {
        "size": size,
        "order": "r-major; index=(r*size*size+g*size+b)*3; sRGB 0..1",
        "values": values,
    }


def _axis_lookup(size: int, value: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    scaled = np.asarray(np.clip(value, 0.0, 1.0), dtype=np.float64) * (size - 1)
    low = np.floor(scaled).astype(np.int64)
    high = np.minimum(low + 1, size - 1)
    return low, high, scaled - low


def sample_lut(rgb01: np.ndarray, lut: dict) -> np.ndarray:
    """Trilinear interpolation through the stored LUT grid."""
    size = int(lut["size"])
    grid = np.asarray(lut["values"], dtype=np.float64).reshape(size, size, size, 3)
    rgb = np.clip(np.asarray(rgb01, dtype=np.float64), 0.0, 1.0)
    r0, r1, rt = _axis_lookup(size, rgb[..., 0])
    g0, g1, gt = _axis_lookup(size, rgb[..., 1])
    b0, b1, bt = _axis_lookup(size, rgb[..., 2])
    c000 = grid[r0, g0, b0]
    c001 = grid[r0, g0, b1]
    c010 = grid[r0, g1, b0]
    c011 = grid[r0, g1, b1]
    c100 = grid[r1, g0, b0]
    c101 = grid[r1, g0, b1]
    c110 = grid[r1, g1, b0]
    c111 = grid[r1, g1, b1]
    rt = np.asarray(rt)[..., None]
    gt = np.asarray(gt)[..., None]
    bt = np.asarray(bt)[..., None]
    c00 = c000 * (1.0 - bt) + c001 * bt
    c01 = c010 * (1.0 - bt) + c011 * bt
    c10 = c100 * (1.0 - bt) + c101 * bt
    c11 = c110 * (1.0 - bt) + c111 * bt
    c0 = c00 * (1.0 - gt) + c01 * gt
    c1 = c10 * (1.0 - gt) + c11 * gt
    return np.clip(c0 * (1.0 - rt) + c1 * rt, 0.0, 1.0)
