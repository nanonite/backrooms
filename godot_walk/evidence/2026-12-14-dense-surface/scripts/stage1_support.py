#!/usr/bin/env python3
"""Stage 1.2 confidence/grazing/discontinuity masks and multi-view support."""

from __future__ import annotations

import dense_common as common
import numpy as np

PARALLAX_MIN_DEG = 3.0
ROUNDTRIP_MAX_PX = 2.0
NEAR_DUPLICATE_BASELINE_M = 0.30


def sample_indices(length: int, stride: int) -> np.ndarray:
    return np.arange(0, length, stride, dtype=np.int64)


def project_room(points: np.ndarray, frame: dict) -> tuple[np.ndarray, np.ndarray]:
    offset = points - frame["centre_room"]
    camera = offset @ frame["rotation_room"]
    depth = camera[..., 2]
    safe = np.where(np.abs(depth) < 1e-9, 1e-9, depth)
    matrix = frame["intrinsics"]
    pixels = np.stack(
        [
            matrix[0, 0] * camera[..., 0] / safe + matrix[0, 2],
            matrix[1, 1] * camera[..., 1] / safe + matrix[1, 2],
        ],
        axis=-1,
    )
    return pixels, depth


def unproject_room(pixels: np.ndarray, depth_m: np.ndarray, frame: dict) -> np.ndarray:
    matrix = frame["intrinsics"]
    x = (pixels[..., 0] - matrix[0, 2]) / matrix[0, 0]
    y = (pixels[..., 1] - matrix[1, 2]) / matrix[1, 1]
    camera = np.stack([x * depth_m, y * depth_m, depth_m], axis=-1)
    return frame["centre_room"] + camera @ frame["rotation_room"].T


def _view_clusters(frames: list[dict]) -> dict[int, int]:
    centres = np.array([frame["centre_room"] for frame in frames])
    clusters: dict[int, int] = {}
    next_id = 0
    for index, frame in enumerate(frames):
        assigned = None
        for prior in range(index):
            if (
                np.linalg.norm(centres[index] - centres[prior])
                < NEAR_DUPLICATE_BASELINE_M
            ):
                assigned = clusters[frames[prior]["frame"]]
                break
        if assigned is None:
            assigned = next_id
            next_id += 1
        clusters[frame["frame"]] = assigned
    return clusters


def _parallax_deg(points: np.ndarray, source: dict, neighbour: dict) -> np.ndarray:
    one = points - source["centre_room"]
    two = points - neighbour["centre_room"]
    dot = np.einsum("ij,ij->i", one, two)
    norm = np.linalg.norm(one, axis=1) * np.linalg.norm(two, axis=1)
    cosine = np.clip(dot / np.maximum(norm, 1e-12), -1.0, 1.0)
    return np.degrees(np.arccos(cosine))


def _pair_measurements(
    source: dict,
    neighbour: dict,
    points: np.ndarray,
    pixels_source: np.ndarray,
    tolerance_m: float | None,
) -> dict:
    pixels_j, depth_j = project_room(points, neighbour)
    height, width = neighbour["depth_m"].shape
    columns = np.rint(pixels_j[:, 0]).astype(np.int64)
    rows = np.rint(pixels_j[:, 1]).astype(np.int64)
    inside = (columns >= 0) & (columns < width) & (rows >= 0) & (rows < height)
    safe_columns = np.clip(columns, 0, width - 1)
    safe_rows = np.clip(rows, 0, height - 1)
    observed_mask = neighbour["mask"][safe_rows, safe_columns]
    observed_depth = neighbour["depth_m"][safe_rows, safe_columns]
    valid = inside & observed_mask & (depth_j > 0.05)
    pixel_ok = (
        inside
        & neighbour["smooth_ok"][safe_rows, safe_columns]
        & neighbour["grazing_ok"][safe_rows, safe_columns]
    )
    back_world = unproject_room(
        pixels_j,
        np.where(valid, observed_depth, 0.0),
        neighbour,
    )
    pixels_back, depth_back = project_room(back_world, source)
    roundtrip = np.linalg.norm(pixels_back - pixels_source, axis=1)
    parallax = _parallax_deg(points, source, neighbour)
    difference = depth_j - observed_depth
    residual = np.abs(difference)
    result = {
        "inside": inside,
        "valid": valid,
        "pixel_ok": pixel_ok,
        "roundtrip_ok": valid & (depth_back > 0.05) & (roundtrip <= ROUNDTRIP_MAX_PX),
        "parallax_ok": inside & (parallax >= PARALLAX_MIN_DEG),
        "residual_m": residual,
        "occluded": valid & (difference > (tolerance_m or 0.0)),
        "contradiction": valid & (difference < -(tolerance_m or 0.0)),
    }
    if tolerance_m is not None:
        result["axial_ok"] = valid & (residual <= tolerance_m)
        result["vote"] = (
            valid
            & pixel_ok
            & result["roundtrip_ok"]
            & result["parallax_ok"]
            & result["axial_ok"]
        )
    return result


def estimate_axial_tolerance(frames: list[dict]) -> dict:
    residuals = []
    for source in frames:
        mask = (
            source["mask"]
            & source["smooth_ok"]
            & source["grazing_ok"]
            & source["confidence_ok"]
        )
        rows, columns = np.nonzero(mask)
        if not len(rows):
            continue
        rows = rows[::5]
        columns = columns[::5]
        points = source["points_room"][rows, columns]
        source_pixels = source["pixels"][rows, columns]
        for neighbour in frames:
            if neighbour["frame"] == source["frame"]:
                continue
            pair = _pair_measurements(
                source,
                neighbour,
                points,
                source_pixels,
                tolerance_m=None,
            )
            selected = (
                pair["valid"]
                & pair["pixel_ok"]
                & pair["roundtrip_ok"]
                & pair["parallax_ok"]
            )
            if selected.any():
                residuals.append(pair["residual_m"][selected])
    pooled = np.concatenate(residuals) if residuals else np.array([0.0])
    median = float(np.median(pooled))
    mad = float(np.median(np.abs(pooled - median)))
    tolerance = float(
        np.clip(
            2.0 * mad,
            common.TRAINING_DEPTH_TOLERANCE_RANGE_M[0],
            common.TRAINING_DEPTH_TOLERANCE_RANGE_M[1],
        )
    )
    return {
        "samples": len(pooled),
        "median_abs_residual_m": round(median, 5),
        "mad_m": round(mad, 5),
        "p95_abs_residual_m": round(float(np.percentile(pooled, 95)), 5),
        "tolerance_m": round(tolerance, 5),
        "clamp_m": list(common.TRAINING_DEPTH_TOLERANCE_RANGE_M),
    }


def compute_support(
    frames: list[dict],
    stride: int,
    tolerance_m: float,
) -> dict:
    clusters = _view_clusters(frames)
    frame_results = {}
    for source in frames:
        rows = sample_indices(source["depth_m"].shape[0], stride)
        columns = sample_indices(source["depth_m"].shape[1], stride)
        grid_mask = (
            source["mask"]
            & source["smooth_ok"]
            & source["grazing_ok"]
            & source["confidence_ok"]
        )[np.ix_(rows, columns)]
        grid_points = source["points_room"][np.ix_(rows, columns)]
        grid_pixels = source["pixels"][np.ix_(rows, columns)]
        grid_support = np.zeros(grid_mask.shape, dtype=bool)
        grid_votes = np.zeros(grid_mask.shape, dtype=np.int16)
        grid_contradiction = np.zeros(grid_mask.shape, dtype=bool)
        grid_occluded = np.zeros(grid_mask.shape, dtype=bool)
        source_rows, source_columns = np.nonzero(grid_mask)
        points = grid_points[source_rows, source_columns]
        source_pixels = grid_pixels[source_rows, source_columns]
        vote_count = np.zeros(len(source_rows), dtype=np.int16)
        cluster_votes: dict[int, np.ndarray] = {}
        contradiction = np.zeros(len(source_rows), dtype=bool)
        occluded = np.zeros(len(source_rows), dtype=bool)
        pair_stats = {}
        for neighbour in frames:
            if neighbour["frame"] == source["frame"]:
                continue
            pair = _pair_measurements(
                source,
                neighbour,
                points,
                source_pixels,
                tolerance_m,
            )
            cluster = clusters[neighbour["frame"]]
            if cluster not in cluster_votes:
                cluster_votes[cluster] = np.zeros(len(source_rows), dtype=bool)
            cluster_votes[cluster] |= pair["vote"]
            contradiction |= pair["contradiction"]
            occluded |= pair["occluded"]
            pair_stats[neighbour["frame"]] = {
                "valid": int(pair["valid"].sum()),
                "vote": int(pair["vote"].sum()),
                "contradiction": int(pair["contradiction"].sum()),
                "occluded": int(pair["occluded"].sum()),
                "parallax_ok": int(pair["parallax_ok"].sum()),
                "roundtrip_ok": int(pair["roundtrip_ok"].sum()),
            }
        for mask in cluster_votes.values():
            vote_count += mask.astype(np.int16)
        supported = (vote_count >= 1) & ~contradiction
        grid_support[source_rows, source_columns] = supported
        grid_votes[source_rows, source_columns] = vote_count
        grid_contradiction[source_rows, source_columns] = contradiction
        grid_occluded[source_rows, source_columns] = occluded
        surviving = int(grid_mask.sum())
        frame_results[source["frame"]] = {
            "rows": rows,
            "columns": columns,
            "grid_mask": grid_mask,
            "grid_support": grid_support,
            "grid_votes": grid_votes,
            "grid_contradiction": grid_contradiction,
            "grid_occluded": grid_occluded,
            "stats": {
                "frame_pixels": int(source["mask"].size),
                "valid_depth_fraction": round(float(source["mask"].mean()), 6),
                "smooth_grazing_fraction": round(
                    float(
                        (
                            source["mask"] & source["smooth_ok"] & source["grazing_ok"]
                        ).mean()
                    ),
                    6,
                ),
                "confidence_kept_fraction": round(
                    float((source["mask"] & source["confidence_ok"]).mean()),
                    6,
                ),
                "surviving_samples": surviving,
                "supported_samples": int(supported.sum()),
                "supported_fraction_of_surviving": round(
                    float(supported.sum()) / max(surviving, 1), 6
                ),
                "unsupported_samples": int((~supported & ~contradiction).sum()),
                "contradiction_samples": int(contradiction.sum()),
                "occluded_samples": int(occluded.sum()),
                "discarded_pixel_fraction": round(
                    1.0
                    - float(np.count_nonzero(supported) * stride * stride)
                    / source["mask"].size,
                    6,
                ),
                "vote_histogram": {
                    str(key): int((vote_count == key).sum())
                    for key in sorted(set(vote_count.tolist()))
                },
            },
            "pairs": pair_stats,
        }
    return {
        "stride": stride,
        "tolerance_m": tolerance_m,
        "parallax_min_deg": PARALLAX_MIN_DEG,
        "roundtrip_max_px": ROUNDTRIP_MAX_PX,
        "near_duplicate_baseline_m": NEAR_DUPLICATE_BASELINE_M,
        "view_clusters": {str(key): value for key, value in clusters.items()},
        "frames": frame_results,
    }


def mesh_from_support(
    frames: list[dict],
    support: dict,
    mask_only: bool = False,
) -> dict:
    triangles = []
    ownership = []
    supported = []
    stride = support["stride"]
    for frame in frames:
        entry = support["frames"][frame["frame"]]
        rows = entry["rows"]
        columns = entry["columns"]
        grid_points = frame["points_room"][np.ix_(rows, columns)]
        if mask_only:
            valid = entry["grid_mask"]
        else:
            valid = entry["grid_support"]
        from stage1_mesh import triangulate_grid

        tri, _ = triangulate_grid(grid_points, valid)
        if len(tri):
            triangles.append(tri)
            ownership.append(np.full(len(tri), frame["frame"], dtype=np.int16))
            supported.append(np.ones(len(tri), dtype=bool))
    if not triangles:
        raise RuntimeError("no triangles from support mask")
    return {
        "triangles": np.concatenate(triangles),
        "ownership": np.concatenate(ownership),
        "supported": np.concatenate(supported),
        "metadata": {
            "stride": stride,
            "mask_only": mask_only,
            "frames": len(frames),
        },
    }
