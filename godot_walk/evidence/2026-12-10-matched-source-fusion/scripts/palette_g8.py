#!/usr/bin/env python3
"""G8: 16-entry RGB555 palette on the controlled patch and the fused sheets."""

from __future__ import annotations

import sys

import fusion_common as common
import numpy as np

sys.path.insert(0, str(common.FALLBACK_SCRIPTS))
import controlled_fusion
import ladder_common
import palette

TRUTH_PX = 512


def shift(original: np.ndarray, reconstructed: np.ndarray) -> float:
    return float(np.mean(np.abs(original - reconstructed)))


def main() -> int:
    common.ensure_runtime()
    patch, _ = controlled_fusion.load_source()
    truth, views = controlled_fusion.render_views(patch)
    fused, _ = controlled_fusion.fuse_views(views)
    palette_fused, entries, labels = palette.quantise(fused)
    histogram = np.bincount(labels, minlength=palette.ENTRIES)
    metrics = ladder_common.image_metrics(
        np.clip(truth, 0, 255).astype(np.uint8),
        np.clip(np.rint(palette_fused), 0, 255).astype(np.uint8),
    )
    records = {}
    for name in ("cathedral_colmap", "antelope_A"):
        wall_path = common.DERIVED / f"sheets/{name}_wall.png"
        floor_path = common.DERIVED / f"sheets/{name}_floor.png"
        for surface, path in (("wall", wall_path), ("floor", floor_path)):
            image = common.base.load_rgb(path).astype(np.float64)
            quantised, palette_entries, labels = palette.quantise(image)
            counts = np.bincount(labels, minlength=palette.ENTRIES)
            output = common.DERIVED / f"sheets/{name}_{surface}_palette16.png"
            common.base.save_rgb(output, quantised)
            records[f"{name}_{surface}"] = {
                "mean_abs_rgb_shift": round(shift(image, quantised), 4),
                "entries": [
                    [int(value) for value in entry] for entry in palette_entries
                ],
                "histogram": [int(value) for value in counts],
                "output": str(output),
                "sha256": common.sha256_file(output),
            }
    payload = {
        "schema_version": 1,
        "issue": 396,
        "status": "16-entry RGB555 palette applied; resolution unchanged",
        "palette": {
            "entries": palette.ENTRIES,
            "seed": palette.SEED,
            "space": "RGB555",
        },
        "controlled_patch": {
            "entries": [[int(value) for value in entry] for entry in entries],
            "histogram": [int(value) for value in histogram],
            "metrics": metrics,
            "gate_g8_pass": bool(
                float(metrics["hf_explained_fraction"]) >= 0.639
                and 0.8 <= float(metrics["hf_energy_ratio"]) <= 1.3
            ),
        },
        "field_sheets": records,
        "display_presnap_reference_mean_rgb": [3.50, 3.62],
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "palette.json", payload)
    print(
        f"G8 explained={metrics['hf_explained_fraction']:.3f} "
        f"energy={metrics['hf_energy_ratio']:.3f} "
        f"pass={payload['controlled_patch']['gate_g8_pass']} "
        f"wall_shift={records['cathedral_colmap_wall']['mean_abs_rgb_shift']:.3f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
