#!/usr/bin/env python3
"""Pin the frozen files, inputs, evidence scripts, receipts and crops for #401."""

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
INPUTS = [
    "godot_walk/evidence/2026-12-10-matched-source-fusion/provenance/sfm_cathedral_A.json",
    "godot_walk/evidence/2026-12-10-matched-source-fusion/provenance/bridge_cathedral_colmap.json",
    "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_unique_colmap.json",
    "godot_walk/evidence/2026-12-11-mesh-colmap-alignment/provenance/spec_scale_1.15.json",
    "godot_walk/evidence/2026-12-11-mesh-colmap-alignment/provenance/alignment.json",
]
SCRIPTS = [
    "gravity_geometry.py",
    "gravity_common.py",
    "cathedral_up.py",
    "cathedral_rescore.py",
    "curved_clip.py",
    "make_crops.py",
    "generate_pinned_hashes.py",
    "test_gravity_reference.py",
]
RECEIPTS = [
    "cathedral_up.json",
    "cathedral_rescore.json",
    "curved_clip.json",
]
RUNTIME = [
    "/mnt/sharedOs/backrooms-track-a-runtime/matched-source-fusion/derived/samples/A/export/vggt_geometry.npz",
    "/mnt/sharedOs/backrooms-track-a-runtime/matched-source-fusion/derived/measurement/A.json",
    "/mnt/sharedOs/backrooms-track-a-runtime/gravity-reference/beelitz84/work/sparse/0/cameras.bin",
    "/mnt/sharedOs/backrooms-track-a-runtime/gravity-reference/beelitz84/work/sparse/0/images.bin",
    "/mnt/sharedOs/backrooms-track-a-runtime/gravity-reference/beelitz84/work/sparse/0/points3D.bin",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def entry(path: Path) -> dict:
    return {"path": str(Path(path).relative_to(ROOT)), "sha256": sha256(path)}


def runtime_entry(path: str) -> dict:
    return {"path": path, "sha256": sha256(Path(path))}


def build() -> dict:
    return {
        "schema_version": 1,
        "issue": 401,
        "frozen": [entry(ROOT / path) for path in FROZEN],
        "inputs": [entry(ROOT / path) for path in INPUTS],
        "scripts": [entry(EVIDENCE / "scripts" / name) for name in SCRIPTS],
        "receipts": [entry(PROVENANCE / name) for name in RECEIPTS],
        "runtime": [runtime_entry(path) for path in RUNTIME],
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
