#!/usr/bin/env python3
"""Compare the fixed-pose canyon captures with and without the vertex bake (381).

Both scenes were rendered from the same #381 geometry-spec pose list, camera and
1.10 m eye height: the #380 loft without a bake and the #381 loft with baked
ambient occlusion and warm top light.  This script proves the manifests are
pose-for-pose identical, measures the per-pose image difference and luminance
gradient energy, and compares near-black pixels with the #377 measured-room
reference to show the pure-black regions being replaced.  PNGs under evidence
are local artifacts under the repository evidence ignore rule; the tracked
after renders live in the candidate room folder.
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
    / "godot_walk/evidence/2026-12-09-canyon-vertex-ao/captures/before/capture_manifest.json"
)
AFTER_MANIFEST = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-vertex-ao-v1/captures/capture_manifest.json"
)
BEFORE_DIR = ROOT / "godot_walk/evidence/2026-12-09-canyon-vertex-ao/captures/before"
AFTER_DIR = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-vertex-ao-v1/captures"
)
REFERENCE_DIR = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-measured-v1/captures"
)
DEFAULT_OUTPUT = (
    ROOT
    / "godot_walk/evidence/2026-12-09-canyon-vertex-ao/provenance/capture_comparison.json"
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


def luminance(path: Path) -> np.ndarray:
    image = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64)
    return 0.2126 * image[:, :, 0] + 0.7152 * image[:, :, 1] + 0.0722 * image[:, :, 2]


def detail_energy(path: Path) -> float:
    """Mean luminance gradient magnitude: a coarse proxy for visible rock detail."""
    values = luminance(path)
    vertical = np.abs(np.diff(values, axis=0)).mean()
    horizontal = np.abs(np.diff(values, axis=1)).mean()
    return round(float((vertical + horizontal) / 2.0), 6)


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
        before_path = BEFORE_DIR / name
        after_path = AFTER_DIR / name
        before_energy = detail_energy(before_path) if before_path.is_file() else None
        after_energy = detail_energy(after_path) if after_path.is_file() else None
        rows.append(
            {
                "id": pose["id"],
                "position": pose["position"],
                "target": pose["target"],
                "before": str(before_path.relative_to(ROOT)),
                "after": str(after_path.relative_to(ROOT)),
                "before_sha256": file_sha256(before_path),
                "after_sha256": file_sha256(after_path),
                "difference": image_difference(before_path, after_path),
                "near_black": {
                    "reference_measured_377": near_black(REFERENCE_DIR / name)
                    if (REFERENCE_DIR / name).is_file()
                    else None,
                    "before": near_black(before_path),
                    "after": near_black(after_path),
                },
                "detail_energy": {
                    "before": before_energy,
                    "after": after_energy,
                    "ratio": round(after_energy / before_energy, 4)
                    if before_energy and after_energy is not None
                    else None,
                },
            }
        )
    differences = [
        row["difference"]["mean_absolute_difference"]
        for row in rows
        if row["difference"].get("available")
    ]
    before_energy = [
        row["detail_energy"]["before"] for row in rows if row["detail_energy"]["before"]
    ]
    after_energy = [
        row["detail_energy"]["after"] for row in rows if row["detail_energy"]["after"]
    ]
    before_black = sum(row["near_black"]["before"]["count"] for row in rows)
    after_black = sum(row["near_black"]["after"]["count"] for row in rows)
    reference_black = sum(
        row["near_black"]["reference_measured_377"]["count"]
        for row in rows
        if row["near_black"]["reference_measured_377"] is not None
    )
    mean_before_energy = float(np.mean(before_energy)) if before_energy else None
    mean_after_energy = float(np.mean(after_energy)) if after_energy else None
    return {
        "schema_version": 1,
        "issue": 381,
        "eye_height_m": 1.10,
        "pose_ids": [pose["id"] for pose in before_poses],
        "pose_match": match,
        "near_black_threshold_max_channel": NEAR_BLACK_MAX_CHANNEL,
        "detail_energy_definition": (
            "mean absolute luminance gradient (vertical + horizontal)/2 over the "
            "1152x648 frame; a coarse proxy for added high-frequency rock detail"
        ),
        "poses": rows,
        "summary": {
            "pose_count": len(rows),
            "mean_absolute_difference": round(float(np.mean(differences)), 4)
            if differences
            else None,
            "max_pose_mean_absolute_difference": round(float(np.max(differences)), 4)
            if differences
            else None,
            "mean_detail_energy_before": round(mean_before_energy, 6)
            if mean_before_energy is not None
            else None,
            "mean_detail_energy_after": round(mean_after_energy, 6)
            if mean_after_energy is not None
            else None,
            "detail_energy_ratio": round(mean_after_energy / mean_before_energy, 4)
            if mean_before_energy and mean_after_energy is not None
            else None,
            "near_black_pixels_reference_377": reference_black,
            "near_black_pixels_before": before_black,
            "near_black_pixels_after": after_black,
            "near_black_delta": after_black - before_black,
            "near_black_delta_from_377": after_black - reference_black,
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
        f"detail energy {summary['mean_detail_energy_before']} -> "
        f"{summary['mean_detail_energy_after']} "
        f"(x{summary['detail_energy_ratio']}) "
        f"near-black 377 {summary['near_black_pixels_reference_377']} -> "
        f"380 {summary['near_black_pixels_before']} -> "
        f"381 {summary['near_black_pixels_after']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
