#!/usr/bin/env python3
"""Pure-NumPy geometry for the #401 gravity/up reference experiment.

These helpers find a gravity axis from two independent kinds of scene
evidence:

* a **Manhattan vertical** from the normals of the dominant, near-vertical
  wall planes (the cross product of two vertical planes is vertical);
* a **horizontal plane axis** from the normal of a large plane whose normal is
  close to a supplied up hint (an overhang in the slot canyon, a floor or a
  ground plane).

Both are expressed in whatever frame the point cloud is in, so they can test a
COLMAP gauge that a centre-only similarity left rolled.
"""

from __future__ import annotations

import numpy as np


def normalise(vector: np.ndarray) -> np.ndarray:
    vector = np.asarray(vector, dtype=np.float64)
    length = float(np.linalg.norm(vector))
    if length <= 0.0:
        raise ValueError("cannot normalise a zero vector")
    return vector / length


def axis_angle_degrees(first: np.ndarray, second: np.ndarray) -> float:
    """Angle between two undirected axes, in degrees, in [0, 90]."""
    dot = abs(float(normalise(first) @ normalise(second)))
    return float(np.degrees(np.arccos(np.clip(dot, -1.0, 1.0))))


def angle_from_to_degrees(first: np.ndarray, second: np.ndarray) -> float:
    """Unsigned angle from ``first`` to ``second`` in [0, 180]."""
    first = normalise(first)
    second = normalise(second)
    cross = np.cross(first, second)
    return float(np.degrees(np.arctan2(np.linalg.norm(cross), float(first @ second))))


def signed_roll_degrees(
    start_up: np.ndarray, target_up: np.ndarray, axis: np.ndarray
) -> float:
    """Roll about ``axis`` that moves ``start_up`` toward ``target_up``."""
    axis = normalise(axis)
    start = normalise(start_up - (start_up @ axis) * axis)
    target = normalise(target_up - (target_up @ axis) * axis)
    angle = float(np.degrees(np.arccos(np.clip(start @ target, -1.0, 1.0))))
    if float(np.cross(start, target) @ axis) < 0.0:
        angle = -angle
    return angle


def rotation_between(source: np.ndarray, target: np.ndarray) -> np.ndarray:
    """Minimal right-handed rotation taking ``source`` onto ``target``."""
    source = normalise(source)
    target = normalise(target)
    cross = np.cross(source, target)
    sine = float(np.linalg.norm(cross))
    cosine = float(source @ target)
    if sine < 1e-12:
        if cosine > 0.0:
            return np.eye(3)
        helper = np.array([1.0, 0.0, 0.0])
        if abs(source[0]) > 0.9:
            helper = np.array([0.0, 1.0, 0.0])
        axis = normalise(np.cross(source, helper))
        return 2.0 * np.outer(axis, axis) - np.eye(3)
    skew = np.array(
        [
            [0.0, -cross[2], cross[1]],
            [cross[2], 0.0, -cross[0]],
            [-cross[1], cross[0], 0.0],
        ]
    )
    return np.eye(3) + skew + skew @ skew * ((1.0 - cosine) / (sine * sine))


def rotation_angle_degrees(rotation: np.ndarray) -> float:
    trace = float(np.trace(rotation))
    return float(np.degrees(np.arccos(np.clip((trace - 1.0) / 2.0, -1.0, 1.0))))


def _plane_from_triplet(points: np.ndarray, rng: np.random.Generator):
    indices = rng.choice(len(points), 3, replace=False)
    sample = points[indices]
    normal = np.cross(sample[1] - sample[0], sample[2] - sample[0])
    length = float(np.linalg.norm(normal))
    if length <= 1e-12:
        return None
    normal = normal / length
    return normal, -float(normal @ sample[0])


def ransac_plane(
    points: np.ndarray,
    threshold: float,
    iterations: int,
    rng: np.random.Generator,
    search_limit: int = 5000,
) -> dict:
    """Largest plane in ``points``; search on a subsample, score on all."""
    points = np.asarray(points, dtype=np.float64)
    search = points
    if len(points) > search_limit:
        search = points[rng.choice(len(points), search_limit, replace=False)]
    best = None
    best_count = -1
    for _ in range(iterations):
        candidate = _plane_from_triplet(search, rng)
        if candidate is None:
            continue
        normal, offset = candidate
        count = int((np.abs(points @ normal + offset) < threshold).sum())
        if count > best_count:
            best_count = count
            best = (normal, offset)
    if best is None:
        raise RuntimeError("RANSAC found no plane")
    return refine_plane(points, best[0], best[1], threshold)


def refine_plane(
    points: np.ndarray, normal: np.ndarray, offset: float, threshold: float
) -> dict:
    """Total-least-squares refit on the inliers of a plane hypothesis."""
    inliers = np.abs(points @ normal + offset) < threshold
    selected = points[inliers]
    centre = selected.mean(axis=0)
    _, _, vectors = np.linalg.svd(selected - centre)
    fitted = normalise(vectors[-1])
    fitted_offset = -float(fitted @ centre)
    residuals = np.abs(points @ fitted + fitted_offset)
    inliers = residuals < threshold
    return {
        "normal": fitted,
        "offset": fitted_offset,
        "inliers": inliers,
        "inlier_count": int(inliers.sum()),
        "median_residual": float(np.median(residuals[inliers])),
        "extent": np.ptp(selected, axis=0),
        "centre": centre,
    }


def iterative_planes(
    points: np.ndarray,
    threshold: float,
    count: int,
    rng: np.random.Generator,
    minimum_points: int = 100,
    iterations: int = 4000,
) -> list[dict]:
    """Repeated RANSAC: largest plane, remove its inliers, repeat."""
    remaining = np.asarray(points, dtype=np.float64)
    planes = []
    for _ in range(count):
        if len(remaining) < minimum_points:
            break
        plane = ransac_plane(remaining, threshold, iterations, rng)
        planes.append(plane)
        remaining = remaining[~plane["inliers"]]
    return planes


def manhattan_vertical(planes: list[dict], maximum_planes: int = 3) -> dict:
    """Vertical axis from the null space of the dominant wall normals."""
    chosen: list[np.ndarray] = []
    weights: list[float] = []
    for plane in planes:
        normal = plane["normal"]
        if all(axis_angle_degrees(normal, other) > 25.0 for other in chosen):
            chosen.append(normal)
            weights.append(float(plane["inlier_count"]))
        if len(chosen) >= maximum_planes:
            break
    if len(chosen) < 2:
        raise RuntimeError("need two distinct wall planes")
    normals = np.array(chosen)
    weight = np.array(weights)
    scatter = np.einsum("i,ij,ik->jk", weight, normals, normals)
    eigenvalues, eigenvectors = np.linalg.eigh(scatter)
    vertical = normalise(eigenvectors[:, 0])
    residual = [axis_angle_degrees(normal, vertical) for normal in chosen]
    return {
        "vertical": vertical,
        "planes_used": len(chosen),
        "eigenvalues": eigenvalues,
        "wall_normal_angles_degrees": residual,
    }


def horizontal_plane_axis(
    points: np.ndarray,
    up_hint: np.ndarray,
    threshold: float,
    iterations: int,
    rng: np.random.Generator,
    cosine_minimum: float = 0.97,
) -> dict:
    """Largest plane whose normal is close to ``up_hint`` (overhang/floor)."""
    points = np.asarray(points, dtype=np.float64)
    up_hint = normalise(up_hint)
    search = points
    if len(points) > 5000:
        search = points[rng.choice(len(points), 5000, replace=False)]
    best = None
    best_count = -1
    for _ in range(iterations):
        candidate = _plane_from_triplet(search, rng)
        if candidate is None:
            continue
        normal, _ = candidate
        if abs(float(normal @ up_hint)) < cosine_minimum:
            continue
        normal, offset = _offset_for_normal(search, normal)
        count = int((np.abs(points @ normal + offset) < threshold).sum())
        if count > best_count:
            best_count = count
            best = (normal, offset)
    if best is None:
        return {"normal": None, "inlier_count": 0, "angle_to_hint_degrees": None}
    plane = refine_plane(points, best[0], best[1], threshold)
    normal = plane["normal"]
    if float(normal @ up_hint) < 0.0:
        normal = -normal
        plane["normal"] = normal
    plane["angle_to_hint_degrees"] = axis_angle_degrees(normal, up_hint)
    return plane


def _offset_for_normal(points: np.ndarray, normal: np.ndarray):
    """Offset that puts the plane through the median point projection."""
    offset = -float(np.median(points @ normal))
    return normal, offset


def path_plane(centres: np.ndarray) -> dict:
    """Best-fit plane of a camera path and its condition number."""
    centres = np.asarray(centres, dtype=np.float64)
    centre = centres.mean(axis=0)
    _, singular, vectors = np.linalg.svd(centres - centre)
    normal = normalise(vectors[-1])
    direction = normalise(vectors[0])
    residual = (centres - centre) @ normal
    return {
        "normal": normal,
        "direction": direction,
        "centre": centre,
        "singular_values": singular,
        "planarity_rms": float(np.sqrt(np.mean(residual * residual))),
        "span": float(singular[0]),
        "flatness_ratio": float(singular[-1] / singular[0]),
    }


def combine_axes(axes: list[np.ndarray], reference: np.ndarray) -> np.ndarray:
    """Sign-align undirected axes to a reference and average them."""
    reference = normalise(reference)
    aligned = [axis if float(axis @ reference) > 0.0 else -axis for axis in axes]
    combined = np.sum(aligned, axis=0)
    return normalise(combined)


def summarise(values: np.ndarray) -> dict:
    values = np.asarray(values, dtype=np.float64)
    return {
        "points": len(values),
        "median_m": round(float(np.median(values)), 4),
        "p75_m": round(float(np.quantile(values, 0.75)), 4),
        "p95_m": round(float(np.quantile(values, 0.95)), 4),
    }
