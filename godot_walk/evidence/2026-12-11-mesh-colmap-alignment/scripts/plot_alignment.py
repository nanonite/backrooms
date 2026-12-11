#!/usr/bin/env python3
"""Small review figure: oracle ceiling and plan error by alignment arm."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import alignment_common as common

ORDER = [
    "baseline",
    "scale_1.05",
    "scale_1.10",
    "scale_1.15",
    "scale_1.20",
    "scale_1.30",
    "fitted_vggt",
    "sliced_colmap",
    "fitted_scale",
    "sliced_scale",
]
LABEL = {
    "baseline": "baseline",
    "scale_1.05": "scale 1.05",
    "scale_1.10": "scale 1.10",
    "scale_1.15": "scale 1.15*",
    "scale_1.20": "scale 1.20",
    "scale_1.30": "scale 1.30",
    "fitted_vggt": "fit vggt",
    "sliced_colmap": "slice colmap",
    "fitted_scale": "fit scale",
    "sliced_scale": "slice scale",
}


def main() -> int:
    oracle = common.read_json(common.PROVENANCE / "oracle_g7.json")["arms"]
    alignment = common.read_json(common.PROVENANCE / "alignment.json")["arms"]
    names = [name for name in ORDER if name in oracle and name in alignment]
    explained = [oracle[name]["median_explained"] for name in names]
    wall = [alignment[name]["fixed_wall_set"]["median_m"] for name in names]
    held = [alignment[name]["fixed_wall_set_held_out"]["median_m"] for name in names]
    g4 = [alignment[name]["g4"]["pass"] for name in names]

    figure, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    colours = ["#2b8a3e" if ok else "#c92a2a" for ok in g4]
    axes[0].bar(range(len(names)), explained, color=colours)
    axes[0].axhline(0.20, color="black", linestyle="--", linewidth=1)
    axes[0].text(0.1, 0.205, "plan target 0.20", fontsize=8)
    axes[0].set_xticks(range(len(names)))
    axes[0].set_xticklabels([LABEL[n] for n in names], rotation=35, ha="right")
    axes[0].set_ylabel("G7 oracle median explained")
    axes[0].set_title("Instrument ceiling (green = G4 pass)")

    positions = np.arange(len(names))
    axes[1].bar(positions - 0.2, wall, width=0.4, label="fixed wall set")
    axes[1].bar(positions + 0.2, held, width=0.4, label="held-out stations")
    axes[1].axhline(0.05, color="black", linestyle="--", linewidth=1)
    axes[1].text(0.1, 0.055, "0.05 m first milestone", fontsize=8)
    axes[1].set_xticks(positions)
    axes[1].set_xticklabels([LABEL[n] for n in names], rotation=35, ha="right")
    axes[1].set_ylabel("plan error (m)")
    axes[1].set_title("Mesh plan error")
    axes[1].legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(common.EVIDENCE / "crops/alignment_summary.png", dpi=110)
    print("PLOT crops/alignment_summary.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
