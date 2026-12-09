#!/usr/bin/env python3
"""Pin every #387 artifact, the base rooms and the frozen files.

Writes ``provenance/pinned_hashes.json`` so a later run can prove that the
candidate sheets, specs, manifests and evidence receipts are the ones the
report describes, and that the four frozen files and the catalog are untouched.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-09-pixel-art-detail"
CANYON = ROOT / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
HALL = ROOT / "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms"
OUTPUT = EVIDENCE / "provenance/pinned_hashes.json"

CANDIDATE_FILES = [
    CANYON / "slot-canyon-pixel-v1/geometry_spec.json",
    CANYON / "slot-canyon-pixel-v1/ao_bake.json",
    CANYON / "slot-canyon-pixel-v1/room.gd",
    CANYON / "slot-canyon-pixel-v1/room.tscn",
    CANYON / "slot-canyon-pixel-v1/loft_mesh.gd",
    CANYON / "slot-canyon-pixel-v1/test_room.gd",
    CANYON / "slot-canyon-pixel-v1/shaders/open_sky.gdshader",
    CANYON / "slot-canyon-pixel-v1/textures/wall_section_sheet.png",
    CANYON / "slot-canyon-pixel-v1/textures/floor_sheet.png",
    CANYON / "slot-canyon-pixel-v1/textures/base_swatch_atlas_manifest.json",
    CANYON / "slot-canyon-pixel-v1/textures/pixel_detail_manifest.json",
    HALL / "industrial-hall-pixel-v1/geometry_spec.json",
    HALL / "industrial-hall-pixel-v1/room.gd",
    HALL / "industrial-hall-pixel-v1/room.tscn",
    HALL / "industrial-hall-pixel-v1/general_loft_mesh.gd",
    HALL / "industrial-hall-pixel-v1/test_room.gd",
    HALL / "industrial-hall-pixel-v1/textures/wall_section_sheet.png",
    HALL / "industrial-hall-pixel-v1/textures/floor_sheet.png",
    HALL / "industrial-hall-pixel-v1/textures/ceiling_sheet.png",
    HALL / "industrial-hall-pixel-v1/textures/base_swatch_atlas_manifest.json",
    HALL / "industrial-hall-pixel-v1/textures/pixel_detail_manifest.json",
]

BASE_FILES = [
    CANYON / "slot-canyon-loft-v2/geometry_spec.json",
    CANYON / "slot-canyon-loft-v2/ao_bake.json",
    CANYON / "slot-canyon-loft-v2/textures/wall_section_sheet.png",
    CANYON / "slot-canyon-loft-v2/textures/floor_sheet.png",
    HALL / "industrial-hall-loft-v1/geometry_spec.json",
    HALL / "industrial-hall-loft-v1/textures/wall_section_sheet.png",
    HALL / "industrial-hall-loft-v1/textures/floor_sheet.png",
    HALL / "industrial-hall-loft-v1/textures/ceiling_sheet.png",
]

EVIDENCE_FILES = [
    EVIDENCE / "pixel_detail_spec.json",
    EVIDENCE / "fixture/pixel_capture.gd",
    EVIDENCE / "scripts/generate_pixel_sheets.py",
    EVIDENCE / "scripts/render_before_after.py",
    EVIDENCE / "scripts/capture_comparison.py",
    EVIDENCE / "scripts/generate_pinned_hashes.py",
    EVIDENCE / "provenance/pixel_sheets.json",
    EVIDENCE / "provenance/render_runs.json",
    EVIDENCE / "provenance/capture_comparison.json",
    ROOT / "scripts/splat_pipeline/pixel_detail.py",
    ROOT / "scripts/splat_pipeline/tests/test_pixel_detail.py",
]

FROZEN_FILES = [
    ROOT / "godot_walk/room_catalog/catalog.json",
    ROOT / "godot_walk/scripts/player.gd",
    ROOT / "godot_walk/project.godot",
    ROOT / "godot_walk/scenes/player.tscn",
    ROOT / "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def entry(path: Path) -> dict:
    return {"path": str(path.relative_to(ROOT)), "sha256": digest(path)}


def main() -> int:
    ledger = {
        "schema_version": 1,
        "issue": 387,
        "candidate": [entry(path) for path in CANDIDATE_FILES],
        "base_rooms": [entry(path) for path in BASE_FILES],
        "evidence": [entry(path) for path in EVIDENCE_FILES],
        "frozen": [entry(path) for path in FROZEN_FILES],
        "counts": {
            "candidate": len(CANDIDATE_FILES),
            "base_rooms": len(BASE_FILES),
            "evidence": len(EVIDENCE_FILES),
            "frozen": len(FROZEN_FILES),
        },
    }
    payload = json.dumps(ledger, indent=2, sort_keys=True) + "\n"
    if "--check" in __import__("sys").argv:
        if not OUTPUT.exists():
            print("missing ledger")
            return 1
        if OUTPUT.read_text() != payload:
            print("DRIFT pinned_hashes.json")
            return 1
        print(f"MATCH {hashlib.sha256(payload.encode()).hexdigest()}")
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(payload)
    print(f"WROTE {OUTPUT.relative_to(ROOT)}")
    print(
        f"  {len(CANDIDATE_FILES)} candidate, {len(BASE_FILES)} base, {len(EVIDENCE_FILES)} evidence, {len(FROZEN_FILES)} frozen"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
