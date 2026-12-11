#!/usr/bin/env python3
"""G6 controlled 12-view fusion, re-run on the same CC0 patch as #394.

The implementation is imported unchanged from the #394 evidence scripts; this
wrapper only changes the issue number and destination so the #396 report has
its own receipt.  G6 tests the fusion code, not the source clip.
"""

from __future__ import annotations

import sys

import fusion_common as common
import numpy as np
from PIL import Image

FALLBACK_SCRIPTS = common.FALLBACK_SCRIPTS
sys.path.insert(0, str(FALLBACK_SCRIPTS))
import controlled_fusion
import ladder_common

TRUTH_PX = 512
VIEW_PX = 480
PATCH_METRES = 4.8


def main() -> int:
    common.ensure_runtime()
    patch, source_path = controlled_fusion.load_source()
    truth, views = controlled_fusion.render_views(patch)
    fused, estimates = controlled_fusion.fuse_views(views)
    metrics = ladder_common.image_metrics(
        np.clip(truth, 0, 255).astype(np.uint8),
        np.clip(np.rint(fused), 0, 255).astype(np.uint8),
    )
    single_view = np.asarray(
        Image.fromarray(np.clip(views[0], 0, 255).astype(np.uint8), mode="RGB").resize(
            (TRUTH_PX, TRUTH_PX), Image.LANCZOS
        )
    ).astype(np.float64)
    single = ladder_common.image_metrics(
        np.clip(truth, 0, 255).astype(np.uint8),
        np.clip(np.rint(single_view), 0, 255).astype(np.uint8),
    )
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
        "issue": 396,
        "status": "controlled 12-view fusion rerun",
        "source": {
            "path": str(source_path),
            "sha256": common.sha256_file(source_path),
            "licence": "CC0 (Poly Haven)",
            "truth_source_px": controlled_fusion.TRUTH_SOURCE_PX,
            "declared_patch_metres": PATCH_METRES,
            "truth_px_per_m": TRUTH_PX / PATCH_METRES,
        },
        "views": {
            "count": controlled_fusion.VIEW_COUNT,
            "px": VIEW_PX,
            "px_per_m": VIEW_PX / PATCH_METRES,
            "exposure_ladder": list(controlled_fusion.EXPOSURE_LADDER),
            "shift_ladder_view_px": [
                list(shift) for shift in controlled_fusion.SHIFT_LADDER
            ],
            "jpeg_quality": 85,
        },
        "fusion": {
            "method": "phase-correlation alignment, Lanczos upsample to 512, median exposure match, mean",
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
        "source_code": str(FALLBACK_SCRIPTS / "controlled_fusion.py"),
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "controlled_fusion.json", payload)
    print(
        f"G6 explained={explained:.4f} energy={energy:.3f} pass={payload['gate_g6']['pass']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
