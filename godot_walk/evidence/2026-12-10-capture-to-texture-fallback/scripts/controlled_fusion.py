#!/usr/bin/env python3
"""G6 controlled fusion arm: 12 synthetic views of a known CC0 4.8 m patch.

The patch is a crop of ``red_sandstone_wall_diff_8k.jpg`` (CC0, Poly Haven). The
512x512 ground truth covers a declared 4.8 m square (106.7 px/m). Twelve views
are rendered at 480x480 (100 px/m) with deterministic sub-pixel shifts, a
+-10 % exposure ladder and JPEG quality 85. The fusion code estimates each
view's shift by phase correlation, upsamples to 512, normalises exposure and
takes a robust mean. Scoring uses the #386 ``ladder_common`` implementation.

G6 passes when ``hf_explained_fraction >= 0.639`` and
``0.8 <= hf_energy_ratio <= 1.3`` (#392 §5.3).

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python controlled_fusion.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture_common as common

LADDER_SCRIPTS = (
    common.ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder/scripts"
)
sys.path.insert(0, str(LADDER_SCRIPTS))
import ladder_common

VIEW_COUNT = 12
VIEW_PX = 480
TRUTH_PX = 512
#: The length-1024 crop is not used; the 4.8 m truth is the full 8K still
#: downsampled to 512 exactly as the #386 ladder declares it.
TRUTH_SOURCE_PX = 512
PATCH_METRES = 4.8
EXPOSURE_LADDER = (
    1.0,
    0.94,
    1.06,
    0.90,
    1.10,
    0.97,
    1.03,
    0.92,
    1.08,
    0.96,
    1.04,
    0.99,
)
SHIFT_LADDER = (
    (0.00, 0.00),
    (0.31, -0.17),
    (-0.24, 0.29),
    (0.45, 0.38),
    (-0.41, -0.36),
    (0.12, 0.46),
    (-0.15, -0.44),
    (0.38, -0.42),
    (-0.46, 0.21),
    (0.27, 0.11),
    (-0.09, -0.28),
    (0.18, -0.05),
)


def load_source() -> tuple[np.ndarray, Path]:
    path = common.POLYHAVEN / "red_sandstone_wall_diff_8k.jpg"
    image = common.load_rgb(path)
    height, width = image.shape[:2]
    if height < TRUTH_SOURCE_PX or width < TRUTH_SOURCE_PX:
        raise RuntimeError("8K still is smaller than the required truth")
    # #386 declares the 512 px sheet over 4.8 m and downsamples the whole 8K
    # still to that sheet; match that so the rung values are comparable.
    truth = np.asarray(
        Image.fromarray(image, mode="RGB").resize((TRUTH_PX, TRUTH_PX), Image.LANCZOS)
    )
    return truth, path


def render_views(truth_source: np.ndarray) -> tuple[np.ndarray, list[np.ndarray]]:
    truth = truth_source
    views = []
    for index in range(VIEW_COUNT):
        shift_x, shift_y = SHIFT_LADDER[index]
        # Shift in the 480-view pixel grid, applied to the 512 truth.
        scale = TRUTH_PX / VIEW_PX
        matrix = np.array(
            [[1.0, 0.0, shift_x * scale], [0.0, 1.0, shift_y * scale]],
            dtype=np.float64,
        )
        shifted = cv2.warpAffine(
            truth,
            matrix,
            (TRUTH_PX, TRUTH_PX),
            flags=cv2.INTER_LANCZOS4,
            borderMode=cv2.BORDER_REFLECT,
        )
        view = np.asarray(
            Image.fromarray(
                np.clip(shifted, 0, 255).astype(np.uint8), mode="RGB"
            ).resize((VIEW_PX, VIEW_PX), Image.LANCZOS)
        ).astype(np.float64)
        view = np.clip(view * EXPOSURE_LADDER[index], 0, 255)
        encoded = cv2.imencode(
            ".jpg",
            cv2.cvtColor(view.astype(np.uint8), cv2.COLOR_RGB2BGR),
            [cv2.IMWRITE_JPEG_QUALITY, 85],
        )[1]
        decoded = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
        views.append(cv2.cvtColor(decoded, cv2.COLOR_BGR2RGB).astype(np.float64))
    return truth.astype(np.float64), views


def estimate_shift(reference: np.ndarray, view: np.ndarray) -> tuple[float, float]:
    reference_grey = common.luminance(reference).astype(np.float32)
    view_grey = common.luminance(view).astype(np.float32)
    window = cv2.createHanningWindow(reference_grey.shape[::-1], cv2.CV_32F)
    (shift_x, shift_y), response = cv2.phaseCorrelate(reference_grey, view_grey, window)
    return float(shift_x), float(shift_y), float(response)


def fuse_views(views: list[np.ndarray]) -> tuple[np.ndarray, list[dict]]:
    reference = views[0]
    estimates = []
    warped = []
    for index, view in enumerate(views):
        shift_x, shift_y, response = estimate_shift(reference, view)
        # phaseCorrelate returns the shift that maps the second image onto the
        # first. The view is already offset by +shift, so align by -shift.
        fusion_px = TRUTH_PX
        target_x = -shift_x * fusion_px / VIEW_PX
        target_y = -shift_y * fusion_px / VIEW_PX
        matrix = np.array(
            [
                [fusion_px / VIEW_PX, 0.0, target_x],
                [0.0, fusion_px / VIEW_PX, target_y],
            ],
            dtype=np.float64,
        )
        warped_view = cv2.warpAffine(
            view,
            matrix,
            (fusion_px, fusion_px),
            flags=cv2.INTER_LANCZOS4,
            borderMode=cv2.BORDER_REFLECT,
        )
        estimates.append(
            {
                "view": index,
                "estimated_shift_view_px": [round(shift_x, 4), round(shift_y, 4)],
                "true_shift_view_px": list(SHIFT_LADDER[index]),
                "phase_response": round(response, 6),
            }
        )
        warped.append(warped_view)
    stack = np.stack(warped, axis=0)
    medians = np.median(stack, axis=0)
    for index, view in enumerate(warped):
        gain = float(np.median(common.luminance(view))) / max(
            float(np.median(common.luminance(medians))), 1e-9
        )
        stack[index] = view / max(gain, 1e-9)
    fused = np.clip(stack.mean(axis=0), 0, 255)
    return fused, estimates


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(arguments)
    common.ensure_runtime()
    patch, source_path = load_source()
    truth, views = render_views(patch)
    fused, estimates = fuse_views(views)
    metrics = ladder_common.image_metrics(
        np.clip(truth, 0, 255).astype(np.uint8),
        np.clip(np.rint(fused), 0, 255).astype(np.uint8),
    )
    single_view_upsampled = np.asarray(
        Image.fromarray(np.clip(views[0], 0, 255).astype(np.uint8), mode="RGB").resize(
            (TRUTH_PX, TRUTH_PX), Image.LANCZOS
        )
    ).astype(np.float64)
    single = ladder_common.image_metrics(
        np.clip(truth, 0, 255).astype(np.uint8),
        np.clip(np.rint(single_view_upsampled), 0, 255).astype(np.uint8),
    )
    truth_uint = np.clip(np.rint(truth), 0, 255).astype(np.uint8)
    fused_uint = np.clip(np.rint(fused), 0, 255).astype(np.uint8)
    common.save_rgb(common.DERIVED / "fields/g6_truth_512.png", truth_uint)
    common.save_rgb(
        common.DERIVED / "fields/g6_single_view_480.png",
        np.clip(np.rint(single_view_upsampled), 0, 255).astype(np.uint8),
    )
    common.save_rgb(common.DERIVED / "fields/g6_fused_512.png", fused_uint)
    rms_shift = float(
        np.sqrt(
            np.mean(
                [
                    (
                        entry["estimated_shift_view_px"][0]
                        - entry["true_shift_view_px"][0]
                    )
                    ** 2
                    + (
                        entry["estimated_shift_view_px"][1]
                        - entry["true_shift_view_px"][1]
                    )
                    ** 2
                    for entry in estimates
                ]
            )
        )
    )
    explained = float(metrics["hf_explained_fraction"])
    energy = float(metrics["hf_energy_ratio"])
    payload = {
        "schema_version": 1,
        "issue": 394,
        "status": "controlled 12-view fusion completed",
        "source": {
            "path": str(source_path),
            "sha256": common.sha256_file(source_path),
            "licence": "CC0 (Poly Haven)",
            "truth_source_px": TRUTH_SOURCE_PX,
            "declared_patch_metres": PATCH_METRES,
            "truth_px_per_m": TRUTH_PX / PATCH_METRES,
        },
        "views": {
            "count": VIEW_COUNT,
            "px": VIEW_PX,
            "px_per_m": VIEW_PX / PATCH_METRES,
            "exposure_ladder": list(EXPOSURE_LADDER),
            "shift_ladder_view_px": [list(shift) for shift in SHIFT_LADDER],
            "jpeg_quality": 85,
        },
        "fusion": {
            "method": "phase-correlation alignment, Lanczos upsample to 512, median exposure match, mean",
            "shift_estimates": estimates,
            "estimated_shift_rms_view_px": round(rms_shift, 4),
            "no_ground_truth_used_for_alignment": True,
        },
        "metrics": metrics,
        "single_view_metrics": single,
        "gate_g6": {
            "min_explained_fraction": 0.639,
            "energy_ratio_band": [0.8, 1.3],
            "explained_fraction": explained,
            "energy_ratio": energy,
            "pass": bool(explained >= 0.639 and 0.8 <= energy <= 1.3),
        },
        "artifacts": {
            "truth": str(common.DERIVED / "fields/g6_truth_512.png"),
            "single_view": str(common.DERIVED / "fields/g6_single_view_480.png"),
            "fused": str(common.DERIVED / "fields/g6_fused_512.png"),
        },
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "controlled_fusion.json", payload)
    print(
        f"G6_OK explained={explained:.4f} energy={energy:.3f} "
        f"pass={payload['gate_g6']['pass']} shift_rms={rms_shift:.3f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
