#!/usr/bin/env python3
"""Numeric matched-capture comparison for the two fusion arms.

Reference is the swatch loft of the *same* mesh; test is the fused sheet on the
same mesh.  The #386 frame metrics are computed with the ladder implementation.
Only small 320x180 crops are written into the evidence tree.
"""

from __future__ import annotations

import sys

import cv2
import fusion_common as common
import numpy as np

sys.path.insert(0, str(common.FALLBACK_SCRIPTS))
LADDER = common.ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder/scripts"
sys.path.insert(0, str(LADDER))
import ladder_common

CROPS = common.EVIDENCE / "crops"
CROP_SIZE = (320, 180)
CROP_POSES = ("spawn_up_corridor", "west_wall_strata", "bend_mid", "bend_exit")
PAIRS = {
    "cathedral": ("cathedral_swatch", "cathedral_fused"),
    "antelope": ("antelope_swatch", "antelope_fused"),
}


def load_capture(arm: str, pose: str) -> np.ndarray:
    return common.base.load_rgb(common.DERIVED / f"captures/{arm}/{pose}.png").astype(
        np.float64
    )


def frame_metrics(reference: np.ndarray, test: np.ndarray) -> dict:
    difference = np.abs(reference - test)
    reference_grey = common.base.luminance(reference)
    test_grey = common.base.luminance(test)
    reference_hp = ladder_common.high_pass(reference_grey).ravel()
    test_hp = ladder_common.high_pass(test_grey).ravel()
    reference_energy = float(np.mean(reference_hp * reference_hp))
    test_energy = float(np.mean(test_hp * test_hp))
    correlation = float(np.corrcoef(reference_hp, test_hp)[0, 1])
    if not np.isfinite(correlation):
        correlation = 0.0
    return {
        "mean_abs_rgb_difference": round(float(difference.mean()), 6),
        "changed_pixel_fraction": round(
            float(np.mean(np.max(difference, axis=2) > 1.0)), 6
        ),
        "detail_energy_ratio": round(test_energy / reference_energy, 6)
        if reference_energy > 0
        else 0.0,
        "hf_correlation": round(correlation, 6),
        "mean_luminance": round(float(test_grey.mean()), 4),
    }


def main() -> int:
    common.ensure_runtime()
    CROPS.mkdir(parents=True, exist_ok=True)
    payload = {"schema_version": 1, "issue": 396, "pairs": {}}
    for label, (reference_arm, test_arm) in PAIRS.items():
        poses = sorted(
            path.stem
            for path in (common.DERIVED / f"captures/{reference_arm}").glob("*.png")
            if path.stem != "capture_manifest"
        )
        per_pose = {}
        for pose in poses:
            per_pose[pose] = frame_metrics(
                load_capture(reference_arm, pose), load_capture(test_arm, pose)
            )
        aggregate = {
            key: round(float(np.mean([entry[key] for entry in per_pose.values()])), 6)
            for key in (
                "mean_abs_rgb_difference",
                "changed_pixel_fraction",
                "detail_energy_ratio",
                "hf_correlation",
                "mean_luminance",
            )
        }
        crops = []
        for pose in CROP_POSES:
            if pose not in per_pose:
                continue
            for arm in (reference_arm, test_arm):
                image = common.base.load_rgb(
                    common.DERIVED / f"captures/{arm}/{pose}.png"
                )
                crop = cv2.resize(image, CROP_SIZE, interpolation=cv2.INTER_AREA)
                path = CROPS / f"{arm}_{pose}.jpg"
                cv2.imwrite(
                    str(path),
                    cv2.cvtColor(crop, cv2.COLOR_RGB2BGR),
                    [cv2.IMWRITE_JPEG_QUALITY, 86],
                )
                crops.append(
                    {
                        "arm": arm,
                        "pose": pose,
                        "path": str(path.relative_to(common.ROOT)),
                    }
                )
        payload["pairs"][label] = {
            "reference_arm": reference_arm,
            "test_arm": test_arm,
            "poses": per_pose,
            "aggregate": aggregate,
            "crops": crops,
        }
    common.write_json(common.PROVENANCE / "capture_comparison.json", payload)
    for label, entry in payload["pairs"].items():
        aggregate = entry["aggregate"]
        print(
            f"{label}: mean_abs={aggregate['mean_abs_rgb_difference']:.3f} "
            f"changed={aggregate['changed_pixel_fraction']:.3f} "
            f"detail={aggregate['detail_energy_ratio']:.3f} "
            f"hf_corr={aggregate['hf_correlation']:.3f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
