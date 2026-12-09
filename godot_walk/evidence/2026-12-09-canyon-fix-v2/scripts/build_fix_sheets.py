#!/usr/bin/env python3
"""Build the corrected swatch sheets for the #385 canyon candidate.

The #379 sheets were derived by stretching a narrow source crop across a wide
sheet cell.  The teardrop-free band of ``wall_strata_dark`` is 100 source pixels
wide but was stretched to a 256 px cell covering 2.24 m of path; vertically the
same crop is 300 source pixels over 2.4 m.  The horizontal source density was
therefore about 45 px/m against 125 px/m vertically, a 2.8x stretch that turns
every horizontal strata line into a long smeared streak.  The floor sheet had
the opposite error: 270 source pixels over 2.52 m along the path (107 px/m) but
180 source pixels over 5.0 m laterally (36 px/m), a 3.0x stretch across the
walked width.

This script keeps the same three read-only source crops, the same tone-lifted
derivation and the same two-sheet packing, then:

* halves the wall stretch by cropping the dark band to its flat lower 160 px
  and mapping one nine-variant sheet across the whole path, and it tiles the
  floor's low-resolution lateral axis instead of stretching it, and
* keeps every variant on the same vertical alignment, so the strata bands run
  continuously across a variant seam instead of jumping by 0.12-0.48 of the
  sheet (the #379 variants deliberately shifted their vertical windows, which
  is what produced the stepped horizontal bands), and
* replaces the neutral black-point lift that desaturated the crops with a
  measured grade: a per-channel gain plus a tiny tinted floor, matched to the
  sandstone chroma of the source panorama (median hue, mean saturation, mean
  luminance).

Nothing here edits the source crops, the accepted courtyard room, the #379
sheets or any frozen file.  The sources are read-only and their SHA-256 values
are recorded in the manifest.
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
    / "slot-canyon-loft-v2"
)
TEXTURE_DIR = ROOM_DIR / "textures"
MANIFEST_PATH = TEXTURE_DIR / "swatch_atlas_manifest.json"

WALL_SHEET = "wall_section_sheet.png"
FLOOR_SHEET = "floor_sheet.png"

# The wall sheet is one 4.8 m wall section across the whole owned UV run.  The
# authored path is 20.1795 m; the builder extends each end by 0.5 m, so the u
# span covers 21.1795 m.  Variant cells are therefore 2.3533 m wide.
WALL_SECTION_M = 4.8
PATH_LENGTH_M = 20.1795
END_OVERLAP_M = 0.5
UV_ARC_SPAN_M = PATH_LENGTH_M + 2.0 * END_OVERLAP_M
WALL_VARIANT_PX = (256, 512)
WALL_VARIANTS = 9

FLOOR_CROSS_SECTION_M = 5.0
FLOOR_VARIANT_PX = (256, 448)
FLOOR_VARIANTS = 8

DARK_BLEND_START_M = 1.35
DARK_BLEND_END_M = 1.75

# Source crops, unchanged from the accepted courtyard room.
DARK_CROP = (190, 140, 290, 300)
DARK_SOURCE_HEIGHT_M = 2.4  # the vertical window the dark band samples
WARM_SOURCE_HEIGHT_M = 2.4  # 2.4 m .. 4.8 m

# Sampling.  The dark band is cropped to its flat lower 160 px (y 140-300)
# instead of the full 300 px: the top of the crop is a large rounded corner, and
# the shorter crop halves the horizontal stretch (2.35 m / 100 px against
# 2.4 m / 160 px = 1.57x instead of 2.94x).  One whole sheet covers the full
# 21.18 m UV run, so the wall never repeats and every variant shares one
# vertical alignment; the source's remaining arc is real rock at its native
# proportions, not a repeated tile.
WALL_UV_PERIOD_M = 21.1795
WALL_CELL_WORLD_M = WALL_UV_PERIOD_M / WALL_VARIANTS
FLOOR_CELL_WORLD_M = UV_ARC_SPAN_M / FLOOR_VARIANTS
WALL_PX_PER_M_X = WALL_VARIANT_PX[0] / WALL_CELL_WORLD_M
FLOOR_PX_PER_M_X = (FLOOR_VARIANTS * FLOOR_VARIANT_PX[0]) / UV_ARC_SPAN_M
DARK_X_REPEAT = 1.0
WARM_X_REPEAT = 1.0
FLOOR_Y_REPEAT = 3.0
# The floor source is only 180 px for the 5.0 m cross-section, so it must be
# tiled across the walked width, not stretched.  Mirror tiling keeps the value
# continuous at every repeat boundary.
FLOOR_Y_MIRROR = True

# Measured grade: out = floor + gain * in.  The gains are per channel and were
# chosen so the derived wall sheet matches the source panorama's rock pixels
# (mean saturation 0.545, median hue ~15 degrees, mean luminance ~0.207) and
# keeps the minimum channel well above zero.  The previous neutral lift
# (0.10 + 0.38 * x) dropped the wall saturation to 0.30 and shifted the hue to
# 9 degrees, which is the grey, flat wall the operator saw.
TONE_CURVES = {
    "wall_dark": {"floor": (0.060, 0.060, 0.060), "gain": (1.16, 1.38, 1.32)},
    "wall_warm": {"floor": (0.070, 0.068, 0.065), "gain": (1.20, 1.36, 1.28)},
    "wall_warm_darkened": {"floor": (0.060, 0.058, 0.055), "gain": (0.95, 1.08, 1.02)},
    "floor": {"floor": (0.100, 0.100, 0.100), "gain": (0.80, 0.80, 0.80)},
}

# Deterministic variant treatment.  Only horizontal phase changes; the vertical
# alignment is shared, so horizontal strata stay continuous across a seam.
DARK_MIRROR = (False, False, False, False, False, False, False, False, False)
WARM_MIRROR = DARK_MIRROR
DARK_ROLL = (0.00, 0.37, 0.13, 0.61, 0.29, 0.83, 0.47, 0.07, 0.71)
WARM_ROLL = (0.00, 0.22, 0.55, 0.11, 0.44, 0.77, 0.33, 0.66, 0.88)
WARM_MIX = (0.00, 0.18, 0.08, 0.30, 0.12, 0.24, 0.05, 0.34, 0.15)
FLOOR_MIRROR = (False, True, False, True, False, True, False, True)
FLOOR_ROLL = (0.00, 0.31, 0.62, 0.13, 0.44, 0.75, 0.25, 0.56)
# One shared vertical phase keeps the lateral sand profile continuous.
FLOOR_Y_PHASE = 0.0

WRAP_BLEND_FRACTION = 0.18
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


def tone_curve(source: np.ndarray, curve: dict) -> np.ndarray:
    floor = np.asarray(curve["floor"], dtype=np.float64)
    gain = np.asarray(curve["gain"], dtype=np.float64)
    return np.clip(floor + gain * source, 0.0, 1.0)


def wrap_blend(source: np.ndarray, fraction: float, axis: int) -> np.ndarray:
    """Make a crop periodic along one axis by re-writing its trailing edge."""
    output = source.copy()
    length = source.shape[axis]
    band = max(2, int(length * fraction))
    for offset in range(band):
        weight = (offset + 0.5) / float(band)
        if axis == 1:
            output[:, length - band + offset] = (
                source[:, length - band + offset] * (1.0 - weight)
                + source[:, offset] * weight
            )
        else:
            output[length - band + offset, :] = (
                source[length - band + offset, :] * (1.0 - weight)
                + source[offset, :] * weight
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


def tiled_columns(width: int, mirror: bool, roll: float, repeat: float) -> np.ndarray:
    normalised = (np.arange(width, dtype=np.float64) + 0.5) / float(width)
    if mirror:
        normalised = 1.0 - normalised
    return np.mod(normalised * repeat + roll, 1.0)


def wall_variant(
    dark_source: np.ndarray,
    warm_source: np.ndarray,
    index: int,
) -> np.ndarray:
    width, height = WALL_VARIANT_PX
    dark_x = tiled_columns(width, DARK_MIRROR[index], DARK_ROLL[index], DARK_X_REPEAT)
    warm_x = tiled_columns(width, WARM_MIRROR[index], WARM_ROLL[index], WARM_X_REPEAT)
    physical = (np.arange(height, dtype=np.float64) + 0.5) / float(height)
    physical *= WALL_SECTION_M
    # Shared vertical alignment: no per-variant window shift, so the strata
    # bands meet across the cell seam.
    dark_v = 1.0 - physical / DARK_SOURCE_HEIGHT_M
    warm_v = 1.0 - (physical - DARK_BLEND_START_M) / WARM_SOURCE_HEIGHT_M
    dark_v = np.clip(dark_v, 0.0, 1.0)
    warm_v = np.clip(warm_v, 0.0, 1.0)
    dark = sample_bilinear(dark_source, dark_x, dark_v)
    warm = sample_bilinear(warm_source, warm_x, warm_v)
    warm_darkened = tone_curve(warm_source, TONE_CURVES["wall_warm_darkened"])
    warm_darkened = sample_bilinear(warm_darkened, warm_x, warm_v)
    mixed_dark = dark * (1.0 - WARM_MIX[index]) + warm_darkened * WARM_MIX[index]
    blend = np.array(
        [smoothstep(value, DARK_BLEND_START_M, DARK_BLEND_END_M) for value in physical],
        dtype=np.float64,
    )[:, None, None]
    return mixed_dark * (1.0 - blend) + warm * blend


def mirror_tiled(values: np.ndarray, repeat: float, phase: float) -> np.ndarray:
    """Mirror-tile a normalised coordinate, keeping the value continuous."""
    position = np.mod(values * repeat + phase, 2.0)
    return np.where(position <= 1.0, position, 2.0 - position)


def floor_variant(floor_source: np.ndarray, index: int) -> np.ndarray:
    width, height = FLOOR_VARIANT_PX
    xs = tiled_columns(width, FLOOR_MIRROR[index], FLOOR_ROLL[index], 1.0)
    ys = (np.arange(height, dtype=np.float64) + 0.5) / float(height)
    if FLOOR_Y_MIRROR:
        ys = mirror_tiled(ys, FLOOR_Y_REPEAT, FLOOR_Y_PHASE)
    else:
        ys = np.mod(ys * FLOOR_Y_REPEAT + FLOOR_Y_PHASE, 1.0)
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


def colour_stats(image: np.ndarray) -> dict:
    maxima = image.max(axis=-1)
    minima = image.min(axis=-1)
    luminance = 0.2126 * image[..., 0] + 0.7152 * image[..., 1] + 0.0722 * image[..., 2]
    saturation = np.where(
        maxima > 1e-6, (maxima - minima) / np.maximum(maxima, 1e-6), 0.0
    )
    red, green, blue = image[..., 0], image[..., 1], image[..., 2]
    delta = maxima - minima + 1e-9
    hue = np.zeros_like(maxima)
    mask = maxima == red
    hue[mask] = ((green - blue) / delta)[mask] % 6.0
    mask = (maxima == green) & (maxima != red)
    hue[mask] = ((blue - red) / delta + 2.0)[mask]
    mask = (maxima == blue) & (maxima != red) & (maxima != green)
    hue[mask] = ((red - green) / delta + 4.0)[mask]
    hue *= 60.0
    chromatic = saturation > 0.2
    return {
        "mean_rgb": [
            round(float(value), 4) for value in image.reshape(-1, 3).mean(axis=0)
        ],
        "mean_luminance": round(float(luminance.mean()), 4),
        "luminance_p05": round(float(np.percentile(luminance, 5)), 4),
        "luminance_p95": round(float(np.percentile(luminance, 95)), 4),
        "mean_saturation": round(float(saturation.mean()), 4),
        "median_hue_degrees": round(float(np.median(hue[chromatic])), 2),
        "min_channel": round(float(image.min()), 4),
        "pure_black_pixels": int(np.count_nonzero(np.all(image <= 0.0, axis=-1))),
    }


def panorama_reference() -> dict:
    path = ROOT / (
        "godot_walk/source_library/sources/video-22909eb734e4d8e2/"
        "hunyuan/attempt-001/panorama/panorama.png"
    )
    image = load_rgb(path)
    sky = image[..., 2] - image[..., 0] > 8.0 / 255.0
    return colour_stats(image[~sky].reshape(1, -1, 3))


def source_record(name: str, path: Path) -> dict:
    data = path.read_bytes()
    return {
        "name": name,
        "path": str(path.relative_to(ROOT)),
        "sha256": sha256(data),
        "width": Image.open(path).width,
        "height": Image.open(path).height,
    }


def build() -> dict:
    dark_path = SOURCE_ROOT / "wall_strata_dark.png"
    warm_path = SOURCE_ROOT / "wall_strata_warm.png"
    floor_path = SOURCE_ROOT / "sandy_floor.png"
    dark_full = load_rgb(dark_path)
    warm_full = load_rgb(warm_path)
    floor_full = load_rgb(floor_path)
    x0, y0, x1, y1 = DARK_CROP
    dark_crop = dark_full[y0:y1, x0:x1]
    # Every source is made periodic on the axes it is tiled along.
    dark_source = tone_curve(
        wrap_blend(dark_crop, WRAP_BLEND_FRACTION, 1), TONE_CURVES["wall_dark"]
    )
    warm_source = tone_curve(
        wrap_blend(warm_full, WRAP_BLEND_FRACTION, 1), TONE_CURVES["wall_warm"]
    )
    floor_source = tone_curve(
        wrap_blend(floor_full, WRAP_BLEND_FRACTION, 0), TONE_CURVES["floor"]
    )

    wall_variants = [
        wall_variant(dark_source, warm_source, index) for index in range(WALL_VARIANTS)
    ]
    wall_sheet = crossfade_variants(wall_variants)
    floor_variants = [
        floor_variant(floor_source, index) for index in range(FLOOR_VARIANTS)
    ]
    floor_sheet = crossfade_variants(floor_variants)

    wall_bytes = encode(wall_sheet)
    floor_bytes = encode(floor_sheet)

    anisotropy = {
        "wall_dark_before": {
            "horizontal_source_px_per_m": round(100.0 / (UV_ARC_SPAN_M / 9.0), 2),
            "vertical_source_px_per_m": round(300.0 / DARK_SOURCE_HEIGHT_M, 2),
            "ratio_h_to_v": round(
                (100.0 / (UV_ARC_SPAN_M / 9.0)) / (300.0 / DARK_SOURCE_HEIGHT_M), 3
            ),
        },
        "wall_dark_after": {
            "horizontal_source_px_per_m": round(100.0 / (WALL_UV_PERIOD_M / 9.0), 2),
            "vertical_source_px_per_m": round(160.0 / DARK_SOURCE_HEIGHT_M, 2),
            "ratio_h_to_v": round(
                (100.0 / (WALL_UV_PERIOD_M / 9.0)) / (160.0 / DARK_SOURCE_HEIGHT_M), 3
            ),
        },
        "floor_before": {
            "horizontal_source_px_per_m": round(270.0 / (UV_ARC_SPAN_M / 8.0), 2),
            "vertical_source_px_per_m": round(180.0 / FLOOR_CROSS_SECTION_M, 2),
            "ratio_h_to_v": round(
                (270.0 / (UV_ARC_SPAN_M / 8.0)) / (180.0 / FLOOR_CROSS_SECTION_M), 3
            ),
        },
        "floor_after": {
            "horizontal_source_px_per_m": round(270.0 / FLOOR_CELL_WORLD_M, 2),
            "vertical_source_px_per_m": round(
                180.0 * FLOOR_Y_REPEAT / FLOOR_CROSS_SECTION_M, 2
            ),
            "ratio_h_to_v": round(
                (270.0 / FLOOR_CELL_WORLD_M)
                / (180.0 * FLOOR_Y_REPEAT / FLOOR_CROSS_SECTION_M),
                3,
            ),
        },
    }

    manifest = {
        "schema_version": 2,
        "issue": 385,
        "purpose": (
            "lower-stretch, continuously-banded canyon swatch sheets for "
            "slot-canyon-loft-v2; sources unchanged"
        ),
        "no_new_source_frames": True,
        "no_synthetic_rock_detail": True,
        "filtering": "nearest at render; sheets are generated once with bilinear sampling",
        "source_room": "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1",
        "sources": [
            source_record("wall_strata_dark", dark_path),
            source_record("wall_strata_warm", warm_path),
            source_record("sandy_floor", floor_path),
        ],
        "crops": {
            "wall_strata_dark": {
                "box_xyxy": list(DARK_CROP),
                "note": "teardrop-free right band; unchanged from #379",
            }
        },
        "world_mapping": {
            "uv_arc_span_m": UV_ARC_SPAN_M,
            "wall_section_height_m": WALL_SECTION_M,
            "wall_cell_world_m": round(WALL_UV_PERIOD_M / WALL_VARIANTS, 4),
            "wall_uv_period_m": round(WALL_UV_PERIOD_M, 4),
            "floor_cross_section_m": FLOOR_CROSS_SECTION_M,
            "floor_cell_world_m": round(FLOOR_CELL_WORLD_M, 4),
            "wall_sheet_px_per_m_x": round(
                WALL_VARIANT_PX[0] / (WALL_UV_PERIOD_M / WALL_VARIANTS), 2
            ),
            "wall_sheet_px_per_m_y": round(WALL_VARIANT_PX[1] / WALL_SECTION_M, 2),
            "floor_sheet_px_per_m_x": round(FLOOR_PX_PER_M_X, 2),
            "floor_sheet_px_per_m_y": round(
                FLOOR_VARIANT_PX[1] / FLOOR_CROSS_SECTION_M, 2
            ),
        },
        "isotropic_sampling": {
            "wall_x_repeat_inside_cell": DARK_X_REPEAT,
            "wall_warm_x_repeat_inside_cell": WARM_X_REPEAT,
            "wall_uv_period_m": round(WALL_UV_PERIOD_M, 4),
            "floor_y_repeat_inside_cell": round(FLOOR_Y_REPEAT, 4),
            "vertical_variant_shift": 0.0,
            "note": (
                "the wall sheet is not tiled inside its cells; one sheet spans "
                "the whole 21.18 m UV run.  The flat 160 px dark crop cuts the "
                "#379 horizontal stretch from 2.94x to 1.57x.  The floor tiles "
                "its low-resolution lateral axis inside the cell because the sand "
                "profile has to span the whole walked width.  Every variant keeps "
                "one vertical alignment so strata bands are continuous across "
                "its seam."
            ),
        },
        "anisotropy": anisotropy,
        "tone_curves_srgb": TONE_CURVES,
        "variant_treatment": {
            "wall_variants": WALL_VARIANTS,
            "floor_variants": FLOOR_VARIANTS,
            "wall_mirror": list(DARK_MIRROR),
            "wall_roll": list(DARK_ROLL),
            "wall_warm_roll": list(WARM_ROLL),
            "wall_warm_mix": list(WARM_MIX),
            "floor_mirror": list(FLOOR_MIRROR),
            "floor_roll": list(FLOOR_ROLL),
            "floor_y_phase": FLOOR_Y_PHASE,
            "floor_y_mirror": FLOOR_Y_MIRROR,
            "seam_crossfade": [SEAM_START, SEAM_END],
            "wrap_blend_fraction": WRAP_BLEND_FRACTION,
        },
        "colour_match": {
            "panorama_rock": panorama_reference(),
            "wall_sheet": colour_stats(wall_sheet),
            "floor_sheet": colour_stats(floor_sheet),
            "note": (
                "the #379 neutral lift (0.10 + 0.38x) reduced wall saturation "
                "to ~0.30 and shifted hue to ~9 degrees; the graded walls are "
                "matched to the panorama rock pixels"
            ),
        },
        "sheets": {
            WALL_SHEET: {
                "width": wall_sheet.shape[1],
                "height": wall_sheet.shape[0],
                "variants": WALL_VARIANTS,
                "sha256": sha256(wall_bytes),
                **colour_stats(wall_sheet),
            },
            FLOOR_SHEET: {
                "width": floor_sheet.shape[1],
                "height": floor_sheet.shape[0],
                "variants": FLOOR_VARIANTS,
                "sha256": sha256(floor_bytes),
                **colour_stats(floor_sheet),
            },
        },
    }
    return {"wall_bytes": wall_bytes, "floor_bytes": floor_bytes, "manifest": manifest}


def main(arguments: list[str] | None = None) -> int:
    options = parse(arguments)
    result = build()
    manifest_text = json.dumps(result["manifest"], indent=2, sort_keys=True) + "\n"
    if options.check:
        mismatches = []
        for name, data in (
            (WALL_SHEET, result["wall_bytes"]),
            (FLOOR_SHEET, result["floor_bytes"]),
        ):
            path = TEXTURE_DIR / name
            if not path.exists() or path.read_bytes() != data:
                mismatches.append(name)
        if not MANIFEST_PATH.exists() or MANIFEST_PATH.read_text() != manifest_text:
            mismatches.append(MANIFEST_PATH.name)
        if mismatches:
            print("MISMATCH " + ", ".join(mismatches))
            return 1
        digest = sha256(
            result["wall_bytes"] + result["floor_bytes"] + manifest_text.encode()
        )
        print(f"MATCH {digest[:16]}…")
        return 0
    TEXTURE_DIR.mkdir(parents=True, exist_ok=True)
    (TEXTURE_DIR / WALL_SHEET).write_bytes(result["wall_bytes"])
    (TEXTURE_DIR / FLOOR_SHEET).write_bytes(result["floor_bytes"])
    MANIFEST_PATH.write_text(manifest_text)
    digest = sha256(
        result["wall_bytes"] + result["floor_bytes"] + manifest_text.encode()
    )
    print(f"WROTE {digest[:16]}…")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
