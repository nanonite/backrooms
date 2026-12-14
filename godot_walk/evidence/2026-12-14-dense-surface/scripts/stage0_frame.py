#!/usr/bin/env python3
"""Stage 0.2-0.4: undistortion/crop adapter, pose gauge and anchor splits."""

from __future__ import annotations

import dense_common as common
import dense_scoring as scoring
import numpy as np


def _p95(values: np.ndarray) -> float:
    values = np.asarray(values, dtype=np.float64)
    values = values[np.isfinite(values)]
    return round(float(np.percentile(values, 95)), 6) if len(values) else 0.0


def _project_pinhole(intrinsics: np.ndarray, normalized: np.ndarray):
    points = normalized @ intrinsics.T
    return points[:, :2] / points[:, 2:3]


def _edge_bins(pixels: np.ndarray) -> dict[str, np.ndarray]:
    x = pixels[:, 0]
    y = pixels[:, 1]
    margin_x = 0.05 * common.FULL_WIDTH
    margin_y = 0.05 * common.FULL_HEIGHT
    return {
        "left_edge": x < margin_x,
        "right_edge": x > common.FULL_WIDTH - margin_x,
        "top_edge": y < margin_y,
        "bottom_edge": y > common.FULL_HEIGHT - margin_y,
        "corners": (x < margin_x)
        | (x > common.FULL_WIDTH - margin_x)
        & ((y < margin_y) | (y > common.FULL_HEIGHT - margin_y)),
        "interior": (x >= margin_x)
        & (x <= common.FULL_WIDTH - margin_x)
        & (y >= margin_y)
        & (y <= common.FULL_HEIGHT - margin_y),
    }


def undistortion_adapter_checks(bundle: dict, reg: dict) -> dict:
    rec = common.geometry.reconstruction()
    camera = common.ma_common.colmap_camera(rec)
    full_k = camera["pinhole_matrix"]
    adapter = common.grid_adapter()
    adapter_k = common.adapter_intrinsics(full_k, adapter)
    crop_k = common.mapanything_crop_matrix(full_k, adapter)
    model = next(iter(rec.cameras.values()))
    observed_pixels = []
    reference_pixels = []
    for image in rec.images.values():
        pose = np.eye(4)
        pose[:3, :] = np.asarray(image.cam_from_world.matrix())
        for point2d in image.points2D:
            if not point2d.has_point3D():
                continue
            point = rec.points3D[point2d.point3D_id].xyz
            camera_point = pose[:3, :3] @ np.asarray(point) + pose[:3, 3]
            if camera_point[2] <= 0.0:
                continue
            pixels, _ = common.ma_common.project_image_points(
                full_k, camera_point[None, :]
            )
            observed = np.asarray(model.cam_from_img(np.asarray(point2d.xy)))
            reference_pixels.append(pixels[0])
            observed_pixels.append(
                [
                    full_k[0, 0] * observed[0] + full_k[0, 2],
                    full_k[1, 1] * observed[1] + full_k[1, 2],
                ]
            )
    reference = np.array(reference_pixels)
    observed = np.array(observed_pixels)
    residual = np.linalg.norm(reference - observed, axis=1)
    grid_reference = common.full_to_grid_pixels(reference, adapter)
    back = common.grid_to_full_pixels(grid_reference, adapter)
    roundtrip = np.linalg.norm(back - reference, axis=1)
    normalized = np.column_stack(
        [
            (reference[:, 0] - full_k[0, 2]) / full_k[0, 0],
            (reference[:, 1] - full_k[1, 2]) / full_k[1, 1],
            np.ones(len(reference)),
        ]
    )
    grid_adapter = _project_pinhole(adapter_k, normalized)
    grid_mapping_error = np.linalg.norm(grid_adapter - grid_reference, axis=1)
    grid_crop = _project_pinhole(crop_k, normalized)
    grid_crop_error = np.linalg.norm(grid_crop - grid_reference, axis=1)
    cols = np.linspace(0.0, common.FULL_WIDTH - 1.0, 17)
    rows = np.linspace(0.0, common.FULL_HEIGHT - 1.0, 13)
    sample_x, sample_y = np.meshgrid(cols, rows)
    sample = np.stack([sample_x.ravel(), sample_y.ravel()], axis=1)
    sample_grid_ref = common.full_to_grid_pixels(sample, adapter)
    sample_norm = np.column_stack(
        [
            (sample[:, 0] - full_k[0, 2]) / full_k[0, 0],
            (sample[:, 1] - full_k[1, 2]) / full_k[1, 1],
            np.ones(len(sample)),
        ]
    )
    sample_adapter = _project_pinhole(adapter_k, sample_norm)
    sample_crop = _project_pinhole(crop_k, sample_norm)
    sample_roundtrip = common.grid_to_full_pixels(sample_grid_ref, adapter)
    bins = _edge_bins(sample)
    bin_errors = {
        name: {
            "adapter_p95_px": _p95(
                np.linalg.norm(sample_adapter[mask] - sample_grid_ref[mask], axis=1)
            ),
            "crop_k_p95_px": _p95(
                np.linalg.norm(sample_crop[mask] - sample_grid_ref[mask], axis=1)
            ),
            "roundtrip_p95_px": _p95(
                np.linalg.norm(sample_roundtrip[mask] - sample[mask], axis=1)
            ),
            "points": int(mask.sum()),
        }
        for name, mask in bins.items()
    }
    predicted_f = bundle["intrinsics"][:, 0, 0].astype(np.float64)
    predicted_cx = bundle["intrinsics"][:, 0, 2].astype(np.float64)
    predicted_cy = bundle["intrinsics"][:, 1, 2].astype(np.float64)
    mask_fractions = bundle["mask"].reshape(len(predicted_f), -1).mean(axis=1)
    checks = {
        "reference_residual_p95_near_1p47": abs(_p95(residual) - 1.47) <= 0.05,
        "adapter_mapping_p95_le_0p1": _p95(grid_mapping_error) <= 0.1
        and _p95(np.linalg.norm(sample_adapter - sample_grid_ref, axis=1)) <= 0.1,
        "adapter_edge_bins_le_0p1": all(
            record["adapter_p95_px"] <= 0.1 for record in bin_errors.values()
        ),
        "roundtrip_p95_le_0p1": _p95(roundtrip) <= 0.1,
        "crop_isotropic_k_fails_edges": bin_errors["left_edge"]["crop_k_p95_px"] > 0.1,
    }
    return {
        "adapter": adapter,
        "full_k": np.round(full_k, 8).tolist(),
        "adapter_anisotropic_k": np.round(adapter_k, 8).tolist(),
        "mapanything_crop_k": np.round(crop_k, 8).tolist(),
        "predicted_k": {
            "fx_min": round(float(predicted_f.min()), 4),
            "fx_max": round(float(predicted_f.max()), 4),
            "cx_median": round(float(np.median(predicted_cx)), 4),
            "cy_median": round(float(np.median(predicted_cy)), 4),
            "fx_over_adapter_fx_median": round(
                float(np.median(predicted_f / adapter_k[0, 0])), 6
            ),
        },
        "mask_fraction": {
            "min": round(float(mask_fractions.min()), 4),
            "median": round(float(np.median(mask_fractions)), 4),
        },
        "pixel_centres": {
            "full_origin": [0.0, 0.0],
            "model_origin": [0.0, 0.0],
            "crop_left": adapter["crop_left"],
            "crop_top": adapter["crop_top"],
        },
        "observations": len(residual),
        "reference_projection_residual_px": {
            "median": round(float(np.median(residual)), 4),
            "p95": _p95(residual),
            "max": round(float(residual.max()), 4),
        },
        "adapter_mapping_error_px": {
            "median": round(float(np.median(grid_mapping_error)), 6),
            "p95": _p95(grid_mapping_error),
            "crop_isotropic_k_p95": _p95(grid_crop_error),
        },
        "roundtrip_error_px": {
            "median": round(float(np.median(roundtrip)), 6),
            "p95": _p95(roundtrip),
        },
        "edge_bins": bin_errors,
        "synthetic_grid_points": len(sample),
        "checks": checks,
        "pass": bool(all(checks.values())),
    }


def pose_and_transform_checks(bundle: dict, reg: dict) -> dict:
    predicted = bundle["camera_poses"].astype(np.float64)
    supplied = bundle["input_camera_poses"].astype(np.float64)
    centres_pred = predicted[:, :3, 3]
    centres_supplied = supplied[:, :3, 3]
    direct = common.ma_common.umeyama(centres_pred, centres_supplied)
    direct_scale, direct_rotation, direct_translation, direct_rms = direct
    direct_angle = float(
        np.degrees(
            np.arccos(np.clip((np.trace(direct_rotation) - 1.0) / 2.0, -1.0, 1.0))
        )
    )
    raw_angles = []
    residual_angles = []
    for frame in range(len(predicted)):
        raw_relative = predicted[frame, :3, :3].T @ supplied[frame, :3, :3]
        raw_angles.append(
            float(
                np.degrees(
                    np.arccos(np.clip((np.trace(raw_relative) - 1.0) / 2.0, -1.0, 1.0))
                )
            )
        )
        aligned = direct_rotation @ predicted[frame, :3, :3]
        relative = aligned.T @ supplied[frame, :3, :3]
        residual_angles.append(
            float(
                np.degrees(
                    np.arccos(np.clip((np.trace(relative) - 1.0) / 2.0, -1.0, 1.0))
                )
            )
        )
    x = np.arange(len(residual_angles), dtype=np.float64)
    slope, _ = np.polyfit(x, residual_angles, 1)
    correlation = float(np.corrcoef(x, residual_angles)[0, 1])
    frames = len(predicted)
    depth_errors_pred = []
    range_to_z_errors = []
    transformed_errors = []
    vertices, pixels = np.meshgrid(
        np.arange(common.MODEL_WIDTH),
        np.arange(common.MODEL_HEIGHT),
        indexing="xy",
    )
    pixel_points = np.stack([vertices, pixels], axis=-1).astype(np.float64)
    for frame in range(frames):
        depth = bundle["depth_z"][frame][..., 0].astype(np.float64)
        mask = bundle["mask"][frame] & np.isfinite(depth) & (depth > 0.0)
        if not mask.any():
            continue
        points_pred = bundle["pts3d"][frame].astype(np.float64)
        unprojected = common.unproject_world(
            depth,
            bundle["intrinsics"][frame].astype(np.float64),
            predicted[frame],
            pixel_points,
        )
        error = np.linalg.norm((unprojected - points_pred)[mask], axis=1)
        depth_errors_pred.extend(error.tolist())
        camera_points = (points_pred[mask] - predicted[frame, :3, 3]) @ predicted[
            frame, :3, :3
        ]
        ranges = np.linalg.norm(camera_points, axis=1)
        unit_z = camera_points[:, 2] / np.maximum(ranges, 1e-12)
        z_from_range = ranges * unit_z
        range_to_z_errors.extend(np.abs(z_from_range - depth[mask]).tolist())
        transformed_room = common.apply_similarity(points_pred, reg)
        unprojected_room = common.apply_similarity(unprojected, reg)
        transformed_errors.extend(
            np.linalg.norm((transformed_room - unprojected_room)[mask], axis=1).tolist()
        )
    # Normal rotation equality: grid normals in predicted frame vs room.
    normal_angle_errors = []
    for frame in range(0, frames, 4):
        points_pred = bundle["pts3d"][frame].astype(np.float64)
        mask = bundle["mask"][frame] & np.isfinite(points_pred).all(axis=2)
        p0 = points_pred[:-1, :-1]
        p1 = points_pred[:-1, 1:]
        p2 = points_pred[1:, :-1]
        valid = mask[:-1, :-1] & mask[:-1, 1:] & mask[1:, :-1]
        normals_pred = np.cross(p1 - p0, p2 - p0)
        length = np.linalg.norm(normals_pred, axis=2)
        valid &= length > 1e-9
        normals_pred = normals_pred / np.maximum(length, 1e-12)[..., None]
        points_room = common.apply_similarity(points_pred, reg)
        r0 = points_room[:-1, :-1]
        r1 = points_room[:-1, 1:]
        r2 = points_room[1:, :-1]
        normals_room = np.cross(r1 - r0, r2 - r0)
        normals_room /= np.maximum(np.linalg.norm(normals_room, axis=2), 1e-12)[
            ..., None
        ]
        rotated = common.rotate_normals(normals_pred[valid], reg)
        dots = np.abs(np.einsum("ij,ij->i", rotated, normals_room[valid]))
        normal_angle_errors.extend(
            np.degrees(np.arccos(np.clip(dots, -1.0, 1.0))).tolist()
        )
    return {
        "direct_predicted_to_supplied": {
            "scale": round(float(direct_scale), 6),
            "rotation_deg": round(float(direct_angle), 6),
            "centre_rms_m": round(float(direct_rms), 6),
            "translation": np.round(direct_translation, 6).tolist(),
        },
        "predicted_to_bridge": {
            "scale": round(reg["scale"], 6),
            "centre_rms_m": round(reg["rms_m"], 6),
        },
        "supplied_to_bridge": {
            "scale": round(reg["colmap_scale"], 6),
            "centre_rms_m": round(reg["colmap_rms_m"], 9),
        },
        "scale_ratio_predicted_over_supplied": round(
            reg["relative_scale_predicted_to_supplied"], 6
        ),
        "never_multiply_scales_note": (
            "predicted points use predicted->bridge 3.981 directly; "
            "supplied COLMAP points use 1.025; their ratio 3.883 is a frame "
            "re-anchoring, not a second transform to apply"
        ),
        "raw_relative_rotation_deg": {
            "min": round(float(min(raw_angles)), 4),
            "median": round(float(np.median(raw_angles)), 4),
            "max": round(float(max(raw_angles)), 4),
        },
        "residual_rotation_after_global_deg": {
            "min": round(float(min(residual_angles)), 4),
            "median": round(float(np.median(residual_angles)), 4),
            "max": round(float(max(residual_angles)), 4),
            "linear_slope_deg_per_frame": round(float(slope), 6),
            "linear_correlation": round(correlation, 6),
        },
        "unprojection_vs_pts3d": {
            "predicted_units_p95": _p95(np.array(depth_errors_pred)),
            "room_metres_p95": _p95(np.array(transformed_errors)),
            "room_metres_max": round(float(np.max(transformed_errors)), 6),
        },
        "unit_ray_range_to_z_abs_error_p95": _p95(np.array(range_to_z_errors)),
        "normal_rotation_equality_deg_p95": _p95(np.array(normal_angle_errors)),
        "checks": {
            "direct_scale_near_3p883": abs(direct_scale - 3.88256) < 0.01,
            "direct_angle_near_7p12": abs(direct_angle - 7.12395) < 0.05,
            "bridge_scale_near_3p981": abs(reg["scale"] - 3.98111) < 0.01,
            "unprojection_p95_under_5cm": _p95(np.array(transformed_errors)) <= 0.05,
            "range_to_z_p95_under_1e-3": _p95(np.array(range_to_z_errors)) <= 1e-3,
            "normal_rotation_error_p95_under_0p1deg": _p95(
                np.array(normal_angle_errors)
            )
            <= 0.1,
        },
    }


def _up_angles(up: np.ndarray, references: dict[str, np.ndarray]) -> dict:
    up = up / max(float(np.linalg.norm(up)), 1e-12)
    return {
        name: round(
            float(
                np.degrees(
                    np.arccos(
                        np.clip(float(np.dot(up, ref) / np.linalg.norm(ref)), -1.0, 1.0)
                    )
                )
            ),
            4,
        )
        for name, ref in references.items()
    }


def up_receipts(bundle: dict, reg: dict) -> dict:
    gravity = common.read_json(
        common.ROOT
        / "godot_walk/evidence/2026-12-11-gravity-reference/provenance/cathedral_up.json"
    )
    _, colmap_rotation, _, _ = common.geometry.similarity()
    cues = gravity["cues"]
    references = {
        "room_y": np.array([0.0, 1.0, 0.0]),
        "combined_up_room": colmap_rotation @ np.array(cues["combined_up_sfm"]),
        "wall_manhattan_up_room": colmap_rotation
        @ np.array(cues["wall_manhattan_up_sfm"]),
        "horizontal_overhang_up_room": colmap_rotation
        @ np.array(cues["horizontal_plane_up_sfm"]),
    }
    supplied_ups = bundle["input_camera_poses"][:, :3, :3] @ np.array([0.0, -1.0, 0.0])
    supplied_mean = supplied_ups.mean(axis=0)
    supplied_mean = (colmap_rotation @ supplied_mean) / np.linalg.norm(
        colmap_rotation @ supplied_mean
    )
    predicted_ups = bundle["camera_poses"][:, :3, :3] @ np.array([0.0, -1.0, 0.0])
    predicted_mean_pred = predicted_ups.mean(axis=0)
    predicted_mean_pred /= np.linalg.norm(predicted_mean_pred)
    predicted_mean_room = reg["rotation"] @ predicted_mean_pred
    return {
        "references": {
            name: np.round(value, 6).tolist() for name, value in references.items()
        },
        "supplied_camera_mean_up_room_angles_deg": _up_angles(
            supplied_mean, references
        ),
        "predicted_camera_mean_up_room_angles_deg": _up_angles(
            predicted_mean_room, references
        ),
        "supplied_vs_predicted_mean_up_deg": round(
            float(
                np.degrees(
                    np.arccos(
                        np.clip(
                            float(np.dot(supplied_mean, predicted_mean_room)),
                            -1.0,
                            1.0,
                        )
                    )
                )
            ),
            4,
        ),
        "frame_up_spread_deg": {
            "supplied": round(_max_spread(supplied_ups), 4),
            "predicted": round(_max_spread(predicted_ups), 4),
        },
    }


def _fit_summary(fit: dict) -> dict:
    keys = (
        "scale",
        "rms_m",
        "residual_median_m",
        "residual_p95_m",
        "rotation_from_centre_only_deg",
        "scale_from_centre_only_ratio",
        "translation_from_centre_only_m",
        "retained_landmarks",
    )
    return {key: fit[key] for key in keys if key in fit}


def _max_spread(ups: np.ndarray) -> float:
    mean = ups.mean(axis=0)
    mean /= np.maximum(np.linalg.norm(mean), 1e-12)
    unit = ups / np.maximum(np.linalg.norm(ups, axis=1, keepdims=True), 1e-12)
    dots = np.clip(unit @ mean, -1.0, 1.0)
    return float(np.degrees(np.arccos(dots)).max())


def _cKDTree(points: np.ndarray):
    from scipy.spatial import cKDTree

    return cKDTree(points)


def _sha_parity(text: object) -> int:
    import hashlib

    digest = hashlib.sha256(f"split407:{text}".encode()).hexdigest()
    return int(digest[:8], 16) % 2


def _weighted_umeyama(
    source: np.ndarray, target: np.ndarray, weights: np.ndarray
) -> tuple[float, np.ndarray, np.ndarray]:
    weights = weights / max(float(weights.sum()), 1e-12)
    source_mean = np.average(source, axis=0, weights=weights)
    target_mean = np.average(target, axis=0, weights=weights)
    xs = source - source_mean
    xt = target - target_mean
    covariance = (xt * weights[:, None]).T @ xs
    u, singular, vt = np.linalg.svd(covariance)
    sign = np.eye(3)
    if np.linalg.det(u) * np.linalg.det(vt) < 0:
        sign[-1, -1] = -1
    rotation = u @ sign @ vt
    variance = float(np.sum(weights * np.sum(xs * xs, axis=1)))
    scale = float(np.trace(np.diag(singular) @ sign) / max(variance, 1e-12))
    translation = target_mean - scale * (rotation @ source_mean)
    return scale, rotation, translation


def _predicted_samples(bundle: dict, reg: dict) -> np.ndarray:
    cloud = []
    for frame in range(len(bundle["frame_names"])):
        points = bundle["pts3d"][frame][::4, ::4].astype(np.float64)
        mask = bundle["mask"][frame][::4, ::4] & np.isfinite(points).all(axis=2)
        depth = bundle["depth_z"][frame][::4, ::4, 0]
        mask &= depth > 0.0
        selected = points[mask]
        if len(selected):
            cloud.append(selected)
    predicted = np.concatenate(cloud, axis=0)
    room = common.apply_similarity(predicted, reg)
    nearest = common.geometry.nearest_path(room, setup_path())
    radial = np.linalg.norm(room - nearest["closest"], axis=1)
    keep = (radial >= 0.6) & (radial <= 3.0) & (room[:, 1] > 0.3)
    return predicted[keep][::2]


_PATH_CACHE: dict | None = None


def setup_path() -> dict:
    global _PATH_CACHE
    if _PATH_CACHE is None:
        bridge = common.read_json(common.BRIDGE)
        _PATH_CACHE = common.geometry.path_arrays(bridge)
    return _PATH_CACHE


def _training_landmark_selection(setup: dict) -> dict:
    labels = setup["labels"]
    spec = common.read_json(
        common.ROOT / "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/"
        "cathedral-loft/geometry_spec_unique_colmap.json"
    )
    station_arc = np.array(
        [float(station["arc_length_m"]) for station in spec["stations"]]
    )
    nearest_station = np.abs(labels["station"][:, None] - station_arc[None, :]).argmin(
        axis=1
    )
    held_out = np.isin(nearest_station, [4, 5, 10, 11])
    mask = labels["wall"] & ~labels["reserved"] & ~held_out
    return {
        "mask": mask,
        "point_ids": [key for key, keep in zip(setup["point_ids"], mask) if keep],
    }


def fit_robust_sim3(
    predicted_samples: np.ndarray,
    landmarks: np.ndarray,
    initial: dict,
    iterations: int = 6,
    trim_quantile: float = 0.85,
) -> dict:
    scale = initial["scale"]
    rotation = initial["rotation"].copy()
    translation = initial["translation"].copy()
    residuals = np.zeros(len(landmarks))
    weights = np.ones(len(landmarks))
    for _ in range(iterations):
        transformed = scale * (predicted_samples @ rotation.T) + translation
        distances, indices = _cKDTree(transformed).query(landmarks, k=1)
        pairs = predicted_samples[indices]
        limit = float(np.quantile(distances, trim_quantile))
        mad = float(np.median(np.abs(distances - np.median(distances))))
        robust_scale = max(1.4826 * mad, 1e-4)
        huber = np.where(
            distances <= 1.5 * robust_scale,
            1.0,
            1.5 * robust_scale / np.maximum(distances, 1e-12),
        )
        weights = huber * (distances <= limit)
        scale, rotation, translation = _weighted_umeyama(pairs, landmarks, weights)
        residuals = np.linalg.norm(
            scale * (pairs @ rotation.T) + translation - landmarks,
            axis=1,
        )
    transformed = scale * (predicted_samples @ rotation.T) + translation
    nearest_residual = _cKDTree(transformed).query(landmarks, k=1)[0]
    rms = float(np.sqrt(np.mean(nearest_residual**2)))
    relative = rotation.T @ initial["rotation"]
    angle = float(
        np.degrees(np.arccos(np.clip((np.trace(relative) - 1.0) / 2.0, -1.0, 1.0)))
    )
    return {
        "scale": float(scale),
        "rotation": rotation,
        "translation": translation,
        "rms_m": rms,
        "residual_median_m": round(float(np.median(residuals)), 5),
        "residual_p95_m": round(float(np.percentile(residuals, 95)), 5),
        "rotation_from_centre_only_deg": round(angle, 6),
        "scale_from_centre_only_ratio": round(float(scale / initial["scale"]), 6),
        "translation_from_centre_only_m": round(
            float(np.linalg.norm(translation - initial["translation"])), 6
        ),
        "retained_landmarks": int(np.sum(weights > 0)),
    }


def _movement(points: np.ndarray, first: dict, second: dict) -> dict:
    a = common.apply_similarity(points, first)
    b = common.apply_similarity(points, second)
    distance = np.linalg.norm(a - b, axis=1)
    return {
        "median_m": round(float(np.median(distance)), 6),
        "p95_m": round(float(np.percentile(distance, 95)), 6),
        "max_m": round(float(distance.max()), 6),
    }


def anchor_split_and_alignment(
    bundle: dict,
    setup: dict,
    reg: dict,
) -> dict:
    selection = _training_landmark_selection(setup)
    labels = setup["labels"]
    mask = selection["mask"]
    landmarks = setup["points"][mask]
    predicted = _predicted_samples(bundle, reg)
    fit = fit_robust_sim3(predicted, landmarks, reg)
    half = np.array([_sha_parity(key) == 0 for key in selection["point_ids"]])
    fit_a = fit_robust_sim3(predicted, landmarks[half], reg)
    fit_b = fit_robust_sim3(predicted, landmarks[~half], reg)
    typical = setup["points"][labels["wall"] & labels["reserved"]]
    movement = _movement(typical, fit_a, fit_b)
    full_movement = _movement(typical, reg, fit)
    _, colmap_rotation, _, _ = common.geometry.similarity()
    rotation_drift = {}
    for name, candidate in (
        ("centre_only", reg),
        ("robust_sim3", fit),
    ):
        angles = []
        predicted_poses = bundle["camera_poses"].astype(np.float64)
        supplied_poses = bundle["input_camera_poses"].astype(np.float64)
        for frame in range(len(predicted_poses)):
            relative = (candidate["rotation"] @ predicted_poses[frame, :3, :3]).T @ (
                colmap_rotation @ supplied_poses[frame, :3, :3]
            )
            angles.append(
                float(
                    np.degrees(
                        np.arccos(
                            np.clip(
                                (np.trace(relative) - 1.0) / 2.0,
                                -1.0,
                                1.0,
                            )
                        )
                    )
                )
            )
        x = np.arange(len(angles), dtype=np.float64)
        slope, _ = np.polyfit(x, angles, 1)
        correlation = float(np.corrcoef(x, angles)[0, 1])
        rotation_drift[name] = {
            "min_deg": round(float(min(angles)), 4),
            "max_deg": round(float(max(angles)), 4),
            "range_deg": round(float(max(angles) - min(angles)), 4),
            "slope_deg_per_frame": round(float(slope), 6),
            "correlation": round(correlation, 6),
            "systematic": bool(
                abs(correlation) > 0.7 and abs(slope) * len(angles) > 0.2
            ),
        }
    split_stable = bool(
        movement["p95_m"] <= 0.025
        and movement["max_m"] <= 0.025
        and not any(record["systematic"] for record in rotation_drift.values())
    )
    return {
        "predicted_samples": len(predicted),
        "training_landmarks": int(mask.sum()),
        "landmark_sides": {
            side: int((mask & (labels["side"] == side)).sum())
            for side in common.geometry.SIDE_BINS
        },
        "landmark_height_range_m": [
            round(float(labels["elevation"][mask].min()), 4),
            round(float(labels["elevation"][mask].max()), 4),
        ],
        "landmarks_excluded_held_out_blocks": [4, 5, 10, 11],
        "centre_only": {
            "scale": round(reg["scale"], 6),
            "rotation_deg": round(reg["relative_rotation_deg"], 6),
        },
        "robust_sim3": fit,
        "split_half": {
            "fit_a": fit_a,
            "fit_b": fit_b,
            "typical_wall_points": len(typical),
            "movement_between_halves": movement,
            "movement_centre_to_robust": full_movement,
            "rotation_drift": rotation_drift,
            "stable": split_stable,
            "stop_threshold_m": 0.025,
        },
        "up": up_receipts(bundle, reg),
        "pass": split_stable,
    }


def _apply_relative_similarity(
    room_points: np.ndarray, base: dict, target: dict
) -> np.ndarray:
    """Move points from ``base`` room frame to ``target`` room frame once."""
    points = np.asarray(room_points, dtype=np.float64)
    predicted = ((points - base["translation"]) / base["scale"]) @ base["rotation"]
    moved = (
        target["scale"] * (predicted.reshape(-1, 3) @ target["rotation"].T)
        + target["translation"]
    )
    return moved.reshape(points.shape)


def alignment_score(
    bundle: dict,
    setup: dict,
    reg: dict,
    fit: dict,
    prepared: dict,
) -> dict:
    import score_surface

    base = score_surface.build_mesh(bundle, reg)
    supported = np.ones(len(base["triangles"]), dtype=bool)
    centre_mesh = {
        "triangles": base["triangles"],
        "ownership": base["ownership"],
        "supported": supported,
    }
    robust_mesh = {
        "triangles": _apply_relative_similarity(base["triangles"], reg, fit),
        "ownership": base["ownership"],
        "supported": supported,
    }
    adapter = common.grid_adapter()
    centre_eval = scoring.evaluate_mesh(
        centre_mesh,
        setup,
        prepared,
        bundle,
        reg,
        adapter,
        0.05,
    )
    robust_eval = scoring.evaluate_mesh(
        robust_mesh,
        setup,
        prepared,
        bundle,
        fit,
        adapter,
        0.05,
    )
    gate = scoring.advance_gate(robust_eval, centre_eval)
    return {
        "centre_only": {
            "bias": centre_eval["bias"]["summary"],
            "strict_over_all": centre_eval["transfer"]["all"]["strict_over_all"],
            "within_3px_over_all": centre_eval["transfer"]["all"][
                "within_3px_over_all"
            ],
            "depth_order_fail": centre_eval["transfer"]["all"]["depth_order_fail"],
        },
        "robust_sim3": {
            "bias": robust_eval["bias"]["summary"],
            "strict_over_all": robust_eval["transfer"]["all"]["strict_over_all"],
            "within_3px_over_all": robust_eval["transfer"]["all"][
                "within_3px_over_all"
            ],
            "depth_order_fail": robust_eval["transfer"]["all"]["depth_order_fail"],
        },
        "advance_gate": gate,
        "note": (
            "#401 0.0761 m used a different held-out set and cannot replace "
            "the #400 score; no alignment gain is claimed without Advance"
        ),
    }


def run() -> dict:
    bundle = common.load_bundle()
    reg = common.registration(bundle)
    setup = scoring.setup()
    prepared = scoring.prepare_trials(setup, bundle)
    adapter = undistortion_adapter_checks(bundle, reg)
    poses = pose_and_transform_checks(bundle, reg)
    anchors = anchor_split_and_alignment(bundle, setup, reg)
    alignment = alignment_score(bundle, setup, reg, anchors["robust_sim3"], prepared)
    alignment["advance_gate"]["checks"]["split_half_stable"] = anchors["split_half"][
        "stable"
    ]
    alignment["advance_gate"]["advance"] = bool(
        alignment["advance_gate"]["advance"] and anchors["split_half"]["stable"]
    )
    anchors["robust_sim3"] = _fit_summary(anchors["robust_sim3"])
    anchors["split_half"]["fit_a"] = _fit_summary(anchors["split_half"]["fit_a"])
    anchors["split_half"]["fit_b"] = _fit_summary(anchors["split_half"]["fit_b"])
    return {
        "schema_version": 1,
        "issue": 407,
        "stage": "0.2-0.4",
        "status": "undistortion/crop adapter, pose gauge, robust Sim(3) and split-half",
        "labels_hash": setup["hash"],
        "labels_hash_matches_400": setup["hash"].startswith("14c96555"),
        "reserved_wall_labels": int(
            (setup["labels"]["wall"] & setup["labels"]["reserved"]).sum()
        ),
        "trials": prepared["count"],
        "adapter_checks": adapter,
        "pose_and_transform": poses,
        "anchor_split_and_alignment": anchors,
        "alignment_score": alignment,
        "operator_approved": False,
    }


if __name__ == "__main__":
    payload = run()
    common.write_json(common.PROVENANCE / "stage0_frame.json", payload)
    print(
        "STAGE0_FRAME "
        f"adapter_pass={payload['adapter_checks']['pass']} "
        f"pose_checks={all(payload['pose_and_transform']['checks'].values())} "
        f"split_stable={payload['anchor_split_and_alignment']['pass']} "
        f"advance={payload['alignment_score']['advance_gate']['advance']}"
    )
