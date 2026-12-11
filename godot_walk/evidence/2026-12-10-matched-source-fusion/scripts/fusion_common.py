#!/usr/bin/env python3
"""Shared paths and camera helpers for the #396 matched-source fusion run.

The projection and fusion classes are imported unchanged from the #394
capture-to-texture fallback so this run measures the same code path.  Only the
paths and the pose source differ: both arms here have a mesh built from (or
matching) the same clip that supplies the frames, so G7 is a real fusion test
instead of a cross-canyon transplant.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-matched-source-fusion"
PROVENANCE = EVIDENCE / "provenance"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/matched-source-fusion")
DERIVED = RUNTIME / "derived"
CLIP = (
    Path("/mnt/sharedOs/backrooms-track-a-runtime/resolution-ladder/peertube")
    / "slot-canyon-cathedral-gorge.mp4"
)
ANTELOPE_CLIP = (
    ROOT
    / "data/videos/Antelope Canyon in 4K - World's Most Iconic Slot Canyon"
    / " - UHD 4K.mp4"
)
ANTELOPE_SOURCE_ID = "video-22909eb734e4d8e2"
ANTELOPE_MEASUREMENT = ROOT / "godot_walk/evidence/2026-12-09-vggt-measure-openworld"
ANTELOPE_V3_ROOM = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-v3-unique"
)
FALLBACK_SCRIPTS = (
    ROOT / "godot_walk/evidence/2026-12-10-capture-to-texture-fallback/scripts"
)
if str(FALLBACK_SCRIPTS) not in sys.path:
    sys.path.append(str(FALLBACK_SCRIPTS))

import capture_common as base

Camera = base.Camera
rotation_matrix_y = base.rotation_matrix_y

#: Cathedral window chosen from the ORB/RANSAC travel probe before any VGGT run:
#: 33.5-38.5 s (frames 1005-1155) is the highest-residual lit slot section with
#: both walls and the floor in frame.  #394's 44.0-48.0 s window is dark and
#: close to the wall; it was kept only as the discarded comparison noted in
#: provenance/window_selection.json.
WINDOW_START_FRAME = 1005
WINDOW_END_FRAME = 1155
SAMPLE_A = (1005, 1155)
SAMPLE_B = (1008, 1152)
FRAMES_PER_SAMPLE = 20
DECLARED_EYE_HEIGHT_M = 1.6
WALL_SHEET_PX = (4608, 512)
FLOOR_SHEET_PX = (2048, 448)


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text())


def write_json(path: Path, payload: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ensure_runtime() -> None:
    for relative in (
        "samples",
        "fields",
        "sheets",
        "captures",
        "contact_sheets",
        "probe",
    ):
        (DERIVED / relative).mkdir(parents=True, exist_ok=True)


def rotation_from_up(up: np.ndarray) -> np.ndarray:
    """Return a right-handed rotation whose rows map world -> Godot axes.

    ``up`` is the measured camera up in VGGT world coordinates.  Godot uses
    Y up; the horizontal axes are arbitrary but must be consistent for every
    camera, station and mesh built from this transform.
    """
    up = np.asarray(up, dtype=np.float64)
    up = up / max(float(np.linalg.norm(up)), 1e-12)
    forward = np.array([0.0, 0.0, -1.0])
    if abs(float(np.dot(forward, up))) > 0.95:
        forward = np.array([1.0, 0.0, 0.0])
    right = np.cross(forward, up)
    right = right / max(float(np.linalg.norm(right)), 1e-12)
    forward = np.cross(up, right)
    forward = forward / max(float(np.linalg.norm(forward)), 1e-12)
    # Rows are the Godot axes expressed in VGGT world coordinates.
    return np.stack([right, up, -forward], axis=0)


def vggt_cameras(
    export_dir: Path,
    images_dir: Path,
    metres_per_unit: float,
    world_rotation: np.ndarray,
    origin_units: np.ndarray,
) -> list[Camera]:
    """Convert a VGGT export into the #394 projection camera type.

    VGGT extrinsics are world-to-camera at 518 px; ``scaled_pinhole_params``
    gives the original-image focal and principal point.  The world transform is
    the same one used to write the loft spec so the mesh and the cameras cannot
    disagree about up or scale.
    """
    geometry = np.load(export_dir / "vggt_geometry.npz")
    extrinsics = geometry["extrinsics"].astype(np.float64)
    intrinsics = geometry["intrinsics"].astype(np.float64)
    names = [str(name) for name in geometry["names"]]
    cameras: list[Camera] = []
    for index, name in enumerate(names):
        rotation_world_to_camera = extrinsics[index][:, :3]
        translation_world_to_camera = extrinsics[index][:, 3]
        rotation_camera_to_world_units = rotation_world_to_camera.T
        centre_units = -rotation_camera_to_world_units @ translation_world_to_camera
        centre_world = metres_per_unit * (
            world_rotation @ (centre_units - origin_units)
        )
        rotation_camera_to_world = world_rotation @ rotation_camera_to_world_units
        camera_matrix = intrinsics[index]
        import cv2  # local import keeps the module import cheap for the tests

        image = cv2.imread(str(images_dir / name), cv2.IMREAD_COLOR)
        if image is None:
            raise FileNotFoundError(images_dir / name)
        height, width = image.shape[:2]
        scale = max(width, height) / 518.0
        cameras.append(
            Camera(
                name=name,
                rotation_cam_to_world=rotation_camera_to_world,
                centre_world=centre_world,
                focal_px=float(camera_matrix[0, 0] * scale),
                cx=width / 2.0,
                cy=height / 2.0,
                width=width,
                height=height,
                gain=1.0,
                k1=0.0,
            )
        )
    return cameras
