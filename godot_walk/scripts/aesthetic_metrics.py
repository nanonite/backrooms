"""Per-frame palette, luminance and image-quality metrics for #417.

All measurements are deterministic and operate only on captured frames or
repository test imagery.  The detail threshold numbers are explicit constants
so reports can cite them.
"""

from __future__ import annotations

import numpy as np
from aesthetic_oklab import (
    cct_from_linear_rgb,
    chroma_hue,
    circular_mean_hue,
    kmeans_oklab,
    rgb_to_hex,
    srgb_to_linear,
    srgb_to_oklab,
)

PIXEL_STRIDE = 4
PALETTE_STRIDE = 8
BLACK_LUMA = 0.02
NEAR_BLACK_LUMA = 0.05
WHITE_CLIP_LUMA = 0.98
BRIGHT_LUMA = 0.85
MID_GRAIN_LOW = 0.02
MID_GRAIN_HIGH = 0.90
RING_EDGES = ((0.0, 0.25), (0.25, 0.55), (0.55, 0.85), (0.85, 1.01))
RING_RADII = (0.125, 0.40, 0.70, 0.925)


def display_luma(rgb01: np.ndarray) -> np.ndarray:
    return 0.2126 * rgb01[..., 0] + 0.7152 * rgb01[..., 1] + 0.0722 * rgb01[..., 2]


def linear_luminance(linear: np.ndarray) -> np.ndarray:
    return 0.2126 * linear[..., 0] + 0.7152 * linear[..., 1] + 0.0722 * linear[..., 2]


def hsv_saturation(rgb01: np.ndarray) -> np.ndarray:
    high = rgb01.max(axis=-1)
    low = rgb01.min(axis=-1)
    safe = np.where(high > 0.01, high, 1.0)
    return np.where(high > 0.01, (high - low) / safe, 0.0)


def _ring_profile(luma: np.ndarray) -> dict[str, float]:
    height, width = luma.shape
    y = np.linspace(-1.0, 1.0, height)[:, None]
    x = np.linspace(-1.0, 1.0, width)[None, :]
    radius = np.sqrt(x * x + y * y) / np.sqrt(2.0)
    values = []
    for low, high in RING_EDGES:
        mask = (radius >= low) & (radius < high)
        values.append(round(float(luma[mask].mean()), 5) if np.any(mask) else 0.0)
    return {"center": values[0], "mid": values[1], "outer": values[2], "corner": values[3]}


def _vignette(profile: dict[str, float]) -> dict[str, float]:
    center = profile["center"]
    outer = profile["outer"]
    corner = profile["corner"]
    if center > 0.005:
        index = max(0.0, 1.0 - corner / center)
        ratio = outer / center
    else:
        index = 0.0
        ratio = 1.0
    values = [profile[key] for key in ("center", "mid", "outer", "corner")]
    slope = float(np.polyfit(RING_RADII, values, 1)[0]) if max(values) > 1e-6 else 0.0
    return {
        "vignette_index": round(index, 5),
        "outer_to_center_ratio": round(ratio, 5),
        "radial_slope": round(slope, 5),
    }


def _grain_sigma(luma: np.ndarray) -> float:
    padded = np.pad(luma, 1, mode="edge")
    blur = (
        padded[:-2, :-2] + padded[:-2, 1:-1] + padded[:-2, 2:]
        + padded[1:-1, :-2] + padded[1:-1, 1:-1] + padded[1:-1, 2:]
        + padded[2:, :-2] + padded[2:, 1:-1] + padded[2:, 2:]
    ) / 9.0
    residual = luma - blur
    mask = (luma > MID_GRAIN_LOW) & (luma < MID_GRAIN_HIGH)
    if not np.any(mask):
        return 0.0
    return float(1.4826 * np.median(np.abs(residual[mask])))


def _bloom_halo(luma: np.ndarray) -> dict[str, float]:
    bright = luma > BRIGHT_LUMA
    bright_fraction = float(bright.mean())
    if not np.any(bright) or bright_fraction > 0.5:
        return {"bright_fraction": round(bright_fraction, 6), "bloom_halo": 0.0}
    coarse = luma[::2, ::2]
    coarse_bright = coarse > BRIGHT_LUMA
    dilated = coarse_bright.copy()
    for _ in range(2):
        grown = dilated.copy()
        grown[1:, :] |= dilated[:-1, :]
        grown[:-1, :] |= dilated[1:, :]
        grown[:, 1:] |= dilated[:, :-1]
        grown[:, :-1] |= dilated[:, 1:]
        dilated = grown
    halo = dilated & ~coarse_bright
    far = ~dilated
    if not np.any(halo) or not np.any(far):
        halo_value = 0.0
    else:
        halo_value = max(0.0, float(coarse[halo].mean() - coarse[far].mean()))
    return {
        "bright_fraction": round(bright_fraction, 6),
        "bloom_halo": round(halo_value, 5),
    }


def _haze_color(sample: np.ndarray, sample_luma: np.ndarray, sample_chroma: np.ndarray) -> list[float]:
    if len(sample_luma) == 0:
        return [0.0, 0.0, 0.0]
    bright = sample_luma >= np.percentile(sample_luma, 60.0)
    calm = sample_chroma <= np.percentile(sample_chroma, 40.0)
    mask = bright & calm
    chosen = sample[mask] if np.any(mask) else sample
    mean = chosen.mean(axis=0)
    return [round(float(value), 5) for value in np.clip(mean, 0.0, 1.0)]


def frame_metrics(
    rgb_u8: np.ndarray, previous_luma: np.ndarray | None = None, palette_k: int = 10
) -> tuple[dict, np.ndarray]:
    """Return (metrics, luma_grid) for one HxWx3 uint8 frame."""
    rgb01 = np.asarray(rgb_u8, dtype=np.float64)[..., :3] / 255.0
    spatial = rgb01[::2, ::2]
    luma = display_luma(spatial)
    sampled = rgb01[::PIXEL_STRIDE, ::PIXEL_STRIDE]
    sampled_lab = srgb_to_oklab(sampled)
    chroma, hue = chroma_hue(sampled_lab)
    linear_sampled = srgb_to_linear(sampled)
    percentiles = np.percentile(luma, [5, 25, 50, 75, 95])
    profile = _ring_profile(luma)
    vignette = _vignette(profile)
    mean_linear = linear_sampled.reshape(-1, 3).mean(axis=0)
    cct = cct_from_linear_rgb(mean_linear)
    warm_cool = float((mean_linear[0] - mean_linear[2]) / max(mean_linear.sum(), 1e-6))
    palette_rgb = rgb01[::PALETTE_STRIDE, ::PALETTE_STRIDE].reshape(-1, 3)
    palette = kmeans_oklab(palette_rgb, k=palette_k, seed=417)
    saturations = hsv_saturation(sampled.reshape(-1, 3))
    frame_diff = 0.0
    if previous_luma is not None and previous_luma.shape == luma.shape:
        frame_diff = float(np.abs(luma - previous_luma).mean())
    sampled_luma = display_luma(sampled)
    acceptable = sampled_luma > BLACK_LUMA
    haze_rgb = _haze_color(sampled.reshape(-1, 3), sampled_luma.reshape(-1), chroma.reshape(-1))
    metrics = {
        "mean_luma": round(float(luma.mean()), 5),
        "mean_linear_luminance": round(float(linear_luminance(linear_sampled).mean()), 5),
        "luminance_percentiles": {
            "p05": round(float(percentiles[0]), 5),
            "p25": round(float(percentiles[1]), 5),
            "p50": round(float(percentiles[2]), 5),
            "p75": round(float(percentiles[3]), 5),
            "p95": round(float(percentiles[4]), 5),
        },
        "black_fraction": round(float((luma < BLACK_LUMA).mean()), 5),
        "near_black_fraction": round(float((luma < NEAR_BLACK_LUMA).mean()), 5),
        "white_clip_fraction": round(float((luma > WHITE_CLIP_LUMA).mean()), 5),
        "saturation_mean": round(float(saturations.mean()), 5),
        "oklab_chroma_mean": round(float(chroma.mean()), 5),
        "oklab_chroma_p90": round(float(np.percentile(chroma, 90.0)), 5),
        "oklab_mean": [round(float(value), 5) for value in sampled_lab.reshape(-1, 3).mean(axis=0)],
        "contrast_std": round(float(luma.std()), 5),
        "contrast_p95_p5": round(float(percentiles[4] - percentiles[0]), 5),
        "cct": cct,
        "warm_cool_index": round(warm_cool, 5),
        "haze_rgb": haze_rgb,
        "haze_hex": rgb_to_hex(haze_rgb),
        "radial_luminance": profile,
        **vignette,
        **_bloom_halo(luma),
        "grain_sigma": round(_grain_sigma(luma), 5),
        "dominant_hue_degrees": circular_mean_hue(hue[acceptable], chroma[acceptable])
        if np.any(acceptable) else None,
        "mean_saturation_weighted_hue": circular_mean_hue(hue, chroma),
        "frame_diff": round(frame_diff, 5),
        "palette": palette,
    }
    return metrics, luma
