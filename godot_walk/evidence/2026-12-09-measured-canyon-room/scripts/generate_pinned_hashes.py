#!/usr/bin/env python3
"""Record SHA-256 identities for the #377 candidate, inputs and frozen files.

The ledger is generated, never hand-written. `--check` proves the committed
ledger still matches the working tree.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CANDIDATE = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1"
)
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-09-measured-canyon-room"
LEDGER = EVIDENCE / "provenance/pinned_hashes.json"

CANDIDATE_FILES = (
    "geometry_spec.json",
    "room.gd",
    "room.tscn",
    "test_room.gd",
    "run_capture_guarded.py",
    "capture_resource_run.json",
)
CANDIDATE_CAPTURE_GLOBS = ("captures/*.png", "captures/capture_manifest.json")
EVIDENCE_FILES = (
    "REPORT.md",
    "fixture/paired_capture.gd",
    "scripts/generate_canyon_geometry.py",
    "scripts/generate_pinned_hashes.py",
    "scripts/render_pair.py",
    "scripts/verify_candidate.py",
    "scripts/test_verify_candidate.py",
    "resource/capture_candidate_resource.json",
    "provenance/render_pair.json",
    "provenance/courtyard_capture_manifest.json",
)
FROZEN_FILES = (
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
    "godot_walk/scripts/player.gd",
    "godot_walk/scenes/player.tscn",
    "godot_walk/project.godot",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/events.jsonl",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/room.gd",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/room.tscn",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/textures/wall_strata_dark.png",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/textures/wall_strata_warm.png",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/textures/sandy_floor.png",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/textures/slot_glow.png",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/textures/rock_rubble.png",
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/hunyuan/attempt-001/panorama/panorama.png",
)
MEASUREMENT_FILES = (
    "godot_walk/evidence/2026-12-09-vggt-measure-openworld/REPORT.md",
    "godot_walk/evidence/2026-12-09-vggt-measure-openworld/measurement/A.json",
    "godot_walk/evidence/2026-12-09-vggt-measure-openworld/measurement/B.json",
    "godot_walk/evidence/2026-12-09-vggt-measure-openworld/measurement/room_comparison.json",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def entries(
    base: Path, relative_paths: tuple[str, ...], globs: tuple[str, ...] = ()
) -> dict[str, str]:
    result: dict[str, str] = {}
    for relative in relative_paths:
        path = base / relative
        if path.is_file():
            result[str(path.relative_to(ROOT))] = sha256(path)
    for pattern in globs:
        for path in sorted(base.glob(pattern)):
            if path.is_file():
                result[str(path.relative_to(ROOT))] = sha256(path)
    return result


def build() -> dict:
    return {
        "schema_version": 1,
        "issue": 377,
        "candidate": entries(CANDIDATE, CANDIDATE_FILES, CANDIDATE_CAPTURE_GLOBS),
        "evidence": entries(EVIDENCE, EVIDENCE_FILES),
        "measurement_inputs": entries(ROOT, MEASUREMENT_FILES),
        "frozen_read_only": entries(ROOT, FROZEN_FILES),
    }


def serialise(document: dict) -> bytes:
    return (json.dumps(document, indent=2, sort_keys=True) + "\n").encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    arguments = parser.parse_args()
    payload = serialise(build())
    if arguments.check:
        if not LEDGER.is_file():
            print(f"MISSING {LEDGER.relative_to(ROOT)}")
            return 1
        if LEDGER.read_bytes() != payload:
            print(f"MISMATCH {LEDGER.relative_to(ROOT)}")
            return 1
        print(f"MATCH {hashlib.sha256(payload).hexdigest()}")
        return 0
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_bytes(payload)
    document = build()
    count = sum(len(group) for group in document.values() if isinstance(group, dict))
    print(f"Wrote {LEDGER.relative_to(ROOT)} with {count} hashes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
