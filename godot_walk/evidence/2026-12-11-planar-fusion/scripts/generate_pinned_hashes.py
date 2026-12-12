#!/usr/bin/env python3
"""Pin the frozen files, library room, inputs, evidence, receipts and crops."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[1]
ROOT = EVIDENCE.parents[2]
PROVENANCE = EVIDENCE / "provenance"
OUTPUT = PROVENANCE / "pinned_hashes.json"

FROZEN = [
    "godot_walk/project.godot",
    "godot_walk/scripts/player.gd",
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
]
LIBRARY_ROOM = Path(
    "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms"
    "/industrial-hall-loft-v1"
)
LIBRARY_FILES = [
    "geometry_spec.json",
    "general_loft_mesh.gd",
    "room.gd",
    "room.tscn",
    "test_room.gd",
    "textures/swatch_atlas_manifest.json",
    "textures/wall_section_sheet.png",
    "textures/floor_sheet.png",
    "textures/ceiling_sheet.png",
]
CANDIDATE_FILES = [
    "geometry_spec_unique.json",
    "geometry_spec_swatch.json",
    "loft_mesh.gd",
    "room.gd",
    "room.tscn",
]
INPUTS = [
    "godot_walk/evidence/2026-12-09-measured-loft-generalize/measurement/A.json",
    "godot_walk/evidence/2026-12-09-measured-loft-generalize/measurement/B.json",
    "godot_walk/evidence/2026-12-09-measured-loft-generalize/measurement/agreement.json",
]
RUNTIME_INPUTS = [
    "/mnt/sharedOs/backrooms-track-a-runtime/measured-loft-generalize/samples/A/export/vggt_geometry.npz",
    "/mnt/sharedOs/backrooms-track-a-runtime/measured-loft-generalize/samples/A/export/vggt_dense.npz",
]
SCRIPTS = [
    "planar_common.py",
    "generate_planar_specs.py",
    "measure_scene.py",
    "project_fuse_planar.py",
    "plane_controls_planar.py",
    "controlled_fusion_planar.py",
    "verify_geometry.py",
    "leave_one_out_g7.py",
    "compare_captures_planar.py",
    "summarize_gates.py",
    "generate_pinned_hashes.py",
    "test_planar_fusion.py",
]
RECEIPTS = [
    "atlas_resolution.json",
    "projection_density_matched.json",
    "plane_controls_planar.json",
    "g6_controlled.json",
    "geometry_receipt.json",
    "leave_one_out_g7.json",
    "capture_comparison.json",
    "gate_summary.json",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def entry(path: Path) -> dict:
    return {"path": str(Path(path).relative_to(ROOT)), "sha256": sha256(path)}


def runtime_entry(path: str) -> dict:
    return {"path": path, "sha256": sha256(Path(path))}


def build() -> dict:
    return {
        "schema_version": 1,
        "issue": 402,
        "frozen": [entry(ROOT / path) for path in FROZEN],
        "library_room": [entry(ROOT / LIBRARY_ROOM / path) for path in LIBRARY_FILES],
        "candidate": [
            entry(EVIDENCE / "rooms/industrial-hall-unique" / path)
            for path in CANDIDATE_FILES
        ],
        "inputs": [entry(ROOT / path) for path in INPUTS],
        "runtime_inputs": [runtime_entry(path) for path in RUNTIME_INPUTS],
        "scripts": [entry(EVIDENCE / "scripts" / name) for name in SCRIPTS],
        "receipts": [entry(PROVENANCE / name) for name in RECEIPTS],
        "crops": [
            {
                "path": str(path.relative_to(EVIDENCE)),
                "sha256": sha256(path),
                "bytes": path.stat().st_size,
            }
            for path in sorted((EVIDENCE / "crops").glob("*.jpg"))
        ],
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)
    payload = build()
    if options.check:
        existing = json.loads(OUTPUT.read_text())
        if existing != payload:
            print("PINNED_HASHES_MISMATCH")
            return 1
        print("PINNED_HASHES_OK")
        return 0
    OUTPUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    print(f"PINNED_HASHES_WRITTEN {len(payload['crops'])} crops")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
