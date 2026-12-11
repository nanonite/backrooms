#!/usr/bin/env python3
"""#398 experiment 0: freeze the #397 comparison for the alignment arms.

The alignment arms are only comparable if they use the #397 sample-A IDs, the
#397 projector, the 3 520 x 384 wall atlas, the #395 UV layout and the same
G7 scorer.  This script does not re-bake anything: it reads the #397 receipts,
extracts one row per held-out frame for the geometric, joint-valid and
oracle-valid masks, and records the baseline oracle that this run reproduced
(0.070802 explained / 0.107800 energy).  The candidate arms are then scored
against the identical frame list and atlas size.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python freeze_comparison.py
"""

from __future__ import annotations

import alignment_common as common

FUSION_PROVENANCE = common.FUSION_EVIDENCE / "provenance"
#: The #397 baseline this run must reproduce.
BASELINE_ORACLE = {"median_explained": 0.070802, "median_energy": 0.1078}
TOLERANCE = 1e-4


def frame_rows() -> list[dict]:
    g7 = common.read_json(FUSION_PROVENANCE / "leave_one_out_overlap_g7.json")
    rows = []
    for record in g7["records"]:
        frames = record["frames"]
        row = {"held_out": record["held_out"]}
        for label in ("geometric", "joint_valid", "oracle_valid"):
            frame = frames.get(label, {})
            if frame.get("skipped"):
                row[label] = {"pixels": frame.get("pixels", 0), "skipped": True}
                continue
            row[label] = {
                "pixels": frame.get("pixels", 0),
                "fused_explained": frame["fused"]["hf_explained_fraction"],
                "single_explained": frame["single"]["hf_explained_fraction"],
                "oracle_explained": frame["oracle"]["hf_explained_fraction"],
                "fused_energy": frame["fused"]["hf_energy_ratio"],
                "oracle_energy": frame["oracle"]["hf_energy_ratio"],
            }
        row["oracle_coverage_fraction"] = record["oracle_coverage_fraction"]
        rows.append(row)
    return rows


def main() -> int:
    g7 = common.read_json(FUSION_PROVENANCE / "leave_one_out_overlap_g7.json")
    projection = common.read_json(FUSION_PROVENANCE / "projection_density_matched.json")
    resolution = common.read_json(FUSION_PROVENANCE / "atlas_resolution.json")
    reproduced = common.PROVENANCE / "oracle_g7.json"
    baseline = (
        common.read_json(reproduced)["arms"]["baseline"]
        if reproduced.exists()
        else None
    )
    reproduced_ok = bool(
        baseline
        and abs(baseline["median_explained"] - BASELINE_ORACLE["median_explained"])
        <= TOLERANCE
        and abs(baseline["median_energy"] - BASELINE_ORACLE["median_energy"])
        <= TOLERANCE
    )
    payload = {
        "schema_version": 1,
        "issue": 398,
        "status": "frozen #397 comparison for the alignment arms",
        "frozen_parameters": {
            "frames": g7["selected_held_out"],
            "wall_atlas_px": resolution["chosen_sheets_px"]["wall"],
            "floor_atlas_px": resolution["chosen_sheets_px"]["floor"],
            "uv_layout": projection["wall"].get("uv_layout", "unique_two_sided"),
            "projector": "fusion_match (the #397 projector)",
            "scorer": "masked high-pass, sigma 1.0 px (#386)",
            "fusion_weights": "density^2 * (0.2 + gradient) * (0.25 + cos^2) * sharpness",
        },
        "baseline_reproduction": {
            "expected": BASELINE_ORACLE,
            "observed": {
                "median_explained": baseline["median_explained"] if baseline else None,
                "median_energy": baseline["median_energy"] if baseline else None,
            },
            "matches": reproduced_ok,
        },
        "per_frame": frame_rows(),
        "source_area": {
            "wall_sampled_area_fraction": projection["wall"]["faces"][
                "sampled_area_fraction"
            ],
            "floor_sampled_area_fraction": projection["floor"]["faces"][
                "sampled_area_fraction"
            ],
            "note": "carried unchanged from #397; the arms re-measure it for their own mesh",
        },
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "frozen_comparison.json", payload)
    print(
        f"FROZEN_COMPARISON frames={len(payload['per_frame'])} "
        f"baseline_reproduced={reproduced_ok}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
