#!/usr/bin/env python3
"""G6 controlled 12-view fusion at the #402 operating point.

The fusion and metric code is imported unchanged from #394/#386.  G6 tests the
code path, not the source clip; re-running it here certifies that the planar
run uses the same controlled fusion that #396/#397 scored.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python controlled_fusion_planar.py
"""

from __future__ import annotations

import sys

import numpy as np
import planar_common as common
from PIL import Image

FALLBACK_SCRIPTS = common.FALLBACK_SCRIPTS
if str(FALLBACK_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(FALLBACK_SCRIPTS))
import controlled_fusion

LADDER_SCRIPTS = (
    common.ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder/scripts"
)
if str(LADDER_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(LADDER_SCRIPTS))
import ladder_common

TRUTH_PX = 512
GATE_EXPLAINED = 0.639
GATE_ENERGY = (0.8, 1.3)


def main() -> int:
    truth, source_path = controlled_fusion.load_source()
    views = controlled_fusion.render_views(truth)[1]
    fused, _estimates = controlled_fusion.fuse_views(views)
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
    payload = {
        "schema_version": 1,
        "issue": 402,
        "status": "controlled fusion code-path check",
        "source": {
            "path": str(source_path),
            "sha256": common.sha256_file(source_path),
            "licence": "CC0 (Poly Haven)",
            "patch_metres": controlled_fusion.PATCH_METRES,
            "truth_px": TRUTH_PX,
            "views": controlled_fusion.VIEW_COUNT,
            "view_px": controlled_fusion.VIEW_PX,
        },
        "fused": {
            "hf_explained_fraction": metrics["hf_explained_fraction"],
            "hf_energy_ratio": metrics["hf_energy_ratio"],
            "psnr_db": metrics.get("psnr_db"),
            "ssim": metrics.get("ssim"),
            "mean_abs_rgb": round(
                float(np.mean(np.abs(truth - np.clip(np.rint(fused), 0, 255)))), 4
            ),
        },
        "single_view": {
            "hf_explained_fraction": single["hf_explained_fraction"],
            "hf_energy_ratio": single["hf_energy_ratio"],
        },
        "gate_g6": {
            "required_explained": GATE_EXPLAINED,
            "required_energy_ratio": list(GATE_ENERGY),
            "explained_pass": bool(metrics["hf_explained_fraction"] >= GATE_EXPLAINED),
            "energy_pass": bool(
                GATE_ENERGY[0] <= metrics["hf_energy_ratio"] <= GATE_ENERGY[1]
            ),
            "pass": bool(
                metrics["hf_explained_fraction"] >= GATE_EXPLAINED
                and GATE_ENERGY[0] <= metrics["hf_energy_ratio"] <= GATE_ENERGY[1]
            ),
        },
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "g6_controlled.json", payload)
    print(
        "G6_CONTROLLED_OK "
        f"explained={metrics['hf_explained_fraction']} "
        f"energy={metrics['hf_energy_ratio']} "
        f"pass={payload['gate_g6']['pass']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
