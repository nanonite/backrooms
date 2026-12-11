#!/usr/bin/env python3
"""#398: re-run the full #397 G7 fusion on the aligned candidate mesh.

The #397 module is imported unchanged.  Only its module-level paths are
redirected so the candidate bake writes into this issue's provenance and does
not overwrite the #397 receipt.  G5 is re-measured by ``oracle_g7.py``; this
script adds the fused and single arms so the G7 gate can be read on the
aligned mesh exactly as it was on the baseline.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python rerun_g7.py
"""

from __future__ import annotations

import json
import shutil

import alignment_common as common

MESH = common.RUNTIME / "fields/scale_1.15_mesh.json"
OUTPUT = common.PROVENANCE / "g7_aligned_scale_115.json"


def main() -> int:
    import leave_one_out_overlap_g7 as g7

    fusion_provenance = common.FUSION_EVIDENCE / "provenance"
    shutil.copyfile(
        fusion_provenance / "atlas_resolution.json",
        common.PROVENANCE / "atlas_resolution.json",
    )
    original = {
        "provenance": common.match.PROVENANCE,
        "evidence": common.match.EVIDENCE,
        "mesh_path": common.match.mesh_path,
    }
    common.match.PROVENANCE = common.PROVENANCE
    common.match.EVIDENCE = common.EVIDENCE
    common.match.mesh_path = lambda: MESH
    try:
        status = g7.main()
    finally:
        common.match.PROVENANCE = original["provenance"]
        common.match.EVIDENCE = original["evidence"]
        common.match.mesh_path = original["mesh_path"]

    written = common.PROVENANCE / "leave_one_out_overlap_g7.json"
    if written.exists():
        document = json.loads(written.read_text())
        document["issue"] = 398
        document["status"] = "full #397 G7 re-run on the aligned 1.15 mesh"
        document["armed_mesh"] = str(MESH)
        common.write_json(OUTPUT, document)
        written.unlink()
    print(f"G7_ALIGNED wrote {OUTPUT}")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
