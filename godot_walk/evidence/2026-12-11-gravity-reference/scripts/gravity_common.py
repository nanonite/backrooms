#!/usr/bin/env python3
"""Shared loading and receipt helpers for the #401 gravity-reference run."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

EVIDENCE = Path(__file__).resolve().parents[1]
ROOT = EVIDENCE.parents[2]
PROVENANCE = EVIDENCE / "provenance"
CROPS = EVIDENCE / "crops"
SCORER_EVIDENCE = ROOT / "godot_walk/evidence/2026-12-11-scorer-controls"
MATCHED_SOURCE = ROOT / "godot_walk/evidence/2026-12-10-matched-source-fusion"
ALIGNMENT_EVIDENCE = ROOT / "godot_walk/evidence/2026-12-11-mesh-colmap-alignment"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/gravity-reference")
CATHEDRAL_RUNTIME = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/matched-source-fusion/derived"
)
VGGT_GEOMETRY = CATHEDRAL_RUNTIME / "samples/A/export/vggt_geometry.npz"
VGGT_MEASUREMENT = CATHEDRAL_RUNTIME / "measurement/A.json"
BEELERTZ_MODEL = RUNTIME / "beelitz84/work/sparse/0"
BEELERTZ_FRAMES = RUNTIME / "beelitz84/frames"
FRAME_WINDOW = (84.0, 100.0)
DECLARED_EYE_HEIGHT_M = 1.6

for path in (ALIGNMENT_EVIDENCE / "scripts", MATCHED_SOURCE / "scripts"):
    if str(path) not in sys.path:
        sys.path.append(str(path))

import alignment_common as alignment


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text())


def write_json(path: Path, payload: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def load_cathedral() -> dict:
    """The #396/#398 Cathedral solve, cloud and room-frame similarity."""
    reconstruction = alignment.reconstruction()
    point_ids = list(reconstruction.points3D.keys())
    points_sfm = np.array(
        [reconstruction.points3D[int(key)].xyz for key in point_ids],
        dtype=np.float64,
    )
    sfm = read_json(alignment.SFM)
    bridge = read_json(alignment.BRIDGE)
    scale, rotation, translation, rms = alignment.similarity()
    points_room = scale * (points_sfm @ rotation.T) + translation
    camera_room = np.array(
        [camera["centre_godot"] for camera in bridge["cameras"]], dtype=np.float64
    ) - np.array([0.0, DECLARED_EYE_HEIGHT_M, 0.0])
    return {
        "reconstruction": reconstruction,
        "point_ids": point_ids,
        "points_sfm": points_sfm,
        "points_room": points_room,
        "camera_room": camera_room,
        "sfm": sfm,
        "bridge": bridge,
        "scale": float(scale),
        "rotation": rotation,
        "translation": translation,
        "similarity_rms_m": float(rms),
        "base_spec": read_json(alignment.BASE_SPEC),
    }


def camera_up_sfm(sfm: dict) -> dict:
    """Per-frame camera up (COLMAP y is down) and the mean direction."""
    ups = np.array(
        [
            np.array(image["rotation_cam_to_world_sfm"], dtype=np.float64)
            @ np.array([0.0, -1.0, 0.0])
            for image in sfm["images"]
        ]
    )
    mean = ups.mean(axis=0)
    mean = mean / np.linalg.norm(mean)
    deviations = np.degrees(np.arccos(np.clip(ups @ mean, -1.0, 1.0)))
    return {
        "per_frame": ups,
        "mean": mean,
        "max_deviation_degrees": float(deviations.max()),
    }


def camera_path_sfm(sfm: dict) -> np.ndarray:
    return np.array([image["centre_sfm"] for image in sfm["images"]], dtype=np.float64)


def load_corrected_cathedral(data: dict) -> dict:
    """Rebuild the #396 bridge with the documented VGGT convention.

    VGGT's ``pose_encoding_to_extri_intri`` returns OpenCV **world-to-camera**
    extrinsics ``[R|t]``.  The camera centre is therefore ``-R.T @ t`` and the
    world camera up is ``R.T @ [0, -1, 0]``.  ``vggt_scene_geometry`` used
    ``-R @ t`` and ``R @ [0, -1, 0]``; this helper applies the documented
    convention and refits the same centre-only similarity.  It does not edit
    the shared pipeline.
    """
    import fusion_common
    import generate_cathedral_colmap_spec as colmap_spec

    geometry = np.load(VGGT_GEOMETRY)
    extrinsics = geometry["extrinsics"].astype(np.float64)
    rotation = extrinsics[:, :3, :3]
    translation = extrinsics[:, :3, 3]
    centres_units = -np.einsum("sji,sj->si", rotation, translation)
    ups = np.einsum("sji,j->si", rotation, np.array([0.0, -1.0, 0.0]))
    up_mean = ups.mean(axis=0)
    up_mean = up_mean / np.linalg.norm(up_mean)
    world_rotation = fusion_common.rotation_from_up(up_mean)
    measurement = read_json(VGGT_MEASUREMENT)
    metres_per_unit = float(measurement["scale"]["metres_per_unit"])
    target = metres_per_unit * (centres_units - centres_units[0]) @ world_rotation.T
    source = camera_path_sfm(data["sfm"])
    scale, rotation, translation, rms = colmap_spec.umeyama_3d(source, target)
    points_room = scale * (data["points_sfm"] @ rotation.T) + translation
    return {
        "centres_units": centres_units,
        "camera_up_vggt": up_mean,
        "world_rotation": world_rotation,
        "target": target,
        "scale": float(scale),
        "rotation": rotation,
        "translation": translation,
        "similarity_rms_m": float(rms),
        "points_room": points_room,
        "camera_room": target,
    }


def buggy_cathedral_frame(data: dict) -> dict:
    """Reconstruct the #396 target from the pre-fix ``-R t`` centres."""
    geometry = np.load(VGGT_GEOMETRY)
    extrinsics = geometry["extrinsics"].astype(np.float64)
    rotation = extrinsics[:, :3, :3]
    translation = extrinsics[:, :3, 3]
    centres_units = -np.einsum("sij,sj->si", rotation, translation)
    ups = np.einsum("sij,j->si", rotation, np.array([0.0, -1.0, 0.0]))
    up_mean = ups.mean(axis=0)
    up_mean = up_mean / np.linalg.norm(up_mean)
    import fusion_common

    world_rotation = fusion_common.rotation_from_up(up_mean)
    measurement = read_json(VGGT_MEASUREMENT)
    metres_per_unit = float(measurement["scale"]["metres_per_unit"])
    target = metres_per_unit * (centres_units - centres_units[0]) @ world_rotation.T
    return {
        "centres_units": centres_units,
        "camera_up_vggt": up_mean,
        "world_rotation": world_rotation,
        "target": target,
    }
