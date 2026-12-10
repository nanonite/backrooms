#!/usr/bin/env python3
"""Audit the source texel density of every measured-loft swatch surface.

Reads the committed swatch manifests and the #385/#383 geometry specs (read
only) and derives, per surface:

* the sheet's own output density in px/m;
* the unique source crop's density in px/m (repeat/tiling excluded, because a
  repeat adds no information);
* unique source pixels per output texel;
* the source shortfall factor (how many times the crop is enlarged);
* what a 1080p and 2160p camera at the same crop would supply;
* the equivalent source height for the #386 4.8 m research patch.

It also records the 512x256 Hunyuan panorama angular resolution, because for
the hall that generated panorama is the only swatch source.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder"
OUTPUT_PATH = EVIDENCE / "provenance/pipeline_density.json"

CANYON = ROOT / "godot_walk/source_library/sources/video-22909eb734e4d8e2"
HALL = ROOT / "godot_walk/source_library/sources/video-ccf9722164a0bdc8"

#: The four measured-loft surfaces, with the physical span each sheet covers.
#: The source crop sizes and physical spans come from the committed manifests
#: and the #385/#383 build constants; they are restated here so the arithmetic
#: is auditable without importing a capture fixture.
SURFACES = [
    {
        "room": "slot-canyon-loft-v2",
        "surface": "canyon wall",
        "sheet": "wall_section_sheet.png",
        "sheet_px": [2304, 512],
        "span_m": [21.1795, 4.8],
        "source": "direct 720p frame crop wall_strata_dark, flat lower 160 px",
        "source_crop_px": [100, 160],
        "source_physical_m": [2.3533, 2.4],
        "source_height_relative_to_720p": 160 / 720.0,
        "unique_source": True,
        "manifest": "godot_walk/source_library/sources/"
        "video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/textures/"
        "swatch_atlas_manifest.json",
    },
    {
        "room": "slot-canyon-loft-v2",
        "surface": "canyon floor",
        "sheet": "floor_sheet.png",
        "sheet_px": [2048, 448],
        "span_m": [20.1795, 5.0],
        "source": "direct 720p frame crop sandy_floor, mirror-tiled 3x laterally",
        "source_crop_px": [270, 180],
        "source_physical_m": [2.52, 5.0],
        "source_height_relative_to_720p": 180 / 720.0,
        "unique_source": True,
        "tiled_repeat": 3.0,
        "manifest": "godot_walk/source_library/sources/"
        "video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/textures/"
        "swatch_atlas_manifest.json",
    },
    {
        "room": "industrial-hall-loft-v1",
        "surface": "hall wall",
        "sheet": "wall_section_sheet.png",
        "sheet_px": [2048, 448],
        "span_m": [25.0898, 4.5],
        "source": "64x64 crop of the 512x256 Hunyuan panorama, 8 variants",
        "source_crop_px": [64, 64],
        "source_physical_m": [25.0898 / 8.0, 4.5],
        "source_height_relative_to_720p": None,
        "unique_source": True,
        "variants": 8,
        "manifest": "godot_walk/source_library/sources/"
        "video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/textures/"
        "swatch_atlas_manifest.json",
    },
    {
        "room": "industrial-hall-loft-v1",
        "surface": "hall floor",
        "sheet": "floor_sheet.png",
        "sheet_px": [1536, 192],
        "span_m": [25.0898, 12.0],
        "source": "168x74 crop of the 512x256 Hunyuan panorama, 6 variants",
        "source_crop_px": [168, 74],
        "source_physical_m": [25.0898 / 6.0, 12.0],
        "source_height_relative_to_720p": None,
        "unique_source": True,
        "variants": 6,
        "manifest": "godot_walk/source_library/sources/"
        "video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/textures/"
        "swatch_atlas_manifest.json",
    },
    {
        "room": "industrial-hall-loft-v1",
        "surface": "hall ceiling",
        "sheet": "ceiling_sheet.png",
        "sheet_px": [1536, 160],
        "span_m": [25.0898, 12.0],
        "source": "176x72 crop of the 512x256 Hunyuan panorama, 6 variants",
        "source_crop_px": [176, 72],
        "source_physical_m": [25.0898 / 6.0, 12.0],
        "source_height_relative_to_720p": None,
        "unique_source": True,
        "variants": 6,
        "manifest": "godot_walk/source_library/sources/"
        "video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/textures/"
        "swatch_atlas_manifest.json",
    },
]


def sha256(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


def surface_record(surface: dict) -> dict:
    sheet_width, sheet_height = surface["sheet_px"]
    span_u, span_v = surface["span_m"]
    output_density = [sheet_width / span_u, sheet_height / span_v]

    crop_width, crop_height = surface["source_crop_px"]
    source_span_u, source_span_v = surface["source_physical_m"]
    source_density = [crop_width / source_span_u, crop_height / source_span_v]
    px_per_output_texel = [
        source_density[0] / output_density[0],
        source_density[1] / output_density[1],
    ]
    shortfall = [
        output_density[0] / source_density[0],
        output_density[1] / source_density[1],
    ]
    projected = {}
    if surface["unique_source"]:
        projected["1080p"] = [
            round(source_density[0] * 1.5, 3),
            round(source_density[1] * 1.5, 3),
        ]
        projected["2160p"] = [
            round(source_density[0] * 3.0, 3),
            round(source_density[1] * 3.0, 3),
        ]
    record = {
        "room": surface["room"],
        "surface": surface["surface"],
        "sheet": surface["sheet"],
        "sheet_px": surface["sheet_px"],
        "span_m": surface["span_m"],
        "output_density_px_per_m": [round(value, 3) for value in output_density],
        "source": surface["source"],
        "source_crop_px": surface["source_crop_px"],
        "source_physical_m": [
            round(value, 4) for value in surface["source_physical_m"]
        ],
        "source_density_px_per_m": [round(value, 3) for value in source_density],
        "unique_source_px_per_output_texel": [
            round(value, 4) for value in px_per_output_texel
        ],
        "source_shortfall_factor": [round(value, 3) for value in shortfall],
        "projected_density_same_crop": projected,
        "equivalent_source_height_px_for_4p8m_by_axis": [
            round(source_density[0] * 4.8, 1),
            round(source_density[1] * 4.8, 1),
        ],
        "equivalent_source_height_px_for_4p8m": round(min(source_density) * 4.8, 1),
        "manifest": surface["manifest"],
        "manifest_sha256": sha256(ROOT / surface["manifest"]),
    }
    if "tiled_repeat" in surface:
        record["tiled_repeat"] = surface["tiled_repeat"]
        record["realised_density_with_repeat_px_per_m"] = [
            round(source_density[0] * surface["tiled_repeat"], 3),
            round(source_density[1], 3),
        ]
        record["repeat_adds_information"] = False
    return record


def panorama_record() -> dict:
    path = HALL / "hunyuan/attempt-005/panorama/panorama.png"
    from PIL import Image

    with Image.open(path) as image:
        width, height = image.size
    angular_x = 360.0 / width
    angular_y = 180.0 / height
    return {
        "path": str(path.relative_to(ROOT)),
        "sha256": sha256(path),
        "size_px": [width, height],
        "degrees_per_pixel": [round(angular_x, 4), round(angular_y, 4)],
        "millimetres_per_pixel_at_2m": round(
            2000.0 * 3.141592653589793 / 180.0 * angular_x, 2
        ),
        "millimetres_per_pixel_at_5m": round(
            5000.0 * 3.141592653589793 / 180.0 * angular_x, 2
        ),
        "note": "The hall swatches are crops of this generated 512x256 panorama; #382 measured the panorama generator at 1.56 GiB / 262.7 s and #384 showed its depth is internally consistent but not a measurement of the filmed slot.",
    }


def build() -> dict:
    return {
        "schema_version": 1,
        "issue": 386,
        "purpose": "measured source texel density of the existing measured-loft swatches",
        "method": "unique crop pixels divided by the physical span each crop covers; repeat/tiling excluded from the information density",
        "surfaces": [surface_record(surface) for surface in SURFACES],
        "hunyuan_panorama": panorama_record(),
        "source_videos": [
            {
                "source": "video-22909eb734e4d8e2",
                "path": "data/videos/Antelope Canyon in 4K - World's Most Iconic Slot Canyon - UHD 4K.mp4",
                "size_px": [1280, 720],
                "sha256": json.loads((CANYON / "source_manifest.json").read_text())[
                    "canonical_video"
                ]["sha256"],
            },
            {
                "source": "video-ccf9722164a0bdc8",
                "path": "data/videos/GoPro Awards_ Haunting FPV Drone Flight Through Abandoned Building.mp4",
                "size_px": [1280, 720],
                "sha256": json.loads((HALL / "source_manifest.json").read_text())[
                    "canonical_video"
                ]["sha256"],
            },
        ],
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)
    payload = json.dumps(build(), indent=2, sort_keys=True) + "\n"
    if options.check:
        if not OUTPUT_PATH.exists() or OUTPUT_PATH.read_text() != payload:
            print(f"DRIFT {OUTPUT_PATH.relative_to(ROOT)}")
            return 1
        print(f"MATCH {OUTPUT_PATH.relative_to(ROOT)}")
        return 0
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(payload)
    print(f"WROTE {OUTPUT_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
