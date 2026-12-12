#!/usr/bin/env python3
"""Measure the 720p hall source and size the side-split atlas.

Reports the source resolution, the per-surface projected source density, the
camera baselines and the mesh-to-point distance, then applies the #397 rule:
each atlas is scaled so its covered-face median output density equals the
measured source median.  This is the G5 input; the mask is measured later by
the bake.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python measure_scene.py
"""

from __future__ import annotations

import itertools

import fusion_match as match
import numpy as np
import planar_common as common

WALL_REFERENCE_PX = (4608, 512)
SURFACE_REFERENCE_PX = (2048, 448)
SWEEP_TARGETS = (40.0, 60.0, 80.0, 100.0, 120.0, 140.0)


def surface_summary(
    triangles,
    candidates,
) -> dict[str, np.ndarray]:
    return match._summarise_candidates(triangles, candidates)


def surface_plan(name: str, triangles, summary: dict, reference_px):
    covered = summary["source_px_per_m"] > 0.0
    source_median = float(np.median(summary["source_px_per_m"][covered]))
    choice = match.choose_sheet_px(triangles, reference_px, source_median, covered)
    sweep = []
    for target in SWEEP_TARGETS:
        candidate = match.choose_sheet_px(triangles, reference_px, target, covered)
        output = match.output_density(triangles, tuple(candidate["chosen_px"]))
        classes = match.classify_faces(summary, output)
        receipt = match.density_receipt(triangles, summary, output, classes)
        sweep.append(
            {
                "target_px_per_m": target,
                "chosen_px": candidate["chosen_px"],
                "achieved_median_px_per_m": candidate["achieved_median_px_per_m"],
                "sampled_area_fraction": round(
                    receipt["sampled"]["area_m2"] / float(summary["areas"].sum()), 4
                ),
                "masked_reasons": receipt["masked"]["reasons"],
            }
        )
    return {
        "surface": name,
        "reference_px": list(reference_px),
        "covered_faces": int(covered.sum()),
        "source_median_px_per_m": round(source_median, 3),
        "choice": choice,
        "sweep": sweep,
    }


def mesh_point_report(cameras) -> dict:
    measurement_points = common.measurement_points(stride=4)
    godot = measurement_points["points"]
    # The VGGT depth reaches far background; keep the hall population: within
    # 6.5 m of the measured path in plan and 0..5 m high.
    measurement = common.read_json(common.MEASUREMENT)
    stations = np.array(
        [
            [camera["centre_metres"][0], camera["centre_metres"][2]]
            for camera in measurement["cameras"]
        ]
    )
    plan = godot[:, [0, 2]]
    best_distance = np.full(len(plan), np.inf)
    for start, end in itertools.pairwise(stations):
        edge = end - start
        ratio = np.clip(
            ((plan - start) @ edge) / max(float(edge @ edge), 1e-9), 0.0, 1.0
        )
        distance = np.linalg.norm(plan - (start + ratio[:, None] * edge), axis=1)
        best_distance = np.minimum(best_distance, distance)
    keep = (
        (best_distance <= 6.5)
        & (godot[:, 1] >= -0.5)
        & (godot[:, 1] <= 5.0)
        & (plan[:, 0] >= stations[:, 0].min() - 1.0)
        & (plan[:, 0] <= stations[:, 0].max() + 1.0)
        & (plan[:, 1] >= stations[:, 1].min() - 1.0)
        & (plan[:, 1] <= stations[:, 1].max() + 1.0)
    )
    hall = godot[keep]
    order = np.linspace(0, len(hall) - 1, min(40_000, len(hall))).astype(int)
    sample = hall[order]
    triangles = common.surface_assets()["all"]
    distances = common.point_to_mesh_distances(sample, triangles)
    return {
        "points_total": len(godot),
        "points_in_hall_envelope": len(hall),
        "points_sampled": len(sample),
        "point_to_mesh_metres": {
            "median": round(float(np.median(distances)), 4),
            "p25": round(float(np.percentile(distances, 25)), 4),
            "p75": round(float(np.percentile(distances, 75)), 4),
            "p95": round(float(np.percentile(distances, 95)), 4),
            "max": round(float(np.max(distances)), 4),
        },
        "camera_height_above_mesh_floor_m": {
            "min": round(float(min(c.centre_world[1] for c in cameras)), 3),
            "median": round(float(np.median([c.centre_world[1] for c in cameras])), 3),
            "max": round(float(max(c.centre_world[1] for c in cameras)), 3),
        },
        "plan_sample_extent_m": {
            "x": [
                round(float(plan[keep, 0].min()), 2),
                round(float(plan[keep, 0].max()), 2),
            ],
            "z": [
                round(float(plan[keep, 1].min()), 2),
                round(float(plan[keep, 1].max()), 2),
            ],
        },
        "envelope": "within 6.5 m of the measured path in plan and 0-5 m high",
        "note": (
            "points are the #383 measurement's own unprojection (shipped VGGT "
            "convention, #401); each frame's vertical is placed with its own "
            "camera-to-floor drop so the flat mesh floor is the reference"
        ),
    }


def main() -> int:
    match.ensure_runtime()
    cameras = common.load_cameras()
    assets = common.surface_assets()
    depths = common.depths(cameras, assets["all"])

    original = match.projection.MAX_VIEWS
    match.projection.MAX_VIEWS = 64
    try:
        wall_candidates = match.projection.triangle_candidates(
            assets["wall"], cameras, depths
        )
        floor_candidates = match.projection.triangle_candidates(
            assets["floor"], cameras, depths
        )
        ceiling_candidates = match.projection.triangle_candidates(
            assets["ceiling"], cameras, depths
        )
    finally:
        match.projection.MAX_VIEWS = original

    wall_summary = surface_summary(assets["wall"], wall_candidates)
    floor_summary = surface_summary(assets["floor"], floor_candidates)
    ceiling_summary = surface_summary(assets["ceiling"], ceiling_candidates)

    wall_plan = surface_plan("wall", assets["wall"], wall_summary, WALL_REFERENCE_PX)
    floor_plan = surface_plan(
        "floor", assets["floor"], floor_summary, SURFACE_REFERENCE_PX
    )
    ceiling_plan = surface_plan(
        "ceiling", assets["ceiling"], ceiling_summary, SURFACE_REFERENCE_PX
    )

    centres = np.array([camera.centre_world for camera in cameras])
    plan = centres[:, [0, 2]]
    steps = np.linalg.norm(np.diff(plan, axis=0), axis=1)
    pairwise = np.linalg.norm(plan[:, None, :] - plan[None, :, :], axis=-1)
    np.fill_diagonal(pairwise, np.inf)
    nearest = pairwise.min(axis=1)

    payload = {
        "schema_version": 1,
        "issue": 402,
        "status": "source measured and atlas sized before any gain is read",
        "source": {
            "source_id": "video-ccf9722164a0bdc8",
            "clip": "GoPro Awards_ Haunting FPV Drone Flight Through Abandoned Building.mp4",
            "width": 1280,
            "height": 720,
            "resolution_label": "720p",
            "frames": 20,
            "frame_indices": [3045 + round(i * (3219 - 3045) / 19) for i in range(20)],
            "vggt_reprojection_error_px": common.read_json(common.MEASUREMENT)[
                "reprojection_error_px"
            ],
        },
        "cameras": {
            "count": len(cameras),
            "focal_px": round(float(np.median([c.focal_px for c in cameras])), 3),
            "focal_px_min": round(float(min(c.focal_px for c in cameras)), 3),
            "focal_px_max": round(float(max(c.focal_px for c in cameras)), 3),
            "focal_px_range_fraction": round(
                float(
                    (
                        max(c.focal_px for c in cameras)
                        - min(c.focal_px for c in cameras)
                    )
                    / np.median([c.focal_px for c in cameras])
                ),
                4,
            ),
            "principal_point": [640.0, 360.0],
            "nearest_neighbour_baseline_m": {
                "median": round(float(np.median(nearest)), 3),
                "p25": round(float(np.percentile(nearest, 25)), 3),
                "p75": round(float(np.percentile(nearest, 75)), 3),
                "min": round(float(nearest.min()), 3),
                "max": round(float(nearest.max()), 3),
            },
            "consecutive_baseline_m": {
                "median": round(float(np.median(steps)), 3),
                "min": round(float(steps.min()), 3),
                "max": round(float(steps.max()), 3),
            },
        },
        "surfaces": {
            "wall": wall_plan,
            "floor": floor_plan,
            "ceiling": ceiling_plan,
        },
        "chosen_sheets_px": {
            "wall": wall_plan["choice"]["chosen_px"],
            "floor": floor_plan["choice"]["chosen_px"],
            "ceiling": ceiling_plan["choice"]["chosen_px"],
        },
        "mesh_vs_points": mesh_point_report(cameras),
        "operator_approved": False,
    }
    match.write_json(common.PROVENANCE / "atlas_resolution.json", payload)
    print(
        "PLANAR_ATLAS_OK "
        f"wall={payload['chosen_sheets_px']['wall']} "
        f"({wall_plan['source_median_px_per_m']} src px/m) "
        f"floor={payload['chosen_sheets_px']['floor']} "
        f"({floor_plan['source_median_px_per_m']}) "
        f"ceiling={payload['chosen_sheets_px']['ceiling']} "
        f"({ceiling_plan['source_median_px_per_m']}) "
        f"nearest_baseline={payload['cameras']['nearest_neighbour_baseline_m']['median']} m"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
