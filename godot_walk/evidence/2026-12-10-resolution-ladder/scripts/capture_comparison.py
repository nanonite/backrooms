#!/usr/bin/env python3
"""Compare the seven ladder captures against the 8K ground-truth arm.

Pose identity is checked before any number is computed: every arm must share the
ground-truth manifest's nine view ids and their position/target vectors, and the
same camera block.  The frame metrics are the #387 ones (mean absolute RGB
difference, changed-pixel fraction, 3x3-Laplacian detail energy, mean luminance,
near-black count) plus a high-pass correlation against the ground-truth frame.

Only small per-arm contact sheets are committed; the 1152x648 captures stay in
the evidence directory under the existing ignore rule.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder"
RUNS = EVIDENCE / "provenance/render_runs.json"
OUTPUT = EVIDENCE / "provenance/captures.json"
CROPS = EVIDENCE / "crops"
REFERENCE = "gt8k"

LUMINANCE = np.array([0.2126, 0.7152, 0.0722], dtype=np.float64)


def load_rgb(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"))


def sha256(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest_views(manifest: dict) -> list[dict]:
    return list(manifest["views"]) + list(manifest["walk_path"])


def pose_key(entry: dict) -> tuple:
    return (
        entry["id"],
        tuple(entry["position"]),
        tuple(entry["target"]),
    )


def luma(rgb: np.ndarray) -> np.ndarray:
    return rgb.astype(np.float64) @ LUMINANCE


def detail_energy(rgb: np.ndarray) -> float:
    gray = luma(rgb)
    return round(float(np.mean(np.abs(cv2.Laplacian(gray, cv2.CV_64F)))), 4)


def frame_metrics(reference: np.ndarray, test: np.ndarray) -> dict:
    difference = np.abs(reference.astype(np.int16) - test.astype(np.int16))
    changed = np.any(difference > 2, axis=2)
    reference_luma = luma(reference)
    test_luma = luma(test)
    reference_hp = (
        reference_luma - cv2.GaussianBlur(reference_luma, (0, 0), 1.0)
    ).ravel()
    test_hp = (test_luma - cv2.GaussianBlur(test_luma, (0, 0), 1.0)).ravel()
    correlation = float(np.corrcoef(reference_hp, test_hp)[0, 1])
    return {
        "mean_abs_rgb_diff": round(float(difference.mean()), 4),
        "changed_pixel_fraction": round(float(changed.mean()), 6),
        "detail_energy_reference": detail_energy(reference),
        "detail_energy_test": detail_energy(test),
        "detail_energy_ratio": round(
            detail_energy(test) / max(detail_energy(reference), 1e-9), 6
        ),
        "high_pass_correlation": round(correlation, 6),
        "mean_luminance_reference": round(float(reference_luma.mean()), 4),
        "mean_luminance_test": round(float(test_luma.mean()), 4),
        "near_black_reference": int(np.count_nonzero(reference.max(axis=2) < 24)),
        "near_black_test": int(np.count_nonzero(test.max(axis=2) < 24)),
    }


def contact_sheet(arm: str, images: list[tuple[str, Path]], path: Path) -> None:
    tile_width, tile_height = 256, 144
    columns = 3
    rows = (len(images) + columns - 1) // columns
    header = 22
    canvas = Image.new(
        "RGB",
        (tile_width * columns, header + tile_height * rows),
        (22, 22, 22),
    )
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (4, 4),
        f"arm {arm}  (3x3 poses, PSX pixel_size 3 / 24 levels)",
        fill=(235, 235, 235),
    )
    for index, (view_id, image_path) in enumerate(images):
        row, column = divmod(index, columns)
        frame = (
            Image.open(image_path)
            .convert("RGB")
            .resize((tile_width, tile_height), Image.LANCZOS)
        )
        x = column * tile_width
        y = header + row * tile_height
        canvas.paste(frame, (x, y))
        draw.rectangle(
            [x, y, x + tile_width - 1, y + tile_height - 1],
            outline=(60, 60, 60),
        )
        draw.text((x + 4, y + 4), view_id, fill=(255, 255, 255))
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(path, format="JPEG", quality=88, optimize=True)


def build() -> dict:
    runs = json.loads(RUNS.read_text())["runs"]
    by_arm = {run["arm"]: run for run in runs}
    reference_run = by_arm[REFERENCE]
    reference_output = ROOT / reference_run["output"]
    reference_manifest = json.loads(
        (reference_output / "capture_manifest.json").read_text()
    )
    reference_views = manifest_views(reference_manifest)
    reference_poses = [pose_key(entry) for entry in reference_views]

    payload = {
        "schema_version": 1,
        "issue": 386,
        "reference_arm": REFERENCE,
        "compositor": {
            "pixel_size": 3,
            "color_levels": 24,
            "renderer": reference_manifest["renderer"],
        },
        "camera": reference_manifest["camera"],
        "arms": [],
        "contact_sheets": [],
    }

    for run in runs:
        output = ROOT / run["output"]
        manifest = json.loads((output / "capture_manifest.json").read_text())
        views = manifest_views(manifest)
        poses = [pose_key(entry) for entry in views]
        if poses != reference_poses:
            raise SystemExit(f"pose mismatch in {run['arm']}")
        if manifest["camera"] != reference_manifest["camera"]:
            raise SystemExit(f"camera mismatch in {run['arm']}")
        orientation = "reference" if run["arm"] == REFERENCE else "candidate"
        pose_records = []
        images = []
        for reference_entry, entry in zip(reference_views, views, strict=True):
            reference_image = load_rgb(
                reference_output / f"{reference_entry['id']}.png"
            )
            test_image = load_rgb(output / f"{entry['id']}.png")
            pose_records.append(
                {
                    "id": entry["id"],
                    "position": entry["position"],
                    "target": entry["target"],
                    "reference_image_sha256": sha256(
                        reference_output / f"{reference_entry['id']}.png"
                    ),
                    "test_image_sha256": sha256(output / f"{entry['id']}.png"),
                    **frame_metrics(reference_image, test_image),
                }
            )
            images.append((entry["id"], output / f"{entry['id']}.png"))
        contact_path = CROPS / f"captures_{run['arm']}.jpg"
        contact_sheet(run["arm"], images, contact_path)
        payload["arms"].append(
            {
                "arm": run["arm"],
                "orientation": orientation,
                "scene": run["scene"],
                "output": run["output"],
                "command": run["command"],
                "pose_count": len(pose_records),
                "poses": pose_records,
                "contact_sheet": str(contact_path.relative_to(ROOT)),
                "contact_sheet_sha256": sha256(contact_path),
            }
        )
        payload["contact_sheets"].append(
            {
                "arm": run["arm"],
                "path": str(contact_path.relative_to(ROOT)),
                "sha256": sha256(contact_path),
                "tile_px": [256, 144],
            }
        )
    return payload


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(arguments)
    payload = build()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(f"WROTE {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
