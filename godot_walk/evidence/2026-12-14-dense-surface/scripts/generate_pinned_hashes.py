#!/usr/bin/env python3
"""Pin frozen files, inputs, scripts and receipts for the #407 study."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[1]
ROOT = EVIDENCE.parents[2]
PROVENANCE = EVIDENCE / "provenance"
OUTPUT = PROVENANCE / "pinned_hashes.json"
POINT_MAPS = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/mapanything/"
    "runs/cathedral_sample_a/point_maps.npz"
)

FROZEN = [
    "godot_walk/project.godot",
    "godot_walk/scripts/player.gd",
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
]
INPUTS = [
    "godot_walk/evidence/2026-12-10-matched-source-fusion/provenance/sfm_cathedral_A.json",
    "godot_walk/evidence/2026-12-10-matched-source-fusion/provenance/bridge_cathedral_colmap.json",
    "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_unique_colmap.json",
    "godot_walk/evidence/2026-12-11-scorer-controls/provenance/geometry_replacement.json",
    "godot_walk/evidence/2026-12-11-scorer-controls/provenance/plane_controls.json",
    "godot_walk/evidence/2026-12-11-gravity-reference/provenance/cathedral_up.json",
    "godot_walk/evidence/2026-12-12-mapanything-cathedral/provenance/surface.json",
]
SCRIPTS = [
    "dense_common.py",
    "dense_scoring.py",
    "stage0_controls.py",
    "stage0_frame.py",
    "stage1_mesh.py",
    "stage1_support.py",
    "stage1_tsdf.py",
    "run_stage1.py",
    "run_precheck.py",
    "generate_pinned_hashes.py",
    "test_dense_surface.py",
]
RECEIPTS = [
    "resource_precheck.json",
    "stage0_controls.json",
    "stage0_frame.json",
    "stage1.json",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def entry(path: Path) -> dict:
    resolved = Path(path).resolve()
    try:
        name = str(resolved.relative_to(ROOT))
    except ValueError:
        name = str(resolved)
    return {"path": name, "sha256": sha256(resolved)}


def build() -> dict:
    receipts = [
        entry(PROVENANCE / name) for name in RECEIPTS if (PROVENANCE / name).is_file()
    ]
    return {
        "schema_version": 1,
        "issue": 407,
        "frozen": [entry(ROOT / path) for path in FROZEN],
        "inputs": [entry(ROOT / path) for path in INPUTS],
        "point_maps": entry(POINT_MAPS) if POINT_MAPS.is_file() else None,
        "scripts": [entry(EVIDENCE / "scripts" / name) for name in SCRIPTS],
        "receipts": receipts,
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)
    payload = build()
    if options.check:
        if not OUTPUT.is_file():
            print("PINNED_HASHES_MISSING")
            return 1
        existing = json.loads(OUTPUT.read_text(encoding="utf-8"))
        if existing != payload:
            print("PINNED_HASHES_MISMATCH")
            return 1
        print("PINNED_HASHES_OK")
        return 0
    OUTPUT.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"PINNED_HASHES_WRITTEN {len(payload['receipts'])} receipts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
