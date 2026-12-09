#!/usr/bin/env python3
"""Compare the #385 before/after matched captures.

Reads the #381 before manifest and the #385 after manifest, asserts that every
pose id, position, target and camera value is identical, and records per-pose
image differences plus the two measurements the report leans on:

* the near-black pixel count (``max channel < 24``), which the colour grade
  should reduce;
* fixed-region colour statistics: the spawn wedge (the dark background the
  open-sky treatment replaces) and the right-wall / strata wall boxes (the
  saturation and luminance the grade should lift toward the panorama).

It is a measurement, not a quality score.  ``--check`` compares the JSON bytes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
SOURCE_SLUG = "video-22909eb734e4d8e2"
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-09-canyon-fix-v2"
ROOM = (
    ROOT
    / "godot_walk/source_library/sources"
    / SOURCE_SLUG
    / "rooms/slot-canyon-loft-v2"
)
BEFORE_DIR = EVIDENCE / "captures/before"
AFTER_DIR = ROOM / "captures"
OUTPUT = EVIDENCE / "provenance/capture_comparison.json"

NEAR_BLACK_MAX_CHANNEL = 24

# Fixed image boxes (y0, y1, x0, x1) in the 1152 x 648 captures.
REGIONS = {
    "spawn_wedge": {"pose": "spawn_up_corridor", "box": [0, 250, 340, 540]},
    "spawn_right_wall": {"pose": "spawn_up_corridor", "box": [150, 350, 650, 1100]},
    "strata_wall": {"pose": "west_wall_strata", "box": [0, 360, 0, 1152]},
    "turn_wedge": {"pose": "walk_02_turn", "box": [0, 150, 0, 320]},
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_image(directory: Path, view_id: str) -> np.ndarray:
    path = directory / f"{view_id}.png"
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float64)


def luminance(image: np.ndarray) -> np.ndarray:
    return 0.2126 * image[..., 0] + 0.7152 * image[..., 1] + 0.0722 * image[..., 2]


def saturation(image: np.ndarray) -> np.ndarray:
    maxima = image.max(axis=-1)
    minima = image.min(axis=-1)
    return np.where(maxima > 1e-6, (maxima - minima) / np.maximum(maxima, 1e-6), 0.0)


def detail_proxy(image: np.ndarray) -> float:
    values = luminance(image)
    laplacian = (
        4.0 * values[1:-1, 1:-1]
        - values[:-2, 1:-1]
        - values[2:, 1:-1]
        - values[1:-1, :-2]
        - values[1:-1, 2:]
    )
    return round(float(np.abs(laplacian).mean()), 4)


def region_stats(image: np.ndarray, box: list[int]) -> dict:
    y0, y1, x0, x1 = box
    crop = image[y0:y1, x0:x1]
    return {
        "mean_rgb": [
            round(float(value), 2) for value in crop.reshape(-1, 3).mean(axis=0)
        ],
        "mean_luminance": round(float(luminance(crop).mean()), 3),
        "mean_saturation": round(float(saturation(crop).mean()), 3),
        "near_black_pixels": int(
            np.count_nonzero(crop.max(axis=-1) < NEAR_BLACK_MAX_CHANNEL)
        ),
    }


def manifest_poses(manifest: dict) -> dict:
    poses = {}
    for view in manifest["views"] + manifest["walk_path"]:
        poses[view["id"]] = {
            "position": [round(float(value), 9) for value in view["position"]],
            "target": [round(float(value), 9) for value in view["target"]],
        }
    return poses


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)
    before_manifest = json.loads((BEFORE_DIR / "capture_manifest.json").read_text())
    after_manifest = json.loads((AFTER_DIR / "capture_manifest.json").read_text())
    before_poses = manifest_poses(before_manifest)
    after_poses = manifest_poses(after_manifest)
    if set(before_poses) != set(after_poses):
        raise SystemExit("before and after view ids differ")
    pose_mismatch = [
        view_id
        for view_id in before_poses
        if before_poses[view_id] != after_poses[view_id]
    ]
    if pose_mismatch:
        raise SystemExit(f"poses drifted: {pose_mismatch}")
    camera_match = before_manifest["camera"] == after_manifest["camera"]

    poses = []
    for view_id in before_poses:
        before = load_image(BEFORE_DIR, view_id)
        after = load_image(AFTER_DIR, view_id)
        if before.shape != after.shape:
            raise SystemExit(f"{view_id} sizes differ")
        difference = np.abs(before - after)
        poses.append(
            {
                "id": view_id,
                "mean_abs_rgb": round(float(difference.mean()), 3),
                "changed_pixel_fraction": round(
                    float(np.mean(difference.max(axis=-1) > 8.0)), 4
                ),
                "near_black_before": int(
                    np.count_nonzero(before.max(axis=-1) < NEAR_BLACK_MAX_CHANNEL)
                ),
                "near_black_after": int(
                    np.count_nonzero(after.max(axis=-1) < NEAR_BLACK_MAX_CHANNEL)
                ),
                "detail_before": detail_proxy(before),
                "detail_after": detail_proxy(after),
                "after_sha256": sha256((AFTER_DIR / f"{view_id}.png").read_bytes()),
            }
        )
    regions = {}
    for name, record in REGIONS.items():
        regions[name] = {
            "pose": record["pose"],
            "box_y0_y1_x0_x1": record["box"],
            "before": region_stats(
                load_image(BEFORE_DIR, record["pose"]), record["box"]
            ),
            "after": region_stats(load_image(AFTER_DIR, record["pose"]), record["box"]),
        }
    receipt = {
        "issue": 385,
        "schema_version": 1,
        "before_manifest_sha256": sha256(
            (BEFORE_DIR / "capture_manifest.json").read_bytes()
        ),
        "after_manifest_sha256": sha256(
            (AFTER_DIR / "capture_manifest.json").read_bytes()
        ),
        "pose_ids_identical": True,
        "poses_identical": True,
        "camera_identical": camera_match,
        "renderer": "Godot Forward+ Vulkan with the project PSX compositor",
        "capture_note": "two renders on the shared GPU (DISPLAY=:1) are not bit-identical: the PSX ordered dither leaves about 1.3 % of pixels within 12/255 across runs",
        "poses": poses,
        "total_near_black_before": sum(pose["near_black_before"] for pose in poses),
        "total_near_black_after": sum(pose["near_black_after"] for pose in poses),
        "mean_abs_rgb": round(
            float(np.mean([pose["mean_abs_rgb"] for pose in poses])), 3
        ),
        "regions": regions,
    }
    text = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    data = text.encode()
    if options.check:
        if not OUTPUT.exists() or OUTPUT.read_bytes() != data:
            print("MISMATCH")
            return 1
        print(f"MATCH {sha256(data)[:16]}…")
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(data)
    print(
        f"WROTE {sha256(data)[:16]}… mean_abs_rgb={receipt['mean_abs_rgb']} "
        f"near_black {receipt['total_near_black_before']}->{receipt['total_near_black_after']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
