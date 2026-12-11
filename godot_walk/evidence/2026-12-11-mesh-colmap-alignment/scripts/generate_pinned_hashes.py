#!/usr/bin/env python3
"""Pin the frozen files, the candidate rooms, this run's evidence and fields."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[1]
ROOT = EVIDENCE.parents[2]
PROVENANCE = EVIDENCE / "provenance"
OUTPUT = PROVENANCE / "pinned_hashes.json"
RUNTIME_FIELDS = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/mesh-colmap-alignment/fields"
)

FROZEN = [
    "godot_walk/project.godot",
    "godot_walk/scripts/player.gd",
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
]

#: The #396 candidate must not move.
BASELINE_ROOM = Path(
    "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft"
)
BASELINE_FILES = [
    "geometry_spec_swatch_colmap.json",
    "geometry_spec_unique_colmap.json",
    "geometry_spec_swatch.json",
    "geometry_spec_unique.json",
    "loft_mesh.gd",
    "room.gd",
    "room.tscn",
    "test_room.gd",
]

ALIGNED_ROOM = Path(
    "godot_walk/evidence/2026-12-11-mesh-colmap-alignment/rooms/cathedral-aligned"
)
ALIGNED_FILES = [
    "geometry_spec_aligned.json",
    "loft_mesh.gd",
    "room.gd",
    "room.tscn",
    "test_room.gd",
]

EVIDENCE_FILES = [
    "scripts/loft_model.py",
    "scripts/alignment_common.py",
    "scripts/reprojection_loop.py",
    "scripts/fit_loft.py",
    "scripts/evaluate_alignment.py",
    "scripts/oracle_g7.py",
    "scripts/freeze_comparison.py",
    "scripts/build_candidate.py",
    "scripts/generate_pinned_hashes.py",
    "scripts/test_mesh_colmap_alignment.py",
    "provenance/frozen_comparison.json",
    "provenance/reprojection_loop.json",
    "provenance/fit_loft.json",
    "provenance/alignment.json",
    "provenance/oracle_g7.json",
    "provenance/g7_aligned_scale_115.json",
    "provenance/spec_scale_1.15.json",
    "provenance/spec_fitted_scale.json",
    "provenance/spec_sliced_scale.json",
    "scripts/rerun_g7.py",
    "scripts/plot_alignment.py",
]

INPUT_ASSETS = [
    "godot_walk/evidence/2026-12-10-matched-source-fusion/provenance/sfm_cathedral_A.json",
    "godot_walk/evidence/2026-12-10-matched-source-fusion/provenance/bridge_cathedral_colmap.json",
    "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_unique_colmap.json",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def entry(path: Path) -> dict:
    return {"path": str(path.relative_to(ROOT)), "sha256": sha256(path)}


def build() -> dict:
    frozen = [entry(ROOT / path) for path in FROZEN]
    baseline = [entry(ROOT / BASELINE_ROOM / name) for name in BASELINE_FILES]
    aligned = [entry(ROOT / ALIGNED_ROOM / name) for name in ALIGNED_FILES]
    evidence = [
        entry(EVIDENCE / path) for path in EVIDENCE_FILES if (EVIDENCE / path).is_file()
    ]
    inputs = [entry(ROOT / path) for path in INPUT_ASSETS]
    runtime = [
        {"path": str(path), "sha256": sha256(path), "bytes": path.stat().st_size}
        for path in sorted(RUNTIME_FIELDS.glob("*_mesh.json"))
    ]
    return {
        "schema_version": 1,
        "issue": 398,
        "frozen": frozen,
        "baseline_candidate": baseline,
        "aligned_candidate": aligned,
        "input_assets": inputs,
        "evidence": evidence,
        "runtime_meshes": runtime,
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)
    data = (json.dumps(build(), indent=2, sort_keys=True) + "\n").encode()
    if options.check:
        if not OUTPUT.exists() or OUTPUT.read_bytes() != data:
            print("MISMATCH")
            return 1
        print(f"MATCH {hashlib.sha256(data).hexdigest()[:16]}")
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(data)
    print(f"WROTE {hashlib.sha256(data).hexdigest()[:16]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
