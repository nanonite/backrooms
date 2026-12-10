#!/usr/bin/env python3
"""Compare the matched-pose captures numerically.

The reference for the frame metrics is the base ``slot-canyon-loft-v2`` room at
the identical nine poses. ``hf_correlation`` is the #386 frame-level number: the
Pearson correlation of the 3x3 high-pass luminance. A contact sheet is written
to the runtime directory; only the metrics and a small crop strip are committed.

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python capture_comparison.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture_common as common

LADDER_SCRIPTS = (
    common.ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder/scripts"
)
sys.path.insert(0, str(LADDER_SCRIPTS))
import ladder_common

ARMS = ("loft-v2", "pixel-v1", "fusion-v1", "fusion-palette-v1")
CROP_POSES = ("spawn_up_corridor", "walk_01_mid", "walk_02_turn", "bend_exit")
CROP_SIZE = (320, 180)


def load_capture(arm: str, pose: str) -> np.ndarray:
    path = common.DERIVED / f"captures/{arm}/{pose}.png"
    return common.load_rgb(path).astype(np.float64)


def frame_metrics(reference: np.ndarray, test: np.ndarray) -> dict:
    difference = np.abs(reference - test)
    changed = float(np.mean(np.max(difference, axis=2) > 1.0))
    reference_grey = common.luminance(reference)
    test_grey = common.luminance(test)
    reference_hp = ladder_common.high_pass(reference_grey).ravel()
    test_hp = ladder_common.high_pass(test_grey).ravel()
    reference_energy = float(np.mean(reference_hp * reference_hp))
    test_energy = float(np.mean(test_hp * test_hp))
    correlation = float(np.corrcoef(reference_hp, test_hp)[0, 1])
    if not np.isfinite(correlation):
        correlation = 0.0
    return {
        "mean_abs_rgb_difference": round(float(difference.mean()), 6),
        "changed_pixel_fraction": round(changed, 6),
        "frame_detail_energy": round(test_energy, 6),
        "detail_energy_ratio": round(test_energy / reference_energy, 6)
        if reference_energy > 0
        else 0.0,
        "hf_correlation": round(correlation, 6),
        "mean_luminance": round(float(test_grey.mean()), 4),
        "near_black_pixels": int(np.sum(np.max(test, axis=2) < 8.0)),
    }


def contact_sheet(arm: str) -> Path:
    tiles = []
    for pose in CROP_POSES:
        image = common.load_rgb(common.DERIVED / f"captures/{arm}/{pose}.png")
        image = cv2.resize(image, CROP_SIZE, interpolation=cv2.INTER_AREA)
        tiles.append(image)
    sheet = np.concatenate(tiles, axis=1)
    path = common.DERIVED / f"contact_sheets/{arm}.png"
    common.save_rgb(path, sheet)
    return path


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(arguments)
    common.ensure_runtime()
    poses = sorted(
        path.stem
        for path in (common.DERIVED / "captures/loft-v2").glob("*.png")
        if path.stem != "capture_manifest"
    )
    if not poses:
        raise RuntimeError("no base captures found")
    reference = {pose: load_capture("loft-v2", pose) for pose in poses}
    records = {}
    for arm in ARMS:
        per_pose = {}
        for pose in poses:
            test = load_capture(arm, pose)
            per_pose[pose] = frame_metrics(reference[pose], test)
        aggregate = {
            key: round(float(np.mean([entry[key] for entry in per_pose.values()])), 6)
            for key in (
                "mean_abs_rgb_difference",
                "changed_pixel_fraction",
                "frame_detail_energy",
                "detail_energy_ratio",
                "hf_correlation",
                "mean_luminance",
            )
        }
        aggregate["near_black_pixels"] = int(
            np.sum([entry["near_black_pixels"] for entry in per_pose.values()])
        )
        records[arm] = {
            "contact_sheet": str(contact_sheet(arm)),
            "per_pose": per_pose,
            "aggregate": aggregate,
        }
    # Small, individually committable crops: four poses x two arms, 320x180.
    crop_records = []
    for arm in ("fusion-v1", "loft-v2"):
        for pose in CROP_POSES:
            image = common.load_rgb(common.DERIVED / f"captures/{arm}/{pose}.png")
            crop = cv2.resize(image, CROP_SIZE, interpolation=cv2.INTER_AREA)
            crop_path = common.EVIDENCE / f"crops/{arm}_{pose}.jpg"
            crop_path.parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(
                str(crop_path),
                cv2.cvtColor(crop, cv2.COLOR_RGB2BGR),
                [cv2.IMWRITE_JPEG_QUALITY, 90],
            )
            crop_records.append(
                {
                    "arm": arm,
                    "pose": pose,
                    "path": str(crop_path.relative_to(common.ROOT)),
                    "sha256": common.sha256_file(crop_path),
                    "crop_px": list(CROP_SIZE),
                }
            )
    payload = {
        "schema_version": 1,
        "issue": 394,
        "reference_arm": "loft-v2",
        "poses": poses,
        "arms": records,
        "committed_crops": {
            "records": crop_records,
            "poses": list(CROP_POSES),
            "arms": ["fusion-v1", "loft-v2"],
            "note": "small crops of CC BY-SA-derived renders; the full captures stay in the runtime directory",
        },
        "gate_g9": {
            "note": (
                "G9 is defined against a gt8k field truth arm; this fallback has no "
                "gt8k for the clip, so these frame correlations are descriptive and "
                "must not be read as a G9 pass"
            ),
            "measured": False,
        },
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "capture_comparison.json", payload)
    for arm, record in records.items():
        aggregate = record["aggregate"]
        print(
            f"{arm}: meanRGB={aggregate['mean_abs_rgb_difference']:.3f} "
            f"changed={aggregate['changed_pixel_fraction']:.3f} "
            f"hfc={aggregate['hf_correlation']:.3f} "
            f"detail={aggregate['detail_energy_ratio']:.3f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
