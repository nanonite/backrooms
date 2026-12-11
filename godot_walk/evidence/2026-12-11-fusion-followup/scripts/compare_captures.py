#!/usr/bin/env python3
"""Compare the swatch and density-matched captures (descriptive, not a gate).

The same Cathedral loft and the same eight poses are captured twice: once with
the committed #395 swatch atlas and once with the density-matched masked
sheets. The numbers describe how much of the room the real 1080p detail
changes; they do not replace the operator walk.

Small 320x180 crops are the only images written into the evidence tree; the
full captures stay in the runtime tree.

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python compare_captures.py
"""

from __future__ import annotations

import cv2
import numpy as np

import fusion_match as match

CAPTURES = match.DERIVED / "captures"
PAIR = ("cathedral_swatch", "cathedral_matched")
CROP_POSES = (
    "spawn_up_corridor",
    "west_wall_strata",
    "bend_mid",
    "bend_exit",
)


def load_capture(arm: str, pose: str) -> np.ndarray:
    return match.common.base.load_rgb(CAPTURES / arm / f"{pose}.png").astype(np.float64)


def frame_metrics(reference: np.ndarray, test: np.ndarray) -> dict:
    difference = np.abs(reference - test)
    reference_grey = match.common.base.luminance(reference)
    test_grey = match.common.base.luminance(test)
    reference_hp = match.ladder_common.high_pass(reference_grey).ravel()
    test_hp = match.ladder_common.high_pass(test_grey).ravel()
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
    reference_arm, test_arm = PAIR
    poses = sorted(
        path.stem
        for path in (CAPTURES / reference_arm).glob("*.png")
        if path.stem != "capture_manifest"
    )
    per_pose = {}
    for pose in poses:
        per_pose[pose] = frame_metrics(
            load_capture(reference_arm, pose),
            load_capture(test_arm, pose),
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
            image = match.common.base.load_rgb(CAPTURES / arm / f"{pose}.png")
            crop = cv2.resize(image, (320, 180), interpolation=cv2.INTER_AREA)
            path = match.EVIDENCE / f"crops/capture_{arm}_{pose}.jpg"
            cv2.imwrite(
                str(path),
                cv2.cvtColor(crop, cv2.COLOR_RGB2BGR),
                [cv2.IMWRITE_JPEG_QUALITY, 86],
            )
            crops.append({"arm": arm, "pose": pose, "path": path.name})
    payload = {
        "schema_version": 1,
        "issue": 397,
        "status": "matched-capture comparison; descriptive, operator walk pending",
        "pairs": {
            "cathedral": {
                "reference_arm": reference_arm,
                "test_arm": test_arm,
                "poses": per_pose,
                "aggregate": aggregate,
                "crops": crops,
            }
        },
        "capture_manifest_swatch": str(
            CAPTURES / reference_arm / "capture_manifest.json"
        ),
        "capture_manifest_matched": str(CAPTURES / test_arm / "capture_manifest.json"),
        "operator_approved": False,
    }
    match.write_json(match.PROVENANCE / "capture_comparison.json", payload)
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
