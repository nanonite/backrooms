#!/usr/bin/env python3
"""Pin frozen files, pre-existing rooms, the candidate and the runtime sheets."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import fusion_common as common

ROOM = common.EVIDENCE / "rooms/cathedral-loft"
OUTPUT = common.PROVENANCE / "pinned_hashes.json"

FROZEN = [
    "godot_walk/project.godot",
    "godot_walk/scripts/player.gd",
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
]

EXISTING_ROOMS = [
    "slot-canyon-loft-v2",
    "slot-canyon-loft-v3-unique",
    "slot-canyon-measured-v1",
]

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

EVIDENCE_FILES = [
    "scripts/fusion_common.py",
    "scripts/prepare_samples.py",
    "scripts/generate_cathedral_spec.py",
    "scripts/generate_cathedral_colmap_spec.py",
    "scripts/bridge_cameras.py",
    "scripts/bridge_colmap_cathedral.py",
    "scripts/run_colmap_cathedral.py",
    "scripts/project_fuse_matched.py",
    "scripts/leave_one_out_g7.py",
    "scripts/controlled_fusion_g6.py",
    "scripts/palette_g8.py",
    "scripts/geometry_receipt.py",
    "scripts/coverage_level_camera.py",
    "scripts/render_matched.py",
    "scripts/compare_captures.py",
    "provenance/samples.json",
    "provenance/cathedral_spec.json",
    "provenance/cathedral_spec_colmap.json",
    "provenance/bridge_cathedral_A.json",
    "provenance/bridge_cathedral_B.json",
    "provenance/bridge_cathedral_colmap.json",
    "provenance/bridge_antelope_A.json",
    "provenance/bridge_antelope_B.json",
    "provenance/projection_cathedral_colmap.json",
    "provenance/projection_antelope_A.json",
    "provenance/controlled_fusion.json",
    "provenance/leave_one_out.json",
    "provenance/palette.json",
    "provenance/geometry.json",
    "provenance/coverage_level_camera.json",
    "provenance/capture_comparison.json",
    "provenance/render_runs.json",
    "provenance/antelope_matched_attempt.json",
    "provenance/self_check.json",
    "provenance/sfm_cathedral_A.json",
]

RUNTIME_SHEETS = [
    "sheets/cathedral_colmap_wall.png",
    "sheets/cathedral_colmap_floor.png",
    "sheets/antelope_A_wall.png",
    "sheets/antelope_A_floor.png",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def entry(path: Path) -> dict:
    return {"path": str(path.relative_to(common.ROOT)), "sha256": sha256(path)}


def build() -> dict:
    frozen = [entry(common.ROOT / path) for path in FROZEN]
    existing = {}
    for room in EXISTING_ROOMS:
        room_dir = (
            common.ROOT
            / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
            / room
        )
        existing[room] = [
            entry(path)
            for path in sorted(room_dir.rglob("*"))
            if path.is_file() and "captures/" not in str(path)
        ]
    candidate = [entry(ROOM / path) for path in CANDIDATE_FILES]
    evidence = [
        entry(common.EVIDENCE / path)
        for path in EVIDENCE_FILES
        if (common.EVIDENCE / path).is_file()
    ]
    runtime = [
        {"path": str(common.DERIVED / path), "sha256": sha256(common.DERIVED / path)}
        for path in RUNTIME_SHEETS
        if (common.DERIVED / path).is_file()
    ]
    return {
        "schema_version": 1,
        "issue": 396,
        "frozen": frozen,
        "existing_rooms": existing,
        "candidate": candidate,
        "evidence": evidence,
        "runtime_derivative_sheets": runtime,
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
        print(f"MATCH {hashlib.sha256(data).hexdigest()[:16]}…")
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(data)
    print(f"WROTE {hashlib.sha256(data).hexdigest()[:16]}…")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
