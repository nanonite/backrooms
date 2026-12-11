#!/usr/bin/env python3
"""Pin the files issue 395 must not change and the artifacts it produces.

The receipt is committed and ``test_unique_uv_layout.py`` re-hashes every entry.
That turns "no existing room or frozen file was edited" into a check rather than
a claim.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-unique-uv-layout"
SOURCE_SLUG = "video-22909eb734e4d8e2"
ROOMS = ROOT / "godot_walk/source_library/sources" / SOURCE_SLUG / "rooms"
OUTPUT = EVIDENCE / "provenance/pinned_hashes.json"

FROZEN = [
    "godot_walk/project.godot",
    "godot_walk/scripts/player.gd",
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
]

EXISTING_ROOMS = [
    "slot-canyon-loft-v2",
    "slot-canyon-vertex-ao-v1",
    "slot-canyon-loft-uv-v1",
    "slot-canyon-loft-v1",
    "slot-canyon-measured-v1",
]

CANDIDATE_ROOM = "slot-canyon-loft-v3-unique"

CANDIDATE_FILES = [
    "ao_bake.json",
    "geometry_spec.json",
    "loft_mesh.gd",
    "room.gd",
    "room.tscn",
    "shaders/open_sky.gdshader",
    "test_room.gd",
    "textures/floor_sheet.png",
    "textures/wall_section_sheet.png",
    "textures/swatch_atlas_manifest.json",
]

EVIDENCE_FILES = [
    "scripts/uv_layout_model.py",
    "scripts/generate_uv_layout_spec.py",
    "scripts/build_unique_sheets.py",
    "scripts/reissue_ao_bake.py",
    "scripts/texel_density.py",
    "scripts/compare_captures.py",
    "scripts/render_matched.py",
    "fixture/compare_layouts.gd",
    "fixture/dump_loft_mesh.gd",
    "fixture/v3_capture.gd",
    "provenance/layout_comparison.json",
    "provenance/texel_density.json",
    "provenance/capture_comparison.json",
    "provenance/render_runs.json",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def entry(path: Path) -> dict:
    return {"path": str(path.relative_to(ROOT)), "sha256": sha256(path)}


def build() -> dict:
    frozen = [entry(ROOT / path) for path in FROZEN]
    existing = {}
    for room in EXISTING_ROOMS:
        room_dir = ROOMS / room
        existing[room] = [
            entry(path)
            for path in sorted(room_dir.rglob("*"))
            if path.is_file() and "captures/" not in str(path)
        ]
    candidate_dir = ROOMS / CANDIDATE_ROOM
    candidate = [entry(candidate_dir / path) for path in CANDIDATE_FILES]
    evidence = [entry(EVIDENCE / path) for path in EVIDENCE_FILES]
    return {
        "schema_version": 1,
        "issue": 395,
        "frozen": frozen,
        "existing_rooms": existing,
        "candidate": candidate,
        "evidence": evidence,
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
