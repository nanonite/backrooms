#!/usr/bin/env python3
"""Compare the unique-swatch and density-matched hall captures (descriptive).

The same derivative room and the same nine matched poses are captured twice:
once with the unique layout painted by the library swatch sheets and once with
the density-matched masked sheets.  The numbers describe how much of the room
the real 720p detail changes; they do not replace the operator walk.

Small 320 x 180 crops are the only images written into the evidence tree; the
full captures stay in the runtime tree.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python compare_captures_planar.py
"""

from __future__ import annotations

import cv2
import numpy as np
import planar_common as common

CAPTURES = common.DERIVED / "captures"
REFERENCE_ARM = "hall_swatch"
TEST_ARM = "hall_matched"
CROP_POSES = ("spawn_up_hall", "east_wall_detail", "walk_02_turn", "hall_exit")


def load_capture(arm: str, pose: str) -> np.ndarray:
    return common.base.load_rgb(CAPTURES / arm / f"{pose}.png").astype(np.float64)


def frame_metrics(reference: np.ndarray, test: np.ndarray) -> dict:
    difference = np.abs(reference - test)
    reference_grey = common.base.luminance(reference)
    test_grey = common.base.luminance(test)
    reference_hp = common.match.ladder_common.high_pass(reference_grey).ravel()
    test_hp = common.match.ladder_common.high_pass(test_grey).ravel()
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
    poses = sorted(
        path.stem
        for path in (CAPTURES / REFERENCE_ARM).glob("*.png")
        if path.name != "capture_manifest.json"
    )
    per_pose = {
        pose: frame_metrics(
            load_capture(REFERENCE_ARM, pose), load_capture(TEST_ARM, pose)
        )
        for pose in poses
    }
    keys = (
        "mean_abs_rgb_difference",
        "changed_pixel_fraction",
        "detail_energy_ratio",
        "hf_correlation",
        "mean_luminance",
    )
    aggregate = {
        key: round(float(np.mean([entry[key] for entry in per_pose.values()])), 6)
        for key in keys
    }
    crops = []
    for pose in CROP_POSES:
        if pose not in per_pose:
            continue
        for arm in (REFERENCE_ARM, TEST_ARM):
            image = common.base.load_rgb(CAPTURES / arm / f"{pose}.png")
            crop = cv2.resize(image, (320, 180), interpolation=cv2.INTER_AREA)
            path = common.CROPS / f"capture_{arm}_{pose}.jpg"
            path.parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(
                str(path),
                cv2.cvtColor(crop, cv2.COLOR_RGB2BGR),
                [cv2.IMWRITE_JPEG_QUALITY, 86],
            )
            crops.append({"arm": arm, "pose": pose, "path": path.name})
    payload = {
        "schema_version": 1,
        "issue": 402,
        "status": "matched-capture comparison; descriptive, operator walk pending",
        "pairs": {
            "industrial_hall": {
                "reference_arm": REFERENCE_ARM,
                "test_arm": TEST_ARM,
                "poses": per_pose,
                "aggregate": aggregate,
                "crops": crops,
            }
        },
        "capture_manifest_swatch": str(
            CAPTURES / REFERENCE_ARM / "capture_manifest.json"
        ),
        "capture_manifest_matched": str(CAPTURES / TEST_ARM / "capture_manifest.json"),
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "capture_comparison.json", payload)
    print(
        "CAPTURE_COMPARISON_OK "
        f"mean_abs={aggregate['mean_abs_rgb_difference']:.3f} "
        f"changed={aggregate['changed_pixel_fraction']:.3f} "
        f"detail={aggregate['detail_energy_ratio']:.3f} "
        f"hf_corr={aggregate['hf_correlation']:.3f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
