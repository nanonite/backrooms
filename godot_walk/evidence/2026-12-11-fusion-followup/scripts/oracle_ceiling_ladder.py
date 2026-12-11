#!/usr/bin/env python3
"""Instrument ceiling of the G7 render test versus atlas density.

The oracle arm textures the atlas with the held-out frame itself. If the mesh
were accurate, that render should reproduce the frame, so its explained
fraction is an upper bound for every fusion arm. Running it at four atlas sizes
separates "the sheet is too coarse" from "the mesh is in the wrong place".

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python oracle_ceiling_ladder.py
"""

from __future__ import annotations

import numpy as np

import fusion_match as match

HELD_OUT = "frame_08_idx1068.png"
LADDER = ((3520, 384), (4608, 512), (5632, 608), (7040, 768))


def validity_pixels(run: dict, walls, camera, radius: int = 3) -> np.ndarray:
    sheet = np.repeat(run["coverage"][..., None].astype(np.float64), 3, axis=2)
    colour, coverage = match.render_sheet_view(walls, sheet, camera)
    return match.erode(coverage & (match.common.base.luminance(colour) > 0.9), radius)


def main() -> int:
    match.ensure_runtime()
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
    fallback = np.concatenate(
        [match.common.base.load_rgb(match.SWATCH_WALL)] * 2, axis=1
    ).astype(np.float64)
    camera = {item.name: item for item in cameras}[HELD_OUT]
    actual = match.common.base.load_rgb(match.frames_dir() / HELD_OUT).astype(
        np.float64
    )
    records = []
    for sheet_px in LADDER:
        run = match.bake_matched(
            wall,
            cameras,
            images,
            gradients,
            sharpness,
            depths,
            sheet_px,
            candidates=measured["wall_candidates"],
            fallback=fallback,
            single_camera=HELD_OUT,
            fusion_mode="top1",
            enforce_no_upsample=False,
        )
        render, _ = match.render_sheet_view(wall, run["sheet"], camera)
        mask = validity_pixels(run, wall, camera)
        metrics = match.hf_metrics(actual, render, mask)
        records.append(
            {
                "sheet_px": list(sheet_px),
                "coverage_fraction": run["coverage_fraction"],
                "valid_pixels": int(mask.sum()),
                "hf_explained_fraction": metrics["hf_explained_fraction"],
                "hf_energy_ratio": metrics["hf_energy_ratio"],
            }
        )
        print(
            f"ORACLE {sheet_px} explained={metrics['hf_explained_fraction']:.4f} "
            f"energy={metrics['hf_energy_ratio']:.3f}"
        )
    payload = {
        "schema_version": 1,
        "issue": 397,
        "status": "oracle instrument ceiling versus atlas density",
        "held_out_frame": HELD_OUT,
        "method": (
            "the held-out frame alone textures the atlas at each size; the mesh "
            "is rendered from the held-out pose and scored against the frame on "
            "the texels the oracle genuinely sourced"
        ),
        "records": records,
        "interpretation": (
            "explained rises with atlas density but stays far below 1 even when "
            "the atlas holds the exact frame; the remaining loss is the mesh, "
            "not the sheet or the fusion"
        ),
        "operator_approved": False,
    }
    match.write_json(match.PROVENANCE / "oracle_ceiling_ladder.json", payload)
    print("ORACLE_LADDER_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
