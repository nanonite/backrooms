#!/usr/bin/env python3
"""#400 experiment 0: do the fusion scorer controls detect a known depth error?

Builds the controls the #398 adversarial review asks for before any more
geometry work:

(a) identity in image coordinates;
(b) a real-texture plane at the #397 incidence, density, filter and mask;
(c) the same plane displaced along its normal by 0.02/0.05/0.10/0.20 m with the
    cameras fixed;
(d) a spatial-block-shuffle null on the real sandstone texture.

Same-view recovery is the bake/read identity arm.  Separated-view transfer is
the source camera's bake rendered from the other camera and scored against that
camera's true view.  The decision output answers one question: can this
instrument see a 0.05 m displacement at the baselines its prior G7 runs used?

Run:
    ~/anaconda3/envs/nerfstudio/bin/python plane_controls.py
"""

from __future__ import annotations

import numpy as np
import plane_scene as scene
import scorer_common as common

IMAGE_SIZE = (768, 576)
INCIDENCE_DEGREES = 25.0
PLANE_WIDTH_M = 7.5
PLANE_HEIGHT_M = 6.0
#: A 2 mm displacement is the smallest step used in the sensitivity ladder.
FINE_STEPS_M = (0.0, 0.01, 0.02, 0.03, 0.05, 0.075, 0.10, 0.15, 0.20)
DENSITY_SWEEP = (66.171, 132.342, 264.684)
#: The measured #397 wall source density implies Z ~ 6.9 m; test 5 and 9 too.
DEPTH_SWEEP = (5.0, 7.0, 9.0)


def build_scene() -> tuple[scene.Plane, dict, dict[str, scene.Camera]]:
    texture, meta = common.load_rock_texture(common.SOURCE_PX_PER_M)
    plane = scene.oblique_plane(
        texture,
        common.PLANE_DEPTH_M,
        common.SOURCE_PX_PER_M,
        INCIDENCE_DEGREES,
        PLANE_WIDTH_M,
        PLANE_HEIGHT_M,
    )
    cameras = {
        "A": scene.camera_looking_forward(
            (-0.5 * max(common.BASELINES_M), 0.0, 0.0),
            common.FOCAL_PX,
            *IMAGE_SIZE,
        ),
        "B": scene.camera_looking_forward(
            (0.5 * max(common.BASELINES_M), 0.0, 0.0),
            common.FOCAL_PX,
            *IMAGE_SIZE,
        ),
    }
    return plane, meta, cameras


def baseline_cameras(
    centre_a: np.ndarray, baseline_m: float
) -> dict[str, scene.Camera]:
    shift = np.array([baseline_m, 0.0, 0.0])
    return {
        "A": scene.camera_looking_forward(
            centre_a - shift / 2.0, common.FOCAL_PX, *IMAGE_SIZE
        ),
        "B": scene.camera_looking_forward(
            centre_a + shift / 2.0, common.FOCAL_PX, *IMAGE_SIZE
        ),
    }


def render_pair(
    plane: scene.Plane, cameras: dict[str, scene.Camera]
) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    return {name: scene.render_plane(camera, plane) for name, camera in cameras.items()}


def transfer(
    source_name: str,
    target_name: str,
    plane: scene.Plane,
    views: dict[str, tuple[np.ndarray, np.ndarray]],
    cameras: dict[str, scene.Camera],
) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    atlas, coverage = scene.bake_plane(
        cameras[source_name], views[source_name][0], plane
    )
    return {
        source_name: scene.render_atlas(cameras[source_name], plane, atlas, coverage),
        target_name: scene.render_atlas(cameras[target_name], plane, atlas, coverage),
        "_atlas": (atlas, coverage),
    }


def common_mask(coverage: list[np.ndarray], radius: int = 3) -> np.ndarray:
    mask = coverage[0].copy()
    for entry in coverage[1:]:
        mask &= entry
    return common.erode(mask, radius)


def score_displacements(
    plane: scene.Plane,
    cameras: dict[str, scene.Camera],
    distances: tuple[float, ...],
) -> dict:
    truth = render_pair(plane, cameras)
    runs = {}
    for distance in distances:
        displaced = plane.displaced(distance)
        directions = {}
        for source, target in (("A", "B"), ("B", "A")):
            result = transfer(source, target, displaced, truth, cameras)
            directions[f"{source}_to_{target}"] = {
                key: result[key] for key in (source, target)
            }
        runs[distance] = directions

    same_coverage = []
    cross_coverage = {"A_to_B": [], "B_to_A": []}
    for distance, directions in runs.items():
        for direction, result in directions.items():
            source, target = direction.split("_to_")
            same_coverage.append(result[source][1] & truth[source][1])
            cross_coverage[direction].append(result[target][1] & truth[target][1])
    same_mask = common_mask(same_coverage)
    cross_masks = {
        direction: common_mask(masks) for direction, masks in cross_coverage.items()
    }
    records = {}
    for distance, directions in runs.items():
        entry = {}
        for direction, result in directions.items():
            source, target = direction.split("_to_")
            same = common.masked_hf_metrics(
                truth[source][0], result[source][0], same_mask
            )
            cross = common.masked_hf_metrics(
                truth[target][0], result[target][0], cross_masks[direction]
            )
            entry[direction] = {"same_view": same, "cross_view": cross}
        records[str(distance)] = entry
    return {
        "records": records,
        "masks": {
            "same_view_pixels": int(same_mask.sum()),
            "cross_view_pixels": {
                direction: int(mask.sum()) for direction, mask in cross_masks.items()
            },
        },
        "truth": truth,
        "runs": runs,
        "same_mask": same_mask,
        "cross_masks": cross_masks,
    }


def identity_control(plane: scene.Plane, cameras: dict[str, scene.Camera]) -> dict:
    view, coverage = scene.render_plane(cameras["A"], plane)
    mask = common.erode(coverage, 3)
    exact = common.masked_hf_metrics(view, view, mask)
    grid_x, grid_y = cameras["A"].pixels()
    resampled = scene.sample_bilinear(view, grid_x, grid_y)
    bilinear = common.masked_hf_metrics(view, resampled, mask)
    repeat, repeat_coverage = scene.render_plane(cameras["A"], plane)
    repeated = common.masked_hf_metrics(
        view, repeat, common.erode(coverage & repeat_coverage, 3)
    )
    return {
        "pixels": int(mask.sum()),
        "exact_copy": exact,
        "integer_bilinear_resample": bilinear,
        "repeated_render": repeated,
    }


def null_control(reference: np.ndarray, mask: np.ndarray, block_px: int) -> dict:
    rng = common.deterministic_rng(common.NULL_SEED + block_px)
    values = []
    energies = []
    for _ in range(common.NULL_SHUFFLES):
        shuffled = scene.block_shuffle(reference, block_px, rng)
        metrics = common.masked_hf_metrics(reference, shuffled, mask)
        values.append(metrics["hf_explained_fraction"])
        energies.append(metrics["hf_energy_ratio"])
    array = np.array(values)
    return {
        "block_px": block_px,
        "shuffles": common.NULL_SHUFFLES,
        "explained": {
            "median": round(float(np.median(array)), 6),
            "p95": round(float(np.quantile(array, 0.95)), 6),
            "max": round(float(np.max(array)), 6),
        },
        "energy_ratio": {
            "median": round(float(np.median(energies)), 6),
            "p95": round(float(np.quantile(energies, 0.95)), 6),
        },
    }


def density_sweep(plane: scene.Plane, cameras: dict[str, scene.Camera]) -> dict:
    views = render_pair(plane, cameras)
    records = {}
    for density in DENSITY_SWEEP:
        candidate = scene.Plane(
            centre=plane.centre.copy(),
            normal=plane.normal.copy(),
            tangent=plane.tangent.copy(),
            bitangent=plane.bitangent.copy(),
            width_m=plane.width_m,
            height_m=plane.height_m,
            texture=plane.texture,
            px_per_m=density,
        )
        entry = {"atlas_px": list(candidate.atlas_shape())}
        for distance in (0.0, 0.05):
            result = transfer("A", "B", candidate.displaced(distance), views, cameras)
            mask = common.erode(views["B"][1] & result["B"][1], 3)
            entry[str(distance)] = common.masked_hf_metrics(
                views["B"][0], result["B"][0], mask
            )
        records[str(density)] = entry
    return records


def depth_sweep(texture: np.ndarray, baseline_m: float = 1.0) -> dict:
    records = {}
    for depth in DEPTH_SWEEP:
        plane = scene.oblique_plane(
            texture,
            depth,
            common.SOURCE_PX_PER_M,
            INCIDENCE_DEGREES,
            PLANE_WIDTH_M,
            PLANE_HEIGHT_M,
        )
        cameras = baseline_cameras(np.array([0.0, 0.0, 0.0]), baseline_m)
        views = render_pair(plane, cameras)
        entry = {}
        for distance in (0.0, 0.05):
            result = transfer("A", "B", plane.displaced(distance), views, cameras)
            mask = common.erode(views["B"][1] & result["B"][1], 3)
            entry[str(distance)] = common.masked_hf_metrics(
                views["B"][0], result["B"][0], mask
            )
        entry["drop_0_to_0p05"] = round(
            entry["0.0"]["hf_explained_fraction"]
            - entry["0.05"]["hf_explained_fraction"],
            6,
        )
        records[str(depth)] = entry
    return records


def detection_summary(sweep: dict, nulls: dict) -> dict:
    null_entries = [entry for baseline in nulls.values() for entry in baseline.values()]
    null_p95 = max(entry["explained"]["p95"] for entry in null_entries)
    null_median = float(
        np.median([entry["explained"]["median"] for entry in null_entries])
    )
    noise = max(null_p95 - null_median, 1e-6)
    summary = {}
    for baseline, block in sweep.items():
        table = block["records"]
        values = {
            float(distance): float(
                np.mean(
                    [
                        table[distance][direction]["cross_view"][
                            "hf_explained_fraction"
                        ]
                        for direction in table[distance]
                    ]
                )
            )
            for distance in table
        }
        same_values = {
            float(distance): float(
                np.mean(
                    [
                        table[distance][direction]["same_view"]["hf_explained_fraction"]
                        for direction in table[distance]
                    ]
                )
            )
            for distance in table
        }
        zero = values[0.0]
        five = values[0.05]
        drop = zero - five
        summary[baseline] = {
            "cross_view_explained_by_displacement": {
                f"{distance:.2f}": round(value, 6)
                for distance, value in sorted(values.items())
            },
            "same_view_explained_by_displacement": {
                f"{distance:.2f}": round(value, 6)
                for distance, value in sorted(same_values.items())
            },
            "same_view_range": [
                round(min(same_values.values()), 6),
                round(max(same_values.values()), 6),
            ],
            "drop_0_to_0p05": round(drop, 6),
            "null_p95": round(null_p95, 6),
            "detection_margin": round(drop / noise, 4),
            "detects_0p05": bool(drop > 0.0 and drop / noise >= 1.0),
            "monotonic_to_0p10": bool(values[0.0] >= values[0.05] >= values[0.10]),
        }
    return {
        "null_median": round(null_median, 6),
        "null_p95": round(null_p95, 6),
        "null_noise_scale": round(noise, 6),
        "by_baseline": summary,
        "all_realistic_baselines_detect": bool(
            all(summary[base]["detects_0p05"] for base in ("0.5", "1.0"))
            if "0.5" in summary and "1.0" in summary
            else False
        ),
    }


def main() -> int:
    common.ensure_runtime()
    plane, meta, _ = build_scene()
    centre_a = np.array([0.0, 0.0, 0.0])
    sweep = {}
    nulls = {}
    identity = None
    crops = []
    for baseline in common.BASELINES_M:
        cameras = baseline_cameras(centre_a, baseline)
        result = score_displacements(plane, cameras, FINE_STEPS_M)
        sweep[str(baseline)] = {
            "records": result["records"],
            "masks": result["masks"],
        }
        if baseline in (0.25, 0.5, 1.0):
            nulls[str(baseline)] = {
                str(block): null_control(
                    result["truth"]["B"][0], result["cross_masks"]["A_to_B"], block
                )
                for block in common.NULL_BLOCK_PX
            }
        if baseline == 0.5:
            identity = identity_control(plane, cameras)
            for distance in (0.0, 0.05, 0.2):
                entry = result["runs"][distance]["A_to_B"]
                common.save_crop(
                    entry["B"][0],
                    common.CROPS / f"plane_b0p50_d{distance:.2f}_transfer.jpg",
                )
                crops.append(f"plane_b0p50_d{distance:.2f}_transfer.jpg")
    density = density_sweep(plane, baseline_cameras(centre_a, 1.0))
    depths = depth_sweep(plane.texture, baseline_m=1.0)
    summary = detection_summary(sweep, nulls)
    payload = {
        "schema_version": 1,
        "issue": 400,
        "status": "scorer plane controls",
        "source": meta,
        "scene": {
            "image_px": list(IMAGE_SIZE),
            "focal_px": common.FOCAL_PX,
            "plane_depth_m": common.PLANE_DEPTH_M,
            "plane_size_m": [PLANE_WIDTH_M, PLANE_HEIGHT_M],
            "incidence_degrees": INCIDENCE_DEGREES,
            "atlas_px_per_m": common.SOURCE_PX_PER_M,
            "baselines_m": list(common.BASELINES_M),
            "displacements_m": list(FINE_STEPS_M),
            "filter": "Gaussian sigma 1.0 high-pass (ladder_common)",
        },
        "identity": identity,
        "null": nulls,
        "density_sweep": density,
        "depth_sweep": depths,
        "sweep": sweep,
        "decision": summary,
        "crops": crops,
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "plane_controls.json", payload)
    print(
        "PLANE_CONTROLS_OK "
        f"identity={payload['identity']['exact_copy']['hf_explained_fraction']} "
        f"null_p95={summary['null_p95']} "
        f"b1.0_d0.05={summary['by_baseline'].get('1.0', {}).get('drop_0_to_0p05')} "
        f"detects={summary['all_realistic_baselines_detect']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
