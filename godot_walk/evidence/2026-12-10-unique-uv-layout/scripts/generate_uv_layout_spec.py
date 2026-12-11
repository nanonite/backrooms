#!/usr/bin/env python3
"""Generate the issue-395 ``geometry_spec.json`` for ``slot-canyon-loft-v3-unique``.

The geometry, stations, matched poses, strata field, open-sky treatment and
vertex-AO bake are carried over from ``slot-canyon-loft-v2`` untouched.  This
generator rewrites only the UV block:

* ``uv_layout`` becomes ``unique_two_sided``, selecting the new spec-driven
  layout in the v3 loft builder;
* the wall atlas is declared as a 4 608 x 512 side split, with the left wall in
  u in [0.0, 0.5] and the right wall in u in [0.5, 1.0];
* u is the per-column path arc length normalised by the longest column on each
  side, and v is the per-ring accumulated cross-section arc from the floor edge
  normalised by the maximum section arc.

The declared spans come from ``uv_layout_model.py`` (a float64 model of the
same ring sweep), so ``test_unique_uv_layout.py`` can compare the GDScript
metrics against them.  Running the generator twice must produce the same bytes;
``--check`` compares against the committed file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-unique-uv-layout"
sys.path.insert(0, str(EVIDENCE / "scripts"))

import uv_layout_model as model

SOURCE_SLUG = "video-22909eb734e4d8e2"
ROOMS = ROOT / "godot_walk/source_library/sources" / SOURCE_SLUG / "rooms"
PREVIOUS_ROOM = ROOMS / "slot-canyon-loft-v2"
CANDIDATE_ROOM = ROOMS / "slot-canyon-loft-v3-unique"
PREVIOUS_SPEC = PREVIOUS_ROOM / "geometry_spec.json"
MANIFEST_PATH = CANDIDATE_ROOM / "textures/swatch_atlas_manifest.json"
SPEC_PATH = CANDIDATE_ROOM / "geometry_spec.json"

CANDIDATE_ID = "slot-canyon-loft-v3-unique"
ISSUE = 395
WALL_SHEET_PX = (4608, 512)
WALL_SIDE_PX = 2304
FLOOR_SHEET_PX = (2048, 448)
TARGET_MAX_DENSITY_RATIO = 2.0


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def relative(path: Path) -> str:
    return str(path.relative_to(ROOT))


def density_block(density: dict) -> dict:
    block: dict = {
        "target_max_over_min": TARGET_MAX_DENSITY_RATIO,
        "unit": "texels per metre (geometric mean of the u and v axes)",
    }
    for surface, stats in density.items():
        block[surface] = {
            key: round(value, 4) if isinstance(value, float) else value
            for key, value in stats.items()
        }
    return block


def build_spec() -> dict:
    spec = load_json(PREVIOUS_SPEC)
    manifest = load_json(MANIFEST_PATH)
    previous_spec_bytes = PREVIOUS_SPEC.read_bytes()
    manifest_bytes = MANIFEST_PATH.read_bytes()
    uv = spec["loft"]["uv"]
    spans = model.unique_uv_model(load_json(PREVIOUS_SPEC))

    uv["uv_layout"] = "unique_two_sided"
    uv["mode"] = (
        "one unique wall atlas per side: u = per-column path arc length normalised "
        "by the longest column on that side, with each column centred in its half "
        "so no end row collapses (left in [0.0, 0.5], right in [0.5, 1.0]); v = "
        "per-ring accumulated cross-section arc from the floor edge normalised by "
        "the maximum section arc; the floor keeps path arc length and lateral "
        "distance on its own sheet"
    )
    uv["note"] = (
        "the #385 swatch mapped both walls onto the same u, so a fused texture "
        "could not hold distinct left and right surfaces and the waist/overhang "
        "slivers collapsed in v.  This layout gives each wall its own half of a "
        "4608 x 512 atlas and makes the v axis proportional to the real section "
        "arc, which brings the measured wall texel density inside 2x"
    )
    uv["repeat"] = "none; each side owns one unique half of the 4608 px wall atlas"
    uv["u_parameter"] = "per_column_path_arc_length"
    uv["u_spans_m"] = {
        "left": round(spans["left_span_m"], 4),
        "right": round(spans["right_span_m"], 4),
        "floor": round(spans["floor_span_m"], 4),
    }
    uv["v_parameter"] = {
        "cap": "ring_lateral_and_height_plane",
        "floor": "ring_lateral_distance",
        "lower": "per_ring_accumulated_section_arc_from_floor",
        "upper": "per_ring_accumulated_section_arc_from_floor",
    }
    uv["v_spans_m"] = {
        "left": round(spans["left_section_span_m"], 4),
        "right": round(spans["right_section_span_m"], 4),
    }
    uv["wall_sheet_px"] = list(WALL_SHEET_PX)
    uv["wall_side_px"] = WALL_SIDE_PX
    uv["side_ranges"] = {"left": [0.0, 0.5], "right": [0.5, 1.0]}
    uv["wall_variants"] = int(manifest["sheets"]["wall_section_sheet.png"]["variants"])
    uv["wall_variants_per_side"] = int(manifest["side_split"]["variants_per_side"])
    uv["wall_sheet_px_per_metre_per_side"] = round(WALL_SIDE_PX / 21.1795, 3)
    uv["texel_density"] = density_block(spans["density"])
    uv["swatch_manifest_path"] = relative(MANIFEST_PATH)
    uv["swatch_manifest_sha256"] = sha256(manifest_bytes)

    spec["candidate_id"] = CANDIDATE_ID
    spec["issue"] = ISSUE
    spec["variant_of"] = "slot-canyon-loft-v2"
    spec["summary"]["uv_layout"] = "unique_two_sided"
    spec["summary"]["wall_atlas_px"] = list(WALL_SHEET_PX)
    spec["summary"]["wall_atlas_side_px"] = WALL_SIDE_PX
    spec["summary"]["wall_atlas_px_per_metre_per_side"] = round(
        WALL_SIDE_PX / 21.1795, 3
    )
    spec["summary"]["uv_wall_variants"] = uv["wall_variants"]
    spec["summary"]["uv_floor_variants"] = manifest["sheets"]["floor_sheet.png"][
        "variants"
    ]
    spec["summary"]["texel_density_target_max_ratio"] = TARGET_MAX_DENSITY_RATIO
    for surface, stats in spans["density"].items():
        spec["summary"][f"texel_density_{surface}_min"] = round(stats["min"], 3)
        spec["summary"][f"texel_density_{surface}_median"] = round(stats["median"], 3)
        spec["summary"][f"texel_density_{surface}_max"] = round(stats["max"], 3)

    derived = spec["derived_from"]
    derived["previous_room"] = "slot-canyon-loft-v2"
    derived["previous_spec_path"] = relative(PREVIOUS_SPEC)
    derived["previous_spec_sha256"] = sha256(previous_spec_bytes)
    derived["swatch_manifest_path"] = relative(MANIFEST_PATH)
    derived["swatch_manifest_sha256"] = sha256(manifest_bytes)
    derived["sheet_builder"] = relative(EVIDENCE / "scripts/build_unique_sheets.py")
    derived["uv_layout_model"] = relative(EVIDENCE / "scripts/uv_layout_model.py")
    derived["spec_generator"] = relative(
        EVIDENCE / "scripts/generate_uv_layout_spec.py"
    )
    derived["report"] = relative(EVIDENCE / "REPORT.md")

    comparison = spec["comparison_rooms"]
    comparison.insert(
        0,
        {
            "geometry": "byte-identical loft with the #385 swatch UV layout (the direct before scene)",
            "room_id": "slot-canyon-loft-v2",
            "scene": "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/room.tscn",
        },
    )
    spec["loft"]["fixes"]["unique_uv_layout"] = {
        "issue": ISSUE,
        "diagnosis": "#394 fused left and right walls into one texel because the swatch mapped both onto the same u; G5's minimum failed on the waist/overhang slivers because v was uniform in height",
        "treatment": "unique two-sided atlas with per-column path u and per-ring section-arc v",
        "geometry": "unchanged: the same 2 882 triangles, stations, rings, strata and vertex-AO bake as slot-canyon-loft-v2",
        "wall_atlas_px": list(WALL_SHEET_PX),
        "side_ranges": {"left": [0.0, 0.5], "right": [0.5, 1.0]},
        "target_max_over_min": TARGET_MAX_DENSITY_RATIO,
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
