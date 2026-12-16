"""OKLab colour math and deterministic k-means swatches for #417.

Pure NumPy helpers shared by the reference-game measurement tool, the
aesthetic profile fit and the Luanti node-tile palette prototype.  No game
assets or third-party palettes are read here.
"""

from __future__ import annotations

import numpy as np

SRGB_LINEAR_THRESHOLD = 0.04045
OKLAB_THRESHOLD = 0.0031308
GAMMA = 2.4


def srgb_to_linear(rgb: np.ndarray) -> np.ndarray:
    """Convert display-referred sRGB values in 0..1 to linear RGB."""
    rgb = np.asarray(rgb, dtype=np.float64)
    lower = rgb / 12.92
    higher = np.power((rgb + 0.055) / 1.055, GAMMA)
    return np.where(rgb <= SRGB_LINEAR_THRESHOLD, lower, higher)


def linear_to_srgb(rgb: np.ndarray) -> np.ndarray:
    """Convert linear RGB to display-referred sRGB values in 0..1."""
    rgb = np.asarray(rgb, dtype=np.float64)
    clipped = np.clip(rgb, 0.0, 1.0)
    lower = clipped * 12.92
    higher = 1.055 * np.power(clipped, 1.0 / GAMMA) - 0.055
    return np.where(clipped <= OKLAB_THRESHOLD, lower, higher)


def linear_to_oklab(linear: np.ndarray) -> np.ndarray:
    """Björn Ottosson's linear-sRGB to OKLab transform."""
    linear = np.asarray(linear, dtype=np.float64)
    r, g, b = linear[..., 0], linear[..., 1], linear[..., 2]
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_, m_, s_ = np.cbrt(l), np.cbrt(m), np.cbrt(s)
    return np.stack(
        (
            0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
            1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
            0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_,
        ),
        axis=-1,
    )


def oklab_to_linear(lab: np.ndarray) -> np.ndarray:
    """Inverse OKLab transform to linear sRGB (unclipped)."""
    lab = np.asarray(lab, dtype=np.float64)
    lightness, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    l_ = lightness + 0.3963377774 * a + 0.2158037573 * b
    m_ = lightness - 0.1055613458 * a - 0.0638541728 * b
    s_ = lightness - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_**3, m_**3, s_**3
    return np.stack(
        (
            4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
        ),
        axis=-1,
    )


def srgb_to_oklab(rgb: np.ndarray) -> np.ndarray:
    return linear_to_oklab(srgb_to_linear(rgb))


def oklab_to_srgb(lab: np.ndarray) -> np.ndarray:
    return linear_to_srgb(oklab_to_linear(lab))


def rgb_to_hex(rgb: np.ndarray) -> str:
    values = np.clip(np.round(np.asarray(rgb) * 255.0), 0, 255).astype(int)
    return f"#{int(values[0]):02x}{int(values[1]):02x}{int(values[2]):02x}"


def chroma_hue(lab: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return (chroma, hue in degrees 0..360) for OKLab rows."""
    lab = np.asarray(lab, dtype=np.float64)
    chroma = np.hypot(lab[..., 1], lab[..., 2])
    hue = np.degrees(np.arctan2(lab[..., 2], lab[..., 1])) % 360.0
    return chroma, hue


def circular_mean_hue(hues: np.ndarray, weights: np.ndarray) -> float | None:
    """Chroma-weighted circular mean hue in degrees, or None for achromatic input."""
    hues = np.asarray(hues, dtype=np.float64)
    weights = np.asarray(weights, dtype=np.float64)
    if hues.size == 0 or float(weights.sum()) <= 0.0:
        return None
    radians = np.radians(hues)
    x = float(np.sum(np.cos(radians) * weights))
    y = float(np.sum(np.sin(radians) * weights))
    if abs(x) < 1e-12 and abs(y) < 1e-12:
        return None
    return round(float(np.degrees(np.arctan2(y, x)) % 360.0), 3)


def cct_from_linear_rgb(mean_linear: np.ndarray) -> dict[str, float | None]:
    """Estimate correlated colour temperature with McCamy's approximation."""
    r, g, b = (float(value) for value in np.asarray(mean_linear)[:3])
    if r + g + b <= 1e-6:
        return {"x": None, "y": None, "cct_kelvin": None}
    x_xyz = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b
    y_xyz = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z_xyz = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b
    total = x_xyz + y_xyz + z_xyz
    if total <= 1e-9:
        return {"x": None, "y": None, "cct_kelvin": None}
    x = x_xyz / total
    y = y_xyz / total
    if abs(0.1858 - y) < 1e-6:
        return {"x": round(x, 5), "y": round(y, 5), "cct_kelvin": None}
    n = (x - 0.3320) / (0.1858 - y)
    kelvin = 449.0 * n**3 + 3525.0 * n**2 + 6823.3 * n + 5520.33
    return {"x": round(x, 5), "y": round(y, 5), "cct_kelvin": round(kelvin, 1)}


def _kmeans_plus_plus(
    points: np.ndarray, k: int, rng: np.random.Generator
) -> np.ndarray:
    centers = np.empty((k, points.shape[1]), dtype=np.float64)
    first = int(rng.integers(0, len(points)))
    centers[0] = points[first]
    closest = np.sum((points - centers[0]) ** 2, axis=1)
    for index in range(1, k):
        total = float(closest.sum())
        if total <= 1e-18:
            centers[index] = points[int(rng.integers(0, len(points)))]
            continue
        probabilities = closest / total
        chosen = int(rng.choice(len(points), p=probabilities))
        centers[index] = points[chosen]
        distance = np.sum((points - centers[index]) ** 2, axis=1)
        closest = np.minimum(closest, distance)
    return centers


def _assign(points: np.ndarray, centers: np.ndarray) -> np.ndarray:
    distances = ((points[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
    return np.argmin(distances, axis=1)


def weighted_kmeans_oklab(
    points_lab: np.ndarray,
    weights: np.ndarray,
    k: int = 10,
    seed: int = 417,
    max_iter: int = 30,
) -> dict:
    """Deterministic weighted OKLab k-means (used for pooled frame swatches)."""
    points = np.asarray(points_lab, dtype=np.float64).reshape(-1, 3)
    sample_weights = np.asarray(weights, dtype=np.float64).reshape(-1)
    if len(points) == 0 or float(sample_weights.sum()) <= 0.0:
        return {"k": 0, "swatches": [], "iterations": 0}
    sample_weights = np.clip(sample_weights, 0.0, None)
    sample_weights = sample_weights / sample_weights.sum()
    unique = np.unique(np.round(points, 5), axis=0)
    k_actual = int(min(k, len(unique)))
    rng = np.random.default_rng(seed)
    centers = _kmeans_plus_plus(points, k_actual, rng)
    iterations = 0
    for iterations in range(1, max_iter + 1):
        distances = ((points[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
        labels = np.argmin(distances, axis=1)
        updated = centers.copy()
        for index in range(k_actual):
            members = labels == index
            total_weight = float(sample_weights[members].sum()) if np.any(members) else 0.0
            if total_weight > 1e-12:
                updated[index] = np.average(points[members], axis=0, weights=sample_weights[members])
            else:
                farthest = int(np.argmax(distances.min(axis=1)))
                updated[index] = points[farthest]
        if np.allclose(updated, centers, atol=1e-7):
            centers = updated
            break
        centers = updated
    distances = ((points[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
    labels = np.argmin(distances, axis=1)
    totals = np.array(
        [float(sample_weights[labels == index].sum()) for index in range(k_actual)]
    )
    order = np.argsort(-totals, kind="stable")
    swatches = []
    for index in order:
        weight = float(totals[index] / max(totals.sum(), 1e-12))
        lab = centers[index]
        swatches.append(
            {
                "hex": rgb_to_hex(oklab_to_srgb(lab)),
                "oklab": [round(float(value), 5) for value in lab],
                "weight": round(weight, 5),
            }
        )
    return {"k": k_actual, "swatches": swatches, "iterations": iterations}


def kmeans_oklab(
    rgb01: np.ndarray, k: int = 10, seed: int = 417, max_iter: int = 30
) -> dict:
    """Deterministic OKLab k-means with weighted swatches (8-12 typical)."""
    pixels = np.asarray(rgb01, dtype=np.float64).reshape(-1, 3)
    if len(pixels) == 0:
        return {"k": 0, "swatches": [], "iterations": 0}
    points = srgb_to_oklab(np.clip(pixels, 0.0, 1.0))
    weights = np.ones(len(points), dtype=np.float64)
    return weighted_kmeans_oklab(points, weights, k=k, seed=seed, max_iter=max_iter)
