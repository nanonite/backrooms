#!/usr/bin/env python3
"""Measure the palette trade-off that decided the composite stage.

The task asked for the layer to be palette-quantised and ordered-dithered to
the compositor (``pixel_size 3``, ``color_levels 24``). Two stages can carry
that: the detail tones, and the composite sheet. This script measures what each
stage costs, so the choice recorded in the report is a measurement rather than a
taste:

* ``snapped_vs_continuous``: mean absolute difference between the sheet snapped
  to 24 levels with a 4x4 Bayer dither and the same sheet left continuous;
* ``after_3x3_block``: the same difference after a 3x3 box average, which is what
  the compositor's ``pixel_size 3`` nearest upscale does to neighbouring texels;
* ``detail_vs_base``: mean absolute difference the detail layer itself makes,
  with no palette snap at all.

``--check`` recomputes the document and compares the digest.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-09-pixel-art-detail"
OUTPUT = EVIDENCE / "provenance/palette_tradeoff.json"
PIPELINE = ROOT / "scripts/splat_pipeline"

sys.path.insert(0, str(PIPELINE))

import numpy as np
import pixel_detail
from PIL import Image

CANYON = ROOT / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
HALL = ROOT / "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms"

SURFACES = [
    (
        CANYON / "slot-canyon-loft-v2",
        "wall_section_sheet.png",
        "sandstone_wall",
        2304,
        512,
        21.1795,
        4.8,
        387,
    ),
    (
        CANYON / "slot-canyon-loft-v2",
        "floor_sheet.png",
        "sandstone_floor",
        2048,
        448,
        20.1795,
        5.0,
        1387,
    ),
    (
        HALL / "industrial-hall-loft-v1",
        "wall_section_sheet.png",
        "concrete_wall",
        2048,
        448,
        25.0898,
        4.5,
        2387,
    ),
    (
        HALL / "industrial-hall-loft-v1",
        "floor_sheet.png",
        "concrete_floor",
        1536,
        192,
        25.0898,
        12.0,
        3387,
    ),
    (
        HALL / "industrial-hall-loft-v1",
        "ceiling_sheet.png",
        "concrete_ceiling",
        1536,
        160,
        25.0898,
        12.0,
        4387,
    ),
]


def block_mean(values: np.ndarray, block: int = 3) -> np.ndarray:
    height = values.shape[0] // block * block
    width = values.shape[1] // block * block
    reshaped = values[:height, :width].reshape(
        height // block, block, width // block, block, 3
    )
    return reshaped.mean(axis=(1, 3))


def measure(entry: tuple) -> dict:
    directory, sheet, recipe_name, width, height, u_span, v_span, seed = entry
    grid = pixel_detail.TexelGrid(int(width), int(height), float(u_span), float(v_span))
    recipe = pixel_detail.MATERIAL_RECIPES[recipe_name]
    with Image.open(directory / "textures" / sheet) as image:
        base = np.asarray(image.convert("RGB"))
    continuous = pixel_detail.generate(
        base,
        pixel_detail.SurfaceRecipe(**{**recipe.as_dict(), "final_levels": 0}),
        grid,
        seed,
    )
    snapped = pixel_detail.generate(
        base,
        pixel_detail.SurfaceRecipe(**{**recipe.as_dict(), "final_levels": 24}),
        grid,
        seed,
    )
    first = continuous.image.astype(np.float64)
    second = snapped.image.astype(np.float64)
    difference = np.abs(first - second).mean()
    blocked = np.abs(block_mean(first) - block_mean(second)).mean()
    detail_change = np.abs(first - base.astype(np.float64)).mean()
    return {
        "surface": recipe_name,
        "sheet": sheet,
        "snapped_vs_continuous_255": round(float(difference), 3),
        "after_3x3_block_255": round(float(blocked), 3),
        "detail_vs_base_255": round(float(detail_change), 3),
        "snap_to_detail_ratio": round(float(difference / max(detail_change, 1e-9)), 2),
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)
    document = {
        "schema_version": 1,
        "issue": 387,
        "note": (
            "mean absolute 8-bit difference; after_3x3_block is what the compositor's "
            "pixel_size 3 nearest upscale leaves of the dither"
        ),
        "surfaces": [measure(entry) for entry in SURFACES],
    }
    payload = json.dumps(document, indent=2, sort_keys=True) + "\n"
    digest = hashlib.sha256(payload.encode()).hexdigest()
    if options.check:
        if not OUTPUT.exists() or OUTPUT.read_text() != payload:
            print("DRIFT palette_tradeoff.json")
            return 1
        print(f"MATCH {digest}")
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(payload)
    print(f"WROTE {OUTPUT.relative_to(ROOT)}")
    for record in document["surfaces"]:
        print(
            f"  {record['surface']:18s} snap {record['snapped_vs_continuous_255']:5.2f}/255 "
            f"3x3 {record['after_3x3_block_255']:4.2f} detail {record['detail_vs_base_255']:4.2f} "
            f"ratio {record['snap_to_detail_ratio']:5.2f}"
        )
    print(f"  digest {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
