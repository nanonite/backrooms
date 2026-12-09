#!/usr/bin/env python3
"""Generate the deterministic ``geometry_spec.json`` for the #385 candidate.

The geometry, stations, matched poses, strata field and vertex-AO bake are
carried over from ``slot-canyon-vertex-ao-v1`` (issue 381) unchanged.  This
generator only rewrites the blocks that describe the three #385 fixes:

* the open-sky background treatment for the dark wedge,
* the isotropic wall/floor UV period and the new swatch sheets,
* the measured colour grade,

and it pins the new sheet manifest.  Running it twice must produce the same
bytes; ``--check`` compares against the committed file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SOURCE_SLUG = "video-22909eb734e4d8e2"
ROOMS = ROOT / "godot_walk/source_library/sources" / SOURCE_SLUG / "rooms"
PREVIOUS_ROOM = ROOMS / "slot-canyon-vertex-ao-v1"
CANDIDATE_ROOM = ROOMS / "slot-canyon-loft-v2"
PREVIOUS_SPEC = PREVIOUS_ROOM / "geometry_spec.json"
MANIFEST_PATH = CANDIDATE_ROOM / "textures/swatch_atlas_manifest.json"
SPEC_PATH = CANDIDATE_ROOM / "geometry_spec.json"

CANDIDATE_ID = "slot-canyon-loft-v2"
ISSUE = 385

# The wall sheet is mapped across the whole 21.18 m UV run: nine 2.353 m cells,
# each 256 px wide.  The dark band is cropped to its flat lower 160 px, so the
# #379 horizontal stretch (100 px over 2.35 m vs 300 px over 2.4 m) drops from
# 2.94x to 1.57x and the wall never repeats.
WALL_UV_PERIOD_M = 21.1795
WALL_CELL_WORLD_M = 2.3533
WALL_SOURCE_PX_PER_M = 42.49
WALL_SHEET_PX_PER_M = 108.77


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text())


def relative(path: Path) -> str:
    return str(path.relative_to(ROOT))


def build_spec() -> dict:
    spec = load_json(PREVIOUS_SPEC)
    manifest = load_json(MANIFEST_PATH)
    previous_spec_bytes = PREVIOUS_SPEC.read_bytes()
    manifest_bytes = MANIFEST_PATH.read_bytes()
    uv = spec["loft"]["uv"]
    uv["mode"] = (
        "u = path arc length with one wall-sheet run across the whole 21.18 m "
        "path (nine 2.35 m cells); v = ring cross-section (wall height above "
        "floor, floor lateral distance); no per-box or per-ring restart"
    )
    uv["note"] = (
        "the wall sheet no longer repeats.  The dark band is cropped to its flat "
        "lower 160 px, which halves the #379 horizontal stretch from 2.94x to "
        "1.57x; every variant shares one vertical alignment so horizontal strata "
        "run continuously across a cell seam.  The floor sheet mirror-tiles its "
        "180 px source three times across the 5.0 m cross-section instead of "
        "stretching it"
    )
    uv["repeat"] = "none within the path; one sheet spans the 21.18 m run"
    uv["u_repeat_period_m"] = WALL_UV_PERIOD_M
    uv["wall_cell_world_m"] = WALL_CELL_WORLD_M
    uv["wall_source_px_per_metre"] = WALL_SOURCE_PX_PER_M
    uv["wall_sheet_px_per_metre"] = WALL_SHEET_PX_PER_M
    uv["floor_lateral_mirror_repeat"] = 3
    uv["vertical_variant_shift"] = 0.0
    uv["swatch_variety"] = (
        "deterministic horizontal mirror/phase variants with one shared vertical "
        "alignment and a dark-to-warm vertical cross-fade; the teardrop-free band "
        "of wall_strata_dark is used and every sheet is graded so no pixel is pure "
        "black and the chroma matches the source panorama rock"
    )
    uv["swatch_manifest_path"] = relative(MANIFEST_PATH)
    uv["swatch_manifest_sha256"] = sha256(manifest_bytes)

    spec["candidate_id"] = CANDIDATE_ID
    spec["issue"] = ISSUE
    spec["variant_of"] = "slot-canyon-vertex-ao-v1"
    spec["summary"]["uv_wall_variants"] = manifest["sheets"]["wall_section_sheet.png"][
        "variants"
    ]
    spec["summary"]["uv_floor_variants"] = manifest["sheets"]["floor_sheet.png"][
        "variants"
    ]
    spec["summary"]["wall_uv_period_m"] = WALL_UV_PERIOD_M
    spec["summary"]["wall_source_px_per_metre"] = WALL_SOURCE_PX_PER_M
    spec["summary"]["wall_before_horizontal_px_per_metre"] = manifest["anisotropy"][
        "wall_dark_before"
    ]["horizontal_source_px_per_m"]
    spec["summary"]["floor_before_horizontal_px_per_metre"] = manifest["anisotropy"][
        "floor_before"
    ]["horizontal_source_px_per_m"]
    spec["summary"]["floor_after_vertical_px_per_metre"] = manifest["anisotropy"][
        "floor_after"
    ]["vertical_source_px_per_m"]
    spec["summary"]["wall_sheet_mean_saturation"] = manifest["sheets"][
        "wall_section_sheet.png"
    ]["mean_saturation"]
    spec["summary"]["wall_sheet_median_hue_degrees"] = manifest["sheets"][
        "wall_section_sheet.png"
    ]["median_hue_degrees"]

    derived = spec["derived_from"]
    derived["previous_room"] = "slot-canyon-vertex-ao-v1"
    derived["previous_spec_path"] = relative(PREVIOUS_SPEC)
    derived["previous_spec_sha256"] = sha256(previous_spec_bytes)
    derived["swatch_manifest_path"] = relative(MANIFEST_PATH)
    derived["swatch_manifest_sha256"] = sha256(manifest_bytes)
    derived["swatch_sheet_builder"] = relative(
        ROOT
        / "godot_walk/evidence/2026-12-09-canyon-fix-v2/scripts/build_fix_sheets.py"
    )
    derived["diagnosis_fixture"] = relative(
        ROOT / "godot_walk/evidence/2026-12-09-canyon-fix-v2/fixture/diagnose_wedge.gd"
    )

    spec["loft"]["open_sky"] = {
        "mode": "custom equirectangular sky shader; panorama below a fixed elevation, warm-to-blue sky above it",
        "shader_path": "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/shaders/open_sky.gdshader",
        "panorama_path": "res://source_library/sources/video-22909eb734e4d8e2/hunyuan/attempt-001/panorama/panorama.png",
        "panorama_role": "camera-centred horizon backdrop; the sky shader only replaces the upper hemisphere the slot opens onto",
        "sky_start_elevation_degrees": 10.0,
        "sky_end_elevation_degrees": 24.0,
        "horizon_sky_colour_srgb": [0.93, 0.86, 0.78],
        "zenith_sky_colour_srgb": [0.52, 0.68, 0.84],
        "why": (
            "the dark wedge is the camera-centred panorama's own dark canyon wall "
            "seen through the open top: ray probes hit no triangle and the "
            "panorama at 14-38 degrees elevation is 20-70/255 dark rock.  "
            "Replacing the upper hemisphere with lit sky is the open-sky "
            "treatment the real slot shows, and it cannot hide geometry because "
            "every visible rim stays a mesh triangle"
        ),
    }
    spec["loft"]["colour_grade"] = {
        "mode": "per-channel affine grade with a small tinted floor, matched to the panorama rock pixels",
        "curves": manifest["tone_curves_srgb"],
        "panorama_rock": manifest["colour_match"]["panorama_rock"],
        "wall_sheet": manifest["colour_match"]["wall_sheet"],
        "floor_sheet": manifest["colour_match"]["floor_sheet"],
        "why": (
            "the #379 neutral lift (0.10 + 0.38 x) added the same constant to "
            "every channel, which dropped the wall saturation from 0.66 to 0.30 "
            "and pulled the hue to 9 degrees; the graded wall is 0.61 saturation "
            "and 13.7 degrees, close to the panorama's 0.55 and 12.9"
        ),
    }
    spec["loft"]["fixes"] = {
        "issue": ISSUE,
        "dark_wedge": {
            "diagnosis": "background, not geometry",
            "evidence": "fixture/diagnose_wedge.gd: all wedge probes in the spawn (elevation 14-38 deg) and walk_02_turn (20-28 deg) poses hit no triangle; the same rays land on the panorama's dark canyon wall (20-70/255)",
            "treatment": "open-sky sky shader above 10-24 degrees elevation",
        },
        "horizontal_streaking": {
            "diagnosis": "anisotropic source sampling plus per-variant vertical window shifts",
            "before": "wall 42.5 px/m horizontally vs 125 px/m vertically (2.94x stretch); floor 36 px/m laterally vs 102 px/m along the path (2.83x stretch); variant vertical shifts of 0.12-0.48 broke the strata alignment at every 2.24 m cell seam",
            "after": "wall 125 px/m both axes; floor 108 vs 102 px/m; one shared vertical alignment",
        },
        "colour_grade": {
            "diagnosis": "neutral black-point lift desaturated the wall crop and pulled the hue red",
            "before": "wall sheet saturation 0.377, hue 9.2 deg, mean luminance 0.221",
            "after": "wall sheet saturation 0.610, hue 13.7 deg, mean luminance 0.223 (panorama rock 0.545 / 12.9 / 0.207)",
        },
        "end_caps": {
            "decision": "kept unchanged",
            "why": "the two cap fans are not visible from any of the nine matched poses, and no probe ever hits one; changing them would move the geometry and invalidate the #381 bake for no visible gain",
            "triangle_count": 2882,
        },
    }
    return spec


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)
    spec = build_spec()
    text = json.dumps(spec, indent="\t") + "\n"
    data = text.encode()
    if options.check:
        if not SPEC_PATH.exists() or SPEC_PATH.read_bytes() != data:
            print("MISMATCH")
            return 1
        print(f"MATCH {sha256(data)[:16]}…")
        return 0
    CANDIDATE_ROOM.mkdir(parents=True, exist_ok=True)
    SPEC_PATH.write_bytes(data)
    print(f"WROTE {sha256(data)[:16]}…")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
