#!/usr/bin/env python3
"""Aggregate the Depth Pro 2 focal-prior COLMAP pilot into results.json.

Reads the per-clip focal JSONs and per-seed COLMAP metrics produced by
estimate_focal.py and run_colmap.py, then writes the compact evidence file
committed with REPORT.md.

Example:
    uv run --project tools/depthpro-colmap python \
        godot_walk/evidence/2026-12-04-depthpro-colmap/analyze.py \
        --workdir /tmp/depthpro340 \
        --out godot_walk/evidence/2026-12-04-depthpro-colmap/results.json
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

# Ground truth for the Mip-NeRF 360 room subset: PINHOLE fx=3172.52943742 at
# 3114x2075 in sparse/0; images_4 is 779x519, so f = fx * 779 / 3114.
ROOM_TRUE_FOCAL_PX = 3172.52943742 * 779 / 3114
SEEDS = ("1", "2", "3")
PROTOCOLS = ("strict", "relaxed")

CLIPS = {
    "corridor_corner": {
        "label": "corridor_corner #337 quarter-second frames",
        "source": "godot_walk/source_library/sources/video-51abd379f94b8f84/frames/issue337-quarter-s-a",
        "true_focal_px": None,
    },
    "corridor_t": {
        "label": "corridor_t quarter-second frames",
        "source": "data/videos/corridor_t.mp4 (every 6th decoded frame)",
        "true_focal_px": None,
    },
    "room": {
        "label": "Mip-NeRF 360 room, 32 consecutive images_4 frames",
        "source": "/home/goya/datasets/mipnerf360/room/images_4 (DSCF4787-DSCF4818)",
        "true_focal_px": ROOM_TRUE_FOCAL_PX,
    },
}


def stats(values: list[float]) -> dict:
    """Summary for a small list, omitting None entries."""
    clean = [value for value in values if value is not None]
    if not clean:
        return {"values": [], "median": None, "min": None, "max": None}
    return {
        "values": clean,
        "median": statistics.median(clean),
        "min": min(clean),
        "max": max(clean),
    }


def load_focal(workdir: Path, clip: str) -> dict:
    """Load the per-frame focal output for a clip."""
    payload = json.loads((workdir / f"focal_{clip}.json").read_text())
    if clip == "room":
        median = payload["summary"]["f_px_median"]
        payload["focal_error_vs_true_pct"] = (
            100.0 * (median - ROOM_TRUE_FOCAL_PX) / ROOM_TRUE_FOCAL_PX
        )
    return payload


def load_runs(workdir: Path, clip: str) -> list[dict]:
    """Load every seed's COLMAP metrics for a clip."""
    runs = []
    for seed in SEEDS:
        metrics = json.loads(
            (workdir / "colmap" / clip / f"seed{seed}" / "metrics.json").read_text()
        )
        runs.extend(metrics["runs"])
    return runs


def summarize_arm(runs: list[dict], arm: str, protocol: str, num_input: int) -> dict:
    """Aggregate one arm/protocol across seeds."""
    selected = [run for run in runs if run["arm"] == arm and run["protocol"] == protocol]
    best_models = [run["best"] for run in selected if run["best"]]
    unique = [run["registered_unique"] for run in selected]
    return {
        "runs": len(selected),
        "registered_unique": stats(unique),
        "registered_best_model": stats([model["registered_images"] for model in best_models]),
        "points": stats([model["points"] for model in best_models]),
        "reprojection_error_px": stats(
            [model["mean_reprojection_error_px"] for model in best_models]
        ),
        "converged_focal_px": stats([model["cameras"][0]["focal_px"] for model in best_models]),
        "split_runs": sum(1 for run in selected if run["splits"]),
        "failed_runs": sum(1 for value in unique if value < num_input / 2),
        "num_input_images": num_input,
    }


def wins(prior: dict, default: dict, num_input: int) -> bool:
    """Apply the issue's decision rule to one arm pair.

    Equal registration only counts when both arms actually registered most of
    the clip; reprojection error on a 2-image degenerate model is not evidence.
    """
    prior_reg = prior["registered_unique"]["median"]
    default_reg = default["registered_unique"]["median"]
    if prior_reg is None or default_reg is None:
        return False
    if prior_reg > default_reg:
        return True
    if prior_reg < default_reg:
        return False
    if prior_reg < 0.8 * num_input:
        return False
    prior_error = prior["reprojection_error_px"]["median"]
    default_error = default["reprojection_error_px"]["median"]
    return (
        prior_error is not None and default_error is not None and prior_error < default_error - 0.02
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    payload = {
        "issue": 340,
        "experiment": "Apple Depth Pro 2 focal prior vs default COLMAP intrinsics",
        "model": "apple/DepthPro2-focal",
        "model_license": "Apple Machine Learning Research Model license (research/non-commercial only)",
        "colmap_version": "3.10-dev (CUDA) from the nerfstudio conda env",
        "seeds": list(SEEDS),
        "protocols": {
            "strict": "stock Mapper thresholds",
            "relaxed": "Mapper.init_min_tri_angle=2, init_min_num_inliers=30, abs_pose_min_num_inliers=15",
        },
        "clips": {},
        "decision": {},
    }

    for clip, meta in CLIPS.items():
        focal = load_focal(args.workdir, clip)
        runs = load_runs(args.workdir, clip)
        num_input = len(focal["frames"])
        entry = {
            **meta,
            "num_input_images": num_input,
            "depth_pro_focal": focal["summary"],
            "depth_pro_focal_error_vs_true_pct": focal.get("focal_error_vs_true_pct"),
            "per_frame": focal["frames"],
            "protocols": {},
        }
        for protocol in PROTOCOLS:
            pair = {
                arm: summarize_arm(runs, arm, protocol, num_input) for arm in ("default", "prior")
            }
            pair["prior_wins"] = wins(pair["prior"], pair["default"], num_input)
            entry["protocols"][protocol] = pair
        payload["clips"][clip] = entry

    for protocol in PROTOCOLS:
        winners = [
            clip
            for clip, entry in payload["clips"].items()
            if entry["protocols"][protocol]["prior_wins"]
        ]
        payload["decision"][protocol] = {
            "clips_where_prior_wins": winners,
            "count": len(winners),
            "meets_two_of_three": len(winners) >= 2,
        }

    strict = payload["decision"]["strict"]["count"]
    relaxed = payload["decision"]["relaxed"]["count"]
    payload["decision"]["recommendation"] = "KEEP" if max(strict, relaxed) >= 2 else "DROP"
    payload["decision"]["rule"] = (
        "KEEP as an optional COLMAP pre-step only if the focal prior reduces failures or "
        "reprojection error or registers more images on at least 2 of 3 inputs under one "
        "fixed protocol; otherwise DROP."
    )
    payload["decision"]["summary"] = (
        f"strict {strict}/3, relaxed {relaxed}/3; no fixed protocol reaches 2/3, so DROP."
        if payload["decision"]["recommendation"] == "DROP"
        else f"strict {strict}/3, relaxed {relaxed}/3."
    )

    args.out.write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload["decision"], indent=2))


if __name__ == "__main__":
    main()
