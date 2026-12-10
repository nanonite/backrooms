#!/usr/bin/env python3
"""Pin every #386 input and output by SHA-256.

The ledger has four groups: the authorized source assets read from the runtime
directory, the committed evidence artifacts, the seven new candidate rooms, and
the five frozen files that must remain byte-identical.  The evidence test reads
this file and checks the frozen group against the hashes it knows.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/resolution-ladder")
OUTPUT = EVIDENCE / "provenance/pinned_hashes.json"
CANDIDATES = EVIDENCE / "provenance/candidate_rooms.json"

FROZEN = [
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/scripts/player.gd",
    "godot_walk/project.godot",
    "godot_walk/scenes/player.tscn",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
]

RUNTIME_INPUTS = [
    "polyhaven/red_sandstone_wall_diff_8k.jpg",
    "polyhaven/concrete_layers_diff_8k.jpg",
    "peertube/slot-canyon-cathedral-gorge.mp4",
    "peertube/beelitz-hospital-drone.mp4",
    "peertube/PROVENANCE.json",
]

EVIDENCE_FILES = [
    "REPORT.md",
    "ladder_spec.json",
    "provenance/ladder_metrics.json",
    "provenance/pipeline_density.json",
    "provenance/video_ladder.json",
    "provenance/candidate_rooms.json",
    "provenance/render_runs.json",
    "provenance/captures.json",
    "crops/ladder_sandstone.jpg",
    "crops/ladder_concrete.jpg",
    "crops/captures_gt8k.jpg",
    "crops/captures_r1080.jpg",
    "crops/captures_r720.jpg",
    "crops/captures_r480.jpg",
    "crops/captures_r204.jpg",
    "crops/captures_r204-pixel.jpg",
    "crops/captures_r720-pixel.jpg",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)

    rooms = json.loads(CANDIDATES.read_text())["rooms"]
    candidate_files = []
    for room in rooms:
        room_dir = ROOT / room["room"]
        for path in sorted(room_dir.rglob("*")):
            if path.is_file():
                candidate_files.append(
                    {
                        "path": str(path.relative_to(ROOT)),
                        "sha256": sha256(path),
                    }
                )
    payload = {
        "schema_version": 1,
        "issue": 386,
        "runtime_inputs": [
            {"path": str(RUNTIME / name), "sha256": sha256(RUNTIME / name)}
            for name in RUNTIME_INPUTS
        ],
        "evidence": [
            {
                "path": str((EVIDENCE / name).relative_to(ROOT)),
                "sha256": sha256(EVIDENCE / name),
            }
            for name in EVIDENCE_FILES
        ],
        "candidate_rooms": candidate_files,
        "frozen": [{"path": name, "sha256": sha256(ROOT / name)} for name in FROZEN],
    }
    serialized = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if options.check:
        if not OUTPUT.exists() or OUTPUT.read_text() != serialized:
            print(f"DRIFT {OUTPUT.relative_to(ROOT)}")
            return 1
        print(f"MATCH {OUTPUT.relative_to(ROOT)}")
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(serialized)
    print(f"WROTE {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
