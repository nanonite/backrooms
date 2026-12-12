"""CPU geometry for measuring open-world video with VGGT.

VGGT is up-to-scale.  These helpers deliberately keep two coordinate systems
separate:

* **VGGT units** are the units of the exported camera matrices and point cloud.
* **metres** are only produced after a declared scale anchor is applied.

The anchor used here is the median distance from the camera to the floor along
the bottom-centre image ray, assuming a declared eye height.  A single global
floor plane is not required: the canyon floor slopes and the camera path drifts,
so the profile is measured relative to the camera at every frame.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

MODEL_RESOLUTION = 518
DEFAULT_EYE_HEIGHT_M = 1.6
MIN_CAMERA_FORWARD = 0.05
FLOOR_STRIP_FRACTION = 0.10
FLOOR_STRIP_CENTRE_FRACTION = 0.30
WIDTH_LATERAL_LIMIT_EYE = 6.0
WALL_LATERAL_LIMIT_EYE = 8.0

#: Extrinsic handling for :func:`camera_path` and :func:`unproject_dense`.
#:
#: VGGT exports OpenCV **world-to-camera** poses, ``x_cam = R x_world + t``.
#: The camera centre is therefore ``-R.T @ t`` and a world-space camera axis
#: ``v`` is ``R.T @ v``.  :data:`EXTRINSIC_CONVENTION_OPENCV` implements that.
#:
#: The original helper (used by #376, #383, #385 and every loft built from
#: their measurements) instead treated ``R`` as camera-to-world: centres
#: ``-R @ t`` and world axes ``R @ v``.  That is a real error, documented in
#: #401 as the source of a ~70 degree roll, but it is the convention every
#: committed VGGT-derived measurement and room was built with.  Keeping it as
#: the default preserves those receipts byte-for-byte; new work must ask for
#: :data:`EXTRINSIC_CONVENTION_OPENCV` explicitly.
EXTRINSIC_CONVENTION_LEGACY = "legacy_camera_to_world"
EXTRINSIC_CONVENTION_OPENCV = "opencv_world_to_camera"
EXTRINSIC_CONVENTIONS = (
    EXTRINSIC_CONVENTION_LEGACY,
    EXTRINSIC_CONVENTION_OPENCV,
)
DEFAULT_EXTRINSIC_CONVENTION = EXTRINSIC_CONVENTION_LEGACY


@dataclass(frozen=True)
class CameraPath:
    """Camera centres and world-space axes in the requested convention.

    ``convention`` records whether the OpenCV world-to-camera pose was inverted
    correctly (``opencv_world_to_camera``) or with the original #376-#385
    transpose error (``legacy_camera_to_world``).
    """

    centres: np.ndarray
    ups: np.ndarray
    rights: np.ndarray
    forwards: np.ndarray
    up_mean: np.ndarray
    convention: str = DEFAULT_EXTRINSIC_CONVENTION


@dataclass(frozen=True)
class DenseGeometry:
    """Spatially subsampled dense points from every VGGT frame."""

    points: np.ndarray
    camera_xyz: np.ndarray
    frame_index: np.ndarray
    pixel_xy: np.ndarray
    image_shape: tuple[int, int]


def _normalise(vector: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(vector))
    if norm == 0.0:
        raise ValueError("cannot normalise a zero vector")
    return vector / norm


def _check_convention(convention: str) -> None:
    if convention not in EXTRINSIC_CONVENTIONS:
        raise ValueError(
            f"unknown extrinsic convention {convention!r}; "
            f"expected one of {EXTRINSIC_CONVENTIONS}"
        )


def camera_path(
    extrinsics: np.ndarray,
    *,
    convention: str = DEFAULT_EXTRINSIC_CONVENTION,
) -> CameraPath:
    """Return camera centres and world-space right/up/forward axes.

    ``convention`` selects how the OpenCV world-to-camera pose is inverted.
    ``opencv_world_to_camera`` is the documented convention; the default
    ``legacy_camera_to_world`` reproduces the #376-#385 helper exactly.
    """
    pose = np.asarray(extrinsics, dtype=np.float64)
    if pose.ndim != 3 or pose.shape[1:] != (3, 4):
        raise ValueError(f"extrinsics must be (S, 3, 4), got {pose.shape}")
    _check_convention(convention)
    rotation = pose[:, :, :3]
    translation = pose[:, :, 3]
    if convention == EXTRINSIC_CONVENTION_OPENCV:
        camera_to_world = np.transpose(rotation, (0, 2, 1))
        centres = -np.einsum("sij,sj->si", camera_to_world, translation)
    else:
        camera_to_world = rotation
        centres = -np.einsum("sij,sj->si", rotation, translation)
    axes = {
        "right": np.array([1.0, 0.0, 0.0]),
        "up": np.array([0.0, -1.0, 0.0]),
        "forward": np.array([0.0, 0.0, 1.0]),
    }
    world_axes = {
        name: np.einsum("sij,j->si", camera_to_world, vector)
        for name, vector in axes.items()
    }
    up_mean = _normalise(world_axes["up"].mean(axis=0))
    return CameraPath(
        centres=centres,
        ups=world_axes["up"],
        rights=world_axes["right"],
        forwards=world_axes["forward"],
        up_mean=up_mean,
        convention=convention,
    )


def _original_bounds(
    original_coords: np.ndarray, model_resolution: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    coords = np.asarray(original_coords, dtype=np.float64)
    if coords.ndim != 2 or coords.shape[1] < 4:
        raise ValueError(f"original_coords must be (S, >=4), got {coords.shape}")
    scale = model_resolution / 1024.0
    return tuple(coords[:, index] * scale for index in range(4))


def unproject_dense(
    depth: np.ndarray,
    extrinsics: np.ndarray,
    intrinsics: np.ndarray,
    original_coords: np.ndarray,
    *,
    stride: int = 2,
    model_resolution: int = MODEL_RESOLUTION,
    convention: str = DEFAULT_EXTRINSIC_CONVENTION,
) -> DenseGeometry:
    """Unproject a spatially uniform subsample of every depth map.

    ``convention`` must match the one used for :func:`camera_path`: the
    camera-to-world rotation is ``R.T`` for ``opencv_world_to_camera`` and
    ``R`` for the legacy helper.
    """
    depth = np.asarray(depth, dtype=np.float64)
    if depth.ndim != 3:
        raise ValueError(f"depth must be (S, H, W), got {depth.shape}")
    if stride <= 0:
        raise ValueError("stride must be positive")
    _check_convention(convention)
    path = camera_path(extrinsics, convention=convention)
    intrinsics = np.asarray(intrinsics, dtype=np.float64)
    frames, height, width = depth.shape
    x1, y1, x2, y2 = _original_bounds(original_coords, model_resolution)
    points: list[np.ndarray] = []
    camera_points: list[np.ndarray] = []
    frame_ids: list[np.ndarray] = []
    pixels: list[np.ndarray] = []
    for frame in range(frames):
        rows, cols = np.meshgrid(
            np.arange(0, height, stride),
            np.arange(0, width, stride),
            indexing="ij",
        )
        values = depth[frame, rows, cols]
        valid = (
            np.isfinite(values)
            & (values > 1e-6)
            & (cols + 0.5 >= x1[frame])
            & (cols + 0.5 < x2[frame])
            & (rows + 0.5 >= y1[frame])
            & (rows + 0.5 < y2[frame])
        )
        if not valid.any():
            continue
        depth_values = values[valid]
        camera = _camera_coordinates(
            cols[valid].astype(np.float64),
            rows[valid].astype(np.float64),
            depth_values,
            intrinsics[frame],
        )
        rotation = np.asarray(extrinsics[frame, :, :3], dtype=np.float64)
        camera_to_world = (
            rotation.T if convention == EXTRINSIC_CONVENTION_OPENCV else rotation
        )
        world = camera @ camera_to_world.T + path.centres[frame]
        points.append(world)
        camera_points.append(camera)
        frame_ids.append(np.full(len(world), frame, dtype=np.int32))
        pixels.append(np.stack([cols[valid], rows[valid]], axis=-1))
    if not points:
        raise ValueError("no valid dense points were unprojected")
    return DenseGeometry(
        points=np.concatenate(points),
        camera_xyz=np.concatenate(camera_points),
        frame_index=np.concatenate(frame_ids),
        pixel_xy=np.concatenate(pixels).astype(np.float32),
        image_shape=(height, width),
    )


def _camera_coordinates(
    pixel_x: np.ndarray,
    pixel_y: np.ndarray,
    depth: np.ndarray,
    intrinsics: np.ndarray,
) -> np.ndarray:
    fx, fy = intrinsics[0, 0], intrinsics[1, 1]
    cx, cy = intrinsics[0, 2], intrinsics[1, 2]
    return np.stack(
        [
            (pixel_x - cx) * depth / fx,
            (pixel_y - cy) * depth / fy,
            depth,
        ],
        axis=-1,
    )


def floor_strip_drops(
    geometry: DenseGeometry,
    original_coords: np.ndarray,
    *,
    model_resolution: int = MODEL_RESOLUTION,
    frames: int | None = None,
) -> dict[str, np.ndarray]:
    """Measure the camera-to-floor drop along the bottom-centre image strip.

    The bottom-centre ray hits the floor close to the camera.  Its vertical
    camera-space offset is the local eye height, independent of a global plane.
    """
    count = int(geometry.frame_index.max()) + 1 if frames is None else frames
    x1, y1, x2, y2 = _original_bounds(original_coords, model_resolution)
    drops = np.full(count, np.nan)
    forwards = np.full(count, np.nan)
    counts = np.zeros(count, dtype=int)
    for frame in range(count):
        strip_y = y1[frame] + (1.0 - FLOOR_STRIP_FRACTION) * (y2[frame] - y1[frame])
        centre_x = 0.5 * (x1[frame] + x2[frame])
        half_width = 0.5 * FLOOR_STRIP_CENTRE_FRACTION * (x2[frame] - x1[frame])
        mask = (
            (geometry.frame_index == frame)
            & (geometry.pixel_xy[:, 1] >= strip_y)
            & (np.abs(geometry.pixel_xy[:, 0] - centre_x) <= half_width)
        )
        if mask.sum() == 0:
            continue
        camera = geometry.camera_xyz[mask]
        drops[frame] = float(np.median(camera[:, 1]))
        forwards[frame] = float(np.median(camera[:, 2]))
        counts[frame] = int(mask.sum())
    return {"drops": drops, "forwards": forwards, "counts": counts}


def estimate_scale(
    drops: np.ndarray,
    forwards: np.ndarray,
    *,
    eye_height_m: float = DEFAULT_EYE_HEIGHT_M,
) -> dict[str, object]:
    """Fix VGGT units to metres from a declared eye height."""
    drops = np.asarray(drops, dtype=np.float64)
    forwards = np.asarray(forwards, dtype=np.float64)
    valid = np.isfinite(drops) & np.isfinite(forwards)
    valid &= (drops > 0.0) & (forwards > MIN_CAMERA_FORWARD)
    if valid.sum() < 3:
        raise ValueError("fewer than three frames have a usable floor ray")
    usable = drops[valid]
    median_drop = float(np.median(usable))
    scale = eye_height_m / median_drop
    q10, q90 = np.percentile(usable, [10, 90])
    return {
        "eye_height_m": eye_height_m,
        "median_drop_units": median_drop,
        "drop_p10_units": float(q10),
        "drop_p90_units": float(q90),
        "drop_iqr_units": float(q90 - q10),
        "units_per_metre": 1.0 / scale,
        "metres_per_unit": scale,
        "valid_frames": int(valid.sum()),
        "total_frames": len(drops),
        "per_frame_drops_units": [
            None if not np.isfinite(v) else float(v) for v in drops
        ],
        "per_frame_forwards_units": [
            None if not np.isfinite(v) else float(v) for v in forwards
        ],
        "note": (
            "scale is declared from the assumed eye height; it is not recovered "
            "from the video"
        ),
    }


def width_profile(
    geometry: DenseGeometry,
    path: CameraPath,
    *,
    eye_drop_units: float,
    scale: float,
    height_low_eye: float = 0.0,
    height_high_eye: float = 0.25,
    lateral_limit_eye: float = WIDTH_LATERAL_LIMIT_EYE,
    eye_height_m: float = DEFAULT_EYE_HEIGHT_M,
) -> dict[str, object]:
    """Lateral wall distances in an eye-height band at every frame."""
    count = len(path.centres)
    widths = np.full(count, np.nan)
    left = np.full(count, np.nan)
    right = np.full(count, np.nan)
    counts = np.zeros(count, dtype=int)
    low = -height_high_eye * eye_drop_units
    high = -height_low_eye * eye_drop_units
    lateral_limit = lateral_limit_eye * eye_drop_units
    for frame in range(count):
        mask = geometry.frame_index == frame
        if not mask.any():
            continue
        relative = geometry.points[mask] - path.centres[frame]
        vertical = relative @ path.ups[frame]
        lateral = relative @ path.rights[frame]
        selected = (
            (vertical >= low)
            & (vertical <= high)
            & (np.abs(lateral) <= lateral_limit)
            & (geometry.camera_xyz[mask][:, 2] > 0.0)
        )
        counts[frame] = int(selected.sum())
        if selected.sum() < 20:
            continue
        low_percentile, high_percentile = np.percentile(lateral[selected], [2, 98])
        left[frame] = float(-low_percentile)
        right[frame] = float(high_percentile)
        widths[frame] = float(high_percentile - low_percentile)
    valid = np.isfinite(widths)
    return {
        "height_band_above_floor_eye": [height_low_eye, height_high_eye],
        "height_band_above_floor_m": [
            height_low_eye * eye_height_m,
            height_high_eye * eye_height_m,
        ],
        "per_frame_width_units": [
            None if not np.isfinite(v) else float(v) for v in widths
        ],
        "per_frame_left_units": [
            None if not np.isfinite(v) else float(v) for v in left
        ],
        "per_frame_right_units": [
            None if not np.isfinite(v) else float(v) for v in right
        ],
        "per_frame_width_metres": [
            None if not np.isfinite(v) else float(v * scale) for v in widths
        ],
        "per_frame_left_metres": [
            None if not np.isfinite(v) else float(v * scale) for v in left
        ],
        "per_frame_right_metres": [
            None if not np.isfinite(v) else float(v * scale) for v in right
        ],
        "per_frame_point_counts": counts.tolist(),
        "valid_frames": int(valid.sum()),
        "total_frames": int(count),
        "median_width_units": None if not valid.any() else float(np.nanmedian(widths)),
        "median_width_metres": (
            None if not valid.any() else float(np.nanmedian(widths) * scale)
        ),
        "min_width_metres": None
        if not valid.any()
        else float(np.nanmin(widths) * scale),
        "max_width_metres": None
        if not valid.any()
        else float(np.nanmax(widths) * scale),
        "width_in_eye_heights": [
            None if not np.isfinite(v) else float(v / eye_drop_units) for v in widths
        ],
    }


def wall_height_profile(
    geometry: DenseGeometry,
    path: CameraPath,
    *,
    eye_drop_units: float,
    scale: float,
    lateral_limit_eye: float = WALL_LATERAL_LIMIT_EYE,
) -> dict[str, object]:
    """Vertical wall extent above the camera at every frame."""
    count = len(path.centres)
    heights = np.full(count, np.nan)
    counts = np.zeros(count, dtype=int)
    lateral_limit = lateral_limit_eye * eye_drop_units
    for frame in range(count):
        mask = geometry.frame_index == frame
        if not mask.any():
            continue
        relative = geometry.points[mask] - path.centres[frame]
        vertical = relative @ path.ups[frame]
        lateral = relative @ path.rights[frame]
        selected = (
            (vertical > 0.0)
            & (np.abs(lateral) <= lateral_limit)
            & (geometry.camera_xyz[mask][:, 2] > 0.0)
        )
        counts[frame] = int(selected.sum())
        if selected.sum() < 20:
            continue
        heights[frame] = float(np.percentile(vertical[selected], 98))
    valid = np.isfinite(heights)
    total = heights + eye_drop_units
    return {
        "lateral_limit_eye": lateral_limit_eye,
        "per_frame_above_camera_units": [
            None if not np.isfinite(v) else float(v) for v in heights
        ],
        "per_frame_total_height_metres": [
            None if not np.isfinite(v) else float(v * scale) for v in total
        ],
        "per_frame_point_counts": counts.tolist(),
        "valid_frames": int(valid.sum()),
        "total_frames": int(count),
        "median_above_camera_metres": (
            None if not valid.any() else float(np.nanmedian(heights) * scale)
        ),
        "max_above_camera_metres": (
            None if not valid.any() else float(np.nanmax(heights) * scale)
        ),
        "median_total_height_metres": (
            None if not valid.any() else float(np.nanmedian(total) * scale)
        ),
        "max_total_height_metres": (
            None if not valid.any() else float(np.nanmax(total) * scale)
        ),
        "above_camera_in_eye_heights": [
            None if not np.isfinite(v) else float(v / eye_drop_units) for v in heights
        ],
    }


def path_metrics(path: CameraPath, *, scale: float) -> dict[str, object]:
    """Horizontal path length, sinuosity and turning from camera centres."""
    horizontal = path.centres - np.outer(path.centres @ path.up_mean, path.up_mean)
    e1 = horizontal[-1] - horizontal[0]
    if float(np.linalg.norm(e1)) == 0.0:
        raise ValueError("camera path has no horizontal extent")
    e1 = _normalise(e1)
    e2 = np.cross(path.up_mean, e1)
    coordinates = np.stack([horizontal @ e1, horizontal @ e2], axis=-1)
    steps = np.linalg.norm(np.diff(coordinates, axis=0), axis=1)
    length = float(steps.sum())
    span = float(np.linalg.norm(coordinates[-1] - coordinates[0]))
    tangents = np.diff(coordinates, axis=0) / steps[:, None]
    dots = np.clip((tangents[:-1] * tangents[1:]).sum(axis=1), -1.0, 1.0)
    turn = np.degrees(np.arccos(dots))
    signed = np.degrees(
        np.arctan2(
            tangents[:-1, 0] * tangents[1:, 1] - tangents[:-1, 1] * tangents[1:, 0],
            dots,
        )
    )
    return {
        "horizontal_length_units": length,
        "horizontal_length_metres": length * scale,
        "straight_span_units": span,
        "straight_span_metres": span * scale,
        "sinuosity": None if span == 0.0 else length / span,
        "total_absolute_turn_degrees": float(turn.sum()),
        "net_turn_degrees": float(signed.sum()),
        "max_segment_units": float(steps.max()),
        "mean_segment_units": float(steps.mean()),
        "per_step_turn_degrees": turn.tolist(),
        "per_step_signed_turn_degrees": signed.tolist(),
    }


def _path_basis(path: CameraPath) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    horizontal = path.centres - np.outer(path.centres @ path.up_mean, path.up_mean)
    e1 = _normalise(horizontal[-1] - horizontal[0])
    e2 = np.cross(path.up_mean, e1)
    return horizontal, e1, e2


def footprint(
    geometry: DenseGeometry,
    path: CameraPath,
    drops: np.ndarray,
    *,
    scale: float,
    cell_size_m: float = 0.25,
    height_band_m: tuple[float, float] = (0.0, 3.0),
    path_radius_m: float = 5.0,
) -> dict[str, object]:
    """Coarse occupied-cell footprint from points above the local floor."""
    horizontal, e1, e2 = _path_basis(path)
    path_xy = np.stack([horizontal @ e1, horizontal @ e2], axis=-1)
    relative = geometry.points - path.centres[geometry.frame_index]
    vertical = np.einsum("ij,ij->i", relative, path.ups[geometry.frame_index])
    local_height = vertical + drops[geometry.frame_index]
    selected = (local_height >= height_band_m[0] / scale) & (
        local_height <= height_band_m[1] / scale
    )
    if selected.sum() == 0:
        raise ValueError("no points are inside the footprint height band")
    points = geometry.points[selected]
    all_xy = np.stack([points @ e1, points @ e2], axis=-1)
    distance = np.min(
        np.linalg.norm(all_xy[:, None, :] - path_xy[None, :, :], axis=-1),
        axis=1,
    )
    all_xy = all_xy[distance <= path_radius_m / scale]
    if len(all_xy) == 0:
        raise ValueError("no points are inside the footprint path radius")
    cell = cell_size_m / scale
    origin = all_xy.min(axis=0)
    indices = np.floor((all_xy - origin) / cell).astype(int)
    size = indices.max(axis=0) + 1
    occupied = np.zeros(tuple(int(v) for v in size), dtype=bool)
    occupied[indices[:, 0], indices[:, 1]] = True
    area = float(occupied.sum()) * cell * cell * scale * scale
    return {
        "cell_size_m": cell_size_m,
        "height_band_m": list(height_band_m),
        "path_radius_m": path_radius_m,
        "grid_shape": [int(v) for v in size],
        "occupied_cells": int(occupied.sum()),
        "occupied_area_m2": area,
        "bounds_metres": {
            "width": float(size[0] * cell * scale),
            "depth": float(size[1] * cell * scale),
        },
        "path_xy_units": path_xy.tolist(),
        "occupied": occupied,
        "origin_units": origin.tolist(),
    }


def ceiling_probe(
    geometry: DenseGeometry,
    path: CameraPath,
    *,
    eye_drop_units: float,
    scale: float,
    lateral_limit_eye: float = WALL_LATERAL_LIMIT_EYE,
    iterations: int = 1500,
    seed: int = 7,
) -> dict[str, object]:
    """Look for a horizontal plane above the camera; a slot canyon has none."""
    count = len(path.centres)
    lateral_limit = lateral_limit_eye * eye_drop_units
    candidates: list[np.ndarray] = []
    for frame in range(count):
        mask = geometry.frame_index == frame
        if not mask.any():
            continue
        relative = geometry.points[mask] - path.centres[frame]
        vertical = relative @ path.ups[frame]
        lateral = relative @ path.rights[frame]
        selected = (
            (vertical > 0.5 / scale)
            & (np.abs(lateral) <= lateral_limit)
            & (geometry.camera_xyz[mask][:, 2] > 0.0)
        )
        if selected.any():
            candidates.append(geometry.points[mask][selected])
    if not candidates:
        return {"detected": False, "reason": "no points above the camera"}
    cloud = np.concatenate(candidates)
    sample = cloud[:: max(1, len(cloud) // 20000)]
    threshold = max(0.05 / scale, 1e-4)
    rng = np.random.default_rng(seed)
    best_count = 0
    for _ in range(iterations):
        rows = rng.choice(len(sample), 3, replace=False)
        a, b, c = sample[rows]
        normal = np.cross(b - a, c - a)
        if float(np.linalg.norm(normal)) < 1e-9:
            continue
        normal = _normalise(normal)
        if abs(float(normal @ path.up_mean)) < np.cos(np.radians(12.0)):
            continue
        if float(normal @ path.up_mean) < 0.0:
            normal = -normal
        offset = float(np.median(sample[rows] @ normal))
        if offset <= 0.0:
            continue
        inliers = int((np.abs(sample @ normal - offset) < threshold).sum())
        best_count = max(best_count, inliers)
    fraction = best_count / len(sample)
    vertical = (cloud - path.centres[0]) @ path.up_mean
    return {
        "detected": bool(fraction >= 0.15),
        "horizontal_plane_inlier_fraction": float(fraction),
        "candidate_points": len(cloud),
        "height_above_first_camera_units_p99": float(np.percentile(vertical, 99)),
        "height_above_first_camera_metres_p99": float(
            np.percentile(vertical, 99) * scale
        ),
        "note": (
            "a slot canyon has no horizontal ceiling; a low fraction is the "
            "expected open-sky result"
        ),
    }
