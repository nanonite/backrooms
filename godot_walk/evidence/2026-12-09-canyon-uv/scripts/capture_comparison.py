#!/usr/bin/env python3
"""Compare the fixed-pose before/after canyon captures (issue 379).

Both scenes were rendered from the same new geometry-spec pose list, camera and
1.10 m eye height.  This script proves the manifests are pose-for-pose
identical and measures the per-pose image difference.  It also counts
near-black pixels before and after, because the #378 complaint was the
pure-black texture-hole look; PNGs under evidence are local artifacts under the
repository evidence ignore rule.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
BEFORE_MANIFEST = (
    ROOT
    / "godot_walk/evidence/2026-12-09-canyon-uv/captures/before/capture_manifest.json"
)
AFTER_MANIFEST = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-uv-v1/captures/capture_manifest.json"
)
BEFORE_DIR = ROOT / "godot_walk/evidence/2026-12-09-canyon-uv/captures/before"
AFTER_DIR = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-uv-v1/captures"
)
DEFAULT_OUTPUT = (
    ROOT / "godot_walk/evidence/2026-12-09-canyon-uv/provenance/capture_comparison.json"
)
NEAR_BLACK_MAX_CHANNEL = 24


def parse(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check", action="store_true")
    return parser.parse_args(arguments)


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def poses(entries: list[dict]) -> list[dict]:
    return [
        {
            "id": entry["id"],
            "position": [round(float(value), 4) for value in entry["position"]],
            "target": [round(float(value), 4) for value in entry["target"]],
        }
        for entry in entries
    ]


def pose_match(first: dict, second: dict) -> dict:
    errors: list[str] = []
    for group in ("views", "walk_path"):
        if poses(first.get(group) or []) != poses(second.get(group) or []):
            errors.append(f"{group} differ")
    if first.get("camera") != second.get("camera"):
        errors.append("camera settings differ")
    if first.get("geometry_spec_sha256") != second.get("geometry_spec_sha256"):
        errors.append("geometry spec hashes differ")
    return {"matched": not errors, "errors": errors}


def image_difference(first: Path, second: Path) -> dict:
    if not first.is_file() or not second.is_file():
        return {"available": False}
    left = np.asarray(Image.open(first).convert("RGB"), dtype=np.int16)
    right = np.asarray(Image.open(second).convert("RGB"), dtype=np.int16)
    if left.shape != right.shape:
        return {
            "available": True,
            "same_size": False,
            "size_first": list(left.shape[1::-1]),
            "size_second": list(right.shape[1::-1]),
        }
    difference = np.abs(left - right)
    return {
        "available": True,
        "same_size": True,
        "mean_absolute_difference": round(float(difference.mean()), 4),
        "max_absolute_difference": int(difference.max()),
        "changed_pixel_fraction": round(float((difference.max(axis=2) > 8).mean()), 6),
    }


def near_black(path: Path) -> dict:
    image = np.asarray(Image.open(path).convert("RGB"), dtype=np.int16)
    maximum = image.max(axis=2)
    return {
        "fraction": round(float((maximum < NEAR_BLACK_MAX_CHANNEL).mean()), 6),
        "count": int((maximum < NEAR_BLACK_MAX_CHANNEL).sum()),
        "pixels": int(maximum.size),
    }


def file_sha256(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def compare() -> dict:
    before = load_json(BEFORE_MANIFEST)
    after = load_json(AFTER_MANIFEST)
    match = pose_match(before, after)
    if not match["matched"]:
        raise SystemExit(
            f"the before/after manifests are not identical: {match['errors']}"
        )
    before_poses = poses(before["views"]) + poses(before["walk_path"])
    rows: list[dict] = []
    for pose in before_poses:
        name = f"{pose['id']}.png"
        rows.append(
            {
                "id": pose["id"],
                "position": pose["position"],
                "target": pose["target"],
                "before": str((BEFORE_DIR / name).relative_to(ROOT)),
                "after": str((AFTER_DIR / name).relative_to(ROOT)),
                "before_sha256": file_sha256(BEFORE_DIR / name),
                "after_sha256": file_sha256(AFTER_DIR / name),
                "difference": image_difference(BEFORE_DIR / name, AFTER_DIR / name),
                "near_black": {
                    "before": near_black(BEFORE_DIR / name),
                    "after": near_black(AFTER_DIR / name),
                },
            }
        )
    differences = [
        row["difference"]["mean_absolute_difference"]
        for row in rows
        if row["difference"].get("available")
    ]
    before_black = sum(row["near_black"]["before"]["count"] for row in rows)
    after_black = sum(row["near_black"]["after"]["count"] for row in rows)
    return {
        "schema_version": 1,
        "issue": 379,
        "eye_height_m": 1.10,
        "pose_ids": [pose["id"] for pose in before_poses],
        "pose_match": match,
        "near_black_threshold_max_channel": NEAR_BLACK_MAX_CHANNEL,
        "poses": rows,
        "summary": {
            "pose_count": len(rows),
            "mean_absolute_difference": round(float(np.mean(differences)), 4)
            if differences
            else None,
            "max_pose_mean_absolute_difference": round(float(np.max(differences)), 4)
            if differences
            else None,
            "near_black_pixels_before": before_black,
            "near_black_pixels_after": after_black,
            "near_black_reduction_fraction": round(
                float(before_black - after_black) / float(before_black), 6
            )
            if before_black
            else None,
        },
    }


def serialise(receipt: dict) -> bytes:
    return (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode("utf-8")


def main() -> int:
    arguments = parse()
    receipt = compare()
    payload = serialise(receipt)
    if arguments.check:
        if not arguments.out.is_file():
            print(f"MISSING {arguments.out}")
            return 1
        if arguments.out.read_bytes() != payload:
            print(f"MISMATCH {arguments.out}")
            return 1
        print(f"MATCH {hashlib.sha256(payload).hexdigest()}")
        return 0
    arguments.out.parent.mkdir(parents=True, exist_ok=True)
    arguments.out.write_bytes(payload)
    summary = receipt["summary"]
    print(
        f"Wrote {arguments.out.relative_to(ROOT)}: "
        f"poses={summary['pose_count']} "
        f"mean MAD={summary['mean_absolute_difference']} "
        f"near-black {summary['near_black_pixels_before']} -> "
        f"{summary['near_black_pixels_after']} "
        f"({summary['near_black_reduction_fraction']} reduction)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
