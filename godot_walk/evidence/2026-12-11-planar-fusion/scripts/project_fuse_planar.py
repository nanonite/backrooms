#!/usr/bin/env python3
"""Bake the density-matched, no-upsample fusion onto the unique hall mesh.

The wall sheet is side-split (left wall in the first half, right wall in the
second) and sized from the measured 720p source density.  Floor and ceiling
keep their own full-width sheets.  Faces the source cannot support at the
chosen output density fall back to the library swatch and are counted, exactly
as #397 does.

The fused sheets are third-party derivatives and stay under
/mnt/sharedOs/backrooms-track-a-runtime/planar-fusion/.  The repository keeps
only the receipt, hashes and small review crops.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python project_fuse_planar.py
"""

from __future__ import annotations

import fusion_match as match
import planar_common as common

TEXTURE_DIR = common.RUNTIME / "rooms/industrial_hall_matched/textures"
SHEET_NAMES = {
    "wall": "wall_section_sheet.png",
    "floor": "floor_sheet.png",
    "ceiling": "ceiling_sheet.png",
}


def sheet_px(resolution: dict, surface: str) -> tuple[int, int]:
    return tuple(resolution["chosen_sheets_px"][surface])


def surface_receipt(
    surface: str,
    triangles,
    summary: dict,
    sheet: tuple[int, int],
    bake: dict,
) -> dict:
    output = match.output_density(triangles, sheet)
    classes = match.classify_faces(summary, output)
    receipt = match.density_receipt(triangles, summary, output, classes)
    receipt["surface"] = surface
    receipt["sheet_px"] = list(sheet)
    receipt["bake"] = {
        "coverage_fraction": bake["coverage_fraction"],
        "hole_fraction": bake["holes"]["hole_fraction"],
        "holes_method": bake["holes"]["method"],
        "mean_hits_per_covered_texel": bake["mean_hits_per_covered_texel"],
        "chosen_views": bake["chosen_histogram"],
    }
    return receipt


def main() -> int:
    match.ensure_runtime()
    TEXTURE_DIR.mkdir(parents=True, exist_ok=True)
    resolution = common.read_json(common.PROVENANCE / "atlas_resolution.json")
    cameras = common.load_cameras()
    images = common.frame_images(cameras)
    sharpness = match.frame_sharpness(images)
    gradients = {
        name: match.projection.gradient_magnitude(image)
        for name, image in images.items()
    }
    assets = common.surface_assets()
    depths = common.depths(cameras, assets["all"])

    original = match.projection.MAX_VIEWS
    match.projection.MAX_VIEWS = 64
    try:
        candidates = {
            surface: match.projection.triangle_candidates(
                assets[surface], cameras, depths
            )
            for surface in ("wall", "floor", "ceiling")
        }
    finally:
        match.projection.MAX_VIEWS = original
    summaries = {
        surface: match._summarise_candidates(assets[surface], candidates[surface])
        for surface in ("wall", "floor", "ceiling")
    }

    fallbacks = common.fallback_sheets()
    fallbacks["wall"] = common.unique_wall_fallback()
    receipts = {}
    sheets = {}
    for surface in ("wall", "floor", "ceiling"):
        size = sheet_px(resolution, surface)
        bake = match.bake_matched(
            assets[surface],
            cameras,
            images,
            gradients,
            sharpness,
            depths,
            size,
            candidates=candidates[surface],
            fallback=fallbacks[surface],
        )
        sheets[surface] = bake["sheet"]
        out = TEXTURE_DIR / SHEET_NAMES[surface]
        common.base.save_rgb(out, bake["sheet"])
        receipts[surface] = surface_receipt(
            surface, assets[surface], summaries[surface], size, bake
        )
        print(
            f"FUSED {surface} sheet={size} "
            f"sampled_area={receipts[surface]['sampled']['area_m2']} "
            f"coverage={bake['coverage_fraction']} "
            f"g5={receipts[surface]['gate_g5_sampled_pass']}"
        )

    payload = {
        "schema_version": 1,
        "issue": 402,
        "status": "density-matched unique-UV fusion baked; masks and fallbacks counted",
        "source": {
            "width": 1280,
            "height": 720,
            "resolution_label": "720p",
            "frames": 20,
        },
        "atlas": {
            surface: list(sheet_px(resolution, surface))
            for surface in ("wall", "floor", "ceiling")
        },
        "receipts": receipts,
        "sheets": {
            surface: {
                "path": str(TEXTURE_DIR / SHEET_NAMES[surface]),
                "sha256": common.sha256_file(TEXTURE_DIR / SHEET_NAMES[surface]),
                "shape": list(sheets[surface].shape),
            }
            for surface in sheets
        },
        "method": {
            "wall_layout": "unique_two_sided (left u[0,.5], right u[.5,1])",
            "floor_layout": "full-width sheet, path arc u, cross-section v",
            "ceiling_layout": "full-width sheet, path arc u, cross-section v",
            "walkable_radius_m": 0.0,
            "fusion": (
                "top-4 views per face, robust weighted mean; weight = "
                "(px_per_m/100)^2 * (0.2 + gradient/80) * (0.25 + cos^2) * sharpness"
            ),
            "no_upsample": (
                "a face is painted only from views whose projected source px/m "
                "is at least the face's output px/m on the worse axis and whose "
                "incidence cosine is >= 0.25; other faces fall back to the "
                "library swatch and are counted"
            ),
        },
        "operator_approved": False,
    }
    match.write_json(common.PROVENANCE / "projection_density_matched.json", payload)
    print("PLANAR_FUSION_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
