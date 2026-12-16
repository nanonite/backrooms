"""Measure #417 before/after prototype captures with the same tool (#417)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "godot_walk" / "scripts"))
from aesthetic_metrics import frame_metrics  # noqa: E402

FIELDS = (
    "mean_luma", "mean_linear_luminance", "luminance_percentiles", "black_fraction",
    "saturation_mean", "oklab_chroma_mean", "contrast_std", "contrast_p95_p5", "cct",
    "warm_cool_index", "haze_hex", "radial_luminance", "vignette_index",
    "outer_to_center_ratio", "grain_sigma", "bloom_halo", "oklab_mean",
)


def _measure(path: Path) -> dict:
    pixels = np.asarray(Image.open(path).convert("RGB"))
    metrics, _ = frame_metrics(pixels, palette_k=8)
    summary = {key: metrics[key] for key in FIELDS}
    summary["path"] = str(path)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot-raw-dir", type=Path, required=True)
    parser.add_argument("--luanti-work-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    payload = {"godot": {}, "luanti": {}}
    for state in ("before", "after"):
        for pose in ("spawn_toward_windows", "support_rows", "roof_grid", "far_boundary"):
            path = args.godot_raw_dir / f"{state}_{pose}.png"
            payload["godot"][f"{state}_{pose}"] = _measure(path)
        for pose in ("spawn_up_hall", "walk_01_forward"):
            path = args.luanti_work_dir / f"shots_{state}" / f"{pose}.png"
            payload["luanti"][f"{state}_{pose}"] = _measure(path)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
