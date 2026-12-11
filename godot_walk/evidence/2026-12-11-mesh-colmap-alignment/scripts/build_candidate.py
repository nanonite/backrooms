#!/usr/bin/env python3
"""Build the #398 walkable candidate room from the widest G4-passing arm.

The candidate is the uniform-width arm: both walls scaled by 1.15 about the
#396 path, which keeps the measured waist/upper ratio, stays inside the 80 deg
wall-dihedral bound and raises the G7 oracle by 12 %.  It is a *new* candidate
directory: the #396 room, the generator, the UV layout, the catalog and every
frozen file are untouched.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python build_candidate.py
"""

from __future__ import annotations

from pathlib import Path

import alignment_common as common

SOURCE_ROOM = common.MATCHED_SOURCE / "rooms/cathedral-loft"
TARGET_ROOM = common.EVIDENCE / "rooms/cathedral-aligned"
SCALE = 1.15
CANDIDATE_ID = "slot-canyon-cathedral-loft-v1-aligned-115"


def aligned_spec() -> dict:
    spec = common.read_json(common.PROVENANCE / f"spec_scale_{SCALE:.2f}.json")
    spec["candidate_id"] = CANDIDATE_ID
    spec["issue"] = 398
    spec["status"] = (
        "experimental candidate; wall registration improved 12 % on the G7 "
        "oracle, target missed"
    )
    spec["registration_accepted"] = False
    spec["scale_calibrated"] = False
    spec["operator_approved"] = False
    spec["generation"]["hand_adjustments"].append(
        {
            "change": "both wall widths scaled by 1.15 about the measured path",
            "reason": (
                "#398: a single uniform widening is the widest arm that keeps "
                "the G4 wall dihedral under 80 deg (78.9 deg) and raises the "
                "G7 oracle from 0.0708 to 0.0792. The per-station fits raise it "
                "further (0.087-0.094) but break the dihedral bound and are "
                "rejected."
            ),
        }
    )
    return spec


def patch_room(source: Path, target: Path, spec_path: str) -> None:
    text = source.read_text()
    text = text.replace(
        "# #396 matched-source fusion candidate:",
        "# #398 aligned Cathedral candidate:",
    )
    text = text.replace(
        'const DEFAULT_SPEC := "res://evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_swatch.json"',
        f'const DEFAULT_SPEC := "{spec_path}"',
    )
    text = text.replace(
        'set_meta("room_id", "slot_canyon_cathedral_loft_v1")',
        f'set_meta("room_id", "{CANDIDATE_ID}")',
    )
    text = text.replace(
        'set_meta("candidate_status", "candidate_pending_review")',
        'set_meta("candidate_status", "experimental_pending_review")',
    )
    target.write_text(text)


def patch_test(source: Path, target: Path, scene: str, spec_path: str) -> None:
    text = source.read_text()
    text = text.replace(
        'const SCENE := "res://evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/room.tscn"',
        f'const SCENE := "{scene}"',
    )
    text = text.replace(
        'const SPEC := "res://evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_unique_colmap.json"',
        f'const SPEC := "{spec_path}"',
    )
    text = text.replace(
        "the #396 Cathedral candidate", "the #398 aligned Cathedral candidate"
    )
    target.write_text(text)


def main() -> int:
    TARGET_ROOM.mkdir(parents=True, exist_ok=True)
    spec_path = "res://evidence/2026-12-11-mesh-colmap-alignment/rooms/cathedral-aligned/geometry_spec_aligned.json"
    scene_path = "res://evidence/2026-12-11-mesh-colmap-alignment/rooms/cathedral-aligned/room.tscn"
    common.write_json(TARGET_ROOM / "geometry_spec_aligned.json", aligned_spec())
    for name in ("loft_mesh.gd",):
        (TARGET_ROOM / name).write_text((SOURCE_ROOM / name).read_text())
    patch_room(SOURCE_ROOM / "room.gd", TARGET_ROOM / "room.gd", spec_path)
    patch_test(
        SOURCE_ROOM / "test_room.gd",
        TARGET_ROOM / "test_room.gd",
        scene_path,
        spec_path,
    )
    (TARGET_ROOM / "room.tscn").write_text(
        "[gd_scene load_steps=2 format=3]\n\n"
        f'[ext_resource type="Script" path="{scene_path.replace("room.tscn", "room.gd")}" id="1_room"]\n\n'
        '[node name="CathedralLoftAligned" type="Node3D"]\n'
        'script = ExtResource("1_room")\n'
    )
    print(f"CANDIDATE_ROOM {TARGET_ROOM} spec={spec_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
