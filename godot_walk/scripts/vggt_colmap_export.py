"""Pure-numpy helpers to turn VGGT camera/depth output into a COLMAP model.

The splat pipeline consumes COLMAP's binary sparse model
(``sparse/0/{cameras,images,points3D}.bin``).  VGGT predicts a camera matrix
and a dense depth map per frame; this module converts those arrays without
requiring pycolmap, so the conversion can be unit-tested on the CPU.

Only the parts the existing pipeline reads are written: per-image PINHOLE
intrinsics, world-to-camera poses, and coloured 3D points.  Splatfacto does not
need 2D observations or tracks, so images carry an empty observation list.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np

# COLMAP camera model id for a full PINHOLE camera (fx, fy, cx, cy).
PINHOLE_MODEL_ID = 1
# VGGT runs at this square resolution; VGGT intrinsics are in this frame.
VGGT_MODEL_RESOLUTION = 518


@dataclass(frozen=True)
class ExportFrame:
    """One registered image: pose, intrinsics at the model resolution, size."""

    name: str
    world_to_camera: np.ndarray
    camera_matrix: np.ndarray
    width: int
    height: int


def rotation_matrix_to_quaternion(rotation: np.ndarray) -> np.ndarray:
    """Return a normalised COLMAP quaternion ``(qw, qx, qy, qz)``.

    Uses the branching form of Shepperd's method so every rotation matrix,
    including 180-degree rotations, stays numerically stable.
    """
    matrix = np.asarray(rotation, dtype=np.float64)
    if matrix.shape != (3, 3):
        raise ValueError(f"rotation must be 3x3, got {matrix.shape}")
    trace = float(np.trace(matrix))
    if trace > 0.0:
        scale = np.sqrt(trace + 1.0) * 2.0
        quat = np.array(
            [
                0.25 * scale,
                (matrix[2, 1] - matrix[1, 2]) / scale,
                (matrix[0, 2] - matrix[2, 0]) / scale,
                (matrix[1, 0] - matrix[0, 1]) / scale,
            ]
        )
    elif matrix[0, 0] > matrix[1, 1] and matrix[0, 0] > matrix[2, 2]:
        scale = np.sqrt(1.0 + matrix[0, 0] - matrix[1, 1] - matrix[2, 2]) * 2.0
        quat = np.array(
            [
                (matrix[2, 1] - matrix[1, 2]) / scale,
                0.25 * scale,
                (matrix[0, 1] + matrix[1, 0]) / scale,
                (matrix[0, 2] + matrix[2, 0]) / scale,
            ]
        )
    elif matrix[1, 1] > matrix[2, 2]:
        scale = np.sqrt(1.0 + matrix[1, 1] - matrix[0, 0] - matrix[2, 2]) * 2.0
        quat = np.array(
            [
                (matrix[0, 2] - matrix[2, 0]) / scale,
                (matrix[0, 1] + matrix[1, 0]) / scale,
                0.25 * scale,
                (matrix[1, 2] + matrix[2, 1]) / scale,
            ]
        )
    else:
        scale = np.sqrt(1.0 + matrix[2, 2] - matrix[0, 0] - matrix[1, 1]) * 2.0
        quat = np.array(
            [
                (matrix[1, 0] - matrix[0, 1]) / scale,
                (matrix[0, 2] + matrix[2, 0]) / scale,
                (matrix[1, 2] + matrix[2, 1]) / scale,
                0.25 * scale,
            ]
        )
    norm = float(np.linalg.norm(quat))
    if norm == 0.0:
        raise ValueError("rotation produced a zero quaternion")
    return quat / norm


def scaled_pinhole_params(frame: ExportFrame) -> tuple[float, float, float, float]:
    """Scale VGGT intrinsics to the original image pixels.

    VGGT sees a square image whose long side is ``VGGT_MODEL_RESOLUTION``.  The
    original image is centred in that square, so the undo scale is
    ``max(width, height) / VGGT_MODEL_RESOLUTION`` and the principal point is
    the original image centre.
    """
    scale = max(frame.width, frame.height) / float(VGGT_MODEL_RESOLUTION)
    camera = np.asarray(frame.camera_matrix, dtype=np.float64)
    fx = float(camera[0, 0] * scale)
    fy = float(camera[1, 1] * scale)
    cx = float(frame.width) / 2.0
    cy = float(frame.height) / 2.0
    return fx, fy, cx, cy


def confidence_summary(confidence: np.ndarray) -> list[dict[str, float | None]]:
    """Summarise VGGT depth confidence for every frame.

    The export keeps a global min/median/max, which cannot show whether one
    frame in a clip is weak.  The measurement work needs a per-frame value, so
    this reports the same robust statistics plus the finite fraction without
    retaining the full confidence map.
    """
    values = np.asarray(confidence, dtype=np.float64)
    if values.ndim == 4 and values.shape[-1] == 1:
        values = values[..., 0]
    if values.ndim != 3:
        raise ValueError(f"confidence must be (S, H, W), got {values.shape}")
    summary: list[dict[str, float | None]] = []
    for frame in values:
        finite = frame[np.isfinite(frame)]
        if finite.size == 0:
            summary.append(
                {
                    "min": None,
                    "p10": None,
                    "median": None,
                    "mean": None,
                    "p90": None,
                    "max": None,
                    "finite_fraction": 0.0,
                }
            )
            continue
        summary.append(
            {
                "min": float(np.min(finite)),
                "p10": float(np.percentile(finite, 10)),
                "median": float(np.median(finite)),
                "mean": float(np.mean(finite)),
                "p90": float(np.percentile(finite, 90)),
                "max": float(np.max(finite)),
                "finite_fraction": float(finite.size / frame.size),
            }
        )
    return summary


def select_dense_points(
    points: np.ndarray,
    confidence: np.ndarray,
    colors: np.ndarray,
    valid: np.ndarray,
    max_points: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Keep high-confidence finite points, spread across every frame.

    VGGT's depth confidence on this footage is compressed (most pixels sit near
    1.0), so a global top-k would take almost every point from the first frames
    and leave later views with no splat seed.  Every frame therefore gets an
    equal quota, and any remainder is filled from the global high-confidence
    pool.  The distractor frame in the FreeView set can then only contribute
    its fair share.

    Returns ``(xyz, rgb, frame_index, pixel_xy)`` flattened arrays.
    """
    if max_points <= 0:
        raise ValueError("max_points must be positive")
    points = np.asarray(points, dtype=np.float32)
    confidence = np.asarray(confidence, dtype=np.float32)
    colors = np.asarray(colors)
    valid = np.asarray(valid, dtype=bool)
    if points.ndim != 4 or points.shape[-1] != 3:
        raise ValueError(f"points must be (S, H, W, 3), got {points.shape}")
    frames, height, width, _ = points.shape
    if confidence.shape != (frames, height, width):
        raise ValueError(
            f"confidence must be {(frames, height, width)}, got {confidence.shape}"
        )
    if colors.shape != (frames, height, width, 3):
        raise ValueError(
            f"colors must be {(frames, height, width, 3)}, got {colors.shape}"
        )
    if valid.shape != (frames, height, width):
        raise ValueError(f"valid must be {(frames, height, width)}, got {valid.shape}")

    finite = np.isfinite(points).all(axis=-1) & np.isfinite(confidence)
    mask = finite & valid
    flat_scores = confidence.reshape(-1)
    quota = max(1, max_points // frames)
    selected: list[np.ndarray] = []
    for frame in range(frames):
        offset = frame * height * width
        indices = np.flatnonzero(mask[frame].reshape(-1)) + offset
        if indices.size:
            take = min(quota, indices.size)
            chosen = np.argpartition(-flat_scores[indices], take - 1)[:take]
            selected.append(indices[chosen])
    if not selected:
        raise ValueError("no valid points to export")
    chosen_all = np.concatenate(selected)
    if chosen_all.size < max_points:
        used = np.zeros(mask.size, dtype=bool)
        used[chosen_all] = True
        remainder = np.flatnonzero(mask.reshape(-1) & ~used)
        extra_count = min(max_points - chosen_all.size, remainder.size)
        if extra_count:
            scores = flat_scores[remainder]
            extra = np.argpartition(-scores, extra_count - 1)[:extra_count]
            chosen_all = np.concatenate([chosen_all, remainder[extra]])

    frame_index, pixel_y, pixel_x = np.unravel_index(
        chosen_all, (frames, height, width)
    )
    pixel_x = pixel_x.astype(np.float32)
    pixel_y = pixel_y.astype(np.float32)
    xyz = points.reshape(-1, 3)[chosen_all]
    rgb = colors.reshape(-1, 3)[chosen_all].astype(np.uint8)
    return xyz, rgb, frame_index.astype(np.int32), np.stack([pixel_x, pixel_y], axis=-1)


def write_colmap_model(
    model_dir: Path,
    frames: list[ExportFrame],
    points: np.ndarray,
    colors: np.ndarray,
) -> None:
    """Write ``cameras.bin``, ``images.bin`` and ``points3D.bin``."""
    if not frames:
        raise ValueError("at least one frame is required")
    points = np.asarray(points, dtype=np.float64)
    colors = np.asarray(colors, dtype=np.uint8)
    if points.ndim != 2 or points.shape[1] != 3:
        raise ValueError(f"points must be (P, 3), got {points.shape}")
    if colors.shape != points.shape:
        raise ValueError(f"colors must match points {points.shape}, got {colors.shape}")

    model_dir = Path(model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)
    _write_cameras(model_dir / "cameras.bin", frames)
    _write_images(model_dir / "images.bin", frames)
    _write_points(model_dir / "points3D.bin", points, colors)


def _write_cameras(path: Path, frames: list[ExportFrame]) -> None:
    with path.open("wb") as handle:
        handle.write(struct.pack("<Q", len(frames)))
        for camera_id, frame in enumerate(frames, start=1):
            fx, fy, cx, cy = scaled_pinhole_params(frame)
            handle.write(
                struct.pack(
                    "<iiQQ", camera_id, PINHOLE_MODEL_ID, frame.width, frame.height
                )
            )
            handle.write(struct.pack("<dddd", fx, fy, cx, cy))


def _write_images(path: Path, frames: list[ExportFrame]) -> None:
    with path.open("wb") as handle:
        handle.write(struct.pack("<Q", len(frames)))
        for image_id, frame in enumerate(frames, start=1):
            pose = np.asarray(frame.world_to_camera, dtype=np.float64)
            if pose.shape != (3, 4):
                raise ValueError(f"world_to_camera must be 3x4, got {pose.shape}")
            quaternion = rotation_matrix_to_quaternion(pose[:, :3])
            translation = pose[:, 3]
            handle.write(struct.pack("<i", image_id))
            handle.write(struct.pack("<dddd", *quaternion.tolist()))
            handle.write(struct.pack("<ddd", *translation.tolist()))
            handle.write(struct.pack("<i", image_id))
            handle.write(frame.name.encode("utf-8") + b"\x00")
            handle.write(struct.pack("<Q", 0))


def _write_points(path: Path, points: np.ndarray, colors: np.ndarray) -> None:
    with path.open("wb") as handle:
        handle.write(struct.pack("<Q", len(points)))
        for index, (xyz, rgb) in enumerate(zip(points, colors), start=1):
            handle.write(struct.pack("<Q", index))
            handle.write(struct.pack("<ddd", *xyz.tolist()))
            handle.write(struct.pack("<BBB", *rgb.tolist()))
            handle.write(struct.pack("<d", 0.0))
            handle.write(struct.pack("<Q", 0))


def write_points_ply(path: Path, points: np.ndarray, colors: np.ndarray) -> None:
    """Write a binary little-endian XYZ+RGB PLY point cloud."""
    points = np.asarray(points, dtype=np.float32)
    colors = np.asarray(colors, dtype=np.uint8)
    if points.shape != colors.shape or points.ndim != 2 or points.shape[1] != 3:
        raise ValueError("points and colours must both be (P, 3)")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    vertex = np.empty(
        len(points),
        dtype=[
            ("x", "<f4"),
            ("y", "<f4"),
            ("z", "<f4"),
            ("red", "u1"),
            ("green", "u1"),
            ("blue", "u1"),
        ],
    )
    vertex["x"], vertex["y"], vertex["z"] = points.T
    vertex["red"], vertex["green"], vertex["blue"] = colors.T
    header = (
        "ply\n"
        "format binary_little_endian 1.0\n"
        f"element vertex {len(points)}\n"
        "property float x\n"
        "property float y\n"
        "property float z\n"
        "property uchar red\n"
        "property uchar green\n"
        "property uchar blue\n"
        "end_header\n"
    )
    with path.open("wb") as handle:
        handle.write(header.encode("ascii"))
        handle.write(vertex.tobytes())
