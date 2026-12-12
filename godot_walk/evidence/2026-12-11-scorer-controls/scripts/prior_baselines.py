#!/usr/bin/env python3
"""Record the view separations the prior G7 runs actually used.

#396 scored frames 03/08/13/18 and #397/#398 scored 07-12.  The plane control
sweeps 0.10-1.50 m; this receipt maps each prior held-out frame to its nearest
one to four other cameras so the control's decision can be read against the
real baselines.  No score is recomputed here.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python prior_baselines.py
"""

from __future__ import annotations

import geometry_common as geometry
import numpy as np
import scorer_common as common

PRIOR_SETS = {
    "issue_396": (
        "frame_03_idx1029.png",
        "frame_08_idx1068.png",
        "frame_13_idx1108.png",
        "frame_18_idx1147.png",
    ),
    "issue_397_398": (
        "frame_07_idx1060.png",
        "frame_08_idx1068.png",
        "frame_09_idx1076.png",
        "frame_10_idx1084.png",
        "frame_11_idx1092.png",
        "frame_12_idx1100.png",
    ),
}
NEIGHBOURS = 4


def main() -> int:
    bridge = geometry.read_json(geometry.BRIDGE)
    names = [camera["name"] for camera in bridge["cameras"]]
    centres = np.array([camera["centre_godot"] for camera in bridge["cameras"]])
    distances = np.linalg.norm(centres[:, None, :] - centres[None, :, :], axis=2)
    output = {"schema_version": 1, "issue": 400, "sets": {}}
    for label, frames in PRIOR_SETS.items():
        rows = []
        for frame in frames:
            index = names.index(frame)
            order = np.argsort(distances[index])
            nearest = [
                {
                    "frame": names[position],
                    "metres": round(float(distances[index, position]), 4),
                }
                for position in order
                if position != index
            ][:NEIGHBOURS]
            rows.append(
                {
                    "frame": frame,
                    "nearest": nearest,
                    "nearest_m": nearest[0]["metres"],
                    "fourth_nearest_m": nearest[-1]["metres"],
                }
            )
        output["sets"][label] = {
            "frames": list(frames),
            "rows": rows,
            "nearest_m_median": round(
                float(np.median([row["nearest_m"] for row in rows])), 4
            ),
            "fourth_nearest_m_median": round(
                float(np.median([row["fourth_nearest_m"] for row in rows])), 4
            ),
        }
    common.write_json(common.PROVENANCE / "prior_baselines.json", output)
    print(
        "PRIOR_BASELINES_OK "
        f"396_nearest={output['sets']['issue_396']['nearest_m_median']} "
        f"397_398_nearest={output['sets']['issue_397_398']['nearest_m_median']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
