#!/usr/bin/env python3
"""Create the three NEW #393 candidate rooms from the #385 canyon room.

Each room is a copy of ``slot-canyon-loft-v2`` (the base swatch arm) with only
its textures, its provenance block and its own spec hash changed:

* ``slot-canyon-sparse-marks-v1``  - arm C, sparse connected strata clusters;
* ``slot-canyon-sparse-palette-v1``- arm C plus a 16-entry per-surface palette;
* ``slot-canyon-sparse-rgb555-v1`` - arm C plus an RGB555 framebuffer pass.

The geometry, UVs, collision, vertex-AO contents and matched poses are the base
room's.  No library room, catalog entry, layout flag or frozen file is touched.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-sparse-marks"
PIPELINE = ROOT / "scripts/splat_pipeline"

sys.path.insert(0, str(PIPELINE))


CANYON = ROOT / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
BASE_ROOM = CANYON / "slot-canyon-loft-v2"
GRAIN_ROOM = CANYON / "slot-canyon-pixel-v1"
RECEIPT = EVIDENCE / "provenance/candidate_rooms.json"
SHEET_RECEIPT = EVIDENCE / "provenance/sparse_sheets.json"
SHEETS = EVIDENCE / "sheets"

ARMS = [
    {
        "slug": "slot-canyon-sparse-marks-v1",
        "arm": "C",
        "label": "sparse connected band-aligned strata clusters",
        "sheet": "wall_section_sheet.png",
    },
    {
        "slug": "slot-canyon-sparse-marks-half-v1",
        "arm": "C-half",
        "label": "sparse marks at half of the #387 mean absolute detail budget",
        "sheet": "wall_section_sheet_half.png",
    },
    {
        "slug": "slot-canyon-sparse-palette-v1",
        "arm": "C+palette16",
        "label": "arm C plus a 16-entry per-surface palette",
        "sheet": "wall_section_sheet_palette16.png",
    },
    {
        "slug": "slot-canyon-sparse-rgb555-v1",
        "arm": "C+rgb555",
        "label": "arm C plus an RGB555 framebuffer approximation",
        "sheet": "wall_section_sheet_rgb555.png",
    },
]

COPY_FILES = [
    "loft_mesh.gd",
    "room.gd",
    "room.tscn",
    "test_room.gd",
    "shaders/open_sky.gdshader",
]


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def load(path: Path) -> dict:
    return json.loads(path.read_text())


def rewrite_room_id(text: str, slug: str) -> str:
    text = text.replace(BASE_ROOM.name, slug)
    return text.replace(
        "SLOT_CANYON_LOFT_V2_TESTS_PASSED",
        slug.replace("-", "_").upper() + "_TESTS_PASSED",
    )


def arm_source(arm: dict, receipt: dict) -> dict:
    """The sheet record that carries this arm's mark statistics."""
    record = receipt["sheets"][arm["sheet"]]
    if "detail_budget" in record:
        return record
    return receipt["sheets"]["wall_section_sheet.png"]


def manifest_text(arm: dict, receipt: dict) -> str:
    sheet_record = receipt["sheets"][arm["sheet"]]
    source = arm_source(arm, receipt)
    manifest = {
        "schema_version": 1,
        "issue": 393,
        "purpose": arm["label"],
        "arm": arm["arm"],
        "generator": "scripts/splat_pipeline/sparse_marks.py",
        "generator_sha256": sha256_file(PIPELINE / "sparse_marks.py"),
        "spec": str((EVIDENCE / "sparse_marks_spec.json").relative_to(ROOT)),
        "spec_sha256": sha256_file(EVIDENCE / "sparse_marks_spec.json"),
        "base_room": str(BASE_ROOM.relative_to(ROOT)),
        "grain_arm_room": str(GRAIN_ROOM.relative_to(ROOT)),
        "sheet": "wall_section_sheet.png",
        "source_sheet": arm["sheet"],
        "sheet_sha256": sheet_record["sha256"],
        "sheet_pixel_sha256": sheet_record["pixel_sha256"],
        "floor_sheet_sha256": receipt["floor_sheet"]["sha256"],
        "floor_role": receipt["floor_sheet"]["role"],
        "detail_budget": source["detail_budget"],
        "config": source["config"],
        "density": source["density"],
        "detail_stats": source["stats"],
        "mean_abs_rgb_diff_255": sheet_record["mean_abs_rgb_diff_255"],
        "near_black_pixels": sheet_record["near_black_pixels"],
        "smoothing": "none; nearest sampling, composite left continuous",
        "compositor": receipt["compositor"],
        "geometry_unchanged": True,
        "uv_unchanged": True,
        "no_new_source_frames": True,
        "no_model_run": True,
        "registration_accepted": False,
        "scale_calibrated": False,
        "operator_approved": False,
    }
    return json.dumps(manifest, indent=2, sort_keys=True) + "\n"


def spec_text(arm: dict, manifest_digest: str, receipt: dict) -> str:
    spec = load(BASE_ROOM / "geometry_spec.json")
    spec["candidate_id"] = arm["slug"]
    spec["sparse_marks"] = {
        "issue": 393,
        "arm": arm["arm"],
        "label": arm["label"],
        "base_room": BASE_ROOM.name,
        "grain_arm_room": GRAIN_ROOM.name,
        "generator": "scripts/splat_pipeline/sparse_marks.py",
        "generator_sha256": sha256_file(PIPELINE / "sparse_marks.py"),
        "manifest_path": (
            f"godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/"
            f"{arm['slug']}/textures/sparse_marks_manifest.json"
        ),
        "compositor": receipt["compositor"],
        "detail_budget": arm_source(arm, receipt)["detail_budget"],
        "geometry_unchanged": True,
        "uv_unchanged": True,
        "no_new_source_frames": True,
        "no_frozen_file_edited": True,
        "registration_accepted": False,
        "scale_calibrated": False,
        "operator_approved": False,
    }
    uv = spec["loft"]["uv"]
    uv["swatch_manifest_path"] = spec["sparse_marks"]["manifest_path"]
    uv["swatch_manifest_sha256"] = manifest_digest
    spec["derived_from"]["sparse_marks_base_room"] = BASE_ROOM.name
    spec["derived_from"]["sparse_marks_evidence"] = "evidence/2026-12-10-sparse-marks"
    return json.dumps(spec, indent=2, sort_keys=True) + "\n"


def bake_text(spec_digest: str) -> str:
    bake = load(BASE_ROOM / "ao_bake.json")
    base_digest = sha256_file(BASE_ROOM / "ao_bake.json")
    bake["candidate"] = "slot-canyon-sparse-marks-v1"
    bake["geometry_spec_sha256"] = spec_digest
    bake["base_bake_sha256"] = base_digest
    bake["reissue_note"] = (
        "vertex records, geometry hash and statistics are byte-identical to the "
        "#385 bake; only the receipt's geometry_spec_sha256 is reissued"
    )
    return json.dumps(bake, indent=2, sort_keys=True) + "\n"


def expected_room(arm: dict, receipt: dict) -> dict[str, bytes]:
    payloads: dict[str, bytes] = {}
    for relative in COPY_FILES:
        text = (BASE_ROOM / relative).read_text()
        payloads[relative] = rewrite_room_id(text, arm["slug"]).encode()
    manifest = manifest_text(arm, receipt).encode()
    payloads["textures/sparse_marks_manifest.json"] = manifest
    spec = spec_text(arm, sha256_bytes(manifest), receipt).encode()
    payloads["geometry_spec.json"] = spec
    payloads["ao_bake.json"] = bake_text(sha256_bytes(spec)).encode()
    payloads["textures/wall_section_sheet.png"] = (SHEETS / arm["sheet"]).read_bytes()
    payloads["textures/floor_sheet.png"] = (
        GRAIN_ROOM / "textures/floor_sheet.png"
    ).read_bytes()
    return payloads


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)

    receipt = load(SHEET_RECEIPT)
    records = []
    problems: list[str] = []
    for arm in ARMS:
        destination = CANYON / arm["slug"]
        payloads = expected_room(arm, receipt)
        if options.check:
            for relative, payload in payloads.items():
                target = destination / relative
                if not target.exists():
                    problems.append(f"missing {target.relative_to(ROOT)}")
                elif target.read_bytes() != payload:
                    problems.append(f"DRIFT {target.relative_to(ROOT)}")
            continue
        if destination.exists():
            shutil.rmtree(destination)
        for relative, payload in payloads.items():
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
        print(f"WROTE {destination.relative_to(ROOT)}")
        records.append(
            {
                "room": str(destination.relative_to(ROOT)),
                "slug": arm["slug"],
                "arm": arm["arm"],
                "label": arm["label"],
                "sheet": arm["sheet"],
                "sheet_sha256": sha256_bytes(
                    payloads["textures/wall_section_sheet.png"]
                ),
                "spec_sha256": sha256_bytes(payloads["geometry_spec.json"]),
                "bake_sha256": sha256_bytes(payloads["ao_bake.json"]),
                "manifest_sha256": sha256_bytes(
                    payloads["textures/sparse_marks_manifest.json"]
                ),
                "scene": str((destination / "room.tscn").relative_to(ROOT)),
            }
        )

    if options.check:
        if problems:
            for problem in problems:
                print(problem)
            return 1
        print(f"MATCH {len(ARMS)} candidate rooms")
        return 0

    receipt_payload = (
        json.dumps(
            {
                "schema_version": 1,
                "issue": 393,
                "base_room": str(BASE_ROOM.relative_to(ROOT)),
                "grain_arm_room": str(GRAIN_ROOM.relative_to(ROOT)),
                "rooms": records,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(receipt_payload)
    print(f"WROTE {RECEIPT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
