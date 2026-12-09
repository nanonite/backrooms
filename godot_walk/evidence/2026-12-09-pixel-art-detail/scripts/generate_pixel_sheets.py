#!/usr/bin/env python3
"""Generate the #387 procedural pixel-art sheets for two candidate rooms.

Reads the committed swatch sheets of the two measured-loft candidates, applies
the seeded detail layer from ``scripts/splat_pipeline/pixel_detail.py`` with the
per-material recipes in ``pixel_detail_spec.json``, and writes NEW sheet files
into NEW candidate room directories. It never edits the source rooms, the
catalog or a frozen file.

``--check`` regenerates in memory and compares the bytes with the committed
sheets, so a drifted recipe, grid or seed fails loudly instead of silently
rewriting the candidate.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-09-pixel-art-detail"
SPEC_PATH = EVIDENCE / "pixel_detail_spec.json"
RECEIPT_PATH = EVIDENCE / "provenance/pixel_sheets.json"
PIPELINE = ROOT / "scripts/splat_pipeline"

sys.path.insert(0, str(PIPELINE))

import numpy as np
import pixel_detail
from PIL import Image

CANYON = ROOT / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
HALL = ROOT / "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms"

#: One entry per sheet: where the base comes from, where the detail goes.
SURFACES = [
    {
        "key": "canyon_wall",
        "room": CANYON / "slot-canyon-pixel-v1",
        "base_dir": CANYON / "slot-canyon-loft-v2",
        "sheet": "wall_section_sheet.png",
        "recipe": "sandstone_wall",
        "grid": {"width": 2304, "height": 512, "u_span_m": 21.1795, "v_span_m": 4.8},
        "u_basis": "u_repeat_period_m (one wall-sheet run over 21.18 m)",
        "seed": 387,
        "ao_bake": "slot-canyon-loft-v2/ao_bake.json",
    },
    {
        "key": "canyon_floor",
        "room": CANYON / "slot-canyon-pixel-v1",
        "base_dir": CANYON / "slot-canyon-loft-v2",
        "sheet": "floor_sheet.png",
        "recipe": "sandstone_floor",
        "grid": {"width": 2048, "height": 448, "u_span_m": 20.1795, "v_span_m": 5.0},
        "u_basis": "path length 20.18 m (floor u = arc length / arc span)",
        "seed": 1387,
        "ao_bake": "slot-canyon-loft-v2/ao_bake.json",
    },
    {
        "key": "hall_wall",
        "room": HALL / "industrial-hall-pixel-v1",
        "base_dir": HALL / "industrial-hall-loft-v1",
        "sheet": "wall_section_sheet.png",
        "recipe": "concrete_wall",
        "grid": {"width": 2048, "height": 448, "u_span_m": 25.0898, "v_span_m": 4.5},
        "u_basis": "path length 25.09 m (u = arc length / arc span)",
        "seed": 2387,
        "ao_bake": None,
    },
    {
        "key": "hall_floor",
        "room": HALL / "industrial-hall-pixel-v1",
        "base_dir": HALL / "industrial-hall-loft-v1",
        "sheet": "floor_sheet.png",
        "recipe": "concrete_floor",
        "grid": {"width": 1536, "height": 192, "u_span_m": 25.0898, "v_span_m": 12.0},
        "u_basis": "path length 25.09 m (u = arc length / arc span)",
        "seed": 3387,
        "ao_bake": None,
    },
    {
        "key": "hall_ceiling",
        "room": HALL / "industrial-hall-pixel-v1",
        "base_dir": HALL / "industrial-hall-loft-v1",
        "sheet": "ceiling_sheet.png",
        "recipe": "concrete_ceiling",
        "grid": {"width": 1536, "height": 160, "u_span_m": 25.0898, "v_span_m": 12.0},
        "u_basis": "path length 25.09 m (u = arc length / arc span)",
        "seed": 4387,
        "ao_bake": None,
    },
]

#: Bin width for the per-height ambient-occlusion ladder read from a bake.
AO_BIN_M = 0.4


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_array(array: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def load_image(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"))


def ao_ladder(bake_path: Path, v_span_m: float) -> list[tuple[float, float]]:
    """Mean AO per height bin for wall-ish vertices of a committed bake."""
    bake = json.loads(bake_path.read_text())
    vertices = [
        entry
        for entry in bake["vertices"]
        if abs(float(entry["normal_y"])) < 0.5 and float(entry["height_m"]) >= 0.0
    ]
    if not vertices:
        return []
    bins = round(v_span_m / AO_BIN_M)
    profile: list[tuple[float, float]] = []
    for index in range(bins):
        low = index * AO_BIN_M
        high = low + AO_BIN_M
        sample = [
            float(entry["ao"])
            for entry in vertices
            if low <= float(entry["height_m"]) < high
        ]
        if sample:
            profile.append(
                (round(low + AO_BIN_M / 2.0, 3), round(sum(sample) / len(sample), 4))
            )
    return profile


def build(surface: dict, recipes: dict[str, pixel_detail.SurfaceRecipe]) -> dict:
    grid = pixel_detail.TexelGrid(**surface["grid"])
    recipe = recipes[surface["recipe"]]
    base_path = surface["base_dir"] / "textures" / surface["sheet"]
    base = load_image(base_path)
    profile = None
    if surface["ao_bake"] and recipe.v_is_height:
        profile = ao_ladder(surface["base_dir"] / "ao_bake.json", grid.v_span_m)
    result = pixel_detail.generate(
        base, recipe, grid, seed=int(surface["seed"]), ao_profile=profile
    )
    record = {
        "key": surface["key"],
        "room": str(surface["room"].relative_to(ROOT)),
        "sheet": surface["sheet"],
        "base_path": str(base_path.relative_to(ROOT)),
        "base_sha256": sha256_file(base_path),
        "base_pixel_sha256": sha256_array(base),
        "output_path": str(
            (surface["room"] / "textures" / surface["sheet"]).relative_to(ROOT)
        ),
        "output_sha256": result.png_sha256,
        "output_pixel_sha256": result.pixel_sha256,
        "recipe": recipe.as_dict(),
        "grid": grid.as_dict(),
        "u_basis": surface["u_basis"],
        "seed": int(surface["seed"]),
        "ao_profile": [list(entry) for entry in profile] if profile else [],
        "density": pixel_detail.detail_density(recipe, grid),
        "stats": result.stats,
        "compositor": {
            "pixel_size": pixel_detail.COMPOSITOR_PIXEL_SIZE,
            "color_levels": pixel_detail.COMPOSITOR_COLOR_LEVELS,
        },
    }
    return {"record": record, "result": result}


def encode(result: pixel_detail.SurfaceDetail) -> bytes:
    return result.png_bytes()


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="compare against committed sheets"
    )
    parser.add_argument(
        "--emit-spec", action="store_true", help="write the recipe spec document"
    )
    options = parser.parse_args(arguments)

    if options.emit_spec:
        SPEC_PATH.parent.mkdir(parents=True, exist_ok=True)
        SPEC_PATH.write_text(
            json.dumps(pixel_detail.spec_document(), indent=2, sort_keys=True) + "\n"
        )
        print(f"WROTE {SPEC_PATH.relative_to(ROOT)}")
        return 0

    spec = json.loads(SPEC_PATH.read_text())
    pixel_detail.validate_spec(spec)
    recipes = pixel_detail.recipes_from_spec(spec)

    records = []
    problems = []
    pending_writes: list[tuple[Path, bytes]] = []
    for surface in SURFACES:
        built = build(surface, recipes)
        record = built["record"]
        records.append(record)
        payload = encode(built["result"])
        target = surface["room"] / "textures" / surface["sheet"]
        if options.check:
            if not target.exists():
                problems.append(f"missing {record['output_path']}")
                continue
            if target.read_bytes() != payload:
                problems.append(f"DRIFT {record['output_path']}")
            else:
                print(f"MATCH {record['sheet']}: {record['output_sha256']}")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            pending_writes.append((target, payload))
            print(f"WROTE {record['output_path']}: {record['output_sha256']}")

    if options.check:
        if problems:
            for problem in problems:
                print(problem)
            return 1
        return 0

    for target, payload in pending_writes:
        target.write_bytes(payload)

    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_PATH.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "issue": 387,
                "spec": str(SPEC_PATH.relative_to(ROOT)),
                "spec_sha256": sha256_file(SPEC_PATH),
                "generator": "scripts/splat_pipeline/pixel_detail.py",
                "generator_sha256": sha256_file(PIPELINE / "pixel_detail.py"),
                "no_new_source_frames": True,
                "no_model_run": True,
                "sheets": records,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    print(f"WROTE {RECEIPT_PATH.relative_to(ROOT)}")
    write_room_manifests(records)
    return 0


def write_room_manifests(records: list[dict]) -> None:
    """One per-room manifest so a room carries its own sheet provenance."""
    grouped: dict[str, list[dict]] = {}
    for record in records:
        grouped.setdefault(record["room"], []).append(record)
    for room, entries in grouped.items():
        manifest = {
            "schema_version": 1,
            "issue": 387,
            "purpose": "seeded procedural pixel-art detail over the unchanged measured-loft swatch sheets",
            "generator": "scripts/splat_pipeline/pixel_detail.py",
            "spec": str(SPEC_PATH.relative_to(ROOT)),
            "spec_sha256": sha256_file(SPEC_PATH),
            "determinism": "every value is a hash of (seed, layer, x, y); same seed and base sheet give the same bytes",
            "base_room": entries[0]["base_path"].split("/textures/")[0],
            "no_new_source_frames": True,
            "no_super_resolution": True,
            "compositor": {
                "pixel_size": pixel_detail.COMPOSITOR_PIXEL_SIZE,
                "color_levels": pixel_detail.COMPOSITOR_COLOR_LEVELS,
            },
            "sheets": {entry["sheet"]: entry for entry in entries},
        }
        path = ROOT / room / "textures" / "pixel_detail_manifest.json"
        path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
        print(f"WROTE {path.relative_to(ROOT)}")


if __name__ == "__main__":
    raise SystemExit(main())
