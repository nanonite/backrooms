#!/usr/bin/env python3
"""#404: fit the existing ring-sweep loft to the MapAnything points.

Reuses the #398 fitter unchanged - same knots, bounds, robust loss, prior and
regularisation, same contiguous hold-out station blocks 4-5 and 10-11, same
wall-selection rule - and swaps only the point cloud: the COLMAP SFM points
become the registered MapAnything point maps.

Two arms are fitted exactly as #398 fitted them:

* ``fitted_scale`` - per-station uniform cross-section scale + centre with the
  measured waist/upper ratio preserved (the #398 candidate-producing arm);
* ``sliced_scale``  - per-station lateral slices, smoothed, as the independent
  second arm.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python fit_loft_ma.py
"""

from __future__ import annotations

import ma_common  # isort: skip - sets sys.path for the #398 modules

import alignment_common as common
import fit_loft as fitter
import numpy as np

#: Uniform cross-section ladder tested for the widest G4-passing candidate, the
#: same construction #398 used after its per-station fits broke the dihedral.
UNIFORM_SCALE_LADDER = tuple(round(1.0 + 0.05 * step, 2) for step in range(7))


def mapanything_points(bundle: dict, registration: dict) -> np.ndarray:
    scale = registration["scale"]
    rotation = registration["rotation"]
    translation = registration["translation"]
    clouds = []
    for frame in range(len(bundle["frame_names"])):
        points = bundle["pts3d"][frame].astype(np.float64)
        mask = bundle["mask"][frame]
        depth = bundle["depth_z"][frame][..., 0]
        valid = mask & np.isfinite(points).all(axis=2) & (depth > 0.0)
        room = scale * (points.reshape(-1, 3) @ rotation.T) + translation
        clouds.append(room[valid.reshape(-1)])
    return np.concatenate(clouds)


def fit_uniform_scale(observations: dict, mask: np.ndarray, spec: dict) -> dict:
    """Single global cross-section scale, centre locked - the #398 candidate family."""
    from scipy.optimize import least_squares

    path = common.path_geometry(spec)

    def parameters(scale: float) -> dict:
        return {
            "centre": np.zeros(len(path["arc"])),
            "waist": path["waist"] * scale,
            "upper": np.minimum(path["upper"] * scale, path["waist"] * scale - 0.15),
        }

    def residual(vector: np.ndarray) -> np.ndarray:
        profile = fitter.profile_residual(
            parameters(float(vector[0])), observations, spec
        )
        return np.concatenate(
            [profile[mask], np.array([fitter.PRIOR_WEIGHT * (float(vector[0]) - 1.0)])]
        )

    result = least_squares(
        residual,
        np.array([1.15]),
        bounds=(np.array([0.85]), np.array([1.45])),
        loss="soft_l1",
        f_scale=fitter.ROBUST_SCALE_M,
        max_nfev=200,
    )
    scale = float(result.x[0])
    values = parameters(scale)
    values["scale"] = np.full(len(path["arc"]), scale)
    return values


def main() -> int:
    with np.load(ma_common.POINT_MAPS, allow_pickle=False) as bundle:
        payload = {key: bundle[key] for key in bundle.files}
    registration = ma_common.point_map_registration(payload)
    points = mapanything_points(payload, registration)
    base_spec = common.read_json(common.BASE_SPEC)
    observations = common.local_coordinates(points, base_spec)
    selection, ratio = fitter.select_wall(observations, base_spec)
    held = common.held_out_stations(len(base_spec["stations"]))[observations["segment"]]
    tight = selection & (ratio >= 0.85) & (ratio <= 1.15)
    print(
        f"points {len(points)} wall {int(selection.sum())} "
        f"(held out {int((selection & held).sum())}, tight {int(tight.sum())})"
    )

    arms = {}
    parameters = {
        "fitted_scale": fitter.fit_scale(observations, selection & ~held, base_spec),
        "sliced_scale": fitter.sliced_scale(observations, selection & ~held, base_spec),
        "uniform_scale": fit_uniform_scale(observations, selection & ~held, base_spec),
    }
    for name, values in parameters.items():
        arms[name] = fitter.summarise(
            name, values, observations, selection, held, base_spec, tight
        )
        common.write_json(
            ma_common.PROVENANCE / f"spec_{name}.json",
            fitter.apply_parameters(base_spec, values),
        )

    payload_out = {
        "schema_version": 1,
        "issue": 404,
        "status": "ring-sweep loft fitted to the MapAnything points",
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
        "fitter": {
            "module": "godot_walk/evidence/2026-12-11-mesh-colmap-alignment/scripts/fit_loft.py",
            "knots_width": fitter.WIDTH_KNOTS.tolist(),
            "knots_centre": fitter.CENTRE_KNOTS.tolist(),
            "robust_scale_m": fitter.ROBUST_SCALE_M,
            "prior_weight": fitter.PRIOR_WEIGHT,
            "smooth_weight": fitter.SMOOTH_WEIGHT,
        },
        "arms": arms,
        "uniform_scale_ladder": list(UNIFORM_SCALE_LADDER),
        "operator_approved": False,
    }
    ma_common.write_json(ma_common.PROVENANCE / "fit_loft.json", payload_out)
    for name, arm in arms.items():
        held_record = arm["residual"].get("held_out", {})
        print(
            f"ARM {name}: held_out median|r|={held_record.get('median_abs_m')} m "
            f"p95={held_record.get('p95_abs_m')} m"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
