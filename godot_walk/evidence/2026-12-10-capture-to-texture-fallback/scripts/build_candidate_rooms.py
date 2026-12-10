#!/usr/bin/env python3
"""Materialise the two #394 candidate rooms for rendering.

The rooms are *not* committed: their wall and floor sheets are derived from a
CC BY-SA 4.0 clip, so the sheets and any room that embeds them stay in the
runtime directory. This script copies the committed ``slot-canyon-loft-v2``
files into the library tree, swaps in the fused runtime sheets, applies the
candidate-only side-split UV (left wall in the first half of the 4608 px sheet,
right wall in the second) and writes a manifest. ``--clean`` removes the rooms
again after the renders, leaving the working tree unchanged.

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python build_candidate_rooms.py
    /home/goya/anaconda3/envs/nerfstudio/bin/python build_candidate_rooms.py --clean
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture_common as common

COPY_FILES = ("ao_bake.json", "room.gd", "room.tscn", "shaders/open_sky.gdshader")
ROOM_IDS = (
    "slot-canyon-capture-fusion-v1",
    "slot-canyon-capture-fusion-palette-v1",
)


def sha256(path: Path) -> str:
    return common.sha256_file(path)


def patch_loft_uv(path: Path) -> None:
    text = path.read_text()
    old = """\t\t\tvar first_u := first_u_floor if floor_segment else first_u_wall
\t\t\tvar second_u := second_u_floor if floor_segment else second_u_wall"""
    new = """\t\t\tvar first_u := first_u_floor if floor_segment else first_u_wall
\t\t\tvar second_u := second_u_floor if floor_segment else second_u_wall
\t\t\t# #394 candidate-only side split. The base loft maps both walls onto
\t\t\t# the same u because it was authored for a repeatable swatch; unique
\t\t\t# two-sided projection needs the right wall in the second half.
\t\t\tif not floor_segment:
\t\t\t\tvar wall_side_offset := 0.0 if segment < 12 else 0.5
\t\t\t\tfirst_u = wall_side_offset + 0.5 * first_u
\t\t\t\tsecond_u = wall_side_offset + 0.5 * second_u"""
    if old not in text:
        raise RuntimeError("loft_mesh.gd UV block not found")
    path.write_text(text.replace(old, new))


def build_room(
    room_id: str, wall_sheet: Path, floor_sheet: Path, palette_applied: bool
) -> dict:
    destination = common.ROOM_ROOT / room_id
    if destination.exists():
        shutil.rmtree(destination)
    (destination / "textures").mkdir(parents=True)
    (destination / "shaders").mkdir(parents=True)
    for relative in COPY_FILES:
        source = common.BASE_ROOM / relative
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    shutil.copy2(common.BASE_ROOM / "loft_mesh.gd", destination / "loft_mesh.gd")
    for relative in ("room.gd", "room.tscn", "loft_mesh.gd"):
        path = destination / relative
        path.write_text(path.read_text().replace(common.BASE_ROOM.name, room_id))
    patch_loft_uv(destination / "loft_mesh.gd")
    shutil.copy2(wall_sheet, destination / "textures/wall_section_sheet.png")
    shutil.copy2(floor_sheet, destination / "textures/floor_sheet.png")

    spec = json.loads((common.BASE_ROOM / "geometry_spec.json").read_text())
    spec["candidate_id"] = room_id
    spec["issue"] = 394
    spec["variant_of"] = common.BASE_ROOM.name
    spec["derived_from"]["capture_to_texture"] = (
        "evidence/2026-12-10-capture-to-texture-fallback"
    )
    spec["derived_from"]["fused_from_clip"] = str(common.CLIP)
    spec["derived_from"]["fused_sheet_licence"] = (
        "CC BY-SA 4.0 derivative; runtime-only, not committed"
    )
    uv = spec["loft"]["uv"]
    uv["wall_sheet_px"] = [4608, 512]
    uv["wall_sheet_px_per_metre"] = 108.77
    uv["wall_uv_side_split"] = {
        "left": [0.0, 0.5],
        "right": [0.5, 1.0],
        "note": (
            "candidate-only: the base sheets share u between both walls because "
            "they were authored for a repeatable swatch; this candidate gives "
            "each side its own half so projection can store unique texture"
        ),
    }
    uv["uv_mode"] = "u = path arc length per side; v = height / 4.8 m"
    uv["swatch_manifest_path"] = (
        f"godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/"
        f"{room_id}/textures/capture_fusion_manifest.json"
    )
    uv["swatch_manifest_sha256"] = ""
    spec["capture_fusion"] = {
        "geometry_unchanged": True,
        "collision_unchanged": True,
        "ao_bake_unchanged": True,
        "uv_changed": "side split only",
        "wall_sheet": str(wall_sheet),
        "wall_sheet_sha256": sha256(wall_sheet),
        "floor_sheet": str(floor_sheet),
        "floor_sheet_sha256": sha256(floor_sheet),
        "palette_applied": palette_applied,
        "registration_accepted": False,
        "scale_calibrated": False,
        "operator_approved": False,
    }
    (destination / "geometry_spec.json").write_text(
        json.dumps(spec, indent=2, sort_keys=True) + "\n"
    )
    manifest = {
        "schema_version": 1,
        "issue": 394,
        "purpose": "multi-frame capture projection candidate",
        "base_room": common.BASE_ROOM.name,
        "clip": str(common.CLIP),
        "clip_licence": "CC BY-SA 4.0",
        "wall_sheet": {
            "runtime_path": str(wall_sheet),
            "sha256": sha256(wall_sheet),
            "px": [4608, 512],
            "palette_applied": palette_applied,
        },
        "floor_sheet": {
            "runtime_path": str(floor_sheet),
            "sha256": sha256(floor_sheet),
            "px": [2048, 448],
            "palette_applied": palette_applied,
        },
        "licence_note": (
            "the sheets are derivatives of a CC BY-SA 4.0 clip and are not "
            "committed; this room exists only for the evidence renders"
        ),
        "geometry_unchanged": True,
        "catalog_changed": False,
        "operator_approved": False,
    }
    manifest_path = destination / "textures/capture_fusion_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    spec = json.loads((destination / "geometry_spec.json").read_text())
    spec["loft"]["uv"]["swatch_manifest_sha256"] = sha256(manifest_path)
    (destination / "geometry_spec.json").write_text(
        json.dumps(spec, indent=2, sort_keys=True) + "\n"
    )
    return {
        "room": room_id,
        "directory": str(destination.relative_to(common.ROOT)),
        "scene": f"res://source_library/sources/video-22909eb734e4d8e2/rooms/{room_id}/room.tscn",
        "spec": f"godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/{room_id}/geometry_spec.json",
        "wall_sheet_sha256": sha256(wall_sheet),
        "floor_sheet_sha256": sha256(floor_sheet),
        "manifest_sha256": sha256(manifest_path),
        "spec_sha256": sha256(destination / "geometry_spec.json"),
        "loft_mesh_sha256": sha256(destination / "loft_mesh.gd"),
        "committed": False,
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clean", action="store_true")
    options = parser.parse_args(arguments)
    if options.clean:
        for room_id in ROOM_IDS:
            destination = common.ROOM_ROOT / room_id
            if destination.exists():
                shutil.rmtree(destination)
                print(f"REMOVED {destination.relative_to(common.ROOT)}")
        return 0
    common.ensure_runtime()
    wall = common.DERIVED / "sheets/wall_fused_4608x512.png"
    floor = common.DERIVED / "sheets/floor_fused_2048x448.png"
    wall_palette = common.DERIVED / "sheets/wall_fused_palette_4608x512.png"
    floor_palette = common.DERIVED / "sheets/floor_fused_palette_2048x448.png"
    for path in (wall, floor, wall_palette, floor_palette):
        if not path.exists():
            raise FileNotFoundError(path)
    records = [
        build_room(ROOM_IDS[0], wall, floor, palette_applied=False),
        build_room(ROOM_IDS[1], wall_palette, floor_palette, palette_applied=True),
    ]
    payload = {
        "schema_version": 1,
        "issue": 394,
        "base_room": str(common.BASE_ROOM.relative_to(common.ROOT)),
        "rooms": records,
        "committed": False,
        "note": "CC BY-SA derivative sheets; rooms are runtime-only and removed after rendering",
    }
    common.write_json(common.PROVENANCE / "candidate_rooms.json", payload)
    print("BUILT " + ", ".join(record["room"] for record in records))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
