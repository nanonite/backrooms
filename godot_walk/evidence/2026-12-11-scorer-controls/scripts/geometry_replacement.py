#!/usr/bin/env python3
"""#400 replacement for the 0.417 m plan statistic.

The old number was a median nearest-wall distance in plan over every COLMAP
point inside the mesh z range.  This script replaces it with four measurements
on a fixed, withheld wall label set:

* signed normal bias against the same-side candidate wall (median, median
  absolute, p95 absolute), with the old statistic reproduced once for context;
* the floor scored as its own population (or reported unsupported);
* first-hit cross-view transfer: cast from an observed pixel, take the first
  mesh hit, reproject into another camera and compare with that camera's
  observation, success within 1 and 3 px over *all* reserved trials;
* counts in fixed side, station, elevation and triangulation-angle bins,
  including empty bins and rejected tracks.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python geometry_replacement.py
"""

from __future__ import annotations

import itertools

import geometry_common as geometry
import numpy as np
import scorer_common as common
import trimesh

DEPTH_ORDER_TOLERANCE_M = 0.5
#: A floor population smaller than this is reported, not scored.
MIN_FLOOR_LABELS = 10
#: Longest observation list per point kept for transfer; all pairs are used.
MAX_TRACK_OBSERVATIONS = 24


def rejected_population(points: np.ndarray, labels: dict) -> dict:
    reasons = {
        "outside_arc": int((~labels["inside_arc"]).sum()),
        "inside_arc": int(labels["inside_arc"].sum()),
        "too_close_to_path": int(
            (labels["inside_arc"] & (labels["radius"] <= geometry.RADIUS_MIN_M)).sum()
        ),
        "beyond_radius": int(
            (labels["inside_arc"] & (labels["radius"] >= geometry.RADIUS_MAX_M)).sum()
        ),
        "weak_radial_normal": int(
            (
                labels["inside_arc"]
                & (labels["radius"] > geometry.RADIUS_MIN_M)
                & (labels["radius"] < geometry.RADIUS_MAX_M)
                & (labels["radial_dot"] < geometry.WALL_NORMAL_DOT)
            ).sum()
        ),
        "low_triangulation": int(
            (
                labels["inside_arc"]
                & (labels["radius"] > geometry.RADIUS_MIN_M)
                & (labels["radius"] < geometry.RADIUS_MAX_M)
                & (labels["radial_dot"] >= geometry.WALL_NORMAL_DOT)
                & (labels["triangulation_deg"] < geometry.MIN_TRIANGULATION_DEG)
            ).sum()
        ),
    }
    return {
        "points": len(points),
        "wall_labels": int(labels["wall"].sum()),
        "wall_reserved": int((labels["wall"] & labels["reserved"]).sum()),
        "floor_labels": int(labels["floor"].sum()),
        "floor_reserved": int((labels["floor"] & labels["reserved"]).sum()),
        "rejection_reasons": reasons,
    }


def legacy_statistic(points: np.ndarray, mesh: dict) -> dict:
    """Reproduce #397's 0.417 m exactly, in its own 1.6 m-shifted frame."""
    shifted = points.copy()
    shifted[:, 1] -= common.read_json(geometry.BRIDGE)["eye_height_m"]
    full = mesh["vertices"][mesh["faces"]]
    z_min, z_max = float(full[:, :, 2].min()), float(full[:, :, 2].max())
    inside = (shifted[:, 2] > z_min) & (shifted[:, 2] < z_max)
    wall_mesh = trimesh.Trimesh(
        vertices=mesh["vertices"], faces=mesh["wall_faces"], process=False
    )
    closest, _, _ = trimesh.proximity.closest_point(wall_mesh, shifted[inside])
    plan = np.linalg.norm(shifted[inside][:, [0, 2]] - closest[:, [0, 2]], axis=1)
    return {
        "population": int(inside.sum()),
        "points_total": len(points),
        "median_m": round(float(np.median(plan)), 4),
        "p25_m": round(float(np.quantile(plan, 0.25)), 4),
        "p75_m": round(float(np.quantile(plan, 0.75)), 4),
        "p95_m": round(float(np.quantile(plan, 0.95)), 4),
        "note": "deprecated #397 nearest-wall plan distance, reproduced once",
    }


def summarise(values: np.ndarray) -> dict:
    finite = values[np.isfinite(values)]
    if len(finite) == 0:
        return {"points": 0}
    absolute = np.abs(finite)
    return {
        "points": len(finite),
        "median_signed_m": round(float(np.median(finite)), 4),
        "median_abs_m": round(float(np.median(absolute)), 4),
        "p25_m": round(float(np.quantile(finite, 0.25)), 4),
        "p75_m": round(float(np.quantile(finite, 0.75)), 4),
        "p95_abs_m": round(float(np.quantile(absolute, 0.95)), 4),
        "max_abs_m": round(float(absolute.max()), 4),
    }


def _bin_name(edges: tuple[float, ...], index: int) -> str:
    return f"{edges[index]:g}_{edges[index + 1]:g}"


def binned_bias(values: np.ndarray, labels: dict, mask: np.ndarray) -> dict:
    output = {
        "side": {},
        "station": {},
        "elevation": {},
        "triangulation": {},
    }
    for side in geometry.SIDE_BINS:
        output["side"][side] = summarise(values[mask & (labels["side"] == side)])
    edge_sets = (
        ("station", geometry.STATION_BINS, "station"),
        ("elevation", geometry.ELEVATION_BINS, "elevation"),
        ("triangulation", geometry.TRIANGULATION_BINS, "triangulation_deg"),
    )
    for label, edges, key in edge_sets:
        for index in range(len(edges) - 1):
            name = _bin_name(edges, index)
            selected = (
                mask & (labels[key] >= edges[index]) & (labels[key] < edges[index + 1])
            )
            output[label][name] = summarise(values[selected])
    return output


def floor_bias(points: np.ndarray, labels: dict, mesh: dict) -> dict:
    mask = labels["floor"] & labels["reserved"]
    if int(mask.sum()) < MIN_FLOOR_LABELS:
        return {
            "supported": False,
            "points": int(mask.sum()),
            "reason": (
                "the sparse solve has too few floor labels; floor is reported "
                "separately and is not scored"
            ),
        }
    floor_faces = mesh["faces"][mesh["surface_of_face"] == "floor"]
    floor_mesh = trimesh.Trimesh(
        vertices=mesh["vertices"], faces=floor_faces, process=False
    )
    _, distance, _ = trimesh.proximity.closest_point(floor_mesh, points[mask])
    return {
        "supported": True,
        "points": int(mask.sum()),
        "median_abs_m": round(float(np.median(distance)), 4),
        "p95_abs_m": round(float(np.quantile(distance, 0.95)), 4),
        "note": "unsigned distance to the nearest candidate floor triangle",
    }


def observation_trials(
    rec,
    labels: dict,
    bridge: dict,
    point_index: dict[int, int],
    path: dict[str, np.ndarray],
    points: np.ndarray,
) -> list[dict]:
    cameras = {camera["name"]: camera for camera in bridge["cameras"]}
    station = {name: float(value) for name, value in zip(path["names"], path["arc"])}
    trials = []
    for point_id, point in rec.points3D.items():
        position = point_index[point_id]
        if not (labels["wall"][position] and labels["reserved"][position]):
            continue
        elements = point.track.elements
        if not 2 <= len(elements) <= MAX_TRACK_OBSERVATIONS:
            continue
        ordered = sorted(
            elements,
            key=lambda element: station[rec.images[element.image_id].name],
        )
        for first, second in itertools.pairwise(ordered):
            for source, target in ((first, second), (second, first)):
                source_image = rec.images[source.image_id]
                target_image = rec.images[target.image_id]
                if source_image.name not in cameras or target_image.name not in cameras:
                    continue
                trials.append(
                    {
                        "point_id": point_id,
                        "xyz": points[position],
                        "source_image": source_image,
                        "target_image": target_image,
                        "source_index": source.point2D_idx,
                        "target_index": target.point2D_idx,
                        "source_camera": geometry.camera_bridge(
                            cameras[source_image.name]
                        ),
                        "target_camera": geometry.camera_bridge(
                            cameras[target_image.name]
                        ),
                        "source_model": rec.cameras[source_image.camera_id],
                        "target_model": rec.cameras[target_image.camera_id],
                        "baseline_m": abs(
                            station[source_image.name] - station[target_image.name]
                        ),
                    }
                )
    return trials


def trial_geometry(trials: list[dict], undistorted: bool, mesh: dict) -> dict:
    origins = np.zeros((len(trials), 3))
    directions = np.zeros((len(trials), 3))
    target_pixels = np.zeros((len(trials), 2))
    for index, trial in enumerate(trials):
        observed_source = np.array(
            trial["source_image"].points2D[trial["source_index"]].xy
        )
        observed_target = np.array(
            trial["target_image"].points2D[trial["target_index"]].xy
        )
        if undistorted:
            source_normalized = np.asarray(
                trial["source_model"].cam_from_img(observed_source)
            )
            target_normalized = np.asarray(
                trial["target_model"].cam_from_img(observed_target)
            )
            target_pixels[index] = np.array(
                [
                    trial["target_camera"]["focal"] * target_normalized[0]
                    + trial["target_camera"]["width"] / 2.0,
                    trial["target_camera"]["focal"] * target_normalized[1]
                    + trial["target_camera"]["height"] / 2.0,
                ]
            )
        else:
            source_camera = trial["source_camera"]
            source_normalized = np.array(
                [
                    (observed_source[0] - source_camera["width"] / 2.0)
                    / source_camera["focal"],
                    (observed_source[1] - source_camera["height"] / 2.0)
                    / source_camera["focal"],
                ]
            )
            target_pixels[index] = observed_target
        origins[index] = trial["source_camera"]["centre"]
        directions[index] = geometry.ray_direction(
            trial["source_camera"], source_normalized
        )
    distance, face = geometry.cast_rays(origins, directions, mesh)
    return {
        "origins": origins,
        "directions": directions,
        "distance": distance,
        "face": face,
        "target_pixels": target_pixels,
    }


def transfer_results(trials: list[dict], cast: dict, mesh: dict) -> dict:
    hit = cast["face"] >= 0
    hit_point = cast["origins"] + cast["distance"][:, None] * cast["directions"]
    errors = np.full(len(trials), np.nan)
    for index, trial in enumerate(trials):
        if not hit[index]:
            continue
        pixels, depth = geometry.project_bridge(
            trial["target_camera"], hit_point[index : index + 1]
        )
        if depth[0] > 0.05:
            errors[index] = float(
                np.linalg.norm(pixels[0] - cast["target_pixels"][index])
            )
    surface = np.where(
        hit, mesh["surface_of_face"][np.maximum(cast["face"], 0)], "none"
    )
    return {
        "hit": hit,
        "surface": surface,
        "errors": errors,
        "hit_point": hit_point,
        "face": cast["face"],
    }


def transfer_flags(
    trials: list[dict],
    results: dict,
    labels: dict,
    frame: dict,
    global_to_wall: np.ndarray,
    point_index: dict[int, int],
) -> dict:
    count = len(trials)
    positions = np.array([point_index[trial["point_id"]] for trial in trials])
    expected_side = np.array([labels["side"][position] for position in positions])
    wall_hit = np.isin(results["surface"], ("lower", "upper"))
    wrong_side = np.zeros(count, dtype=bool)
    for index, trial in enumerate(trials):
        if not results["hit"][index] or not wall_hit[index]:
            continue
        wall_position = int(global_to_wall[int(results["face"][index])])
        if wall_position >= 0:
            wrong_side[index] = frame["side"][wall_position] != expected_side[index]
    surface_mismatch = results["hit"] & ~wall_hit
    depth_fail = np.zeros(count, dtype=bool)
    for index, trial in enumerate(trials):
        if not results["hit"][index]:
            continue
        _, hit_depth = geometry.project_bridge(
            trial["target_camera"], results["hit_point"][index : index + 1]
        )
        _, point_depth = geometry.project_bridge(
            trial["target_camera"], trial["xyz"][None, :]
        )
        depth_fail[index] = (
            abs(float(hit_depth[0]) - float(point_depth[0])) > DEPTH_ORDER_TOLERANCE_M
        )
    return {
        "positions": positions,
        "wrong_side": wrong_side,
        "surface_mismatch": surface_mismatch,
        "depth_fail": depth_fail,
        "out_of_view": np.isnan(results["errors"]) & results["hit"],
    }


def bin_transfer(
    trials: list[dict],
    results: dict,
    flags: dict,
    labels: dict,
    mask: np.ndarray,
) -> dict:
    positions = flags["positions"]
    side = np.array([labels["side"][position] for position in positions])
    station = labels["station"][positions]
    elevation = labels["elevation"][positions]
    triangulation = labels["triangulation_deg"][positions]
    within_one = results["errors"] <= 1.0
    within_three = results["errors"] <= 3.0

    def record(selected: np.ndarray) -> dict:
        total = int(selected.sum())
        if total == 0:
            return {"trials": 0}
        finite = selected & np.isfinite(results["errors"])
        return {
            "trials": total,
            "hit": int((selected & results["hit"]).sum()),
            "no_hit": int((selected & ~results["hit"]).sum()),
            "out_of_view": int((selected & flags["out_of_view"]).sum()),
            "wrong_side": int((selected & flags["wrong_side"]).sum()),
            "surface_mismatch": int((selected & flags["surface_mismatch"]).sum()),
            "depth_order_fail": int((selected & flags["depth_fail"]).sum()),
            "within_1px": int((selected & within_one).sum()),
            "within_3px": int((selected & within_three).sum()),
            "within_1px_over_all": round(
                float((selected & within_one).sum()) / total, 6
            ),
            "within_3px_over_all": round(
                float((selected & within_three).sum()) / total, 6
            ),
            "median_error_px": round(float(np.median(results["errors"][finite])), 4)
            if finite.any()
            else None,
            "p95_error_px": round(
                float(np.quantile(results["errors"][finite], 0.95)), 4
            )
            if finite.any()
            else None,
        }

    output = {
        "all": record(mask),
        "side": {},
        "station": {},
        "elevation": {},
        "triangulation": {},
    }
    for value in geometry.SIDE_BINS:
        output["side"][value] = record(mask & (side == value))
    for label, edges, values in (
        ("station", geometry.STATION_BINS, station),
        ("elevation", geometry.ELEVATION_BINS, elevation),
        ("triangulation", geometry.TRIANGULATION_BINS, triangulation),
    ):
        for index in range(len(edges) - 1):
            name = _bin_name(edges, index)
            selected = mask & (values >= edges[index]) & (values < edges[index + 1])
            output[label][name] = record(selected)
    return output


def global_to_wall_map(mesh: dict) -> np.ndarray:
    mapping = np.full(len(mesh["faces"]), -1, dtype=np.int64)
    mapping[mesh["wall_global_ids"]] = np.arange(len(mesh["wall_global_ids"]))
    return mapping


def main() -> int:
    common.ensure_runtime()
    rec = geometry.reconstruction()
    sfm = geometry.read_json(geometry.SFM)
    bridge = geometry.read_json(geometry.BRIDGE)
    scale, rotation, _, rms = geometry.similarity()
    points, point_ids = geometry.cloud()
    point_index = {key: index for index, key in enumerate(point_ids)}
    path = geometry.path_arrays(bridge)
    labels = geometry.build_labels(points, point_ids, rec, sfm, rotation, path)
    mesh = geometry.mesh_arrays()
    frame = geometry.wall_face_frame(mesh, path, labels["up"])
    global_to_wall = global_to_wall_map(mesh)

    wall_mask = labels["wall"] & labels["reserved"]
    bias = geometry.signed_wall_bias(points, labels, mesh, frame, wall_mask)
    bias_summary = summarise(bias["signed_m"][wall_mask])
    bias_bins = binned_bias(bias["signed_m"], labels, wall_mask)

    trials = observation_trials(rec, labels, bridge, point_index, path, points)
    baselines = np.array([trial["baseline_m"] for trial in trials])
    transfer = {}
    for label, undistorted in (("undistorted", True), ("raw", False)):
        cast = trial_geometry(trials, undistorted, mesh)
        results = transfer_results(trials, cast, mesh)
        flags = transfer_flags(
            trials, results, labels, frame, global_to_wall, point_index
        )
        transfer[label] = bin_transfer(
            trials,
            results,
            flags,
            labels,
            np.ones(len(trials), dtype=bool),
        )

    payload = {
        "schema_version": 1,
        "issue": 400,
        "status": "fixed withheld wall labels replace the 0.417 m plan statistic",
        "inputs": {
            "sparse_model": str(geometry.SPARSE),
            "mesh": str(geometry.MESH),
            "sfm": str(geometry.SFM),
            "bridge": str(geometry.BRIDGE),
            "colmap_points": len(points),
        },
        "similarity": {
            "scale": round(float(scale), 8),
            "rms_m": round(float(rms), 8),
            "note": "SFM centres -> bridge centres, no eye-height offset",
        },
        "frame": {
            "colmap_up_in_room": [round(float(value), 5) for value in labels["up"]],
            "colmap_up_angle_from_room_y_degrees": round(
                float(np.degrees(np.arccos(np.clip(labels["up"][1], -1.0, 1.0)))),
                3,
            ),
        },
        "labels": {
            "hash": geometry.label_hash(labels, point_ids),
            "fixed_before_scoring": True,
            "population": rejected_population(points, labels),
            "wall_reserved_side_counts": {
                side: int((wall_mask & (labels["side"] == side)).sum())
                for side in geometry.SIDE_BINS
            },
            "floor_reserved": int((labels["floor"] & labels["reserved"]).sum()),
        },
        "legacy_plan_statistic": legacy_statistic(points, mesh),
        "signed_wall_bias": {
            "summary": bias_summary,
            "bins": bias_bins,
        },
        "floor": floor_bias(points, labels, mesh),
        "first_hit_transfer": {
            "trial_rule": (
                "for each reserved wall point, every consecutive pair of its "
                "observations in path order, in both directions; each trial is "
                "one source pixel cast into the mesh and checked against the "
                "target camera's observation"
            ),
            "max_track_observations": MAX_TRACK_OBSERVATIONS,
            "trials": len(trials),
            "baseline_m": {
                "median": round(float(np.median(baselines)), 4)
                if len(baselines)
                else None,
                "p95": round(float(np.quantile(baselines, 0.95)), 4)
                if len(baselines)
                else None,
            },
            "arms": transfer,
        },
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "geometry_replacement.json", payload)
    print(
        "GEOMETRY_REPLACEMENT_OK "
        f"wall_reserved={payload['labels']['population']['wall_reserved']} "
        f"legacy={payload['legacy_plan_statistic']['median_m']} "
        f"bias_median={bias_summary.get('median_signed_m')} "
        f"bias_abs={bias_summary.get('median_abs_m')} "
        f"floor={payload['labels']['floor_reserved']} "
        f"within3={payload['first_hit_transfer']['arms']['undistorted']['all'].get('within_3px_over_all')}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
