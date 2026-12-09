#!/usr/bin/env python3
"""Pin the #385 candidate, evidence, source and frozen hashes.

Writes ``provenance/pinned_hashes.json``.  ``--check`` fails when any pinned
file changed.  Frozen files (catalog, player, project and material language)
must keep their accepted hashes; the candidate must stay out of the catalog.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SOURCE_SLUG = "video-22909eb734e4d8e2"
ROOM = (
    ROOT
    / "godot_walk/source_library/sources"
    / SOURCE_SLUG
    / "rooms/slot-canyon-loft-v2"
)
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-09-canyon-fix-v2"
OUTPUT = EVIDENCE / "provenance/pinned_hashes.json"

CANDIDATE = [
    "geometry_spec.json",
    "ao_bake.json",
    "loft_mesh.gd",
    "room.gd",
    "room.tscn",
    "test_room.gd",
    "shaders/open_sky.gdshader",
    "textures/wall_section_sheet.png",
    "textures/floor_sheet.png",
    "textures/swatch_atlas_manifest.json",
    "captures/capture_manifest.json",
    "captures/spawn_up_corridor.png",
    "captures/walk_01_forward.png",
    "captures/west_wall_strata.png",
    "captures/open_sky_slot.png",
    "captures/bend_exit.png",
    "captures/walk_00_entry.png",
    "captures/walk_01_mid.png",
    "captures/walk_02_turn.png",
    "captures/walk_03_exit.png",
]

EVIDENCE_FILES = [
    "fixture/diagnose_wedge.gd",
    "fixture/v2_capture.gd",
    "fixture/dump_bake_geometry.gd",
    "scripts/build_fix_sheets.py",
    "scripts/generate_loft_v2_spec.py",
    "scripts/bake_vertex_ao.py",
    "scripts/capture_comparison.py",
    "scripts/render_before_after.py",
    "scripts/verify_candidate.py",
    "scripts/generate_pinned_hashes.py",
    "scripts/test_verify_candidate.py",
    "provenance/bake_geometry.json",
    "provenance/capture_comparison.json",
    "provenance/render_runs.json",
]

SOURCES = [
    f"godot_walk/source_library/sources/{SOURCE_SLUG}/rooms/slot-canyon-courtyard-v1/textures/wall_strata_dark.png",
    f"godot_walk/source_library/sources/{SOURCE_SLUG}/rooms/slot-canyon-courtyard-v1/textures/wall_strata_warm.png",
    f"godot_walk/source_library/sources/{SOURCE_SLUG}/rooms/slot-canyon-courtyard-v1/textures/sandy_floor.png",
    f"godot_walk/source_library/sources/{SOURCE_SLUG}/hunyuan/attempt-001/panorama/panorama.png",
    f"godot_walk/source_library/sources/{SOURCE_SLUG}/rooms/slot-canyon-vertex-ao-v1/geometry_spec.json",
    f"godot_walk/source_library/sources/{SOURCE_SLUG}/rooms/slot-canyon-vertex-ao-v1/ao_bake.json",
    "godot_walk/evidence/2026-12-09-vggt-measure-openworld/measurement/A.json",
    "godot_walk/evidence/2026-12-09-vggt-measure-openworld/measurement/A.json",
]

FROZEN = [
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/scripts/player.gd",
    "godot_walk/project.godot",
    "godot_walk/scenes/player.tscn",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
]

FROZEN_EXPECTED = {
    "godot_walk/room_catalog/catalog.json": "fffa4e49157e0364986aa5551de338b67777be8167ab9528f55dcc07cbc45a3a",
    "godot_walk/scripts/player.gd": "67746b987e8db645bb72bebd915d0ea263167c12d2e9fcb020ab72b07ab18c23",
    "godot_walk/project.godot": "a84e5567df657859d4265f2f36a9f2a18d2fe69ebf39f05b36bb95eadf59ccf7",
    "godot_walk/scenes/player.tscn": "2fc7064e58713029897facd54812886154f6661d8e4ba14c5f7a3d99bda5dbea",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md": "0e479479da8069ecbce0a56914517e43fbfa6ae564b173c76aba6390587fcc86",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def relative(path: Path) -> str:
    return str(path.relative_to(ROOT))


def pin(paths: list[Path]) -> dict:
    return {relative(path): sha256(path) for path in sorted(set(paths))}


def build() -> dict:
    candidate = pin([ROOM / name for name in CANDIDATE])
    evidence = pin([EVIDENCE / name for name in EVIDENCE_FILES])
    sources = pin([ROOT / name for name in SOURCES])
    frozen = pin([ROOT / name for name in FROZEN])
    for name, expected in FROZEN_EXPECTED.items():
        if frozen.get(name) != expected:
            raise SystemExit(f"frozen file changed: {name}")
    catalog = json.loads((ROOT / FROZEN[0]).read_text())
    blob = json.dumps(catalog)
    if "slot-canyon-loft-v2" in blob:
        raise SystemExit("candidate is registered in the catalog")
    if (
        not json.loads(ROOM.joinpath("geometry_spec.json").read_text()).get("issue")
        == 385
    ):
        raise SystemExit("candidate spec issue is not 385")
    return {
        "issue": 385,
        "schema_version": 1,
        "candidate_id": "slot-canyon-loft-v2",
        "catalog_contains_candidate": False,
        "registration_accepted": False,
        "scale_calibrated": False,
        "operator_approved": False,
        "frozen": frozen,
        "source": sources,
        "candidate": candidate,
        "evidence": evidence,
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)
    receipt = build()
    text = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    data = text.encode()
    if options.check:
        if not OUTPUT.exists() or OUTPUT.read_bytes() != data:
            print("MISMATCH")
            return 1
        print(f"MATCH {hashlib.sha256(data).hexdigest()[:16]}…")
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(data)
    print(
        f"WROTE {hashlib.sha256(data).hexdigest()[:16]}… "
        f"candidate={len(receipt['candidate'])} evidence={len(receipt['evidence'])} "
        f"source={len(receipt['source'])} frozen={len(receipt['frozen'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
