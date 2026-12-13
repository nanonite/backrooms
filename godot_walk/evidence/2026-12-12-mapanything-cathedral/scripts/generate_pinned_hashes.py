#!/usr/bin/env python3
"""Pin the frozen files, inputs, scripts, receipts and crops for #404."""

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
BASE_ROOM = Path(
    "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft"
)
BASE_ROOM_FILES = [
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
    "godot_walk/evidence/2026-12-11-scorer-controls/provenance/geometry_replacement.json",
    "godot_walk/evidence/2026-12-11-mesh-colmap-alignment/provenance/fit_loft.json",
]
SCRIPTS = [
    "ma_common.py",
    "run_mapanything.py",
    "score_surface.py",
    "fit_loft_ma.py",
    "freeview_filter.py",
    "gates.py",
    "generate_pinned_hashes.py",
    "test_mapanything_cathedral.py",
]
RECEIPTS = [
    "inference.json",
    "surface.json",
    "freeview.json",
    "fit_loft.json",
]
OPTIONAL_RECEIPTS = ["gates.json"]


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def entry(path: Path) -> dict:
    return {"path": str(Path(path).relative_to(ROOT)), "sha256": sha256(path)}


def build() -> dict:
    receipts = [entry(PROVENANCE / name) for name in RECEIPTS]
    for name in OPTIONAL_RECEIPTS:
        if (PROVENANCE / name).is_file():
            receipts.append(entry(PROVENANCE / name))
    return {
        "schema_version": 1,
        "issue": 404,
        "frozen": [entry(ROOT / path) for path in FROZEN],
        "base_room": [entry(ROOT / BASE_ROOM / path) for path in BASE_ROOM_FILES],
        "inputs": [entry(ROOT / path) for path in INPUTS],
        "scripts": [entry(EVIDENCE / "scripts" / name) for name in SCRIPTS],
        "receipts": receipts,
        "candidate_room": [
            entry(path)
            for path in sorted((EVIDENCE / "rooms/cathedral-ma").glob("*"))
            if path.is_file()
        ],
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
