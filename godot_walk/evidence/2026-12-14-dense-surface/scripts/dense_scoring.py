#!/usr/bin/env python3
"""The frozen #400/#407 scorer on any candidate triangle surface.

It keeps the #400 label split, label hash, projection rule, signed same-side
wall bias and consecutive-observation first-hit transfer unchanged, and adds
the strict success column plus target z-buffer / foreground flags specified in
the #407 design note.  Geometry rays use Open3D's CPU Embree scene because the
trimesh pyembree wrapper misses hits on dense coplanar grids in this host.
"""

from __future__ import annotations

import dense_common as common  # isort: skip - sets sys.path before score_surface
import numpy as np
import open3d as o3d
import score_surface


def _setup_cache() -> dict:
    rec = common.geometry.reconstruction()
    setup = score_surface.build_labels(rec)
    setup["rec"] = rec
    setup["path"] = setup["path"]
    setup["points"] = setup["points"]
    setup["point_ids"] = setup["point_ids"]
    setup["point_index"] = {key: index for index, key in enumerate(setup["point_ids"])}
    setup["labels"]["index"] = setup["point_index"]
    setup["bridge_cameras"] = {
        camera["name"]: camera for camera in setup["bridge"]["cameras"]
    }
    return setup


def prepare_trials(setup: dict, bundle: dict) -> dict:
    """Freeze the #400 trial list and vectorise its source/target geometry."""
    rec = setup["rec"]
    labels = setup["labels"]
    bridge = setup["bridge"]
    path = setup["path"]
    points = setup["points"]
    point_index = setup["point_index"]
    trials = common.replacement.observation_trials(
        rec, labels, bridge, point_index, path, points
    )
    count = len(trials)
    names = [str(value) for value in bundle["frame_names"]]
    name_index = {name: index for index, name in enumerate(names)}
    origins = np.zeros((count, 3))
    directions = np.zeros((count, 3))
    target_pixels = np.zeros((count, 2))
    xyz = np.zeros((count, 3))
    positions = np.zeros(count, dtype=np.int64)
    source_frames = np.zeros(count, dtype=np.int64)
    target_frames = np.zeros(count, dtype=np.int64)
    target_centre = np.zeros((count, 3))
    target_rotation = np.zeros((count, 3, 3))
    target_focal = np.zeros(count)
    target_width = np.zeros(count)
    target_height = np.zeros(count)
    for index, trial in enumerate(trials):
        source_pixel = np.array(
            trial["source_image"].points2D[trial["source_index"]].xy
        )
        target_pixel = np.array(
            trial["target_image"].points2D[trial["target_index"]].xy
        )
        source_norm = np.asarray(trial["source_model"].cam_from_img(source_pixel))
        target_norm = np.asarray(trial["target_model"].cam_from_img(target_pixel))
        target_camera = trial["target_camera"]
        target_pixels[index] = [
            target_camera["focal"] * target_norm[0] + target_camera["width"] / 2.0,
            target_camera["focal"] * target_norm[1] + target_camera["height"] / 2.0,
        ]
        origins[index] = trial["source_camera"]["centre"]
        directions[index] = common.geometry.ray_direction(
            trial["source_camera"], source_norm
        )
        xyz[index] = trial["xyz"]
        positions[index] = point_index[trial["point_id"]]
        source_frames[index] = name_index[trial["source_image"].name]
        target_frames[index] = name_index[trial["target_image"].name]
        target_centre[index] = target_camera["centre"]
        target_rotation[index] = target_camera["rotation"]
        target_focal[index] = target_camera["focal"]
        target_width[index] = target_camera["width"]
        target_height[index] = target_camera["height"]
    return {
        "trials": trials,
        "count": count,
        "origins": origins,
        "directions": directions,
        "target_pixels": target_pixels,
        "xyz": xyz,
        "positions": positions,
        "source_frames": source_frames,
        "target_frames": target_frames,
        "target_centre": target_centre,
        "target_rotation": target_rotation,
        "target_focal": target_focal,
        "target_width": target_width,
        "target_height": target_height,
        "frame_names": names,
        "frame_index": name_index,
    }


def _project_target_bridge(points: np.ndarray, prepared: dict) -> dict:
    offset = points - prepared["target_centre"]
    camera_points = np.einsum("nj,nji->ni", offset, prepared["target_rotation"])
    depth = camera_points[:, 2]
    safe = np.where(np.abs(depth) < 1e-9, 1e-9, depth)
    pixels = np.stack(
        [
            prepared["target_focal"] * camera_points[:, 0] / safe
            + prepared["target_width"] / 2.0,
            prepared["target_focal"] * camera_points[:, 1] / safe
            + prepared["target_height"] / 2.0,
        ],
        axis=1,
    )
    return {"pixels": pixels, "depth": depth}


def _open3d_scene(triangles: np.ndarray) -> o3d.t.geometry.RaycastingScene:
    scene = o3d.t.geometry.RaycastingScene()
    if len(triangles) == 0:
        return scene
    flat = np.asarray(triangles, dtype=np.float32).reshape(-1, 3)
    faces = np.arange(len(flat), dtype=np.uint32).reshape(-1, 3)
    scene.add_triangles(
        o3d.t.geometry.TriangleMesh(o3d.core.Tensor(flat), o3d.core.Tensor(faces))
    )
    return scene


def _cast_fold(
    scene: o3d.t.geometry.RaycastingScene,
    origins: np.ndarray,
    directions: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    if len(origins) == 0:
        return np.array([]), np.array([], dtype=np.int64)
    rays = np.concatenate(
        [
            origins.astype(np.float32),
            directions.astype(np.float32),
        ],
        axis=1,
    )
    answer = scene.cast_rays(o3d.core.Tensor(rays))
    distance = answer["t_hit"].numpy().astype(np.float64)
    primitive = answer["primitive_ids"].numpy().astype(np.int64)
    miss = ~np.isfinite(distance)
    distance[miss] = np.inf
    primitive[miss] = -1
    return distance, primitive


def cast_leave_source_out(
    prepared: dict,
    mesh_for_source,
) -> dict:
    """Cast every trial against the mesh built without its source frame."""
    count = prepared["count"]
    distance = np.full(count, np.inf)
    face = np.full(count, -1, dtype=np.int64)
    supported = np.zeros(count, dtype=bool)
    scenes: dict[int, tuple[o3d.t.geometry.RaycastingScene, dict]] = {}
    for frame in np.unique(prepared["source_frames"]):
        frame = int(frame)
        selection = np.nonzero(prepared["source_frames"] == frame)[0]
        mesh = mesh_for_source(frame)
        key = id(mesh)
        if key not in scenes:
            scenes[key] = (_open3d_scene(mesh["triangles"]), mesh)
        scene, mesh = scenes[key]
        fold_distance, fold_face = _cast_fold(
            scene,
            prepared["origins"][selection],
            prepared["directions"][selection],
        )
        distance[selection] = fold_distance
        face[selection] = fold_face
        face_support = mesh.get("supported")
        if face_support is not None and len(fold_face):
            hit_mask = fold_face >= 0
            support_values = np.zeros(len(fold_face), dtype=bool)
            support_values[hit_mask] = face_support[np.maximum(fold_face[hit_mask], 0)]
            supported[selection] = support_values
        else:
            supported[selection] = fold_face >= 0
    return {
        "distance": distance,
        "face": face,
        "supported": supported,
    }


def normal_bias(
    mesh: dict,
    setup: dict,
    label_mask: np.ndarray | None = None,
) -> dict:
    triangles = mesh["triangles"]
    classified = score_surface.classify_faces(
        triangles, setup["path"], setup["labels"]["up"]
    )
    labels = setup["labels"]
    points = setup["points"]
    mask = labels["wall"] & labels["reserved"]
    if label_mask is not None:
        mask = mask & label_mask
    vertices = triangles.reshape(-1, 3)
    faces = np.arange(len(triangles) * 3, dtype=np.int64).reshape(-1, 3)
    wall_face_ids = np.nonzero(classified["wall"])[0]
    frame = {
        "side": classified["side"][wall_face_ids],
        "normals": classified["normals"][wall_face_ids],
    }
    submesh = {
        "vertices": vertices,
        "wall_faces": faces[wall_face_ids],
    }
    bias = common.geometry.signed_wall_bias(points, labels, submesh, frame, mask)
    values = bias["signed_m"]
    if label_mask is not None:
        values = np.where(label_mask, values, np.nan)
    return {
        "summary": common.summarise(values[mask]),
        "bins": common.replacement.binned_bias(values, labels, mask),
        "wall_triangles": int(classified["wall"].sum()),
        "values": values,
    }


def _sample_zbuffer(bundle: dict, reg: dict, frame: int):
    intrinsics = bundle["intrinsics"][frame].astype(np.float64)
    cam2world = bundle["camera_poses"][frame].astype(np.float64)
    depth = bundle["depth_z"][frame][..., 0].astype(np.float64)
    mask = bundle["mask"][frame].astype(bool)
    return {
        "K": intrinsics,
        "pose": cam2world,
        "depth": depth * reg["scale"],
        "mask": mask & (depth > 0.0),
    }


def _target_zbuffer_checks(
    hit: np.ndarray,
    hit_point: np.ndarray,
    prepared: dict,
    bundle: dict,
    reg: dict,
    adapter: dict,
    tolerance_m: float,
) -> dict:
    count = prepared["count"]
    hit_depth = np.full(count, np.nan)
    observed = np.full(count, np.nan)
    valid = np.zeros(count, dtype=bool)
    inverse_scale = 1.0 / reg["scale"]
    safe_hit_point = np.where(hit[:, None], hit_point, 0.0)
    room_to_pred = ((safe_hit_point - reg["translation"]) * inverse_scale) @ reg[
        "rotation"
    ]
    for frame in np.unique(prepared["target_frames"]):
        frame = int(frame)
        selection = np.nonzero((prepared["target_frames"] == frame) & hit)[0]
        if not len(selection):
            continue
        buffer = _sample_zbuffer(bundle, reg, frame)
        points = room_to_pred[selection]
        offset = points - buffer["pose"][:3, 3]
        camera_points = offset @ buffer["pose"][:3, :3]
        depth = camera_points[:, 2] * reg["scale"]
        pixels, _ = common.project_camera(points, buffer["K"], buffer["pose"])
        columns = np.rint(pixels[:, 0]).astype(np.int64)
        rows = np.rint(pixels[:, 1]).astype(np.int64)
        height, width = buffer["depth"].shape
        inside = (columns >= 0) & (columns < width) & (rows >= 0) & (rows < height)
        hit_depth[selection] = depth
        safe_columns = np.clip(columns, 0, width - 1)
        safe_rows = np.clip(rows, 0, height - 1)
        sampled_mask = inside & buffer["mask"][safe_rows, safe_columns]
        sampled_depth = buffer["depth"][safe_rows, safe_columns]
        valid[selection] = sampled_mask
        observed[selection] = np.where(sampled_mask, sampled_depth, np.nan)
    agreement = valid & (np.abs(hit_depth - observed) <= tolerance_m)
    return {
        "hit_depth_m": hit_depth,
        "observed_depth_m": observed,
        "valid": valid,
        "agreement": agreement,
        "unknown_visibility": hit & ~valid,
        "foreground_obstruction": hit & valid & (hit_depth > observed + tolerance_m),
    }


def _observation_labels(prepared: dict, labels: dict) -> dict:
    positions = prepared["positions"]
    return {
        "side": labels["side"][positions],
        "station": labels["station"][positions],
        "elevation": labels["elevation"][positions],
        "triangulation": labels["triangulation_deg"][positions],
    }


def _record(selected: np.ndarray, arrays: dict) -> dict:
    total = int(selected.sum())
    if total == 0:
        return {"trials": 0}
    errors = arrays["errors"]
    finite = selected & np.isfinite(errors)
    hit = selected & arrays["hit"]
    return {
        "trials": total,
        "hit": int(hit.sum()),
        "no_hit": int((selected & ~arrays["hit"]).sum()),
        "ray_coverage": round(float(hit.sum()) / total, 6),
        "out_of_view": int((selected & arrays["out_of_view"]).sum()),
        "wrong_side": int((selected & arrays["wrong_side"]).sum()),
        "surface_mismatch": int((selected & arrays["surface_mismatch"]).sum()),
        "depth_order_fail": int((selected & arrays["depth_order_fail"]).sum()),
        "foreground_obstruction": int(
            (selected & arrays["foreground_obstruction"]).sum()
        ),
        "hit_behind_observed_wall": int(
            (selected & arrays["behind_observed_wall"]).sum()
        ),
        "unknown_visibility": int((selected & arrays["unknown_visibility"]).sum()),
        "measured_support": int((selected & arrays["measured_support"]).sum()),
        "target_zbuffer_ok": int((selected & arrays["target_zbuffer_ok"]).sum()),
        "within_1px": int((selected & arrays["within_one"]).sum()),
        "within_3px": int((selected & arrays["within_three"]).sum()),
        "within_1px_over_all": round(
            float((selected & arrays["within_one"]).sum()) / total, 6
        ),
        "within_3px_over_all": round(
            float((selected & arrays["within_three"]).sum()) / total, 6
        ),
        "strict": int((selected & arrays["strict"]).sum()),
        "strict_over_all": round(float((selected & arrays["strict"]).sum()) / total, 6),
        "median_error_px": round(float(np.median(errors[finite])), 4)
        if finite.any()
        else None,
        "p95_error_px": round(float(np.quantile(errors[finite], 0.95)), 4)
        if finite.any()
        else None,
    }


def _bin_records(selected: np.ndarray, values: np.ndarray, bins: tuple) -> dict:
    output = {}
    for index in range(len(bins) - 1):
        name = f"{bins[index]:g}_{bins[index + 1]:g}"
        mask = selected & (values >= bins[index]) & (values < bins[index + 1])
        output[name] = mask
    return output


def summarise_transfer(arrays: dict, observation_labels: dict, selection):
    selected = np.ones(arrays["count"], dtype=bool)
    if selection is not None:
        selected = np.asarray(selection, dtype=bool)

    def record(mask):
        return _record(mask & selected, arrays)

    output = {
        "all": record(np.ones(arrays["count"], dtype=bool)),
        "side": {},
        "station": {},
        "elevation": {},
        "triangulation": {},
    }
    for side in common.geometry.SIDE_BINS:
        output["side"][side] = record(observation_labels["side"] == side)
    for name, bins, values in (
        ("station", common.geometry.STATION_BINS, observation_labels["station"]),
        (
            "elevation",
            common.geometry.ELEVATION_BINS,
            observation_labels["elevation"],
        ),
        (
            "triangulation",
            common.geometry.TRIANGULATION_BINS,
            observation_labels["triangulation"],
        ),
    ):
        masks = _bin_records(np.ones(arrays["count"], dtype=bool), values, bins)
        for label, mask in masks.items():
            output[name][label] = record(mask)
    return output


def evaluate_mesh(
    mesh: dict,
    setup: dict,
    prepared: dict,
    bundle: dict,
    reg: dict,
    adapter: dict,
    depth_tolerance_m: float,
    mesh_for_source=None,
    label_selection: np.ndarray | None = None,
    trial_selection: np.ndarray | None = None,
) -> dict:
    if mesh_for_source is None:
        ownership = mesh.get("ownership")
        if ownership is None:
            mesh_for_source = lambda _frame: mesh
        else:
            owner_set = set(np.unique(ownership).tolist())

            def mesh_for_source(frame: int) -> dict:
                if frame not in owner_set:
                    return mesh
                keep = ownership != frame
                return {
                    key: (
                        value[keep]
                        if key in ("triangles", "ownership", "supported")
                        and value is not None
                        and len(value) == len(ownership)
                        else value
                    )
                    for key, value in mesh.items()
                }

    bias = normal_bias(mesh, setup, label_selection)
    cast = cast_leave_source_out(prepared, mesh_for_source)
    hit = cast["face"] >= 0
    hit_point = prepared["origins"] + cast["distance"][:, None] * prepared["directions"]
    target_hit = _project_target_bridge(hit_point, prepared)
    target_label = _project_target_bridge(prepared["xyz"], prepared)
    errors = np.full(prepared["count"], np.nan)
    finite_projection = hit & (target_hit["depth"] > 0.05)
    errors[finite_projection] = np.linalg.norm(
        target_hit["pixels"][finite_projection]
        - prepared["target_pixels"][finite_projection],
        axis=1,
    )
    out_of_view = hit & ~finite_projection
    labels = setup["labels"]
    path = setup["path"]
    observation_labels = _observation_labels(prepared, labels)
    nearest = common.geometry.nearest_path(np.where(hit[:, None], hit_point, 0.0), path)
    radial = hit_point - nearest["closest"]
    radial_length = np.linalg.norm(radial, axis=1)
    wall_like = (
        hit
        & (radial_length >= common.WALL_RADIUS_M[0])
        & (radial_length <= common.WALL_RADIUS_M[1])
        & (hit_point[:, 1] > 0.3)
    )
    lateral_axis = np.cross(nearest["tangent"], labels["up"])
    lateral_axis /= np.maximum(np.linalg.norm(lateral_axis, axis=1), 1e-12)[:, None]
    signed = np.einsum("ij,ij->i", radial, lateral_axis)
    hit_side = np.where(signed < 0.0, "left", "right")
    wrong_side = wall_like & (hit_side != observation_labels["side"])
    depth_order_fail = hit & (
        np.abs(target_hit["depth"] - target_label["depth"])
        > common.DEPTH_ORDER_TOLERANCE_M
    )
    z_buffer = _target_zbuffer_checks(
        hit,
        hit_point,
        prepared,
        bundle,
        reg,
        adapter,
        depth_tolerance_m,
    )
    behind_wall = hit & (
        target_hit["depth"] > target_label["depth"] + depth_tolerance_m
    )
    within_one = errors <= 1.0
    within_three = errors <= 3.0
    class_ok = wall_like & ~wrong_side
    depth_ok = ~depth_order_fail
    support_ok = cast["supported"]
    strict = (
        hit & within_three & class_ok & depth_ok & support_ok & z_buffer["agreement"]
    )
    arrays = {
        "count": prepared["count"],
        "hit": hit,
        "errors": errors,
        "out_of_view": out_of_view,
        "wrong_side": wrong_side,
        "surface_mismatch": hit & ~wall_like,
        "depth_order_fail": depth_order_fail,
        "foreground_obstruction": z_buffer["foreground_obstruction"],
        "behind_observed_wall": behind_wall,
        "unknown_visibility": z_buffer["unknown_visibility"],
        "measured_support": hit & support_ok,
        "target_zbuffer_ok": hit & z_buffer["agreement"],
        "within_one": within_one,
        "within_three": within_three,
        "strict": strict,
    }
    transfer = summarise_transfer(arrays, observation_labels, trial_selection)
    return {
        "bias": {
            "summary": bias["summary"],
            "bins": bias["bins"],
            "wall_triangles": bias["wall_triangles"],
        },
        "transfer": transfer,
        "mesh": {
            "triangles": len(mesh["triangles"]),
            "wall_triangles": bias["wall_triangles"],
            "supported_fraction": round(
                float(np.mean(mesh["supported"]))
                if mesh.get("supported") is not None
                else 1.0,
                6,
            ),
        },
        "arrays": {
            "bias_values": bias["values"],
            "transfer": arrays,
            "observation_labels": observation_labels,
        },
    }


def summarise_scope(
    evaluation: dict,
    setup: dict,
    label_mask: np.ndarray | None = None,
    trial_mask: np.ndarray | None = None,
) -> dict:
    labels = setup["labels"]
    values = evaluation["arrays"]["bias_values"]
    mask = labels["wall"] & labels["reserved"]
    if label_mask is not None:
        mask = mask & label_mask
    transfer = summarise_transfer(
        evaluation["arrays"]["transfer"],
        evaluation["arrays"]["observation_labels"],
        trial_mask,
    )
    return {
        "bias": {
            "summary": common.summarise(values[mask]),
            "bins": common.replacement.binned_bias(values, labels, mask),
        },
        "transfer": transfer,
        "mesh": evaluation["mesh"],
    }


def advance_gate(candidate: dict, baseline: dict) -> dict:
    cand_all = candidate["transfer"]["all"]
    base_all = baseline["transfer"]["all"]
    cand_bias = candidate["bias"]["summary"]
    base_bias = baseline["bias"]["summary"]
    checks = {
        "absolute_median_falls": cand_bias.get("median_abs_m", 9)
        < base_bias.get("median_abs_m", 0),
        "strict_transfer_rises": cand_all.get("strict_over_all", 0)
        > base_all.get("strict_over_all", 0),
        "absolute_p95_no_loss": cand_bias.get("p95_abs_m", 9)
        <= base_bias.get("p95_abs_m", 0),
        "within_1px_no_loss": cand_all.get("within_1px_over_all", 0)
        >= base_all.get("within_1px_over_all", 0),
        "within_3px_no_loss": cand_all.get("within_3px_over_all", 0)
        >= base_all.get("within_3px_over_all", 0),
        "ray_coverage_no_loss": cand_all.get("ray_coverage", 0)
        >= base_all.get("ray_coverage", 0),
        "depth_failures_fewer": cand_all.get("depth_order_fail", 0)
        / max(cand_all.get("trials", 1), 1)
        < base_all.get("depth_order_fail", 0) / max(base_all.get("trials", 1), 1),
    }
    high_cand = candidate["transfer"]["triangulation"].get("45_90", {"trials": 0})
    high_base = baseline["transfer"]["triangulation"].get("45_90", {"trials": 0})
    if high_cand.get("trials", 0) > 0:
        checks["high_angle_no_loss"] = high_cand.get(
            "within_3px_over_all", 0
        ) >= high_base.get("within_3px_over_all", 0)
    return {
        "checks": checks,
        "advance": bool(all(checks.values())),
    }


def geometry_go(evaluation: dict, setup: dict) -> dict:
    labels = setup["labels"]
    arrays = evaluation["arrays"]
    values = arrays["bias_values"]
    mask_all = labels["wall"] & labels["reserved"]
    sides = {}
    for side in common.geometry.SIDE_BINS:
        selected = mask_all & (labels["side"] == side)
        signed = values[selected]
        finite = signed[np.isfinite(signed)]
        within = finite[np.abs(finite) <= 0.05]
        supported_5cm = float(len(within) / selected.sum()) if selected.sum() else 0.0
        sides[side] = {
            "points": int(selected.sum()),
            "finite": len(finite),
            "supported_5cm_fraction": round(supported_5cm, 6),
            "median_abs_m": round(float(np.median(np.abs(finite))), 4)
            if len(finite)
            else None,
        }
    overall = common.summarise(values[mask_all])
    transfer = evaluation["transfer"]["all"]
    depth_rate = transfer.get("depth_order_fail", 0) / max(transfer.get("trials", 1), 1)
    checks = {
        "left_median_le_0p05": sides["left"]["median_abs_m"] is not None
        and sides["left"]["median_abs_m"] <= 0.05,
        "right_median_le_0p05": sides["right"]["median_abs_m"] is not None
        and sides["right"]["median_abs_m"] <= 0.05,
        "left_supported_ge_50pct": sides["left"]["supported_5cm_fraction"] >= 0.50,
        "right_supported_ge_50pct": sides["right"]["supported_5cm_fraction"] >= 0.50,
        "p95_le_0p15": overall.get("p95_abs_m", 9) <= 0.15,
        "depth_fail_le_5pct": depth_rate <= 0.05,
    }
    return {
        "overall": overall,
        "sides": sides,
        "depth_failure_fraction": round(float(depth_rate), 6),
        "checks": checks,
        "geometry_go": bool(all(checks.values())),
    }


__all__ = [
    "advance_gate",
    "cast_leave_source_out",
    "evaluate_mesh",
    "geometry_go",
    "normal_bias",
    "prepare_trials",
    "score_surface",
    "setup",
    "summarise_scope",
]

_CACHE: dict | None = None


def setup() -> dict:
    global _CACHE
    if _CACHE is None:
        _CACHE = _setup_cache()
    return _CACHE
