#!/usr/bin/env python3
"""Pin the frozen files, committed specs, receipts, candidates and runtime inputs.

``--check`` re-hashes everything and fails if any pinned byte moved.  The frozen
files and the committed library/evidence specs must stay byte-identical: this
audit only reads them.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[1]
ROOT = EVIDENCE.parents[2]
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime")
OUTPUT = EVIDENCE / "provenance/pinned_hashes.json"

FROZEN = [
    "godot_walk/project.godot",
    "godot_walk/scripts/player.gd",
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
]
COMMITTED_SPECS = [
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/geometry_spec.json",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/geometry_spec.json",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/geometry_spec.json",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/geometry_spec.json",
    "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/geometry_spec.json",
    "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_unique.json",
    "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_swatch.json",
    "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_unique_colmap.json",
    "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_swatch_colmap.json",
]
COMMITTED_MEASUREMENTS = [
    "godot_walk/evidence/2026-12-09-vggt-measure-openworld/measurement/A.json",
    "godot_walk/evidence/2026-12-09-vggt-measure-openworld/measurement/B.json",
    "godot_walk/evidence/2026-12-09-vggt-measure-openworld/measurement/agreement.json",
    "godot_walk/evidence/2026-12-09-measured-loft-generalize/measurement/A.json",
    "godot_walk/evidence/2026-12-09-measured-loft-generalize/measurement/B.json",
    "godot_walk/evidence/2026-12-09-measured-loft-generalize/measurement/agreement.json",
]
COMMITTED_SCRIPTS = [
    "godot_walk/scripts/vggt_scene_geometry.py",
    "godot_walk/scripts/measure_open_world_vggt.py",
    "godot_walk/scripts/test_vggt_scene_geometry.py",
]
CANDIDATES = [
    "rooms/canyon-loft-v1/geometry_spec.json",
    "rooms/canyon-loft-v2/geometry_spec.json",
    "rooms/hall-loft-v1/geometry_spec.json",
    "rooms/cathedral-loft-v1/geometry_spec_swatch.json",
    "rooms/cathedral-loft-v1/geometry_spec_unique.json",
    "rooms/cathedral-loft-v1-colmap/geometry_spec_unique_colmap.json",
    "rooms/cathedral-loft-v1-colmap/geometry_spec_swatch_colmap.json",
    "scripts/convention_common.py",
    "scripts/remeasure.py",
    "scripts/quantify.py",
    "scripts/build_candidates.py",
    "scripts/verify_g4.py",
    "scripts/generate_pinned_hashes.py",
    "scripts/test_convention_audit.py",
    "fixture/dump_loft_metrics.gd",
]
RECEIPTS = [
    "provenance/measurement_delta.json",
    "provenance/loft_delta.json",
]
MEASUREMENTS = [
    f"measurement/{source}/{sample}_{convention}.json"
    for source in ("canyon", "hall", "cathedral")
    for sample in ("A", "B")
    for convention in ("legacy", "opencv")
] + [
    f"measurement/{source}/agreement_{convention}.json"
    for source in ("canyon", "hall", "cathedral")
    for convention in ("legacy", "opencv")
]
G4_METRICS = [
    f"provenance/g4_metrics/{loft}_{arm}.json"
    for loft in (
        "canyon-loft-v1",
        "canyon-loft-v2",
        "hall-loft-v1",
        "cathedral-loft-v1-vggt",
        "cathedral-loft-v1-colmap",
    )
    for arm in ("committed", "candidate")
]
RUNTIME_INPUTS = (
    [
        f"{RUNTIME}/vggt-measure-openworld/samples/{sample}/export/{name}"
        for sample in ("A", "B")
        for name in ("vggt_geometry.npz", "vggt_dense.npz", "export_meta.json")
    ]
    + [
        f"{RUNTIME}/measured-loft-generalize/samples/{sample}/export/{name}"
        for sample in ("A", "B")
        for name in ("vggt_geometry.npz", "vggt_dense.npz", "export_meta.json")
    ]
    + [
        f"{RUNTIME}/matched-source-fusion/derived/samples/{sample}/export/{name}"
        for sample in ("A", "B")
        for name in ("vggt_geometry.npz", "vggt_dense.npz", "export_meta.json")
    ]
)


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build() -> dict:
    groups = {
        "frozen": FROZEN,
        "committed_specs": COMMITTED_SPECS,
        "committed_measurements": COMMITTED_MEASUREMENTS,
        "committed_scripts": COMMITTED_SCRIPTS,
        "candidates": CANDIDATES,
        "receipts": RECEIPTS,
        "measurements": MEASUREMENTS,
        "g4_metrics": G4_METRICS,
    }
    table: dict[str, dict[str, str]] = {}
    for group, paths in groups.items():
        table[group] = {}
        for relative in paths:
            path = (
                EVIDENCE / relative
                if group
                in {
                    "candidates",
                    "receipts",
                    "measurements",
                    "g4_metrics",
                }
                else ROOT / relative
            )
            if not path.is_file():
                raise SystemExit(f"missing pinned file: {path}")
            table[group][relative] = sha256(path)
    runtime = {}
    for relative in RUNTIME_INPUTS:
        path = Path(relative)
        if not path.is_file():
            raise SystemExit(f"missing runtime input: {path}")
        runtime[relative] = sha256(path)
    table["runtime_inputs"] = runtime
    return {
        "schema_version": 1,
        "issue": 405,
        "algorithm": "sha256",
        "files": table,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    arguments = parser.parse_args()
    pinned = build()
    if arguments.check:
        if not OUTPUT.is_file():
            print(f"MISSING {OUTPUT}")
            return 1
        if json.loads(OUTPUT.read_text(encoding="utf-8")) != pinned:
            print("PINNED_HASHES_MISMATCH")
            return 1
        print("PINNED_HASHES_OK")
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(pinned, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
