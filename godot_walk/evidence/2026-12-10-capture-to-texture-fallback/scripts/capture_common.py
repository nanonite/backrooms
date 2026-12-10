#!/usr/bin/env python3
"""Shared paths, hashing and image helpers for the #394 capture-to-texture run.

Everything here is measurement code. No model weights, no network, no package
installs. Third-party frames, fused sheets and render captures live under the
runtime directory and are never written into a library room, catalog or frozen
file by this module.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-capture-to-texture-fallback"
PROVENANCE = EVIDENCE / "provenance"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/resolution-ladder")
DERIVED = RUNTIME / "derived/capture-fallback"
CLIP = RUNTIME / "peertube/slot-canyon-cathedral-gorge.mp4"
POLYHAVEN = RUNTIME / "polyhaven"
BASE_ROOM = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-v2"
)
ROOM_ROOT = BASE_ROOM.parent
COLMAP = Path("/home/goya/anaconda3/envs/nerfstudio/bin/colmap")
CONDA_PYTHON = Path("/home/goya/anaconda3/envs/nerfstudio/bin/python")

#: The window selected in ``select_window.py`` (4 s at 6 fps = 24 frames).
WINDOW_START_S = 44.0
WINDOW_DURATION_S = 4.0
FRAME_FPS = 6
#: 1.6 m is the plan's declared eye-height anchor (#392 §2.1), not a measurement.
DECLARED_EYE_HEIGHT_M = 1.6
#: Wall sheet geometry copied from ``slot-canyon-loft-v2``.
#: Candidate-only side split: left wall in the first half, right wall in the
#: second half, so each wall keeps the base 108.8 px/m density.
WALL_SHEET_PX = (4608, 512)
BASE_WALL_SHEET_PX = (2304, 512)
FLOOR_SHEET_PX = (2048, 448)
WALL_SHEET_PX_PER_M = (2304 / 21.1795, 512 / 4.8)
FLOOR_SHEET_PX_PER_M = (2048 / 20.1795, 448 / 5.0)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha256_array(array: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text())


def write_json(path: Path, payload: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def load_rgb(path: Path) -> np.ndarray:
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(path)
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


def save_rgb(path: Path, array: np.ndarray) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(
        str(path),
        cv2.cvtColor(
            np.clip(np.rint(array), 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR
        ),
    )


def luminance(rgb: np.ndarray) -> np.ndarray:
    return rgb.astype(np.float64) @ np.array([0.2126, 0.7152, 0.0722])


@dataclass
class Camera:
    name: str
    rotation_cam_to_world: np.ndarray
    centre_world: np.ndarray
    focal_px: float
    cx: float
    cy: float
    width: int
    height: int
    gain: float = 1.0
    k1: float = 0.0

    def world_to_camera(self, points: np.ndarray) -> np.ndarray:
        points = np.asarray(points, dtype=np.float64)
        return (points - self.centre_world) @ self.rotation_cam_to_world

    def project(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Return pixel coordinates (x right, y down) and camera-space depth."""
        camera = self.world_to_camera(points)
        depth = camera[..., 2]
        safe = np.where(np.abs(depth) < 1e-9, 1e-9, depth)
        x = self.focal_px * camera[..., 0] / safe + self.cx
        y = self.focal_px * camera[..., 1] / safe + self.cy
        return np.stack([x, y], axis=-1), depth

    def inside(self, pixels: np.ndarray, margin: float = 0.0) -> np.ndarray:
        return (
            (pixels[..., 0] >= margin)
            & (pixels[..., 0] < self.width - margin)
            & (pixels[..., 1] >= margin)
            & (pixels[..., 1] < self.height - margin)
        )


def bilinear_sample(image: np.ndarray, pixels: np.ndarray) -> np.ndarray:
    """Bilinear RGB sample; ``pixels`` is (..., 2) in (x, y) with y down."""
    height, width = image.shape[:2]
    x = np.clip(pixels[..., 0], 0.0, width - 1.001)
    y = np.clip(pixels[..., 1], 0.0, height - 1.001)
    x0 = np.floor(x).astype(np.int64)
    y0 = np.floor(y).astype(np.int64)
    x1 = np.minimum(x0 + 1, width - 1)
    y1 = np.minimum(y0 + 1, height - 1)
    fx = (x - x0)[..., None]
    fy = (y - y0)[..., None]
    top = image[y0, x0] * (1.0 - fx) + image[y0, x1] * fx
    bottom = image[y1, x0] * (1.0 - fx) + image[y1, x1] * fx
    return top * (1.0 - fy) + bottom * fy


def unit(vector: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(vector))
    if norm < 1e-12:
        return vector
    return vector / norm


def rotation_matrix_y(angle: float) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]])


def umeyama_2d(
    source: np.ndarray, target: np.ndarray
) -> tuple[float, np.ndarray, np.ndarray, float]:
    """Least-squares 2D similarity target = scale * R(source) + t.

    Returns ``(scale, rotation_2x2, translation, rms_residual)``. The rotation is
    restricted to a proper rotation; a reflected fit is a failure signal, not a
    result.
    """
    source = np.asarray(source, dtype=np.float64)
    target = np.asarray(target, dtype=np.float64)
    source_mean = source.mean(axis=0)
    target_mean = target.mean(axis=0)
    source_centred = source - source_mean
    target_centred = target - target_mean
    covariance = target_centred.T @ source_centred / len(source)
    u, singular, vt = np.linalg.svd(covariance)
    correction = np.eye(2)
    if np.linalg.det(u) * np.linalg.det(vt) < 0.0:
        correction[-1, -1] = -1.0
    rotation = u @ correction @ vt
    variance = float(np.mean(np.sum(source_centred * source_centred, axis=1)))
    scale = (
        float(np.trace(np.diag(singular) @ correction) / variance)
        if variance > 0
        else 0.0
    )
    translation = target_mean - scale * (rotation @ source_mean)
    residual = target - (scale * (source @ rotation.T) + translation)
    rms = float(np.sqrt(np.mean(np.sum(residual * residual, axis=1))))
    return scale, rotation, translation, rms


def ensure_runtime() -> None:
    for relative in (
        "work",
        "fields",
        "sheets",
        "frames",
        "captures",
        "contact_sheets",
    ):
        (DERIVED / relative).mkdir(parents=True, exist_ok=True)


def main() -> int:
    print(f"ROOT={ROOT}")
    print(f"CLIP={CLIP} exists={CLIP.exists()}")
    print(f"DERIVED={DERIVED}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
