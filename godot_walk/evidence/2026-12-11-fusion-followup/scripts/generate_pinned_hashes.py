#!/usr/bin/env python3
"""Pin the frozen files, the #396 candidate, this run's evidence and sheets."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[1]
ROOT = EVIDENCE.parents[2]
PROVENANCE = EVIDENCE / "provenance"
OUTPUT = PROVENANCE / "pinned_hashes.json"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/fusion-followup/derived")

FROZEN = [
    "godot_walk/project.godot",
    "godot_walk/scripts/player.gd",
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
]

CANDIDATE_ROOM = Path(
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

EVIDENCE_FILES = [
    "scripts/fusion_match.py",
    "scripts/select_atlas_resolution.py",
    "scripts/project_fuse_density_matched.py",
    "scripts/leave_one_out_overlap_g7.py",
    "scripts/geometry_vs_points.py",
    "scripts/palette_g8_followup.py",
    "scripts/compare_captures.py",
    "scripts/oracle_ceiling_ladder.py",
    "scripts/generate_pinned_hashes.py",
    "scripts/test_fusion_followup.py",
    "provenance/atlas_resolution.json",
    "provenance/projection_density_matched.json",
    "provenance/geometry_vs_points.json",
    "provenance/leave_one_out_overlap_g7.json",
    "provenance/oracle_ceiling_ladder.json",
    "provenance/palette_followup.json",
    "provenance/capture_comparison.json",
]

INPUT_ASSETS = [
    "godot_walk/evidence/2026-12-10-matched-source-fusion/provenance/sfm_cathedral_A.json",
    "godot_walk/evidence/2026-12-10-matched-source-fusion/provenance/bridge_cathedral_colmap.json",
    "godot_walk/evidence/2026-12-10-matched-source-fusion/provenance/projection_cathedral_colmap.json",
    "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_unique_colmap.json",
]


def runtime_sheets() -> list[Path]:
    receipt = PROVENANCE / "projection_density_matched.json"
    if not receipt.exists():
        return []
    document = json.loads(receipt.read_text())
    return [
        Path(document["wall"]["sheet_path"]),
        Path(document["floor"]["sheet_path"]),
    ]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def entry(path: Path) -> dict:
    return {"path": str(path.relative_to(ROOT)), "sha256": sha256(path)}


def build() -> dict:
    frozen = [entry(ROOT / path) for path in FROZEN]
    candidate = [entry(ROOT / CANDIDATE_ROOM / path) for path in CANDIDATE_FILES]
    evidence = [
        entry(EVIDENCE / path) for path in EVIDENCE_FILES if (EVIDENCE / path).is_file()
    ]
    inputs = [entry(ROOT / path) for path in INPUT_ASSETS]
    runtime = [
        {"path": str(path), "sha256": sha256(path)}
        for path in runtime_sheets()
        if path.is_file()
    ]
    crops = [
        {
            "path": str(path.relative_to(EVIDENCE)),
            "sha256": sha256(path),
            "bytes": path.stat().st_size,
        }
        for path in sorted((EVIDENCE / "crops").glob("*.jpg"))
    ]
    return {
        "schema_version": 1,
        "issue": 397,
        "frozen": frozen,
        "candidate": candidate,
        "input_assets": inputs,
        "evidence": evidence,
        "runtime_derivative_sheets": runtime,
        "crops": crops,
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
