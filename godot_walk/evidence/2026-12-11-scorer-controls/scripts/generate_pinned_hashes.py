#!/usr/bin/env python3
"""Pin the frozen files, inputs, evidence scripts, receipts and crops for #400."""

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
CANDIDATE = Path(
    "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft"
)
CANDIDATE_FILES = [
    "geometry_spec_swatch_colmap.json",
    "geometry_spec_unique_colmap.json",
    "geometry_spec_swatch.json",
    "geometry_spec_unique.json",
    "loft_mesh.gd",
    "room.gd",
    "room.tscn",
    "test_room.gd",
]
INPUTS = [
    "godot_walk/evidence/2026-12-10-matched-source-fusion/provenance/sfm_cathedral_A.json",
    "godot_walk/evidence/2026-12-10-matched-source-fusion/provenance/bridge_cathedral_colmap.json",
    "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_unique_colmap.json",
    "godot_walk/evidence/2026-12-11-fusion-followup/provenance/geometry_vs_points.json",
]
SCRIPTS = [
    "scorer_common.py",
    "plane_scene.py",
    "plane_controls.py",
    "prior_baselines.py",
    "geometry_common.py",
    "geometry_replacement.py",
    "generate_pinned_hashes.py",
    "test_scorer_controls.py",
]
RECEIPTS = [
    "plane_controls.json",
    "prior_baselines.json",
    "geometry_replacement.json",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def entry(path: Path) -> dict:
    return {"path": str(Path(path).relative_to(ROOT)), "sha256": sha256(path)}


def build() -> dict:
    return {
        "schema_version": 1,
        "issue": 400,
        "frozen": [entry(ROOT / path) for path in FROZEN],
        "candidate": [entry(ROOT / CANDIDATE / path) for path in CANDIDATE_FILES],
        "inputs": [entry(ROOT / path) for path in INPUTS],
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
