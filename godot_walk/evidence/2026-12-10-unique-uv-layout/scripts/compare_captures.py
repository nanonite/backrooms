#!/usr/bin/env python3
"""Compare the #395 matched captures against the byte-identical #385 baseline.

Both renders use the same harness, pose list, camera and PSX compositor, so the
pose manifests must match value for value.  The report needs three things from
this comparison:

* how much of the frame the UV change actually moves (mean abs RGB, changed
  pixels);
* whether the image gains or loses high-frequency detail (the swatch had
  smear and the unique atlas changes the sampling);
* the high-pass correlation with the baseline, i.e. whether the same rock
  structure is still in the same place.

It is a measurement, not a quality score.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-unique-uv-layout"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/unique-uv-layout")
V2_DIR = RUNTIME / "captures/loft-v2"
V3_DIR = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-v3-unique/captures"
)
OUTPUT = EVIDENCE / "provenance/capture_comparison.json"
NEAR_BLACK_MAX_CHANNEL = 24


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_image(directory: Path, view_id: str) -> np.ndarray:
    return np.asarray(
        Image.open(directory / f"{view_id}.png").convert("RGB"), dtype=np.float64
    )


def luminance(image: np.ndarray) -> np.ndarray:
    return 0.2126 * image[..., 0] + 0.7152 * image[..., 1] + 0.0722 * image[..., 2]


def high_pass(image: np.ndarray) -> np.ndarray:
    values = luminance(image)
    padded = np.pad(values, 1, mode="edge")
    blurred = (
        padded[:-2, 1:-1]
        + padded[2:, 1:-1]
        + padded[1:-1, :-2]
        + padded[1:-1, 2:]
        + padded[1:-1, 1:-1]
    ) / 5.0
    return values - blurred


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


def hf_correlation(first: np.ndarray, second: np.ndarray) -> float:
    a = high_pass(first).ravel()
    b = high_pass(second).ravel()
    a = a - a.mean()
    b = b - b.mean()
    denominator = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return round(float((a * b).sum() / denominator), 4) if denominator > 0 else 0.0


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
    v2_manifest = json.loads((V2_DIR / "capture_manifest.json").read_text())
    v3_manifest = json.loads((V3_DIR / "capture_manifest.json").read_text())
    v2_poses = manifest_poses(v2_manifest)
    v3_poses = manifest_poses(v3_manifest)
    if set(v2_poses) != set(v3_poses):
        raise SystemExit("view ids differ")
    mismatch = [
        view_id for view_id in v2_poses if v2_poses[view_id] != v3_poses[view_id]
    ]
    if mismatch:
        raise SystemExit(f"poses drifted: {mismatch}")
    poses: list[dict] = []
    for view_id in v2_poses:
        before = load_image(V2_DIR, view_id)
        after = load_image(V3_DIR, view_id)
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
                "detail_before": detail_proxy(before),
                "detail_after": detail_proxy(after),
                "detail_ratio": round(
                    detail_proxy(after) / max(detail_proxy(before), 1e-9), 4
                ),
                "near_black_before": int(
                    np.count_nonzero(before.max(axis=-1) < NEAR_BLACK_MAX_CHANNEL)
                ),
                "near_black_after": int(
                    np.count_nonzero(after.max(axis=-1) < NEAR_BLACK_MAX_CHANNEL)
                ),
                "hf_correlation": hf_correlation(before, after),
                "after_sha256": sha256((V3_DIR / f"{view_id}.png").read_bytes()),
            }
        )
    receipt = {
        "issue": 395,
        "schema_version": 1,
        "before_manifest_sha256": sha256(
            (V2_DIR / "capture_manifest.json").read_bytes()
        ),
        "after_manifest_sha256": sha256(
            (V3_DIR / "capture_manifest.json").read_bytes()
        ),
        "pose_ids_identical": True,
        "poses_identical": True,
        "camera_identical": v2_manifest["camera"] == v3_manifest["camera"],
        "renderer": "Godot Forward+ Vulkan with the project PSX compositor",
        "capture_note": (
            "the two renders are not bit-identical: the PSX ordered dither leaves "
            "about one percent of pixels within 12/255 across runs, and the v3 "
            "right wall now samples the mirrored half of the side-split atlas"
        ),
        "poses": poses,
        "mean_abs_rgb": round(
            float(np.mean([pose["mean_abs_rgb"] for pose in poses])), 3
        ),
        "mean_detail_ratio": round(
            float(np.mean([pose["detail_ratio"] for pose in poses])), 4
        ),
        "mean_hf_correlation": round(
            float(np.mean([pose["hf_correlation"] for pose in poses])), 4
        ),
    }
    data = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode()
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
        f"detail_ratio={receipt['mean_detail_ratio']} hf_corr={receipt['mean_hf_correlation']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
