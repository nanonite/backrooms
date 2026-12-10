#!/usr/bin/env python3
"""Write the pinned-hash receipt for the #394 evidence.

Records the frozen-file hashes (so the report can prove they are unchanged), the
consumed clip/frames, the base and fused sheets, the evidence scripts and the
runtime captures. Nothing here modifies a library room or catalog file.

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python generate_pinned_hashes.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture_common as common

FROZEN = (
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/scripts/player.gd",
    "godot_walk/project.godot",
    "godot_walk/scenes/player.tscn",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
)


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(arguments)
    common.ensure_runtime()
    scripts = sorted((common.EVIDENCE / "scripts").glob("*.py"))
    evidence_files = [
        path
        for path in sorted(common.EVIDENCE.rglob("*"))
        if path.is_file()
        and "captures" not in path.parts
        and "__pycache__" not in path.parts
        and path.name != "pinned_hashes.json"
    ]
    runtime_files = [
        common.DERIVED / "sheets/wall_fused_4608x512.png",
        common.DERIVED / "sheets/floor_fused_2048x448.png",
        common.DERIVED / "sheets/wall_fused_palette_4608x512.png",
        common.DERIVED / "sheets/floor_fused_palette_2048x448.png",
        common.DERIVED / "fields/g6_truth_512.png",
        common.DERIVED / "fields/g6_fused_512.png",
        common.DERIVED / "fields/g6_fused_palette_512.png",
    ]
    payload = {
        "schema_version": 1,
        "issue": 394,
        "consumed_inputs": {
            "clip": {
                "path": str(common.CLIP),
                "sha256": common.sha256_file(common.CLIP),
                "licence": "CC BY-SA 4.0",
            },
            "polyhaven_patch": {
                "path": str(common.POLYHAVEN / "red_sandstone_wall_diff_8k.jpg"),
                "sha256": common.sha256_file(
                    common.POLYHAVEN / "red_sandstone_wall_diff_8k.jpg"
                ),
                "licence": "CC0",
            },
            "base_room": common.BASE_ROOM.name,
            "base_wall_sheet": {
                "path": str(common.BASE_ROOM / "textures/wall_section_sheet.png"),
                "sha256": common.sha256_file(
                    common.BASE_ROOM / "textures/wall_section_sheet.png"
                ),
            },
            "base_floor_sheet": {
                "path": str(common.BASE_ROOM / "textures/floor_sheet.png"),
                "sha256": common.sha256_file(
                    common.BASE_ROOM / "textures/floor_sheet.png"
                ),
            },
        },
        "frozen_files_unchanged": {
            relative: common.sha256_file(common.ROOT / relative) for relative in FROZEN
        },
        "evidence_scripts": {
            str(path.relative_to(common.ROOT)): common.sha256_file(path)
            for path in scripts
        },
        "evidence_files": {
            str(path.relative_to(common.ROOT)): common.sha256_file(path)
            for path in evidence_files
        },
        "runtime_derivatives": {
            str(path): common.sha256_file(path)
            for path in runtime_files
            if path.exists()
        },
        "committed": True,
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "pinned_hashes.json", payload)
    print(f"WROTE pinned_hashes.json ({len(evidence_files)} evidence files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
