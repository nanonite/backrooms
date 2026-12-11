#!/usr/bin/env python3
"""Bake the Cathedral loft at the measured source density, with masks (G5).

Reads the sizes chosen by ``select_atlas_resolution.py``, bakes the wall and
floor with the sharpness/incidence weighted fusion, and refuses to sample a
face whose source view is coarser than the face's output texel density. The
masked faces fall back to the committed #395 swatch and are counted by reason.

The fused sheets are written to the runtime tree; only metrics, sizes and
hashes are written into the evidence tree.

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python project_fuse_density_matched.py
"""

from __future__ import annotations

import numpy as np

import fusion_match as match


def main() -> int:
    match.ensure_runtime()
    resolution = match.read_json(match.PROVENANCE / "atlas_resolution.json")
    wall_px = tuple(resolution["chosen_sheets_px"]["wall"])
    floor_px = tuple(resolution["chosen_sheets_px"]["floor"])
    cameras = match.load_cameras(match.bridge_path(), match.frames_dir())
    images = match.frame_images(cameras, match.frames_dir())
    sharpness = match.frame_sharpness(images)
    gradients = {
        name: match.projection.gradient_magnitude(image)
        for name, image in images.items()
    }
    wall, floor = match.surface_assets()
    all_triangles = match.projection.TriangleSet(
        match.common.read_json(match.mesh_path())["surfaces"],
        ("floor", "lower", "upper"),
    )
    depths = {
        camera.name: match.projection.rasterize_depth(all_triangles.triangles, camera)
        for camera in cameras
    }
    measured = match.measure_source(wall, floor, cameras, depths)
    wall_fallback = np.concatenate(
        [match.common.base.load_rgb(match.SWATCH_WALL)] * 2, axis=1
    ).astype(np.float64)
    floor_fallback = match.common.base.load_rgb(match.SWATCH_FLOOR).astype(np.float64)
    wall_bake = match.bake_matched(
        wall,
        cameras,
        images,
        gradients,
        sharpness,
        depths,
        wall_px,
        candidates=measured["wall_candidates"],
        fallback=wall_fallback,
    )
    floor_bake = match.bake_matched(
        floor,
        cameras,
        images,
        gradients,
        sharpness,
        depths,
        floor_px,
        candidates=measured["floor_candidates"],
        fallback=floor_fallback,
    )
    wall_path = match.DERIVED / f"sheets/wall_matched_{wall_px[0]}x{wall_px[1]}.png"
    floor_path = match.DERIVED / f"sheets/floor_matched_{floor_px[0]}x{floor_px[1]}.png"
    match.common.base.save_rgb(wall_path, wall_bake["sheet"])
    match.common.base.save_rgb(floor_path, floor_bake["sheet"])
    wall_classes = match.classify_faces(
        measured["wall"], match.output_density(wall, wall_px)
    )
    floor_classes = match.classify_faces(
        measured["floor"], match.output_density(floor, floor_px)
    )
    wall_receipt = match.density_receipt(
        wall,
        measured["wall"],
        match.output_density(wall, wall_px),
        wall_classes,
    )
    floor_receipt = match.density_receipt(
        floor,
        measured["floor"],
        match.output_density(floor, floor_px),
        floor_classes,
    )
    old_density = match.read_json(
        match.MATCHED_SOURCE / "provenance/projection_cathedral_colmap.json"
    )
    payload = {
        "schema_version": 1,
        "issue": 397,
        "status": "density-matched projection and masked fusion",
        "arm": "cathedral",
        "source": {
            "clip": str(match.common.CLIP),
            "clip_sha256": match.read_json(
                match.MATCHED_SOURCE
                / "rooms/cathedral-loft/geometry_spec_unique_colmap.json"
            )["source"]["clip_sha256"],
            "licence": "CC BY-SA 4.0; fused sheets stay in the runtime tree",
        },
        "mesh": {
            "path": str(match.mesh_path()),
            "sha256": match.sha256_file(match.mesh_path()),
            "triangle_count": int(wall_bake["faces"]["face_count"])
            + int(floor_bake["faces"]["face_count"]),
            "wall_faces": int(wall_bake["faces"]["face_count"]),
            "floor_faces": int(floor_bake["faces"]["face_count"]),
        },
        "parameters": {
            "min_sampling_cos": match.MIN_SAMPLING_COS,
            "max_views_per_face": match.MAX_VIEWS,
            "supersample": match.SUPERSAMPLE,
            "fusion": (
                "per-texel robust weighted mean; weight = (source px/m / 100)^2 "
                "* (0.2 + source gradient / 80) * (0.25 + cos^2) * frame "
                "sharpness; samples over 42 RGB from the view median are rejected"
            ),
            "sharpness": {
                "definition": "clipped Laplacian-variance ratio to the set median",
                "values": {name: round(value, 4) for name, value in sharpness.items()},
            },
            "no_upsample": "a view is used only when source px/m >= output px/m",
        },
        "wall": {
            "sheet_px": list(wall_px),
            "sheet_path": str(wall_path),
            "sheet_sha256": match.sha256_file(wall_path),
            "coverage_fraction": wall_bake["coverage_fraction"],
            "holes": wall_bake["holes"],
            "mean_hits_per_covered_texel": wall_bake["mean_hits_per_covered_texel"],
            "chosen_histogram": wall_bake["chosen_histogram"],
            "faces": wall_bake["faces"],
            "density": wall_receipt,
        },
        "floor": {
            "sheet_px": list(floor_px),
            "sheet_path": str(floor_path),
            "sheet_sha256": match.sha256_file(floor_path),
            "coverage_fraction": floor_bake["coverage_fraction"],
            "holes": floor_bake["holes"],
            "mean_hits_per_covered_texel": floor_bake["mean_hits_per_covered_texel"],
            "faces": floor_bake["faces"],
            "density": floor_receipt,
        },
        "comparison_to_396": {
            "wall_sheet_px": old_density["wall_sheet_px"],
            "wall_output_px_per_m_median": old_density["wall"]["density"][
                "output_px_per_m"
            ]["median"],
            "wall_source_px_per_m_median": old_density["wall"]["density"][
                "source_px_per_m"
            ]["median"],
            "wall_density_ratio_to_source": round(
                old_density["wall"]["density"]["output_px_per_m"]["median"]
                / old_density["wall"]["density"]["source_px_per_m"]["median"],
                4,
            ),
            "this_wall_output_px_per_m_median": wall_receipt["output_px_per_m"][
                "worst_axis_median"
            ],
            "this_wall_density_ratio_to_source": wall_receipt[
                "density_match_median_ratio"
            ],
        },
        "gate_g5": {
            "sampled_pass": bool(
                wall_receipt["gate_g5_sampled_pass"]
                and floor_receipt["gate_g5_sampled_pass"]
            ),
            "interpretation": wall_receipt["gate_g5_interpretation"],
            "wall_sampled_area_fraction": wall_bake["faces"]["sampled_area_fraction"],
            "floor_sampled_area_fraction": floor_bake["faces"]["sampled_area_fraction"],
            "fallback_note": (
                "masked faces carry the committed #395 swatch, not upsampled "
                "source; their area fraction is reported under faces.reasons"
            ),
        },
        "operator_approved": False,
        "registration_accepted": False,
        "scale_calibrated": False,
    }
    match.write_json(match.PROVENANCE / "projection_density_matched.json", payload)
    print(
        "PROJECTION_DENSITY_OK "
        f"wall={wall_px} cov={wall_bake['coverage_fraction']:.3f} "
        f"sampled_area={wall_bake['faces']['sampled_area_fraction']:.3f} "
        f"g5={payload['gate_g5']['sampled_pass']} "
        f"density_ratio={wall_receipt['density_match_median_ratio']:.3f} "
        f"floor={floor_px} cov={floor_bake['coverage_fraction']:.3f} "
        f"sampled_area={floor_bake['faces']['sampled_area_fraction']:.3f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
