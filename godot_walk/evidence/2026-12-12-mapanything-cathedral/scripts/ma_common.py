#!/usr/bin/env python3
"""Shared plumbing for the #404 MapAnything-on-Cathedral experiment.

Read-only over the #396 COLMAP solve, the #396 bridge, the #400 withheld
labels and the #398 loft builders.  The inference itself runs in an isolated
``uv`` virtual environment under the runtime directory; nothing here imports
MapAnything or torch, so every scoring script runs in the project's existing
Python.

Third-party derivatives (undistorted frames, raw point maps, meshes) stay under
``/mnt/sharedOs/backrooms-track-a-runtime/mapanything/``.  This evidence tree
keeps scripts, JSON receipts, hashes and 320 x 180 review crops only.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

EVIDENCE = Path(__file__).resolve().parents[1]
ROOT = EVIDENCE.parents[2]
PROVENANCE = EVIDENCE / "provenance"
CROPS = EVIDENCE / "crops"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/mapanything")

CHECKPOINT_DIR = RUNTIME / "map-anything-apache"
CHECKPOINT = CHECKPOINT_DIR / "model.safetensors"
CHECKPOINT_SHA256 = "fa06c0fdccefc5048e072c85935d5789b1e36b307f3859033c17f9dcb9fd5201"
MODEL_REPO = RUNTIME / "src/map-anything"
VENV_PYTHON = RUNTIME / "venv/bin/python"
RUN_DIR = RUNTIME / "runs/cathedral_sample_a"
POINT_MAPS = RUN_DIR / "point_maps.npz"
INFERENCE_RECEIPT = EVIDENCE / "provenance/inference.json"

SCORER_EVIDENCE = ROOT / "godot_walk/evidence/2026-12-11-scorer-controls"
SCORER_SCRIPTS = SCORER_EVIDENCE / "scripts"
ALIGN_EVIDENCE = ROOT / "godot_walk/evidence/2026-12-11-mesh-colmap-alignment"
ALIGN_SCRIPTS = ALIGN_EVIDENCE / "scripts"
MATCHED_SOURCE = ROOT / "godot_walk/evidence/2026-12-10-matched-source-fusion"

for path in (SCORER_SCRIPTS, ALIGN_SCRIPTS, MATCHED_SOURCE / "scripts"):
    if str(path) not in sys.path:
        sys.path.append(str(path))

SPARSE = (
    RUNTIME.parent / "matched-source-fusion/derived/work/colmap_cathedral_A/sparse/0"
)
FRAMES_DIR = RUNTIME.parent / "matched-source-fusion/derived/samples/A/chrono"
SFM = MATCHED_SOURCE / "provenance/sfm_cathedral_A.json"
BRIDGE = MATCHED_SOURCE / "provenance/bridge_cathedral_colmap.json"
BASE_SPEC = MATCHED_SOURCE / "rooms/cathedral-loft/geometry_spec_unique_colmap.json"
DECLARED_EYE_HEIGHT_M = 1.6


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text())


def write_json(path: Path, payload: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_checkpoint() -> dict:
    if not CHECKPOINT.is_file():
        raise RuntimeError(f"missing checkpoint {CHECKPOINT}")
    digest = sha256_file(CHECKPOINT)
    return {
        "path": str(CHECKPOINT),
        "sha256": digest,
        "sha256_operator_supplied": CHECKPOINT_SHA256,
        "matches": digest == CHECKPOINT_SHA256,
        "bytes": CHECKPOINT.stat().st_size,
        "licence": "Apache-2.0",
        "weights_licence": "Apache-2.0 (README front matter)",
    }


def reconstruction():
    import pycolmap

    if not SPARSE.is_dir():
        raise RuntimeError(f"no COLMAP model under {SPARSE}")
    return pycolmap.Reconstruction(str(SPARSE))


def colmap_camera(rec) -> dict:
    camera = next(iter(rec.cameras.values()))
    focal, cx, cy, k1 = [float(value) for value in camera.params]
    return {
        "model": str(camera.model),
        "width": int(camera.width),
        "height": int(camera.height),
        "focal": focal,
        "cx": cx,
        "cy": cy,
        "k1": k1,
        "pinhole_matrix": np.array(
            [[focal, 0.0, cx], [0.0, focal, cy], [0.0, 0.0, 1.0]]
        ),
    }


def cam2world_opencv(image) -> np.ndarray:
    """COLMAP ``cam_from_world`` -> OpenCV cam-to-world 4 x 4."""
    world_to_camera = np.eye(4)
    world_to_camera[:3, :] = np.asarray(image.cam_from_world.matrix())
    return np.linalg.inv(world_to_camera)


def undistorted_frames(rec, limit: int | None = None) -> list[dict]:
    """COLMAP image names in projection order with EXIF-free undistorted pixels.

    The frames directory holds the very PNGs the solve was run on, so the only
    edit is the ``SIMPLE_RADIAL`` k1 undistortion that converts the camera to
    the pinhole model MapAnything accepts.
    """
    import cv2

    camera = colmap_camera(rec)
    matrix = camera["pinhole_matrix"]
    distortion = np.array([camera["k1"], 0.0, 0.0, 0.0])
    names = sorted(rec.images.values(), key=lambda image: image.name)
    if limit is not None:
        names = names[:limit]
    frames = []
    for image in names:
        path = FRAMES_DIR / image.name
        if not path.is_file():
            raise RuntimeError(f"missing frame {path}")
        raw = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if raw is None:
            raise RuntimeError(f"cannot read {path}")
        undistorted = cv2.undistort(raw, matrix, distortion)
        frames.append(
            {
                "name": image.name,
                "path": path,
                "raw": raw,
                "undistorted": undistorted,
                "cam2world": cam2world_opencv(image),
            }
        )
    return frames


def bridge_cameras() -> dict[str, dict]:
    return {camera["name"]: camera for camera in read_json(BRIDGE)["cameras"]}


def bridge_centres() -> np.ndarray:
    return np.array([camera["centre_godot"] for camera in read_json(BRIDGE)["cameras"]])


def umeyama(source: np.ndarray, target: np.ndarray):
    """Similarity source -> target; the #396 helper, unchanged."""
    import generate_cathedral_colmap_spec as colmap_spec

    return colmap_spec.umeyama_3d(np.asarray(source), np.asarray(target))


def point_map_registration(bundle: dict) -> dict:
    """MapAnything predicted camera centres -> bridge centres (#400 protocol)."""
    predicted = np.asarray(bundle["camera_poses"])[:, :3, 3]
    scale, rotation, translation, rms = umeyama(predicted, bridge_centres())
    return {
        "scale": float(scale),
        "rotation": rotation,
        "translation": translation,
        "rms_m": float(rms),
    }


def colmap_similarity() -> dict:
    """SFM camera centres -> bridge centres, no eye-height shift (#400 rule)."""
    sfm = read_json(SFM)
    source = np.array([image["centre_sfm"] for image in sfm["images"]])
    scale, rotation, translation, rms = umeyama(source, bridge_centres())
    return {
        "scale": float(scale),
        "rotation": rotation,
        "translation": translation,
        "rms_m": float(rms),
        "source": "COLMAP SFM camera centres -> bridge centre_godot",
    }


def project_image_points(matrix: np.ndarray, camera_points: np.ndarray):
    depth = camera_points[:, 2]
    safe = np.where(np.abs(depth) < 1e-9, 1e-9, depth)
    pixels = np.stack(
        [
            matrix[0, 0] * camera_points[:, 0] / safe + matrix[0, 2],
            matrix[1, 1] * camera_points[:, 1] / safe + matrix[1, 2],
        ],
        axis=1,
    )
    return pixels, depth


def image_to_camera(point: np.ndarray) -> np.ndarray:
    x, y = point
    return np.array([x, y, 1.0])


def review_crop(image: np.ndarray, output: Path, size=(320, 180)) -> None:
    import cv2

    output.parent.mkdir(parents=True, exist_ok=True)
    height, width = image.shape[:2]
    scale = min(size[0] / width, size[1] / height)
    resized = cv2.resize(
        image,
        (max(1, int(width * scale)), max(1, int(height * scale))),
        interpolation=cv2.INTER_AREA,
    )
    cv2.imwrite(str(output), resized)
