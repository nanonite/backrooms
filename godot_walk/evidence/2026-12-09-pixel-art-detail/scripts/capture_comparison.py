#!/usr/bin/env python3
"""Compare the #387 matched before/after captures pose for pose.

The two manifests of a room pair must be *identical in poses*: same ids, same
positions, same targets, same camera. If a pose drifts, the comparison refuses
rather than reporting a difference that is really a camera move.

Reported per pose:

* mean absolute RGB difference (0-255) over every pixel;
* the fraction of pixels whose largest channel difference exceeds 4/255;
* high-frequency energy (mean absolute 3x3 Laplacian of the luminance) before
  and after - the quantity the detail layer is supposed to raise;
* mean luminance and its standard deviation before and after - a proxy for
  whether the detail layer flattened the source's tone;
* near-black pixels (max channel < 24).

``--check`` re-runs the arithmetic and compares the receipt hash, so a drifted
capture set fails loudly.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-09-pixel-art-detail"
CANYON_BEFORE = EVIDENCE / "captures/canyon_before"
CANYON_AFTER = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/captures"
)
HALL_BEFORE = EVIDENCE / "captures/hall_before"
HALL_AFTER = (
    ROOT
    / "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/captures"
)
RECEIPT = EVIDENCE / "provenance/capture_comparison.json"

PAIRS = [
    {"room": "slot-canyon-pixel-v1", "before": CANYON_BEFORE, "after": CANYON_AFTER},
    {"room": "industrial-hall-pixel-v1", "before": HALL_BEFORE, "after": HALL_AFTER},
]

CHANGED_THRESHOLD = 4
NEAR_BLACK = 24


def load_manifest(directory: Path) -> dict:
    return json.loads((directory / "capture_manifest.json").read_text())


def pose_key(view: dict) -> tuple:
    return (
        view["id"],
        tuple(round(float(value), 6) for value in view["position"]),
        tuple(round(float(value), 6) for value in view["target"]),
    )


def load_rgb(path: Path):
    import numpy as np
    from PIL import Image

    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"), dtype=np.float64)


def luminance(rgb):
    return rgb @ [0.2126, 0.7152, 0.0722]


def laplacian_energy(gray) -> float:
    import numpy as np

    kernel = np.array([[0.0, 1.0, 0.0], [1.0, -4.0, 1.0], [0.0, 1.0, 0.0]])
    height, width = gray.shape
    window = np.zeros((height - 2, width - 2, 9), dtype=np.float64)
    index = 0
    for row in range(3):
        for column in range(3):
            window[:, :, index] = gray[
                row : row + height - 2, column : column + width - 2
            ]
            index += 1
    response = window @ kernel.reshape(-1)
    return float(abs(response).mean())


def compare_pose(view: dict, before: Path, after: Path) -> dict:
    import numpy as np

    first = load_rgb(before / f"{view['id']}.png")
    second = load_rgb(after / f"{view['id']}.png")
    if first.shape != second.shape:
        raise SystemExit(f"{view['id']}: capture sizes differ")
    difference = np.abs(first - second)
    first_luminance = luminance(first)
    second_luminance = luminance(second)
    return {
        "id": view["id"],
        "mean_abs_rgb_diff": round(float(difference.mean()), 3),
        "changed_pixel_fraction": round(
            float((difference.max(axis=2) > CHANGED_THRESHOLD).mean()), 5
        ),
        "detail_before": round(laplacian_energy(first_luminance), 4),
        "detail_after": round(laplacian_energy(second_luminance), 4),
        "luminance_mean_before": round(float(first_luminance.mean()), 3),
        "luminance_mean_after": round(float(second_luminance.mean()), 3),
        "luminance_std_before": round(float(first_luminance.std()), 3),
        "luminance_std_after": round(float(second_luminance.std()), 3),
        "near_black_before": int((first.max(axis=2) < NEAR_BLACK).sum()),
        "near_black_after": int((second.max(axis=2) < NEAR_BLACK).sum()),
    }


def compare_pair(entry: dict) -> dict:
    before_manifest = load_manifest(entry["before"])
    after_manifest = load_manifest(entry["after"])
    before_poses = {pose_key(view) for view in before_manifest["views"]}
    after_poses = {pose_key(view) for view in after_manifest["views"]}
    if before_poses != after_poses:
        raise SystemExit(f"{entry['room']}: capture poses are not identical")
    for key in ("fov_degrees", "near", "far", "eye_height_m"):
        if before_manifest["camera"][key] != after_manifest["camera"][key]:
            raise SystemExit(f"{entry['room']}: camera {key} differs")
    poses = [
        compare_pose(view, entry["before"], entry["after"])
        for view in before_manifest["views"]
    ]
    return {
        "room": entry["room"],
        "pose_count": len(poses),
        "poses_identical": True,
        "camera_identical": True,
        "scene_before": before_manifest["scene"],
        "scene_after": after_manifest["scene"],
        "poses": poses,
        "mean_abs_rgb_diff": round(
            sum(pose["mean_abs_rgb_diff"] for pose in poses) / len(poses), 3
        ),
        "detail_before": round(
            sum(pose["detail_before"] for pose in poses) / len(poses), 4
        ),
        "detail_after": round(
            sum(pose["detail_after"] for pose in poses) / len(poses), 4
        ),
        "near_black_before": sum(pose["near_black_before"] for pose in poses),
        "near_black_after": sum(pose["near_black_after"] for pose in poses),
    }


def build_receipt() -> dict:
    return {
        "schema_version": 1,
        "issue": 387,
        "method": (
            "matched poses read from each room's own spec; the candidate copies the base room's "
            "matched_poses verbatim, so the before/after manifests are identical in poses by construction"
        ),
        "note": "The difference is large where the detail layer touches every wall texel; it is not a quality score.",
        "pairs": [compare_pair(entry) for entry in PAIRS],
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)
    receipt = build_receipt()
    payload = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    digest = hashlib.sha256(payload.encode()).hexdigest()
    if options.check:
        if not RECEIPT.exists():
            print("missing receipt")
            return 1
        if RECEIPT.read_text() != payload:
            print("DRIFT capture_comparison.json")
            return 1
        print(f"MATCH {digest}")
        return 0
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(payload)
    print(f"WROTE {RECEIPT.relative_to(ROOT)}")
    for pair in receipt["pairs"]:
        print(
            f"  {pair['room']}: mean diff {pair['mean_abs_rgb_diff']} "
            f"detail {pair['detail_before']} -> {pair['detail_after']} "
            f"near-black {pair['near_black_before']} -> {pair['near_black_after']}"
        )
    print(f"  digest {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
