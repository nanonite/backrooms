#!/usr/bin/env python3
"""Stage 1 mesh/sample primitives on the cached #404 depth maps."""

from __future__ import annotations

import cv2
import dense_common as common
import numpy as np

GRAZING_COS_MIN = 0.25
CONFIDENCE_DROP_FRACTION = 0.20
AXIAL_MAD_CLAMP_M = (0.02, 0.05)


def frame_names(bundle: dict) -> list[str]:
    return [str(value) for value in bundle["frame_names"]]


def select_training_views(bundle: dict, reg: dict) -> dict:
    names = frame_names(bundle)
    bridge = common.read_json(common.BRIDGE)
    centres = np.array([c["centre_godot"] for c in bridge["cameras"]])
    _, _, vt = np.linalg.svd(centres - centres.mean(axis=0), full_matrices=False)
    lateral = (centres - centres.mean(axis=0)) @ vt[1]
    path = common.geometry.path_arrays(bridge)
    sharpness = []
    for name in names:
        raw = cv2.imread(str(common.ma_common.FRAMES_DIR / name), cv2.IMREAD_GRAYSCALE)
        if raw is None:
            raise RuntimeError(f"missing frame {name}")
        small = cv2.resize(raw, (480, 270), interpolation=cv2.INTER_AREA)
        sharpness.append(float(cv2.Laplacian(small, cv2.CV_64F).var()))
    training = list(range(15))
    median_sharp = float(np.median([sharpness[i] for i in training]))
    best = None
    for start in range(15 - 4 + 1):
        indices = list(range(start, start + 4))
        spread = float(lateral[indices].max() - lateral[indices].min())
        min_sharp = min(sharpness[i] for i in indices)
        all_sharp = all(sharpness[i] >= median_sharp for i in indices)
        if all_sharp and (best is None or spread * min_sharp > best["score"]):
            best = {
                "indices": indices,
                "names": [names[i] for i in indices],
                "lateral_spread_m": round(spread, 4),
                "min_sharpness": round(min_sharp, 2),
                "score": spread * min_sharp,
            }
    if best is None:
        raise RuntimeError("no four consecutive sharp training views")
    stations = [float(path["arc"][i]) for i in best["indices"]]
    best["stations_m"] = [round(value, 4) for value in stations]
    best["segment_station_m"] = [
        round(min(stations) - 1.0, 4),
        round(max(stations) + 1.0, 4),
    ]
    best["training_frame_indices"] = training
    best["median_training_sharpness"] = round(median_sharp, 2)
    best["all_sharpness"] = [round(value, 2) for value in sharpness]
    best["lateral_coordinates_m"] = [round(float(value), 4) for value in lateral]
    return best


def pixel_grid(height: int, width: int) -> np.ndarray:
    grid_x, grid_y = np.meshgrid(
        np.arange(width, dtype=np.float64),
        np.arange(height, dtype=np.float64),
    )
    return np.stack([grid_x, grid_y], axis=-1)


def _sample_indices(length: int, stride: int, include_end: bool = False) -> np.ndarray:
    indices = np.arange(0, length, stride, dtype=np.int64)
    if include_end and indices[-1] != length - 1:
        indices = np.concatenate([indices, [length - 1]])
    return indices


def smooth_depth_residual_m(
    depth_z: np.ndarray, mask: np.ndarray, scale: float
) -> tuple[np.ndarray, np.ndarray]:
    """Second-difference predictor in camera Z, converted to room metres."""
    depth_m = depth_z.astype(np.float64) * scale
    valid = mask & np.isfinite(depth_m) & (depth_m > 0.0)
    padded = np.pad(depth_m, 1, mode="constant", constant_values=np.nan)
    padded[~np.pad(valid, 1, mode="constant", constant_values=False)] = np.nan
    left = padded[1:-1, :-2]
    right = padded[1:-1, 2:]
    up = padded[:-2, 1:-1]
    down = padded[2:, 1:-1]
    pred_x = 0.5 * (left + right)
    pred_y = 0.5 * (up + down)
    residual_x = np.abs(depth_m - pred_x)
    residual_y = np.abs(depth_m - pred_y)
    both_x = np.isfinite(residual_x)
    both_y = np.isfinite(residual_y)
    residual = np.where(both_x & both_y, 0.5 * (residual_x + residual_y), np.nan)
    residual = np.where(
        ~both_x & both_y, residual_y, np.where(both_x & ~both_y, residual_x, residual)
    )
    residual = np.where(np.isfinite(residual), residual, 0.0)
    return residual, valid


def training_jump_threshold(bundle: dict, reg: dict, frame_indices: list[int]) -> dict:
    samples = []
    for frame in frame_indices:
        residual, valid = smooth_depth_residual_m(
            bundle["depth_z"][frame][..., 0].astype(np.float64),
            bundle["mask"][frame].astype(bool),
            reg["scale"],
        )
        values = residual[valid]
        if len(values):
            samples.append(values[::17])
    pooled = np.concatenate(samples) if samples else np.array([0.0])
    median = float(np.median(pooled))
    mad = float(np.median(np.abs(pooled - median)))
    robust = median + 4.0 * 1.4826 * mad
    threshold = float(np.clip(robust, 0.02, 0.06))
    return {
        "threshold_m": round(threshold, 5),
        "median_m": round(median, 5),
        "mad_m": round(mad, 5),
        "p95_m": round(float(np.percentile(pooled, 95)), 5),
        "p99_m": round(float(np.percentile(pooled, 99)), 5),
        "samples": len(pooled),
    }


def _grid_normals(points: np.ndarray, valid: np.ndarray) -> np.ndarray:
    dx_right = np.roll(points, -1, axis=1) - points
    dx_left = points - np.roll(points, 1, axis=1)
    valid_right = np.roll(valid, -1, axis=1)
    valid_left = np.roll(valid, 1, axis=1)
    dx = np.where(
        valid_right[..., None],
        dx_right,
        np.where(valid_left[..., None], dx_left, 0.0),
    )
    valid_x = valid_right | valid_left
    dy_down = np.roll(points, -1, axis=0) - points
    dy_up = points - np.roll(points, 1, axis=0)
    valid_down = np.roll(valid, -1, axis=0)
    valid_up = np.roll(valid, 1, axis=0)
    dy = np.where(
        valid_down[..., None],
        dy_down,
        np.where(valid_up[..., None], dy_up, 0.0),
    )
    valid_y = valid_down | valid_up
    normals = np.cross(dx, dy)
    length = np.linalg.norm(normals, axis=-1)
    good = valid & valid_x & valid_y & (length > 1e-12)
    normals = normals / np.maximum(length, 1e-12)[..., None]
    return normals, good


def _confidence_rank(
    depth_z: np.ndarray, confidence: np.ndarray, valid: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    rank = np.zeros(depth_z.shape, dtype=np.float64)
    keep = np.zeros(depth_z.shape, dtype=bool)
    values = depth_z[valid]
    if len(values) == 0:
        return rank, keep
    edges = np.quantile(values, np.linspace(0.0, 1.0, 11))
    edges = np.unique(edges)
    bands = np.digitize(depth_z, edges[1:-1], right=False)
    for band in np.unique(bands[valid]):
        selected = valid & (bands == band)
        count = int(selected.sum())
        if count == 0:
            continue
        confs = confidence[selected]
        order = np.argsort(-confs, kind="stable")
        ranks = np.empty(count, dtype=np.float64)
        ranks[order] = np.arange(count, dtype=np.float64) / max(count - 1, 1)
        ranks = 1.0 - ranks
        rank[selected] = ranks
        keep[selected] = ranks >= CONFIDENCE_DROP_FRACTION
    return rank, keep


def load_surface_frame(
    bundle: dict,
    reg: dict,
    frame: int,
    jump_threshold_m: float,
) -> dict:
    depth_z = bundle["depth_z"][frame][..., 0].astype(np.float64)
    mask = bundle["mask"][frame].astype(bool) & np.isfinite(depth_z) & (depth_z > 0.0)
    intrinsics = bundle["intrinsics"][frame].astype(np.float64)
    pose = bundle["camera_poses"][frame].astype(np.float64)
    height, width = depth_z.shape
    pixels = pixel_grid(height, width)
    points_pred = common.unproject_world(depth_z, intrinsics, pose, pixels)
    points_room = common.apply_similarity(points_pred, reg)
    normals_pred, normals_ok = _grid_normals(points_pred, mask)
    normals_room = common.rotate_normals(normals_pred, reg)
    centres_room = common.apply_similarity(pose[:3, 3].reshape(1, 3), reg)[0]
    rotation_room = reg["rotation"] @ pose[:3, :3]
    view = centres_room - points_room
    view_norm = np.linalg.norm(view, axis=-1, keepdims=True)
    incidence = np.abs(
        np.einsum("ijk,ijk->ij", normals_room, view)
        / np.maximum(view_norm[..., 0], 1e-12)
    )
    incidence = np.where(normals_ok, incidence, 0.0)
    residual, smooth_valid = smooth_depth_residual_m(depth_z, mask, reg["scale"])
    smooth_ok = smooth_valid & (residual <= jump_threshold_m)
    grazing_ok = mask & normals_ok & (incidence >= GRAZING_COS_MIN)
    confidence = bundle["conf"][frame].astype(np.float64)
    confidence_rank, confidence_ok = _confidence_rank(depth_z, confidence, mask)
    return {
        "frame": frame,
        "name": str(bundle["frame_names"][frame]),
        "depth_z": depth_z,
        "depth_m": depth_z * reg["scale"],
        "mask": mask,
        "pixels": pixels,
        "points_pred": points_pred,
        "points_room": points_room,
        "normals_room": normals_room,
        "normals_ok": normals_ok,
        "incidence_cos": incidence,
        "residual_m": residual,
        "smooth_ok": smooth_ok,
        "grazing_ok": grazing_ok,
        "confidence": confidence,
        "confidence_rank": confidence_rank,
        "confidence_ok": confidence_ok,
        "intrinsics": intrinsics,
        "pose_pred": pose,
        "centre_room": centres_room,
        "rotation_room": rotation_room,
        "scale": reg["scale"],
    }


def triangulate_grid(
    points_room: np.ndarray,
    valid: np.ndarray,
    max_edge_m: float = common.MAX_EDGE_M,
) -> tuple[np.ndarray, np.ndarray]:
    """Two triangles per valid quad, dropping long edges; returns tri, cell ids."""
    height, width = valid.shape
    rows, columns = np.meshgrid(
        np.arange(height - 1), np.arange(width - 1), indexing="ij"
    )
    rows = rows.ravel()
    columns = columns.ravel()
    corners = np.stack(
        [
            valid[rows, columns],
            valid[rows, columns + 1],
            valid[rows + 1, columns + 1],
            valid[rows + 1, columns],
        ],
        axis=1,
    )
    keep = corners.all(axis=1)
    rows, columns = rows[keep], columns[keep]
    tl = points_room[rows, columns]
    tr = points_room[rows, columns + 1]
    br = points_room[rows + 1, columns + 1]
    bl = points_room[rows + 1, columns]
    first = np.stack([tl, tr, br], axis=1)
    second = np.stack([tl, br, bl], axis=1)
    triangles = np.concatenate([first, second], axis=0)
    cell_ids = np.concatenate(
        [
            rows * (width - 1) + columns,
            rows * (width - 1) + columns,
        ]
    )
    edges = np.stack(
        [
            np.linalg.norm(triangles[:, 1] - triangles[:, 0], axis=1),
            np.linalg.norm(triangles[:, 2] - triangles[:, 1], axis=1),
            np.linalg.norm(triangles[:, 0] - triangles[:, 2], axis=1),
        ],
        axis=1,
    )
    keep_tri = edges.max(axis=1) <= max_edge_m
    return triangles[keep_tri], cell_ids[keep_tri]


def build_depth_mesh(
    frames: list[dict],
    stride: int,
    jump_filter: bool = True,
    confidence_filter: bool = False,
    ownership_ids: list[int] | None = None,
) -> dict:
    triangles = []
    ownership = []
    supported = []
    if ownership_ids is None:
        ownership_ids = [frame["frame"] for frame in frames]
    for frame, owner in zip(frames, ownership_ids):
        valid = frame["mask"].copy()
        if jump_filter:
            valid &= frame["smooth_ok"] & frame["grazing_ok"]
        if confidence_filter:
            valid &= frame["confidence_ok"]
        # The frame components on the grid are full resolution; sub-sample.
        rows = _sample_indices(valid.shape[0], stride)
        columns = _sample_indices(valid.shape[1], stride)
        sub_points = frame["points_room"][np.ix_(rows, columns)]
        sub_valid = valid[np.ix_(rows, columns)]
        tri, _ = triangulate_grid(sub_points, sub_valid)
        if len(tri):
            triangles.append(tri)
            ownership.append(np.full(len(tri), owner, dtype=np.int16))
            supported.append(np.ones(len(tri), dtype=bool))
    if not triangles:
        raise RuntimeError("no valid depth triangles")
    triangles_array = np.concatenate(triangles)
    return {
        "triangles": triangles_array,
        "ownership": np.concatenate(ownership),
        "supported": np.concatenate(supported),
        "metadata": {
            "stride": stride,
            "jump_filter": jump_filter,
            "confidence_filter": confidence_filter,
            "frames": len(frames),
        },
    }
