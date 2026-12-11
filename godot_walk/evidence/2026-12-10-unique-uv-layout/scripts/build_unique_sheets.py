#!/usr/bin/env python3
"""Build the issue-395 side-split wall atlas from the committed #385 sheet.

The #385 wall sheet is one 2 304 x 512 nine-cell photograph covering the whole
21.18 m path.  It was authored as a repeatable swatch, so the builder mapped the
left and right walls onto the same u and a fused texture could not hold two
different walls.  This script keeps the committed pixels and lays them out once
per side:

* left wall  -> u in [0.0, 0.5]  (pixels 0 .. 2 303)
* right wall -> u in [0.5, 1.0]  (pixels 2 304 .. 4 607)

The right half is a horizontal mirror of the same committed sheet, so the two
walls sample visibly different strata while the seam at u = 0.5 stays
continuous (the mirror starts on the column the left half ends on).  No new
source frame, no synthetic rock detail, no edit to the #385 sheet or any other
room.  The floor sheet is copied byte-for-byte because the floor already has a
unique, non-tiled lateral map.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
SOURCE_ROOM = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-v2"
)
CANDIDATE_ROOM = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-v3-unique"
)
SOURCE_TEXTURES = SOURCE_ROOM / "textures"
TEXTURES = CANDIDATE_ROOM / "textures"
MANIFEST_PATH = TEXTURES / "swatch_atlas_manifest.json"

WALL_SHEET = "wall_section_sheet.png"
FLOOR_SHEET = "floor_sheet.png"
WALL_SIDE_PX = 2304
WALL_SHEET_PX = (2 * WALL_SIDE_PX, 512)
FLOOR_SHEET_PX = (2048, 448)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def relative(path: Path) -> str:
    return str(path.relative_to(ROOT))


def build_wall_sheet(source: Image.Image) -> Image.Image:
    pixels = np.asarray(source.convert("RGB"), dtype=np.uint8)
    if pixels.shape[1] != WALL_SIDE_PX:
        raise SystemExit(
            f"expected a {WALL_SIDE_PX} px source sheet, found {pixels.shape[1]}"
        )
    mirrored = np.fliplr(pixels)
    combined = np.concatenate([pixels, mirrored], axis=1)
    if combined.shape[1] != WALL_SHEET_PX[0] or combined.shape[0] != WALL_SHEET_PX[1]:
        raise SystemExit(f"unexpected combined shape {combined.shape}")
    return Image.fromarray(combined, mode="RGB")


def write_png(image: Image.Image, path: Path) -> bytes:
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=False)
    return path.read_bytes()


def build_manifest(wall_bytes: bytes, floor_bytes: bytes) -> dict:
    manifest = load_json(SOURCE_TEXTURES / "swatch_atlas_manifest.json")
    source_wall = (SOURCE_TEXTURES / WALL_SHEET).read_bytes()
    manifest["schema_version"] = 3
    manifest["issue"] = 395
    manifest["purpose"] = (
        "side-split unique wall atlas for slot-canyon-loft-v3-unique; the #385 "
        "pixels are laid out once per side (right half horizontally mirrored) so "
        "a fused texture can hold distinct left and right walls"
    )
    manifest["source_sheet"] = {
        "path": relative(SOURCE_TEXTURES / WALL_SHEET),
        "sha256": sha256(source_wall),
        "width": WALL_SIDE_PX,
        "height": WALL_SHEET_PX[1],
    }
    manifest["uv_layout"] = "unique_two_sided"
    manifest["side_split"] = {
        "wall_sides": 2,
        "pixels_per_side": WALL_SIDE_PX,
        "left_u_range": [0.0, 0.5],
        "right_u_range": [0.5, 1.0],
        "right_half": "horizontal mirror of the committed #385 sheet; the join repeats the shared column so u = 0.5 has no seam",
        "variants_per_side": 9,
    }
    manifest["sheets"][WALL_SHEET] = {
        **manifest["sheets"][WALL_SHEET],
        "width": WALL_SHEET_PX[0],
        "height": WALL_SHEET_PX[1],
        "variants": 18,
        "variants_per_side": 9,
        "side_px": WALL_SIDE_PX,
        "sha256": sha256(wall_bytes),
    }
    manifest["sheets"][FLOOR_SHEET] = {
        **manifest["sheets"][FLOOR_SHEET],
        "width": FLOOR_SHEET_PX[0],
        "height": FLOOR_SHEET_PX[1],
        "sha256": sha256(floor_bytes),
    }
    manifest["unique_sampling"] = {
        "u_parameter": "per-column path arc length, normalised by the longest column on that side and centred so no end row collapses",
        "v_parameter": "per-ring accumulated cross-section arc from the floor edge, normalised by the maximum section arc",
        "wall_px_per_m_left_longest": round(WALL_SIDE_PX / 26.4969, 3),
        "wall_px_per_m_right_longest": round(WALL_SIDE_PX / 18.2513, 3),
        "wall_v_px_per_m": round(WALL_SHEET_PX[1] / 5.1459, 3),
        "floor_u_px_per_m": round(FLOOR_SHEET_PX[0] / 26.1596, 3),
        "floor_v_px_per_m": round(FLOOR_SHEET_PX[1] / 5.0, 3),
        "note": "the spans are declared from the deterministic ring model; texel_density.py recomputes them from the dumped mesh",
    }
    return manifest


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Compare built bytes with the committed textures",
    )
    options = parser.parse_args(arguments)

    source_wall = Image.open(SOURCE_TEXTURES / WALL_SHEET)
    wall_image = build_wall_sheet(source_wall)
    floor_bytes = (SOURCE_TEXTURES / FLOOR_SHEET).read_bytes()

    if options.check:
        wall_path = TEXTURES / WALL_SHEET
        if not wall_path.exists():
            print("MISSING")
            return 1
        expected = wall_path.read_bytes()
        produced = _encode(wall_image)
        if expected != produced:
            print("MISMATCH")
            return 1
        print(f"MATCH {sha256(expected)[:16]}…")
        return 0

    wall_bytes = write_png(wall_image, TEXTURES / WALL_SHEET)
    (TEXTURES / FLOOR_SHEET).write_bytes(floor_bytes)
    manifest = build_manifest(wall_bytes, floor_bytes)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent="\t") + "\n", encoding="utf-8")
    print(f"WROTE {sha256(wall_bytes)[:16]}… {WALL_SHEET_PX[0]}x{WALL_SHEET_PX[1]}")
    return 0


def _encode(image: Image.Image) -> bytes:
    from io import BytesIO

    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=False)
    return buffer.getvalue()


if __name__ == "__main__":
    raise SystemExit(main())
