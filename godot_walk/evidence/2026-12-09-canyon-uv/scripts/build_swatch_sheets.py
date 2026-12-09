#!/usr/bin/env python3
"""Build the non-repeating swatch sheets for the #379 canyon candidate.

The #377/#378 candidates reused three Hunyuan crop-plan swatches at a fixed
2.4 m / 3.0 m tile.  The #378 loft removed the per-box UV restart but the same
crop still repeated every tile, which made the shadowed teardrop in
``wall_strata_dark`` read as a repeating texture hole.

This script derives two review sheets from those same, unchanged sources:

* ``wall_section_sheet.png`` — a vertical dark-to-warm wall section (0-1.35 m
  dark, 1.35-1.75 m cross-fade, 1.75-4.8 m warm) repeated horizontally as nine
  deterministic mirror/vertical-shift variants.  The lower band uses the teardrop-free
  right side of the dark crop, and every source is lifted with a fixed sRGB
  black-point curve so no pixel is pure black.
* ``floor_sheet.png`` — eight deterministic mirror/vertical-shift variants of the sandy
  floor crop.

The variants are cross-faded inside the sheet, so the UV run has no internal
seam and no tile boundary.  Nearest filtering and the project compositor are
unchanged.  The sources are read-only; a manifest records their hashes, the
crops, the curves and the derived-sheet hashes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
SOURCE_ROOT = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-courtyard-v1/textures"
)
ROOM_DIR = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-uv-v1"
)
TEXTURE_DIR = ROOM_DIR / "textures"
MANIFEST_PATH = TEXTURE_DIR / "swatch_atlas_manifest.json"

WALL_SHEET = "wall_section_sheet.png"
FLOOR_SHEET = "floor_sheet.png"

# The wall sheet covers the full authored wall height (the tallest wall is
# 4.4018 m plus the 0.12 m rim lip) so the vertical run cannot wrap.  The lower
# band meets the measured 1.5 m waist through a short cross-fade.
WALL_SECTION_M = 4.8
DARK_BLEND_START_M = 1.35
DARK_BLEND_END_M = 1.75
WALL_VARIANT_PX = (256, 512)
WALL_VARIANTS = 9

# The floor sheet covers a 5.0 m cross-section: the widest measured waist is
# 4.8211 m, so the lateral run stays below 1.0 and cannot wrap.
FLOOR_CROSS_SECTION_M = 5.0
FLOOR_VARIANT_PX = (256, 448)
FLOOR_VARIANTS = 8

# sRGB black-point lift: out = floor + gain * in.  The dark crop's 47 % of
# pixels were below 10/255 in the source; the lift keeps the strata readable
# and removes the pure-black "hole" without adding synthetic detail.
TONE_CURVES = {
    "wall_dark": {"floor": 0.10, "gain": 0.38},
    "wall_warm": {"floor": 0.16, "gain": 0.80},
    "wall_warm_darkened": {"floor": 0.14, "gain": 0.45},
    "floor": {"floor": 0.12, "gain": 0.65},
}

# The dark source crop contains a deep-shadow teardrop between roughly x=50
# and x=190.  The right band (x >= 190) is the same source wall without the
# teardrop; using it removes the repeating hole rather than trying to paint
# over it.  The crop is recorded in the manifest and kept read-only.
DARK_CROP = (190, 0, 290, 300)
# Before tone mapping, each source is made horizontally periodic by cross-fading
# its trailing edge into its leading edge.  This keeps a mirror/vertical-shift variant
# from introducing a hard source-edge stripe, without changing the crop centre.
WRAP_BLEND_FRACTION = 0.18

# Deterministic variant treatment.  No random numbers are used.  Horizontal
# mirroring is the only horizontal transform: a normal/mirror boundary maps the
# same source edge on both sides, so the sheet has no periodic dark seam.  The
# vertical shifts and warm-mix weights provide the variety instead.
DARK_MIRROR = (False, True, False, True, False, True, False, True, False)
DARK_ROLL = (0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00)
DARK_WARM_MIX = (0.00, 0.18, 0.08, 0.30, 0.12, 0.24, 0.05, 0.34, 0.15)
DARK_V_SHIFT = (0.00, 0.00, 0.12, 0.12, 0.24, 0.24, 0.36, 0.36, 0.48)
WARM_ROLL = (0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00)
WARM_V_SHIFT = (0.00, 0.00, 0.08, 0.08, 0.16, 0.16, 0.24, 0.24, 0.32)
FLOOR_MIRROR = (False, True, False, True, False, True, False, True)
FLOOR_ROLL = (0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00, 0.00)
FLOOR_V_SHIFT = (0.00, 0.00, 0.12, 0.12, 0.24, 0.24, 0.36, 0.36)

# A smoothstep cross-fade keeps the first and last quarter of each variant
# complete; only the middle half of a tile blends with its neighbour.
SEAM_START = 0.30
SEAM_END = 0.70


def parse(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Compare generated sheets with the committed bytes instead of writing",
    )
    return parser.parse_args(arguments)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_rgb(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float64) / 255.0


def tone_curve(source: np.ndarray, curve: dict[str, float]) -> np.ndarray:
    return np.clip(float(curve["floor"]) + float(curve["gain"]) * source, 0.0, 1.0)


def wrap_blend(source: np.ndarray, fraction: float) -> np.ndarray:
    """Make a crop horizontally periodic by re-writing its trailing edge."""
    _height, width = source.shape[:2]
    band = max(2, int(width * fraction))
    output = source.copy()
    for offset in range(band):
        weight = (offset + 0.5) / float(band)
        output[:, width - band + offset] = (
            source[:, width - band + offset] * (1.0 - weight)
            + source[:, offset] * weight
        )
    return output


def sample_bilinear(source: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    height, width = source.shape[:2]
    px = np.clip(xs, 0.0, 1.0) * (width - 1)
    py = np.clip(ys, 0.0, 1.0) * (height - 1)
    x0 = np.floor(px).astype(np.int64)
    y0 = np.floor(py).astype(np.int64)
    x1 = np.minimum(x0 + 1, width - 1)
    y1 = np.minimum(y0 + 1, height - 1)
    fx = (px - x0)[None, :, None]
    fy = (py - y0)[:, None, None]
    top = source[y0][:, x0] * (1.0 - fx) + source[y0][:, x1] * fx
    bottom = source[y1][:, x0] * (1.0 - fx) + source[y1][:, x1] * fx
    return top * (1.0 - fy) + bottom * fy


def smoothstep(value: float, start: float, end: float) -> float:
    if value <= start:
        return 0.0
    if value >= end:
        return 1.0
    ratio = (value - start) / (end - start)
    return ratio * ratio * (3.0 - 2.0 * ratio)


def variant_columns(width: int, mirror: bool, roll: float) -> np.ndarray:
    normalised = (np.arange(width, dtype=np.float64) + 0.5) / float(width)
    if mirror:
        normalised = 1.0 - normalised
    return np.mod(normalised + roll, 1.0)


def wall_variant(
    dark_source: np.ndarray,
    warm_source: np.ndarray,
    index: int,
) -> np.ndarray:
    width, height = WALL_VARIANT_PX
    dark_x = variant_columns(width, DARK_MIRROR[index], DARK_ROLL[index])
    warm_x = variant_columns(width, DARK_MIRROR[index], WARM_ROLL[index])
    physical = (np.arange(height, dtype=np.float64) + 0.5) / float(height)
    physical *= WALL_SECTION_M
    dark_v = 1.0 - (1.0 - DARK_V_SHIFT[index]) * (physical / 2.4)
    warm_v = WARM_V_SHIFT[index] + (1.0 - WARM_V_SHIFT[index]) * (
        1.0 - (physical - DARK_BLEND_START_M) / (WALL_SECTION_M - DARK_BLEND_START_M)
    )
    dark_v = np.clip(dark_v, 0.0, 1.0)
    warm_v = np.clip(warm_v, 0.0, 1.0)
    dark = sample_bilinear(dark_source, dark_x, dark_v)
    warm = sample_bilinear(warm_source, warm_x, warm_v)
    warm_darkened = tone_curve(warm_source, TONE_CURVES["wall_warm_darkened"])
    warm_darkened = sample_bilinear(warm_darkened, warm_x, warm_v)
    mixed_dark = (
        dark * (1.0 - DARK_WARM_MIX[index]) + warm_darkened * DARK_WARM_MIX[index]
    )
    blend = np.array(
        [smoothstep(value, DARK_BLEND_START_M, DARK_BLEND_END_M) for value in physical],
        dtype=np.float64,
    )[:, None, None]
    return mixed_dark * (1.0 - blend) + warm * blend


def floor_variant(floor_source: np.ndarray, index: int) -> np.ndarray:
    width, height = FLOOR_VARIANT_PX
    xs = variant_columns(width, FLOOR_MIRROR[index], FLOOR_ROLL[index])
    ys = (np.arange(height, dtype=np.float64) + 0.5) / float(height)
    ys = FLOOR_V_SHIFT[index] + (1.0 - FLOOR_V_SHIFT[index]) * ys
    return sample_bilinear(floor_source, xs, ys)


def crossfade_variants(variants: list[np.ndarray]) -> np.ndarray:
    count = len(variants)
    height, width = variants[0].shape[:2]
    output = np.empty((height, count * width, 3), dtype=np.float64)
    for column in range(count * width):
        position = column / float(width)
        first = int(np.floor(position)) % count
        second = (first + 1) % count
        fraction = position - np.floor(position)
        fraction = smoothstep(fraction, SEAM_START, SEAM_END)
        local = column % width
        output[:, column] = (
            variants[first][:, local] * (1.0 - fraction)
            + variants[second][:, local] * fraction
        )
    return output


def encode(image: np.ndarray) -> bytes:
    from io import BytesIO

    buffer = BytesIO()
    pixels = np.clip(image * 255.0 + 0.5, 0.0, 255.0).astype(np.uint8)
    Image.fromarray(pixels, mode="RGB").save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def source_record(name: str, path: Path) -> dict:
    return {
        "name": name,
        "path": str(path.relative_to(ROOT)),
        "sha256": sha256(path.read_bytes()),
        "width": Image.open(path).width,
        "height": Image.open(path).height,
    }


def build() -> tuple[dict[str, bytes], dict]:
    dark_path = SOURCE_ROOT / "wall_strata_dark.png"
    warm_path = SOURCE_ROOT / "wall_strata_warm.png"
    floor_path = SOURCE_ROOT / "sandy_floor.png"
    for path in (dark_path, warm_path, floor_path):
        if not path.is_file():
            raise SystemExit(f"missing source swatch: {path}")

    dark_crop = Image.open(dark_path).convert("RGB").crop(DARK_CROP)
    dark_source = tone_curve(
        wrap_blend(
            np.asarray(dark_crop, dtype=np.float64) / 255.0, WRAP_BLEND_FRACTION
        ),
        TONE_CURVES["wall_dark"],
    )
    warm_source = tone_curve(
        wrap_blend(load_rgb(warm_path), WRAP_BLEND_FRACTION), TONE_CURVES["wall_warm"]
    )
    floor_source = tone_curve(
        wrap_blend(load_rgb(floor_path), WRAP_BLEND_FRACTION), TONE_CURVES["floor"]
    )

    wall_sheet = crossfade_variants(
        [
            wall_variant(dark_source, warm_source, index)
            for index in range(WALL_VARIANTS)
        ]
    )
    floor_sheet = crossfade_variants(
        [floor_variant(floor_source, index) for index in range(FLOOR_VARIANTS)]
    )

    wall_bytes = encode(wall_sheet)
    floor_bytes = encode(floor_sheet)
    sheets = {WALL_SHEET: wall_bytes, FLOOR_SHEET: floor_bytes}

    manifest = {
        "schema_version": 1,
        "issue": 379,
        "purpose": (
            "non-repeating canyon swatch sheets for slot-canyon-loft-uv-v1; "
            "sources unchanged, derived pixels are tone-lifted crops, mirrors, "
            "vertical shifts and cross-fades only"
        ),
        "source_room": str(
            (
                ROOT
                / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
                / "slot-canyon-courtyard-v1"
            ).relative_to(ROOT)
        ),
        "sources": [
            source_record("wall_strata_dark", dark_path),
            source_record("wall_strata_warm", warm_path),
            source_record("sandy_floor", floor_path),
        ],
        "crops": {
            "wall_strata_dark": {
                "box_xyxy": list(DARK_CROP),
                "note": (
                    "teardrop-free upper-right band of the unchanged dark crop; "
                    "the deep-shadow teardrop occupies approximately x=50-190, "
                    "y=110-280 and the lower-right corner is a deep shadow, so "
                    "the crop stops at y=300"
                ),
            }
        },
        "wrap_blend_fraction": WRAP_BLEND_FRACTION,
        "tone_curves_srgb": TONE_CURVES,
        "filtering": "nearest at render; sheets are generated once with bilinear sampling",
        "variant_treatment": {
            "wall_variants": WALL_VARIANTS,
            "wall_variant_px": list(WALL_VARIANT_PX),
            "wall_mirror": list(DARK_MIRROR),
            "wall_dark_roll": list(DARK_ROLL),
            "wall_dark_v_shift": list(DARK_V_SHIFT),
            "wall_warm_mix": list(DARK_WARM_MIX),
            "wall_warm_roll": list(WARM_ROLL),
            "wall_warm_v_shift": list(WARM_V_SHIFT),
            "floor_variants": FLOOR_VARIANTS,
            "floor_variant_px": list(FLOOR_VARIANT_PX),
            "floor_mirror": list(FLOOR_MIRROR),
            "floor_roll": list(FLOOR_ROLL),
            "floor_v_shift": list(FLOOR_V_SHIFT),
            "seam_crossfade": [SEAM_START, SEAM_END],
        },
        "wall_section": {
            "physical_height_m": WALL_SECTION_M,
            "dark_blend_start_m": DARK_BLEND_START_M,
            "dark_blend_end_m": DARK_BLEND_END_M,
            "variant_physical_width_m": None,
        },
        "floor_section": {
            "physical_cross_section_m": FLOOR_CROSS_SECTION_M,
            "variant_physical_width_m": None,
        },
        "sheets": {
            WALL_SHEET: {
                "path": str((TEXTURE_DIR / WALL_SHEET).relative_to(ROOT)),
                "sha256": sha256(wall_bytes),
                "width": wall_sheet.shape[1],
                "height": wall_sheet.shape[0],
                "variants": WALL_VARIANTS,
                "min_channel": round(float(wall_sheet.min()) * 255.0),
                "pure_black_pixels": int(
                    np.count_nonzero(np.all(wall_sheet <= 0.0, axis=2))
                ),
            },
            FLOOR_SHEET: {
                "path": str((TEXTURE_DIR / FLOOR_SHEET).relative_to(ROOT)),
                "sha256": sha256(floor_bytes),
                "width": floor_sheet.shape[1],
                "height": floor_sheet.shape[0],
                "variants": FLOOR_VARIANTS,
                "min_channel": round(float(floor_sheet.min()) * 255.0),
                "pure_black_pixels": int(
                    np.count_nonzero(np.all(floor_sheet <= 0.0, axis=2))
                ),
            },
        },
        "no_new_source_frames": True,
        "no_synthetic_rock_detail": True,
    }
    manifest_bytes = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode(
        "utf-8"
    )
    return {**sheets, MANIFEST_PATH.name: manifest_bytes}, manifest


def main() -> int:
    arguments = parse()
    outputs, manifest = build()
    if arguments.check:
        failures = 0
        for name, payload in outputs.items():
            path = TEXTURE_DIR / name
            if not path.is_file():
                print(f"MISSING {path.relative_to(ROOT)}")
                failures += 1
            elif path.read_bytes() != payload:
                print(f"MISMATCH {path.relative_to(ROOT)}")
                failures += 1
        if failures:
            return 1
        print(
            "MATCH "
            f"{outputs[MANIFEST_PATH.name] and sha256(outputs[MANIFEST_PATH.name])}"
        )
        return 0
    TEXTURE_DIR.mkdir(parents=True, exist_ok=True)
    for name, payload in outputs.items():
        (TEXTURE_DIR / name).write_bytes(payload)
    print(
        "Wrote "
        f"{TEXTURE_DIR.relative_to(ROOT)}: "
        f"wall={manifest['sheets'][WALL_SHEET]['width']}x"
        f"{manifest['sheets'][WALL_SHEET]['height']} "
        f"({WALL_VARIANTS} variants), "
        f"floor={manifest['sheets'][FLOOR_SHEET]['width']}x"
        f"{manifest['sheets'][FLOOR_SHEET]['height']} "
        f"({FLOOR_VARIANTS} variants), "
        f"sha256={sha256(outputs[MANIFEST_PATH.name])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
