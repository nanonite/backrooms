#!/usr/bin/env python3
"""Stage 1.3 sparse projective TSDF over supported depth samples."""

from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree
from skimage import measure

VOXEL_SIZE_M = 0.02
TRUNCATION_M = 0.06


def _sample_frame_arrays(frame: dict, rows: np.ndarray, columns: np.ndarray) -> dict:
    index = np.ix_(rows, columns)
    return {
        "frame": frame["frame"],
        "rows": rows,
        "columns": columns,
        "points": frame["points_room"][index],
        "depth_m": frame["depth_m"][index],
        "mask": frame["mask"][index],
        "smooth_ok": frame["smooth_ok"][index],
        "grazing_ok": frame["grazing_ok"][index],
        "confidence_rank": frame["confidence_rank"][index],
        "incidence": frame["incidence_cos"][index],
        "centre": frame["centre_room"],
        "rotation": frame["rotation_room"],
        "intrinsics": frame["intrinsics"],
    }


def _sampled_frames(
    frames: list[dict],
    support: dict,
    exclude: int | None,
) -> list[dict]:
    output = []
    for frame in frames:
        if exclude is not None and frame["frame"] == exclude:
            continue
        entry = support["frames"][frame["frame"]]
        output.append(_sample_frame_arrays(frame, entry["rows"], entry["columns"]))
    return output


def _bbox(sampled: list[dict], support: dict, pad_m: float) -> dict:
    points = []
    for frame in sampled:
        entry = support["frames"][frame["frame"]]
        grid = frame["points"][entry["grid_support"]]
        if len(grid):
            points.append(grid)
    if not points:
        raise RuntimeError("no supported points for TSDF")
    stacked = np.concatenate(points, axis=0)
    low = stacked.min(axis=0) - pad_m
    high = stacked.max(axis=0) + pad_m
    return {"low": low, "high": high, "points": len(stacked)}


def _voxel_labels(
    points: np.ndarray,
    frame: dict,
    stride: int,
    support_grid: np.ndarray,
) -> dict:
    offset = points - frame["centre"]
    camera = offset @ frame["rotation"]
    depth = camera[:, 2]
    safe = np.where(np.abs(depth) < 1e-9, 1e-9, depth)
    matrix = frame["intrinsics"]
    u = matrix[0, 0] * camera[:, 0] / safe + matrix[0, 2]
    v = matrix[1, 1] * camera[:, 1] / safe + matrix[1, 2]
    height, width = support_grid.shape
    columns = np.rint((u - frame["columns"][0]) / stride).astype(np.int64)
    rows = np.rint((v - frame["rows"][0]) / stride).astype(np.int64)
    inside = (
        (depth > 0.05)
        & (columns >= 0)
        & (columns < width)
        & (rows >= 0)
        & (rows < height)
    )
    safe_columns = np.clip(columns, 0, width - 1)
    safe_rows = np.clip(rows, 0, height - 1)
    return {
        "depth": depth,
        "inside": inside,
        "rows": safe_rows,
        "columns": safe_columns,
    }


def _integrate_chunk(
    voxel_points: np.ndarray,
    sampled: list[dict],
    support: dict,
    stride: int,
    truncation_m: float,
    voxel_size_m: float,
) -> dict:
    count = len(voxel_points)
    weight_sum = np.zeros(count, dtype=np.float32)
    tsdf_sum = np.zeros(count, dtype=np.float32)
    camera_mask = np.zeros(count, dtype=np.uint16)
    free_space_mask = np.zeros(count, dtype=np.uint16)
    min_obs = np.full(count, np.inf, dtype=np.float32)
    max_obs = np.full(count, -np.inf, dtype=np.float32)
    for bit, frame in enumerate(sampled):
        entry = support["frames"][frame["frame"]]
        labels = _voxel_labels(voxel_points, frame, stride, entry["grid_support"])
        inside = labels["inside"]
        if inside.any():
            selected = np.nonzero(inside)[0]
            rows = labels["rows"][selected]
            columns = labels["columns"][selected]
            depth = labels["depth"][selected]
            obs = frame["depth_m"][rows, columns]
            observed = frame["mask"][rows, columns] & (obs > 0.0)
            smooth = frame["smooth_ok"][rows, columns]
            grazing = frame["grazing_ok"][rows, columns]
            observation_valid = observed & smooth & grazing
            supported = entry["grid_support"][rows, columns]
            difference = obs - depth
            delta = difference / truncation_m
            band = observation_valid & supported & (np.abs(delta) <= 1.0)
            if band.any():
                band_rows = selected[band]
                weights = (
                    frame["confidence_rank"][rows[band], columns[band]]
                    * frame["incidence"][rows[band], columns[band]]
                ).astype(np.float32)
                weight_sum[band_rows] += weights
                tsdf_sum[band_rows] += weights * np.clip(delta[band], -1.0, 1.0).astype(
                    np.float32
                )
                camera_mask[band_rows] |= np.uint16(1 << bit)
                obs_band = obs[band].astype(np.float32)
                min_obs[band_rows] = np.minimum(min_obs[band_rows], obs_band)
                max_obs[band_rows] = np.maximum(max_obs[band_rows], obs_band)
            free = observation_valid & (delta > 1.0)
            if free.any():
                free_space_mask[selected[free]] |= np.uint16(1 << bit)
    return {
        "weight_sum": weight_sum,
        "tsdf_sum": tsdf_sum,
        "camera_mask": camera_mask,
        "free_space_mask": free_space_mask,
        "min_obs": min_obs,
        "max_obs": max_obs,
    }


def _popcount(values: np.ndarray) -> np.ndarray:
    result = np.zeros(values.shape, dtype=np.uint8)
    work = values.copy()
    while np.any(work):
        result += (work & 1).astype(np.uint8)
        work >>= 1
    return result


def fuse_tsdf(
    frames: list[dict],
    support: dict,
    exclude: int | None = None,
    voxel_size_m: float = VOXEL_SIZE_M,
    truncation_m: float = TRUNCATION_M,
) -> dict:
    stride = support["stride"]
    sampled = _sampled_frames(frames, support, exclude)
    bbox = _bbox(sampled, support, pad_m=max(truncation_m, voxel_size_m * 2.0))
    origin = bbox["low"]
    extent = bbox["high"] - bbox["low"]
    dims = np.maximum(np.ceil(extent / voxel_size_m).astype(int) + 1, 1)
    volume_shape = tuple(int(value) for value in dims)
    weight_sum = np.zeros(volume_shape, dtype=np.float32)
    tsdf_sum = np.zeros(volume_shape, dtype=np.float32)
    camera_mask = np.zeros(volume_shape, dtype=np.uint16)
    free_mask = np.zeros(volume_shape, dtype=np.uint16)
    spread = np.zeros(volume_shape, dtype=np.float32)
    chunk = 8
    xs = origin[0] + np.arange(volume_shape[0]) * voxel_size_m
    ys = origin[1] + np.arange(volume_shape[1]) * voxel_size_m
    for start in range(0, volume_shape[2], chunk):
        stop = min(start + chunk, volume_shape[2])
        zs = origin[2] + np.arange(start, stop) * voxel_size_m
        grid_x, grid_y, grid_z = np.meshgrid(xs, ys, zs, indexing="ij")
        points = np.stack([grid_x.ravel(), grid_y.ravel(), grid_z.ravel()], axis=1)
        result = _integrate_chunk(
            points,
            sampled,
            support,
            stride,
            truncation_m,
            voxel_size_m,
        )
        shape = grid_x.shape
        weight_sum[:, :, start:stop] = result["weight_sum"].reshape(shape)
        tsdf_sum[:, :, start:stop] = result["tsdf_sum"].reshape(shape)
        camera_mask[:, :, start:stop] = result["camera_mask"].reshape(shape)
        free_mask[:, :, start:stop] = result["free_space_mask"].reshape(shape)
        observed_spread = (result["max_obs"] - result["min_obs"]).reshape(shape)
        spread[:, :, start:stop] = np.where(
            np.isfinite(observed_spread) & (result["weight_sum"].reshape(shape) > 0),
            observed_spread,
            0.0,
        )
    support_volume = (weight_sum > 0) & (_popcount(camera_mask) >= 2) & (free_mask == 0)
    conflict_volume = (weight_sum > 0) & (free_mask != 0)
    volume = np.where(weight_sum > 0, tsdf_sum / np.maximum(weight_sum, 1e-12), 0.0)
    if not support_volume.any():
        raise RuntimeError("TSDF produced no supported cells")
    vertices, faces, _, _ = measure.marching_cubes(
        volume,
        level=0.0,
        spacing=(voxel_size_m, voxel_size_m, voxel_size_m),
        mask=support_volume,
        allow_degenerate=False,
    )
    vertices = vertices.astype(np.float64) + origin
    triangles = vertices[faces]
    centroids = triangles.mean(axis=1)
    supported_indices = np.argwhere(support_volume)
    supported_centres = origin + supported_indices * voxel_size_m
    nearest_supported = cKDTree(supported_centres).query(centroids, k=1)[1]
    nearest_cells = supported_indices[nearest_supported]
    face_source_masks = camera_mask[
        nearest_cells[:, 0], nearest_cells[:, 1], nearest_cells[:, 2]
    ]
    face_spread = spread[nearest_cells[:, 0], nearest_cells[:, 1], nearest_cells[:, 2]]
    face_support = np.ones(len(triangles), dtype=bool)
    face_normals = np.cross(
        triangles[:, 1] - triangles[:, 0],
        triangles[:, 2] - triangles[:, 0],
    )
    face_normals /= np.maximum(
        np.linalg.norm(face_normals, axis=1, keepdims=True), 1e-12
    )
    return {
        "triangles": triangles,
        "ownership": np.full(len(triangles), -1, dtype=np.int16),
        "supported": face_support,
        "source_masks": face_source_masks,
        "spread_m": face_spread,
        "face_normals": face_normals,
        "metadata": {
            "voxel_size_m": voxel_size_m,
            "truncation_m": truncation_m,
            "volume_shape": list(volume_shape),
            "voxels": int(np.prod(volume_shape)),
            "supported_voxels": int(support_volume.sum()),
            "conflict_voxels": int(conflict_volume.sum()),
            "supported_voxel_fraction": round(
                float(support_volume.sum()) / float(np.prod(volume_shape)),
                8,
            ),
            "mean_face_spread_m": round(float(np.mean(face_spread)), 5)
            if len(face_spread)
            else 0.0,
            "p95_face_spread_m": round(float(np.percentile(face_spread, 95)), 5)
            if len(face_spread)
            else 0.0,
            "source_camera_counts": {
                str(count): int((_popcount(face_source_masks) == count).sum())
                for count in sorted(set(_popcount(face_source_masks).tolist()))
            },
            "points_bbox": bbox["points"],
        },
    }
