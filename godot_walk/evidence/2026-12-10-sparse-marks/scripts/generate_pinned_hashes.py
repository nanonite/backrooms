#!/usr/bin/env python3
"""Pin the #393 evidence, candidate-room and frozen-file SHA-256 identities.

``--check`` re-hashes the tree and compares it with the committed ledger, so a
drifted sheet, room, capture or report fails loudly.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-sparse-marks"
CANYON = ROOT / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
LEDGER = EVIDENCE / "provenance/pinned_hashes.json"

CANDIDATE_ROOMS = [
    "slot-canyon-sparse-marks-v1",
    "slot-canyon-sparse-marks-half-v1",
    "slot-canyon-sparse-palette-v1",
    "slot-canyon-sparse-rgb555-v1",
]

BASE_FILES = [
    "geometry_spec.json",
    "ao_bake.json",
    "loft_mesh.gd",
    "room.gd",
    "room.tscn",
    "test_room.gd",
    "shaders/open_sky.gdshader",
    "textures/floor_sheet.png",
    "textures/wall_section_sheet.png",
]

GENERATOR_FILES = [
    "scripts/splat_pipeline/sparse_marks.py",
    "scripts/splat_pipeline/tests/test_sparse_marks.py",
]

FROZEN_FILES = [
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/scripts/player.gd",
    "godot_walk/project.godot",
    "godot_walk/scenes/player.tscn",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def records(paths: list[Path]) -> list[dict]:
    return [
        {"path": str(path.relative_to(ROOT)), "sha256": digest(path)}
        for path in sorted(paths)
    ]


def collect() -> dict:
    candidate_files: list[Path] = []
    for slug in CANDIDATE_ROOMS:
        candidate_files.extend(
            path for path in (CANYON / slug).rglob("*") if path.is_file()
        )
    base_files = [CANYON / "slot-canyon-loft-v2" / relative for relative in BASE_FILES]
    base_files += [
        CANYON / "slot-canyon-pixel-v1" / relative for relative in BASE_FILES
    ]
    evidence_files = [
        path
        for path in EVIDENCE.rglob("*")
        if path.is_file()
        and path != LEDGER
        and "captures" not in path.parts
        and "__pycache__" not in path.parts
        and path.suffix != ".pyc"
    ]
    return {
        "schema_version": 1,
        "issue": 393,
        "candidate_rooms": records(candidate_files),
        "base_rooms": records(base_files),
        "evidence": records(evidence_files),
        "generator": records([ROOT / relative for relative in GENERATOR_FILES]),
        "frozen": records([ROOT / relative for relative in FROZEN_FILES]),
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)
    payload = json.dumps(collect(), indent=2, sort_keys=True) + "\n"
    if options.check:
        if not LEDGER.exists():
            print("missing ledger")
            return 1
        if LEDGER.read_text() != payload:
            print(f"DRIFT {LEDGER.relative_to(ROOT)}")
            return 1
        print(f"MATCH {LEDGER.relative_to(ROOT)}")
        return 0
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text(payload)
    print(f"WROTE {LEDGER.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
