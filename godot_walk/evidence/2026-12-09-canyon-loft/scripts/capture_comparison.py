#!/usr/bin/env python3
"""Compare the matched loft / measured / courtyard captures (issue 378).

All three scenes were rendered from the same pose list, camera and eye height.
This script proves the manifests are pose-for-pose identical and measures the
per-pose image difference. It also compares the re-rendered measured scene with
the #377 captures to show renderer determinism. PNGs under evidence are local
artifacts (repository evidence ignore rule), so this receipt is not part of the
pinned ledger.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
LOFT_MANIFEST = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-v1/captures/capture_manifest.json"
)
MEASURED_MANIFEST = (
    ROOT
    / "godot_walk/evidence/2026-12-09-canyon-loft/captures/measured/capture_manifest.json"
)
COURTYARD_MANIFEST = (
    ROOT
    / "godot_walk/evidence/2026-12-09-canyon-loft/captures/courtyard/capture_manifest.json"
)
MEASURED_CAPTURE_DIR = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-measured-v1/captures"
)
LOFT_CAPTURE_DIR = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-v1/captures"
)
EVIDENCE_CAPTURE_DIR = ROOT / "godot_walk/evidence/2026-12-09-canyon-loft/captures"
DEFAULT_OUTPUT = (
    ROOT
    / "godot_walk/evidence/2026-12-09-canyon-loft/provenance/capture_comparison.json"
)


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


def file_sha256(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def compare() -> dict:
    loft = load_json(LOFT_MANIFEST)
    measured = load_json(MEASURED_MANIFEST)
    courtyard = load_json(COURTYARD_MANIFEST)
    loft_pose_ids = poses(loft["views"]) + poses(loft["walk_path"])
    measured_pose_ids = poses(measured["views"]) + poses(measured["walk_path"])
    courtyard_pose_ids = poses(courtyard["views"]) + poses(courtyard["walk_path"])
    if loft_pose_ids != measured_pose_ids or loft_pose_ids != courtyard_pose_ids:
        raise SystemExit("the three capture manifests are not pose-for-pose identical")
    rows: list[dict] = []
    for pose in loft_pose_ids:
        name = f"{pose['id']}.png"
        rows.append(
            {
                "id": pose["id"],
                "position": pose["position"],
                "target": pose["target"],
                "loft_vs_measured": image_difference(
                    LOFT_CAPTURE_DIR / name, EVIDENCE_CAPTURE_DIR / "measured" / name
                ),
                "loft_vs_courtyard": image_difference(
                    LOFT_CAPTURE_DIR / name, EVIDENCE_CAPTURE_DIR / "courtyard" / name
                ),
            }
        )
    determinism_rows = []
    for pose in measured_pose_ids:
        name = f"{pose['id']}.png"
        rerender = EVIDENCE_CAPTURE_DIR / "measured" / name
        tracked = MEASURED_CAPTURE_DIR / name
        determinism_rows.append(
            {
                "id": pose["id"],
                "sha256_match": file_sha256(rerender) == file_sha256(tracked),
                "difference": image_difference(rerender, tracked),
            }
        )
    measured_diffs = [
        row["loft_vs_measured"]["mean_absolute_difference"]
        for row in rows
        if row["loft_vs_measured"].get("available")
    ]
    courtyard_diffs = [
        row["loft_vs_courtyard"]["mean_absolute_difference"]
        for row in rows
        if row["loft_vs_courtyard"].get("available")
    ]
    determinism_diffs = [
        row["difference"]["mean_absolute_difference"]
        for row in determinism_rows
        if row["difference"].get("available")
    ]
    return {
        "schema_version": 1,
        "issue": 378,
        "eye_height_m": 1.10,
        "pose_ids": [pose["id"] for pose in loft_pose_ids],
        "pose_match": {
            "measured": pose_match(loft, measured),
            "courtyard": pose_match(loft, courtyard),
        },
        "poses": rows,
        "mean_absolute_difference": {
            "loft_vs_measured": round(float(np.mean(measured_diffs)), 4)
            if measured_diffs
            else None,
            "loft_vs_courtyard": round(float(np.mean(courtyard_diffs)), 4)
            if courtyard_diffs
            else None,
        },
        "renderer_determinism": {
            "measured_rerender_vs_issue_377": {
                "poses": determinism_rows,
                "mean_absolute_difference": round(float(np.mean(determinism_diffs)), 4)
                if determinism_diffs
                else None,
                "identical_file_hashes": sum(
                    1 for row in determinism_rows if row["sha256_match"]
                ),
                "pose_count": len(determinism_rows),
            }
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
    determinism = receipt["renderer_determinism"]["measured_rerender_vs_issue_377"]
    print(
        f"Wrote {arguments.out.relative_to(ROOT)}: "
        f"loft-vs-measured MAD "
        f"{receipt['mean_absolute_difference']['loft_vs_measured']}, "
        f"loft-vs-courtyard MAD "
        f"{receipt['mean_absolute_difference']['loft_vs_courtyard']}, "
        f"{determinism['identical_file_hashes']}/{determinism['pose_count']} "
        "measured re-renders hash-identical"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
