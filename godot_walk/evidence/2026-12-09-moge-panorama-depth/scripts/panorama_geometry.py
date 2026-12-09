"""Pure geometry for the #384 MoGe panorama cross-section.

No torch and no CLI: the evidence tests import this module on CPU only.
Conventions follow MoGe's panorama code: v=0 is +Z (up), v=0.5 is the horizon,
u wraps azimuth; depth is ray distance in MoGe v1 units (up-to-scale).
"""

from __future__ import annotations

import numpy as np

EYE_HEIGHT_M = 1.6
FLOOR_MIN_DOWN_DEG = 70.0
DEFAULT_BIN_DEG = 2.0
DEFAULT_AXIS_STEP_DEG = 2.0
DEFAULT_HALF_WINDOW_DEG = 15.0
DEFAULT_MIN_BINS = 5
DEFAULT_MAX_RADIUS_M = 30.0
BANDS_M = {
    "floor": (0.0, 0.5),
    "waist": (0.5, 1.5),
    "upper": (1.5, 3.0),
}


def erp_directions(width: int, height: int) -> np.ndarray:
    u = (np.arange(width) + 0.5) / width
    v = (np.arange(height) + 0.5) / height
    theta = (1.0 - u) * 2.0 * np.pi
    phi = v * np.pi
    sin_phi = np.sin(phi)[:, None]
    return np.stack(
        [
            sin_phi * np.cos(theta)[None, :],
            sin_phi * np.sin(theta)[None, :],
            np.cos(phi)[:, None] * np.ones_like(u)[None, :],
        ],
        axis=-1,
    )


def elevation_degrees(height: int) -> np.ndarray:
    v = (np.arange(height) + 0.5) / height
    return 90.0 - v * 180.0


def points_from_depth(depth: np.ndarray, directions: np.ndarray) -> np.ndarray:
    return depth[..., None] * directions


def estimate_floor_height_units(
    points: np.ndarray,
    valid: np.ndarray,
    elevation_deg: np.ndarray,
    min_down_deg: float = FLOOR_MIN_DOWN_DEG,
) -> dict:
    down = valid & (elevation_deg[:, None] <= -min_down_deg)
    if int(down.sum()) < 100:
        raise ValueError(
            f"only {int(down.sum())} downward pixels below -{min_down_deg} deg; "
            "cannot anchor the floor"
        )
    heights = (-points[..., 2])[down]
    heights = heights[np.isfinite(heights)]
    median = float(np.median(heights))
    for _ in range(8):
        keep = np.abs(heights - median) <= 0.25 * abs(median)
        if int(keep.sum()) < 100:
            break
        updated = float(np.median(heights[keep]))
        if abs(updated - median) < 1e-9:
            median = updated
            break
        median = updated
    kept = heights[np.abs(heights - median) <= 0.25 * abs(median)]
    return {
        "floor_height_units": median,
        "p10_units": float(np.percentile(kept, 10)),
        "p90_units": float(np.percentile(kept, 90)),
        "pixel_count": int(down.sum()),
        "kept_count": int(kept.size),
        "min_down_deg": min_down_deg,
    }


def band_azimuth_radii(
    points: np.ndarray,
    valid: np.ndarray,
    floor_units: float,
    band_m: tuple[float, float],
    metres_per_unit: float,
    bin_deg: float = DEFAULT_BIN_DEG,
    max_radius_m: float = DEFAULT_MAX_RADIUS_M,
    min_count: int = 3,
) -> dict:
    height_m = (points[..., 2] + floor_units) * metres_per_unit
    radius_m = np.hypot(points[..., 0], points[..., 1]) * metres_per_unit
    azimuth = np.degrees(np.arctan2(points[..., 1], points[..., 0])) % 360.0
    in_band = (
        valid
        & (height_m >= band_m[0])
        & (height_m < band_m[1])
        & (radius_m > 0.05)
        & (radius_m <= max_radius_m)
    )
    bins_per_turn = round(360 / bin_deg)
    bins = np.floor(azimuth / bin_deg).astype(np.int32) % bins_per_turn
    centres, radii, counts = [], [], []
    for index in range(bins_per_turn):
        selected = in_band & (bins == index)
        count = int(selected.sum())
        if count < min_count:
            continue
        centres.append((index + 0.5) * bin_deg)
        radii.append(float(np.median(radius_m[selected])))
        counts.append(count)
    return {
        "centres_deg": np.array(centres),
        "radii_m": np.array(radii),
        "counts": np.array(counts),
        "in_band_pixels": int(in_band.sum()),
        "coverage_fraction": len(centres) * bin_deg / 360.0,
    }


def _window_median(
    centres: np.ndarray,
    radii: np.ndarray,
    start_deg: float,
    end_deg: float,
    min_bins: int,
) -> float | None:
    span = (end_deg - start_deg) % 360.0
    relative = (centres - start_deg) % 360.0
    selected = relative <= span
    if int(selected.sum()) < min_bins:
        return None
    return float(np.median(radii[selected]))


def axis_widths(
    centres: np.ndarray,
    radii: np.ndarray,
    step_deg: float = DEFAULT_AXIS_STEP_DEG,
    half_window_deg: float = DEFAULT_HALF_WINDOW_DEG,
    min_bins: int = DEFAULT_MIN_BINS,
) -> list[dict]:
    widths = []
    for axis in np.arange(0.0, 180.0, step_deg):
        left = _window_median(
            centres,
            radii,
            axis - 90 - half_window_deg,
            axis - 90 + half_window_deg,
            min_bins,
        )
        right = _window_median(
            centres,
            radii,
            axis + 90 - half_window_deg,
            axis + 90 + half_window_deg,
            min_bins,
        )
        if left is None or right is None:
            continue
        widths.append(
            {
                "axis_deg": float(axis) % 180.0,
                "left_m": left,
                "right_m": right,
                "width_m": left + right,
            }
        )
    return widths


def summarise_widths(widths: list[dict]) -> dict:
    if not widths:
        raise ValueError("no axis produced a left+right pair")
    values = np.array([item["width_m"] for item in widths])
    argmin = int(np.argmin(values))
    return {
        "axis_count": len(widths),
        "width_min_m": float(values.min()),
        "width_p05_m": float(np.percentile(values, 5)),
        "width_median_m": float(np.median(values)),
        "width_p90_m": float(np.percentile(values, 90)),
        "width_max_m": float(values.max()),
        "argmin_axis_deg": widths[argmin]["axis_deg"],
        "argmin_left_m": widths[argmin]["left_m"],
        "argmin_right_m": widths[argmin]["right_m"],
    }


def wall_tops(
    points: np.ndarray,
    valid: np.ndarray,
    floor_units: float,
    metres_per_unit: float,
    bin_deg: float = DEFAULT_BIN_DEG,
    max_radius_m: float = 15.0,
) -> dict:
    height_m = (points[..., 2] + floor_units) * metres_per_unit
    radius_m = np.hypot(points[..., 0], points[..., 1]) * metres_per_unit
    azimuth = np.degrees(np.arctan2(points[..., 1], points[..., 0])) % 360.0
    bins_per_turn = round(360 / bin_deg)
    bins = np.floor(azimuth / bin_deg).astype(np.int32) % bins_per_turn
    tops = []
    for index in range(bins_per_turn):
        selected = (
            valid & (bins == index) & (radius_m <= max_radius_m) & (radius_m > 0.05)
        )
        if not selected.any():
            continue
        tops.append(float(np.max(height_m[selected])))
    if not tops:
        return {"bins": 0}
    tops_array = np.array(tops)
    return {
        "bins": len(tops),
        "median_top_m": float(np.median(tops_array)),
        "p90_top_m": float(np.percentile(tops_array, 90)),
        "min_top_m": float(tops_array.min()),
        "max_top_m": float(tops_array.max()),
        "max_radius_m": max_radius_m,
    }


def point_extent(
    points: np.ndarray, valid: np.ndarray, floor_units: float, metres_per_unit: float
) -> dict:
    sampled = points[valid]
    sampled = sampled[np.isfinite(sampled).all(axis=-1)]
    if sampled.size == 0:
        return {"points": 0}
    metric = sampled * metres_per_unit
    radius = np.hypot(metric[:, 0], metric[:, 1])
    return {
        "points": int(sampled.shape[0]),
        "x_min_m": float(metric[:, 0].min()),
        "x_max_m": float(metric[:, 0].max()),
        "y_min_m": float(metric[:, 1].min()),
        "y_max_m": float(metric[:, 1].max()),
        "height_min_m": float((metric[:, 2] + floor_units * metres_per_unit).min()),
        "height_max_m": float((metric[:, 2] + floor_units * metres_per_unit).max()),
        "horizontal_max_m": float(radius.max()),
        "horizontal_p99_m": float(np.percentile(radius, 99)),
    }


def upward_geometry(
    depth: np.ndarray,
    valid: np.ndarray,
    elevation_deg: np.ndarray,
    min_up_deg: float = 60.0,
) -> dict:
    rows = elevation_deg >= min_up_deg
    up_mask = np.broadcast_to(rows[:, None], depth.shape)
    up = valid & up_mask
    total = int(up_mask.sum())
    finite = int(up.sum())
    values = depth[up]
    values = values[np.isfinite(values)]
    return {
        "elevation_at_least_deg": min_up_deg,
        "valid_fraction": finite / total,
        "valid_pixels": finite,
        "total_pixels": total,
        "median_depth_units": float(np.median(values)) if values.size else None,
    }


def compare_with_vggt(bands: dict, vggt: dict) -> dict:
    waist = bands["waist"]
    upper = bands["upper"]
    station0 = float(vggt["width"]["per_frame_width_metres"][0])
    cohort = [
        float(vggt["width_bands"]["waist"]["median_width_metres"]),
    ]
    vggt_upper = float(vggt["width_bands"]["upper"]["median_width_metres"])
    vggt_waist = float(vggt["width_bands"]["waist"]["median_width_metres"])
    ratio = waist["width_min_m"] / station0
    return {
        "moge_waist_axis_min_m": waist["width_min_m"],
        "moge_waist_axis_median_m": waist["width_median_m"],
        "moge_upper_axis_min_m": upper["width_min_m"],
        "vggt_station0_waist_m": station0,
        "vggt_waist_cohort_median_m": cohort[0],
        "vggt_upper_cohort_median_m": vggt_upper,
        "ratio_moge_min_to_station0": ratio,
        "ratio_moge_min_to_cohort": waist["width_min_m"] / vggt_waist,
        "within_25_percent_band": bool(0.75 <= ratio <= 1.25),
        "moge_upper_over_waist": upper["width_median_m"] / waist["width_median_m"],
        "vggt_upper_over_waist": vggt_upper / vggt_waist,
        "declared_eye_height_m": EYE_HEIGHT_M,
        "eye_height_sensitivity_m": [
            waist["width_min_m"] * 1.5 / EYE_HEIGHT_M,
            waist["width_min_m"] * 1.7 / EYE_HEIGHT_M,
        ],
    }


def measure(
    depth: np.ndarray,
    mask: np.ndarray,
    vggt_records: list[dict],
    bin_deg: float = DEFAULT_BIN_DEG,
) -> dict:
    height, width = depth.shape
    directions = erp_directions(width, height)
    elevation = elevation_degrees(height)
    valid = mask & np.isfinite(depth)
    points = points_from_depth(depth, directions)

    floor = estimate_floor_height_units(points, valid, elevation)
    floor_units = floor["floor_height_units"]
    metres_per_unit = EYE_HEIGHT_M / floor_units

    bands = {}
    for name, band in BANDS_M.items():
        radii = band_azimuth_radii(
            points, valid, floor_units, band, metres_per_unit, bin_deg
        )
        widths = axis_widths(radii["centres_deg"], radii["radii_m"])
        bands[name] = {
            "height_band_m": list(band),
            **summarise_widths(widths),
            "azimuth_coverage_fraction": radii["coverage_fraction"],
            "in_band_pixels": radii["in_band_pixels"],
        }

    comparison = compare_with_vggt(bands, vggt_records[0])
    cohort_ratios = [
        bands["waist"]["width_min_m"]
        / float(record["width_bands"]["waist"]["median_width_metres"])
        for record in vggt_records
    ]
    comparison["ratio_moge_min_to_each_vggt_sampling"] = cohort_ratios

    return {
        "schema_version": 1,
        "width": int(width),
        "height": int(height),
        "stats": {
            "finite_fraction_all": float(np.isfinite(depth).mean()),
            "mask_fraction": float(mask.mean()),
            "finite_and_masked_fraction": float(valid.mean()),
            "nan_count": int(np.isnan(depth).sum()),
            "infinite_count": int(np.isinf(depth).sum()),
            "depth_min_units": float(np.min(depth[np.isfinite(depth)])),
            "depth_median_units": float(np.median(depth[np.isfinite(depth)])),
            "depth_max_units": float(np.max(depth[np.isfinite(depth)])),
        },
        "scale": {
            **floor,
            "eye_height_m": EYE_HEIGHT_M,
            "metres_per_unit": metres_per_unit,
            "note": (
                "declared from an assumed 1.6 m eye height, the same anchor #376 "
                "used; the panorama's generator-implied camera height is not known"
            ),
        },
        "point_extent": point_extent(points, valid, floor_units, metres_per_unit),
        "bands": bands,
        "wall_tops": wall_tops(points, valid, floor_units, metres_per_unit),
        "upward": upward_geometry(depth, valid, elevation),
        "comparison_376": comparison,
    }
