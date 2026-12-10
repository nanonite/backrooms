#!/usr/bin/env python3
"""Create NEW candidate rooms that carry one resolution-ladder arm each.

The geometry, collision, AO bake, matched poses and spec fields that describe the
loft are copied byte-for-byte from ``slot-canyon-loft-v2``.  The only changes
are:

* the wall sheet, replaced by one recovered 512x512 arm (tiled by the UV period);
* ``loft.uv.u_repeat_period_m``, set so one 512 px tile covers 4.7066 m and the
  108.8 px/m sheet density is preserved across the 21.18 m run;
* the candidate id, room script path and provenance block.

No existing room, catalog entry, layout flag or frozen file is touched.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder"
SOURCE_ROOM = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-v2"
)
ROOM_ROOT = SOURCE_ROOM.parent
DERIVED = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/resolution-ladder/derived/sheets"
)
BUILD_RECEIPT = EVIDENCE / "provenance/candidate_rooms.json"

#: 21.1795 m / 4.5 tiles = 4.7066 m per 512 px tile, i.e. 108.8 px/m.
U_PERIOD_M = 4.7066
TILE_COUNT = 4.5

ARMS = [
    ("gt8k", "sandstone_gt8k.png", None, "ground truth 8K downsample"),
    ("r1080", "sandstone_1080_lanczos.png", 1080, "lanczos"),
    ("r720", "sandstone_720_lanczos.png", 720, "lanczos"),
    ("r480", "sandstone_480_lanczos.png", 480, "lanczos"),
    ("r204", "sandstone_204_lanczos.png", 204, "lanczos"),
    ("r204-pixel", "sandstone_204_procedural.png", 204, "procedural"),
    ("r720-pixel", "sandstone_720_procedural.png", 720, "procedural"),
]

COPY_FILES = [
    "ao_bake.json",
    "loft_mesh.gd",
    "room.gd",
    "room.tscn",
    "shaders/open_sky.gdshader",
]
COPY_TEXTURES = ["floor_sheet.png"]


def sha256(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def room_id(arm: str) -> str:
    return f"slot-canyon-resladder-{arm}"


def copy_room(arm: str) -> Path:
    destination = ROOM_ROOT / room_id(arm)
    if destination.exists():
        shutil.rmtree(destination)
    (destination / "textures").mkdir(parents=True)
    (destination / "shaders").mkdir(parents=True)
    for relative in COPY_FILES:
        source = SOURCE_ROOM / relative
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    for relative in COPY_TEXTURES:
        shutil.copy2(
            SOURCE_ROOM / "textures" / relative, destination / "textures" / relative
        )
    return destination


def rewrite_room_id(destination: Path) -> None:
    old = SOURCE_ROOM.name
    new = destination.name
    for relative in ("room.gd", "room.tscn"):
        path = destination / relative
        path.write_text(path.read_text().replace(old, new))


def spec_block(arm: str, source_sheet: Path, rung: int | None, recovery: str) -> dict:
    return {
        "issue": 386,
        "arm": arm,
        "rung_px": rung,
        "recovery": recovery,
        "source_sheet": str(source_sheet),
        "source_sheet_sha256": sha256(source_sheet),
        "sheet_px": [512, 512],
        "sheet_density_px_per_m": 106.667,
        "u_repeat_period_m": U_PERIOD_M,
        "tile_count_across_wall_run": TILE_COUNT,
        "no_model_weights": True,
        "note": (
            "the wall sheet is one ladder arm tiled 4.5x across the 21.18 m run; "
            "geometry, collision, AO bake and matched poses are the base room's"
        ),
    }


def write_spec(destination: Path, block: dict) -> None:
    base = json.loads((SOURCE_ROOM / "geometry_spec.json").read_text())
    base["candidate_id"] = destination.name
    base["resolution_ladder"] = block
    uv = base["loft"]["uv"]
    uv["u_repeat_period_m"] = U_PERIOD_M
    uv["wall_cell_world_m"] = U_PERIOD_M
    uv["wall_source_px_per_metre"] = 108.78
    uv["wall_sheet_px_per_metre"] = 108.78
    uv["wall_variants"] = 9
    uv["mode"] = (
        "u = path arc length with the 512 px ladder sheet repeating every "
        "4.7066 m (4.5 tiles over the 21.18 m run); v = ring cross-section"
    )
    uv["note"] = (
        "the #385 stretch diagnosis is unchanged; this candidate replaces the "
        "wall sheet with a controlled resolution-ladder arm and preserves the "
        "108.8 px/m sheet density by repeating the 512 px sheet 4.5 times"
    )
    uv["swatch_manifest_path"] = (
        f"godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/"
        f"{destination.name}/textures/resolution_ladder_manifest.json"
    )
    uv["swatch_manifest_sha256"] = ""
    base["summary"]["wall_uv_period_m"] = U_PERIOD_M
    base["derived_from"]["resolution_ladder_base_room"] = SOURCE_ROOM.name
    base["derived_from"]["resolution_ladder"] = "evidence/2026-12-10-resolution-ladder"
    (destination / "geometry_spec.json").write_text(
        json.dumps(base, indent=2, sort_keys=True) + "\n"
    )


def write_manifest(destination: Path, block: dict) -> Path:
    manifest = {
        "schema_version": 1,
        "issue": 386,
        "purpose": "one resolution-ladder arm as a new candidate wall sheet",
        "base_room": str(SOURCE_ROOM.relative_to(ROOT)),
        "arm": block,
        "geometry_unchanged": True,
        "catalog_changed": False,
        "operator_approved": False,
    }
    path = destination / "textures" / "resolution_ladder_manifest.json"
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return path


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)

    records = []
    for arm, sheet_name, rung, recovery in ARMS:
        source_sheet = DERIVED / sheet_name
        if not source_sheet.exists():
            print(f"MISSING runtime sheet {source_sheet}")
            return 1
        destination = copy_room(arm)
        rewrite_room_id(destination)
        block = spec_block(arm, source_sheet, rung, recovery)
        write_spec(destination, block)
        manifest = write_manifest(destination, block)
        shutil.copy2(source_sheet, destination / "textures" / "wall_section_sheet.png")
        spec_path = destination / "geometry_spec.json"
        # The manifest hash is only known after the file exists; patch the UV block.
        spec = json.loads(spec_path.read_text())
        spec["loft"]["uv"]["swatch_manifest_sha256"] = sha256(manifest)
        spec_path.write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n")
        records.append(
            {
                "room": str(destination.relative_to(ROOT)),
                "arm": arm,
                "rung_px": rung,
                "recovery": recovery,
                "sheet_path": str(
                    (destination / "textures" / "wall_section_sheet.png").relative_to(
                        ROOT
                    )
                ),
                "sheet_sha256": sha256(
                    destination / "textures" / "wall_section_sheet.png"
                ),
                "spec_sha256": sha256(spec_path),
                "manifest_sha256": sha256(manifest),
                "scene": str((destination / "room.tscn").relative_to(ROOT)),
            }
        )

    payload = (
        json.dumps(
            {
                "schema_version": 1,
                "issue": 386,
                "base_room": str(SOURCE_ROOM.relative_to(ROOT)),
                "u_repeat_period_m": U_PERIOD_M,
                "tile_count": TILE_COUNT,
                "rooms": records,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    if options.check:
        if not BUILD_RECEIPT.exists() or BUILD_RECEIPT.read_text() != payload:
            print(f"DRIFT {BUILD_RECEIPT.relative_to(ROOT)}")
            return 1
        print(f"MATCH {BUILD_RECEIPT.relative_to(ROOT)}")
        return 0
    BUILD_RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    BUILD_RECEIPT.write_text(payload)
    print(f"WROTE {BUILD_RECEIPT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
