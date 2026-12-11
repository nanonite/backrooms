#!/usr/bin/env python3
"""#398 experiment 2 and 3: fit the ring sweep with the cameras locked.

Two geometry arms are built from the same 8 550 COLMAP points and the same two
contiguous hold-out station blocks:

* **fitted-vggt** — a smooth per-station centre offset, waist width and upper
  width resumed from the #396 VGGT widths, with a second-difference penalty and
  a weak prior to the original spec.  Cameras and path are locked.
* **sliced-colmap** — the plan's COLMAP-only loft: for each station, robust
  left/right lateral positions in a lower and an upper height band, with only
  short bracketed gaps interpolated.

Both arms keep the #383 generator and the #395 UV layout; only station scalar
fields change.  The fit is judged on station blocks that never enter the loss.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python fit_loft.py
"""

from __future__ import annotations

import copy

import numpy as np
from scipy.optimize import least_squares

import alignment_common as common

#: Smooth width knots (station index) and centre knots.
WIDTH_KNOTS = np.array([0, 5, 10, 15, 19])
CENTRE_KNOTS = np.array([0, 4, 8, 12, 19])
#: Bounds keep the generator's own clamps well inside legal values.
WAIST_BOUNDS = (1.20, 3.20)
UPPER_BOUNDS = (0.30, 2.40)
CENTRE_BOUNDS = (-1.50, 1.50)
#: Maximum deviation of a fitted knot from the #396 prior, in metres.
WAIST_DELTA_M = 0.35
UPPER_DELTA_M = 0.30
CENTRE_DELTA_M = 0.25
#: Loss scale and regularisation strengths.
ROBUST_SCALE_M = 0.15
PRIOR_WEIGHT = 0.05
SMOOTH_WEIGHT = 0.40
#: Sliced-loft support: minimum points per band and maximum gap to interpolate.
SLICE_HALF_WIDTH_M = 0.55
SLICE_MIN_POINTS = 8
SLICE_MAX_GAP_STATIONS = 3
#: Robust percentile of |lateral| taken as the wall face.
SLICE_PERCENTILE = 70.0


def interpolation(knots: np.ndarray, count: int) -> np.ndarray:
    basis = np.zeros((count, len(knots)))
    for index in range(count):
        left = int(
            np.clip(np.searchsorted(knots, index, side="right") - 1, 0, len(knots) - 2)
        )
        span = knots[left + 1] - knots[left]
        ratio = (index - knots[left]) / span if span > 0 else 0.0
        basis[index, left] = 1.0 - ratio
        basis[index, left + 1] = ratio
    return basis


def interpolate_at(values: np.ndarray, index: np.ndarray, t: np.ndarray) -> np.ndarray:
    return values[index] * (1.0 - t) + values[index + 1] * t


def select_wall(observations: dict, spec: dict) -> tuple[np.ndarray, np.ndarray]:
    loft = spec["loft"]
    path = common.path_geometry(spec)
    half = common.profile_half_width(
        observations["height"],
        interpolate_at(path["waist"], observations["segment"], observations["t"]),
        interpolate_at(path["upper"], observations["segment"], observations["t"]),
        interpolate_at(path["height"], observations["segment"], observations["t"]),
        loft,
    )
    ratio = np.abs(observations["lateral"]) / np.maximum(half, 1e-9)
    base = (
        (observations["arc"] > common.ARC_MARGIN_M)
        & (observations["arc"] < path["arc"][-1] - common.ARC_MARGIN_M)
        & (observations["height"] > 0.30)
        & (
            observations["height"]
            < interpolate_at(path["height"], observations["segment"], observations["t"])
            - 0.05
        )
        & (observations["distance_to_path"] < 3.0)
    )
    wall = (
        base
        & (ratio >= common.WALL_RATIO_MIN)
        & (ratio <= 1.0 + common.WALL_OUTSIDE_M / np.maximum(half, 1e-9))
    )
    return wall, ratio


def profile_residual(parameters: dict, observations: dict, spec: dict) -> np.ndarray:
    loft = spec["loft"]
    index, t = observations["segment"], observations["t"]
    centre = interpolate_at(parameters["centre"], index, t)
    waist = interpolate_at(parameters["waist"], index, t)
    upper = interpolate_at(parameters["upper"], index, t)
    total = interpolate_at(common.path_geometry(spec)["height"], index, t)
    half = common.profile_half_width(observations["height"], waist, upper, total, loft)
    side = np.where(observations["lateral"] >= centre, 1.0, -1.0)
    return side * (observations["lateral"] - centre) - half


def unpack(
    vector: np.ndarray, width_basis: np.ndarray, centre_basis: np.ndarray
) -> dict[str, np.ndarray]:
    centre_count = len(CENTRE_KNOTS)
    width_count = len(WIDTH_KNOTS)
    centre = centre_basis @ vector[:centre_count]
    waist = width_basis @ vector[centre_count : centre_count + width_count]
    upper = width_basis @ vector[centre_count + width_count :]
    return {"centre": centre, "waist": waist, "upper": upper}


def fit(observations: dict, mask: np.ndarray, spec: dict) -> dict[str, np.ndarray]:
    path = common.path_geometry(spec)
    count = len(path["arc"])
    width_basis = interpolation(WIDTH_KNOTS, count)
    centre_basis = interpolation(CENTRE_KNOTS, count)
    waist_prior = path["waist"]
    upper_prior = path["upper"]

    def residual(vector: np.ndarray) -> np.ndarray:
        parameters = unpack(vector, width_basis, centre_basis)
        profile = profile_residual(parameters, observations, spec)
        smooth = [
            SMOOTH_WEIGHT * np.diff(parameters[name], 2)
            for name in ("centre", "waist", "upper")
        ]
        prior = [
            PRIOR_WEIGHT * (parameters["waist"] - waist_prior),
            PRIOR_WEIGHT * (parameters["upper"] - upper_prior),
            PRIOR_WEIGHT * parameters["centre"],
        ]
        # Upper width may not reach the waist clamp (generator clamps anyway).
        overlap = 0.5 * np.maximum(
            parameters["upper"] - (parameters["waist"] - 0.12), 0.0
        )
        return np.concatenate([profile[mask], *smooth, *prior, overlap])

    initial = np.concatenate(
        [
            np.zeros(len(CENTRE_KNOTS)),
            waist_prior[WIDTH_KNOTS],
            upper_prior[WIDTH_KNOTS],
        ]
    )
    lower = np.concatenate(
        [
            np.full(len(CENTRE_KNOTS), -CENTRE_DELTA_M),
            np.maximum(waist_prior[WIDTH_KNOTS] - WAIST_DELTA_M, WAIST_BOUNDS[0]),
            np.maximum(upper_prior[WIDTH_KNOTS] - UPPER_DELTA_M, UPPER_BOUNDS[0]),
        ]
    )
    upper = np.concatenate(
        [
            np.full(len(CENTRE_KNOTS), CENTRE_DELTA_M),
            np.minimum(waist_prior[WIDTH_KNOTS] + WAIST_DELTA_M, WAIST_BOUNDS[1]),
            np.minimum(upper_prior[WIDTH_KNOTS] + UPPER_DELTA_M, UPPER_BOUNDS[1]),
        ]
    )
    result = least_squares(
        residual,
        initial,
        bounds=(lower, upper),
        loss="soft_l1",
        f_scale=ROBUST_SCALE_M,
        max_nfev=600,
    )
    return unpack(result.x, width_basis, centre_basis)


def sliced_widths(
    observations: dict, mask: np.ndarray, spec: dict
) -> dict[str, np.ndarray]:
    path = common.path_geometry(spec)
    count = len(path["arc"])
    waist = path["waist"].copy()
    upper = path["upper"].copy()
    lower_support = np.zeros(count, dtype=bool)
    upper_support = np.zeros(count, dtype=bool)
    lower_estimate = np.full(count, np.nan)
    upper_estimate = np.full(count, np.nan)
    for station in range(count):
        window = mask & (
            np.abs(observations["arc"] - path["arc"][station]) <= SLICE_HALF_WIDTH_M
        )
        if window.sum() < SLICE_MIN_POINTS:
            continue
        heights = observations["height"][window]
        lateral = np.abs(observations["lateral"][window])
        low = heights <= np.quantile(heights, 0.4)
        high = heights >= np.quantile(heights, 0.65)
        if low.sum() >= SLICE_MIN_POINTS:
            lower_estimate[station] = 2.0 * float(
                np.percentile(lateral[low], SLICE_PERCENTILE)
            )
            lower_support[station] = True
        if high.sum() >= SLICE_MIN_POINTS:
            upper_estimate[station] = 2.0 * float(
                np.percentile(lateral[high], SLICE_PERCENTILE)
            )
            upper_support[station] = True

    def fill(
        estimate: np.ndarray, support: np.ndarray, prior: np.ndarray
    ) -> np.ndarray:
        filled = estimate.copy()
        indices = np.nonzero(support)[0]
        if len(indices) == 0:
            return prior.copy()
        # Interpolate only across short bracketed gaps; hold the ends.
        for station in range(count):
            if support[station]:
                continue
            previous = indices[indices < station]
            following = indices[indices > station]
            if len(previous) and len(following):
                left, right = previous[-1], following[0]
                if right - left <= SLICE_MAX_GAP_STATIONS:
                    ratio = (station - left) / (right - left)
                    filled[station] = (
                        estimate[left] * (1.0 - ratio) + estimate[right] * ratio
                    )
                    continue
            filled[station] = prior[station]
        return filled

    waist = fill(lower_estimate, lower_support, path["waist"])
    upper = fill(upper_estimate, upper_support, path["upper"])
    waist = np.clip(waist, WAIST_BOUNDS[0], WAIST_BOUNDS[1])
    upper = np.clip(upper, UPPER_BOUNDS[0], UPPER_BOUNDS[1])
    upper = np.minimum(upper, waist - 0.15)
    return {
        "centre": np.zeros(count),
        "waist": waist,
        "upper": upper,
        "support": {
            "waist": lower_support.astype(int),
            "upper": upper_support.astype(int),
        },
    }


def fit_scale(
    observations: dict, mask: np.ndarray, spec: dict
) -> dict[str, np.ndarray]:
    """Per-station uniform cross-section scale + centre, ratio preserved.

    Scaling both widths by the same factor keeps each station's measured
    waist/upper ratio, so a widening shallows the waist-to-shoulder crease
    instead of sharpening it.  That is the arm expected to stay inside G4.
    """
    path = common.path_geometry(spec)
    count = len(path["arc"])
    scale_basis = interpolation(CENTRE_KNOTS, count)
    centre_basis = interpolation(CENTRE_KNOTS, count)
    waist_prior = path["waist"]
    upper_prior = path["upper"]
    log_bounds = (np.log(0.85), np.log(1.45))

    def unpack_scale(vector: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        log_scale = scale_basis @ vector[: len(CENTRE_KNOTS)]
        centre = centre_basis @ vector[len(CENTRE_KNOTS) :]
        return np.exp(log_scale), centre

    def residual(vector: np.ndarray) -> np.ndarray:
        scale, centre = unpack_scale(vector)
        parameters = {
            "centre": centre,
            "waist": waist_prior * scale,
            "upper": upper_prior * scale,
        }
        profile = profile_residual(parameters, observations, spec)
        return np.concatenate(
            [
                profile[mask],
                SMOOTH_WEIGHT * np.diff(scale, 2),
                SMOOTH_WEIGHT * np.diff(centre, 2),
                PRIOR_WEIGHT * (scale - 1.0),
                PRIOR_WEIGHT * centre,
            ]
        )

    initial = np.concatenate([np.zeros(len(CENTRE_KNOTS)), np.zeros(len(CENTRE_KNOTS))])
    lower = np.concatenate(
        [
            np.full(len(CENTRE_KNOTS), log_bounds[0]),
            np.full(len(CENTRE_KNOTS), -CENTRE_DELTA_M),
        ]
    )
    upper = np.concatenate(
        [
            np.full(len(CENTRE_KNOTS), log_bounds[1]),
            np.full(len(CENTRE_KNOTS), CENTRE_DELTA_M),
        ]
    )
    result = least_squares(
        residual,
        initial,
        bounds=(lower, upper),
        loss="soft_l1",
        f_scale=ROBUST_SCALE_M,
        max_nfev=600,
    )
    scale, centre = unpack_scale(result.x)
    waist = np.clip(waist_prior * scale, WAIST_BOUNDS[0], WAIST_BOUNDS[1])
    upper_width = np.clip(upper_prior * scale, UPPER_BOUNDS[0], UPPER_BOUNDS[1])
    return {
        "centre": centre,
        "waist": waist,
        "upper": np.minimum(upper_width, waist - 0.15),
        "scale": scale,
    }


def sliced_scale(
    observations: dict, mask: np.ndarray, spec: dict
) -> dict[str, np.ndarray]:
    path = common.path_geometry(spec)
    sliced = sliced_widths(observations, mask, spec)
    scale = sliced["waist"] / np.maximum(path["waist"], 1e-9)
    # Smooth the per-station scale with the same knot basis, then rebuild.
    basis = interpolation(WIDTH_KNOTS, len(path["arc"]))
    knots, *_ = np.linalg.lstsq(basis, scale, rcond=None)
    smooth = np.clip(basis @ knots, 0.85, 1.45)
    waist = np.clip(path["waist"] * smooth, WAIST_BOUNDS[0], WAIST_BOUNDS[1])
    upper = np.clip(path["upper"] * smooth, UPPER_BOUNDS[0], UPPER_BOUNDS[1])
    return {
        "centre": np.zeros(len(path["arc"])),
        "waist": waist,
        "upper": np.minimum(upper, waist - 0.15),
        "scale": smooth,
    }


def apply_parameters(spec: dict, parameters: dict[str, np.ndarray]) -> dict:
    result = copy.deepcopy(spec)
    for index, station in enumerate(result["stations"]):
        station["waist_width_m"] = round(float(parameters["waist"][index]), 4)
        station["upper_width_m"] = round(float(parameters["upper"][index]), 4)
        station["floor_width_m"] = station["waist_width_m"]
        offset = float(parameters["centre"][index])
        # Move the station laterally along the local right vector.
        heading = float(station["heading_radians"])
        station["position"][0] = round(
            float(station["position"][0]) + np.cos(heading) * offset, 6
        )
        station["position"][1] = round(
            float(station["position"][1]) - np.sin(heading) * offset, 6
        )
    result["candidate_id"] = result["candidate_id"] + "-aligned"
    result["generation"]["hand_adjustments"].append(
        {
            "change": "per-station centre offsets and waist/upper widths fitted to the COLMAP points",
            "reason": "#398: the #396 loft is 0.27 m (median) from the supported wall points; this arm resumes the ring sweep from the measured widths against the locked cameras",
        }
    )
    return result


def summarise(
    name: str,
    parameters: dict[str, np.ndarray],
    observations: dict,
    selection: np.ndarray,
    held: np.ndarray,
    spec: dict,
    tight: np.ndarray | None = None,
) -> dict:
    profile = profile_residual(parameters, observations, spec)
    records = {}
    masks = [
        ("train", selection & ~held),
        ("held_out", selection & held),
        ("all_wall", selection),
    ]
    if tight is not None:
        masks.append(("tight_all", tight))
        masks.append(("tight_held_out", tight & held))
    for label, mask in masks:
        if not mask.any():
            records[label] = {"points": 0}
            continue
        absolute = np.abs(profile[mask])
        records[label] = {
            "points": int(mask.sum()),
            "median_abs_m": round(float(np.median(absolute)), 4),
            "median_signed_m": round(float(np.median(profile[mask])), 4),
            "p75_abs_m": round(float(np.quantile(absolute, 0.75)), 4),
            "p95_abs_m": round(float(np.quantile(absolute, 0.95)), 4),
        }
    summary = {
        "arm": name,
        "residual": records,
        "waist_m": [round(float(v), 4) for v in parameters["waist"]],
        "upper_m": [round(float(v), 4) for v in parameters["upper"]],
        "centre_m": [round(float(v), 4) for v in parameters["centre"]],
    }
    if "scale" in parameters:
        summary["scale"] = [round(float(v), 4) for v in parameters["scale"]]
    return summary


def main() -> int:
    rec = common.reconstruction()
    points, _ = common.cloud_in_room(rec)
    base_spec = common.read_json(common.BASE_SPEC)
    observations = common.local_coordinates(points, base_spec)
    selection, ratio = select_wall(observations, base_spec)
    held = common.held_out_stations(len(base_spec["stations"]))[observations["segment"]]
    tight = selection & (ratio >= 0.85) & (ratio <= 1.15)
    print(
        f"wall points {int(selection.sum())} "
        f"(held out {int((selection & held).sum())}, tight {int(tight.sum())})"
    )

    baseline = {
        "centre": np.zeros(len(base_spec["stations"])),
        "waist": common.path_geometry(base_spec)["waist"],
        "upper": common.path_geometry(base_spec)["upper"],
    }
    fitted = fit(observations, selection & ~held, base_spec)
    sliced = sliced_widths(observations, selection & ~held, base_spec)
    fitted_scale = fit_scale(observations, selection & ~held, base_spec)
    sliced_scale_arm = sliced_scale(observations, selection & ~held, base_spec)

    arms = {
        "baseline": summarise(
            "baseline", baseline, observations, selection, held, base_spec, tight
        ),
        "fitted_vggt": summarise(
            "fitted_vggt", fitted, observations, selection, held, base_spec, tight
        ),
        "sliced_colmap": summarise(
            "sliced_colmap", sliced, observations, selection, held, base_spec, tight
        ),
        "fitted_scale": summarise(
            "fitted_scale",
            fitted_scale,
            observations,
            selection,
            held,
            base_spec,
            tight,
        ),
        "sliced_scale": summarise(
            "sliced_scale",
            sliced_scale_arm,
            observations,
            selection,
            held,
            base_spec,
            tight,
        ),
    }
    for name, parameters in (
        ("fitted_vggt", fitted),
        ("sliced_colmap", sliced),
        ("fitted_scale", fitted_scale),
        ("sliced_scale", sliced_scale_arm),
    ):
        target = common.PROVENANCE / f"spec_{name}.json"
        common.write_json(target, apply_parameters(base_spec, parameters))
    payload = {
        "schema_version": 1,
        "issue": 398,
        "status": "loft arms fitted with the cameras locked",
        "points_total": len(points),
        "wall_selection": int(selection.sum()),
        "wall_selection_rule": {
            "ratio_min": common.WALL_RATIO_MIN,
            "outside_m": common.WALL_OUTSIDE_M,
            "distance_to_path_max_m": 3.0,
            "arc_margin_m": common.ARC_MARGIN_M,
        },
        "holdout": {
            "blocks": common.station_blocks(len(base_spec["stations"])),
            "points": int((selection & held).sum()),
        },
        "knots": {
            "width_stations": WIDTH_KNOTS.tolist(),
            "centre_stations": CENTRE_KNOTS.tolist(),
        },
        "arms": arms,
        "arm_specs": {
            name: f"provenance/spec_{name}.json"
            for name in ("fitted_vggt", "sliced_colmap", "fitted_scale", "sliced_scale")
        },
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "fit_loft.json", payload)
    for name, arm in arms.items():
        held_record = arm["residual"].get("held_out", {})
        print(
            f"ARM {name}: held_out median|r|={held_record.get('median_abs_m')} m "
            f"p95={held_record.get('p95_abs_m')} m"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
