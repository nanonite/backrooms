#!/usr/bin/env python3
"""Generate the pinned hash ledger for the #381 vertex-AO evidence.

The ledger covers the new room (including the bake, the two copied swatch
sheets and the tracked review renders), the evidence scripts and fixtures, the
deterministic receipts, the #376/#377/#378/#379/#380 inputs the room builds on,
the accepted courtyard crops, and the frozen files that must stay
byte-identical.  ``--check`` proves nothing changed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CANDIDATE = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-vertex-ao-v1"
)
PREVIOUS = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-displace-v1"
)
GRANDPARENT = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-uv-v1"
)
LOFT = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-v1"
)
MEASURED = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-measured-v1"
)
COURTYARD = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-courtyard-v1"
)
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-09-canyon-vertex-ao"
LEDGER_PATH = EVIDENCE / "provenance/pinned_hashes.json"

CANDIDATE_FILES = (
    "geometry_spec.json",
    "ao_bake.json",
    "loft_mesh.gd",
    "room.gd",
    "room.tscn",
    "test_room.gd",
    "textures/swatch_atlas_manifest.json",
    "textures/wall_section_sheet.png",
    "textures/floor_sheet.png",
    "captures/capture_manifest.json",
    "capture_resource_run.json",
)
EVIDENCE_FILES = (
    "fixture/dump_ao_mesh.gd",
    "fixture/dump_bake_geometry.gd",
    "fixture/ao_capture.gd",
    "scripts/bake_vertex_ao.py",
    "scripts/capture_comparison.py",
    "scripts/generate_ao_spec.py",
    "scripts/generate_pinned_hashes.py",
    "scripts/render_before_after.py",
    "scripts/test_bake_ao.py",
    "scripts/test_verify_candidate.py",
    "scripts/verify_candidate.py",
    "provenance/bake_geometry.json",
    "provenance/mesh_metrics.json",
    "provenance/render_before_after.json",
    "provenance/capture_comparison.json",
)
MEASUREMENT_INPUTS = (
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/geometry_spec.json",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/loft_mesh.gd",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/room.gd",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/room.tscn",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/test_room.gd",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/captures/capture_manifest.json",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/capture_resource_run.json",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/textures/swatch_atlas_manifest.json",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/textures/wall_section_sheet.png",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-displace-v1/textures/floor_sheet.png",
    "godot_walk/evidence/2026-12-09-vggt-measure-openworld/measurement/A.json",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/geometry_spec.json",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/room.gd",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/room.tscn",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/test_room.gd",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/captures/capture_manifest.json",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/geometry_spec.json",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/loft_mesh.gd",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/room.gd",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/room.tscn",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/test_room.gd",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/captures/capture_manifest.json",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/geometry_spec.json",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/loft_mesh.gd",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/room.gd",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/room.tscn",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/test_room.gd",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/captures/capture_manifest.json",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/textures/swatch_atlas_manifest.json",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/textures/wall_section_sheet.png",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/textures/floor_sheet.png",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/room.gd",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/room.tscn",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/textures/crop_manifest.json",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/textures/wall_strata_dark.png",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/textures/wall_strata_warm.png",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/textures/sandy_floor.png",
    "godot_walk/evidence/2026-12-09-measured-canyon-room/provenance/courtyard_capture_manifest.json",
)
FROZEN_FILES = (
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/scripts/player.gd",
    "godot_walk/project.godot",
    "godot_walk/scenes/player.tscn",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
)


def parse(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    return parser.parse_args(arguments)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def relative(path: Path) -> str:
    return str(path.relative_to(ROOT))


def collect() -> dict:
    candidate = {
        relative(CANDIDATE / name): sha256(CANDIDATE / name) for name in CANDIDATE_FILES
    }
    for path in sorted((CANDIDATE / "captures").glob("*.png")):
        candidate[relative(path)] = sha256(path)
    evidence = {
        relative(EVIDENCE / name): sha256(EVIDENCE / name) for name in EVIDENCE_FILES
    }
    measurement_inputs = {name: sha256(ROOT / name) for name in MEASUREMENT_INPUTS}
    frozen_read_only = {name: sha256(ROOT / name) for name in FROZEN_FILES}
    return {
        "schema_version": 1,
        "issue": 381,
        "note": (
            "Generated ledger. The before-capture PNGs under evidence are local "
            "render artifacts under the evidence ignore rule and are pinned by "
            "hash in the capture-comparison receipt instead."
        ),
        "candidate": dict(sorted(candidate.items())),
        "evidence": dict(sorted(evidence.items())),
        "measurement_inputs": dict(sorted(measurement_inputs.items())),
        "frozen_read_only": dict(sorted(frozen_read_only.items())),
    }


def serialise(ledger: dict) -> bytes:
    return (json.dumps(ledger, indent=2, sort_keys=True) + "\n").encode("utf-8")


def main() -> int:
    arguments = parse()
    ledger = collect()
    payload = serialise(ledger)
    if arguments.check:
        if not LEDGER_PATH.is_file():
            print(f"MISSING {relative(LEDGER_PATH)}")
            return 1
        if LEDGER_PATH.read_bytes() != payload:
            print(f"MISMATCH {relative(LEDGER_PATH)}")
            return 1
        print(f"MATCH {hashlib.sha256(payload).hexdigest()}")
        return 0
    LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    LEDGER_PATH.write_bytes(payload)
    print(
        f"Wrote {relative(LEDGER_PATH)}: "
        f"{len(ledger['candidate'])} candidate, {len(ledger['evidence'])} evidence, "
        f"{len(ledger['measurement_inputs'])} inputs, "
        f"{len(ledger['frozen_read_only'])} frozen files"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
