#!/usr/bin/env python3
"""Compare the #393 matched captures pose for pose.

Every pair must be *identical in poses*: same ids, same positions, same targets,
same camera.  If a pose drifts, the comparison refuses rather than reporting a
difference that is really a camera move.

Reported per pose and per pair:

* mean absolute RGB difference (0-255) over every pixel and over the central
  wall crop (the middle 60% x 60% of the frame);
* the fraction of pixels whose largest channel difference exceeds 4/255;
* high-frequency energy (mean absolute 3x3 Laplacian of the luminance) before
  and after;
* mean luminance and its standard deviation;
* near-black pixels (max channel < 24).

The repeat pair (C rendered twice from the same room and seed) is the
dither-variation estimate: the PSX ordered dither is not bit-reproducible.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-sparse-marks"
CAPTURES = EVIDENCE / "captures"
CROPS = EVIDENCE / "crops"
RECEIPT = EVIDENCE / "provenance/capture_comparison.json"

ARMS = {
    "a": {"label": "A base #385 swatch", "dir": CAPTURES / "arm_a_base"},
    "b": {"label": "B #387 grain", "dir": CAPTURES / "arm_b_grain"},
    "c": {"label": "C sparse marks", "dir": CAPTURES / "arm_c_sparse"},
    "h": {"label": "C-half sparse marks", "dir": CAPTURES / "arm_c_half"},
    "p": {"label": "C + palette16", "dir": CAPTURES / "arm_c_palette16"},
    "f": {"label": "C + rgb555", "dir": CAPTURES / "arm_c_rgb555"},
    "c_repeat": {"label": "C repeat", "dir": CAPTURES / "arm_c_sparse_repeat"},
}

PAIRS = [
    ("b_vs_a", "b", "a", "the #387 grain arm against the base swatch"),
    ("c_vs_a", "c", "a", "the sparse arm against the base swatch"),
    ("c_vs_b", "c", "b", "sparse vs grain with arm B's floor held fixed"),
    ("h_vs_a", "h", "a", "the half-budget sparse arm against the base swatch"),
    ("h_vs_c", "h", "c", "the half-budget sensitivity arm against the matched arm"),
    ("p_vs_c", "p", "c", "the 16-entry per-surface palette toggle"),
    ("f_vs_c", "f", "c", "the RGB555 framebuffer toggle"),
    ("c_repeat_vs_c", "c_repeat", "c", "the same room and seed rendered twice"),
]

CHANGED_THRESHOLD = 4
NEAR_BLACK = 24
CENTRAL_MARGIN = 0.2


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


def central_crop(rgb):
    height, width = rgb.shape[:2]
    top = int(height * CENTRAL_MARGIN)
    left = int(width * CENTRAL_MARGIN)
    bottom = height - top
    right = width - left
    return rgb[top:bottom, left:right]


def compare_pose(view: dict, before: Path, after: Path) -> dict:
    import numpy as np

    first = load_rgb(before / f"{view['id']}.png")
    second = load_rgb(after / f"{view['id']}.png")
    if first.shape != second.shape:
        raise SystemExit(f"{view['id']}: capture sizes differ")
    difference = np.abs(first - second)
    first_luminance = luminance(first)
    second_luminance = luminance(second)
    crop_first = load_rgb(before / f"{view['id']}.png")
    crop_first = central_crop(crop_first)
    crop_second = central_crop(load_rgb(after / f"{view['id']}.png"))
    return {
        "id": view["id"],
        "mean_abs_rgb_diff": round(float(difference.mean()), 3),
        "central_crop_mean_abs_rgb_diff": round(
            float(np.abs(crop_first - crop_second).mean()), 3
        ),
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


def compare_pair(name: str, before_key: str, after_key: str, note: str) -> dict:
    before = ARMS[before_key]["dir"]
    after = ARMS[after_key]["dir"]
    before_manifest = load_manifest(before)
    after_manifest = load_manifest(after)
    before_poses = {pose_key(view) for view in before_manifest["views"]}
    after_poses = {pose_key(view) for view in after_manifest["views"]}
    if before_poses != after_poses:
        raise SystemExit(f"{name}: capture poses are not identical")
    for key in ("fov_degrees", "near", "far", "eye_height_m"):
        if before_manifest["camera"][key] != after_manifest["camera"][key]:
            raise SystemExit(f"{name}: camera {key} differs")
    poses = [compare_pose(view, before, after) for view in before_manifest["views"]]
    count = len(poses)
    return {
        "pair": name,
        "before": before_key,
        "after": after_key,
        "before_label": ARMS[before_key]["label"],
        "after_label": ARMS[after_key]["label"],
        "note": note,
        "pose_count": count,
        "poses_identical": True,
        "camera_identical": True,
        "scene_before": before_manifest["scene"],
        "scene_after": after_manifest["scene"],
        "poses": poses,
        "mean_abs_rgb_diff": round(
            sum(pose["mean_abs_rgb_diff"] for pose in poses) / count, 3
        ),
        "central_crop_mean_abs_rgb_diff": round(
            sum(pose["central_crop_mean_abs_rgb_diff"] for pose in poses) / count, 3
        ),
        "changed_pixel_fraction": round(
            sum(pose["changed_pixel_fraction"] for pose in poses) / count, 5
        ),
        "detail_before": round(sum(pose["detail_before"] for pose in poses) / count, 4),
        "detail_after": round(sum(pose["detail_after"] for pose in poses) / count, 4),
        "detail_ratio": round(
            sum(pose["detail_after"] for pose in poses)
            / sum(pose["detail_before"] for pose in poses),
            4,
        ),
        "near_black_before": sum(pose["near_black_before"] for pose in poses),
        "near_black_after": sum(pose["near_black_after"] for pose in poses),
    }


def build_contact_sheets() -> list[dict]:
    """One A | B | C strip and one C | P | F strip per pose."""
    from PIL import Image

    records = []
    CROPS.mkdir(parents=True, exist_ok=True)
    views = [view["id"] for view in load_manifest(ARMS["a"]["dir"])["views"]]
    for view_id in views:
        for name, keys in (
            ("abc", ("a", "b", "c")),
            ("toggles", ("c", "p", "f")),
            ("contrast", ("c", "h")),
        ):
            images = [
                Image.open(ARMS[key]["dir"] / f"{view_id}.png").convert("RGB")
                for key in keys
            ]
            width, height = images[0].size
            sheet = Image.new("RGB", (width * len(images), height))
            for index, image in enumerate(images):
                sheet.paste(image, (index * width, 0))
            path = CROPS / f"contact_{name}_{view_id}.jpg"
            sheet.save(path, format="JPEG", quality=88)
            records.append(
                {
                    "path": str(path.relative_to(ROOT)),
                    "pose": view_id,
                    "arms": list(keys),
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                }
            )
    return records


def capture_hashes() -> list[dict]:
    """SHA-256 of every raw capture and manifest (the files stay local)."""
    records = []
    for key, arm in ARMS.items():
        directory = arm["dir"]
        for path in sorted(directory.glob("*")):
            if path.is_file():
                records.append(
                    {
                        "arm": key,
                        "path": str(path.relative_to(ROOT)),
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    }
                )
    return records


def build_receipt() -> dict:
    return {
        "schema_version": 1,
        "issue": 393,
        "method": (
            "matched poses read from each room's own spec; every candidate copies "
            "the base room's matched_poses verbatim, so the manifests are identical "
            "in poses by construction"
        ),
        "changed_pixel_threshold": CHANGED_THRESHOLD,
        "near_black_threshold": NEAR_BLACK,
        "central_crop_margin_fraction": CENTRAL_MARGIN,
        "note": (
            "The difference is large where a layer touches every wall texel; it is "
            "not a quality score. Arm B's floor sheet is held in arm C so c_vs_b "
            "isolates the wall."
        ),
        "pairs": [compare_pair(*entry) for entry in PAIRS],
        "contact_sheets": build_contact_sheets(),
        "capture_files": capture_hashes(),
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)
    receipt = build_receipt()
    if options.check:
        if not RECEIPT.exists():
            print("missing receipt")
            return 1
        if json.loads(RECEIPT.read_text()) != receipt:
            print("DRIFT capture_comparison.json")
            return 1
        print(f"MATCH {RECEIPT.relative_to(ROOT)}")
        return 0
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(f"WROTE {RECEIPT.relative_to(ROOT)}")
    for pair in receipt["pairs"]:
        print(
            f"  {pair['pair']}: mean diff {pair['mean_abs_rgb_diff']} "
            f"(wall crop {pair['central_crop_mean_abs_rgb_diff']}) "
            f"detail {pair['detail_before']} -> {pair['detail_after']} "
            f"({pair['detail_ratio']}) "
            f"near-black {pair['near_black_before']} -> {pair['near_black_after']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
