#!/usr/bin/env python3
"""G7 field arm: leave-one-view-out fusion against a single-frame arm.

For each held-out frame the wall sheet is rebuilt twice from the remaining
frames: once with the per-face best view only (the Waechter-style single-view
arm) and once with the per-texel robust multi-view mean (the fusion arm). The
loft mesh is then rendered from the held-out frame's own bridged pose and the
high-frequency content of each render is compared with that frame.

This is a *within-clip* test. It asks whether multi-frame fusion predicts a
frame it never saw better than one frame per face does. The mesh is still the
Antelope-derived loft and the clip is Cathedral Gorge, so the absolute
correlation also carries the cross-canyon error; that limitation is reported.

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python leave_one_out.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture_common as common
import project_fuse as projection

LADDER_SCRIPTS = (
    common.ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder/scripts"
)
sys.path.insert(0, str(LADDER_SCRIPTS))
import ladder_common

HELD_OUT = ("f_006.jpg", "f_012.jpg", "f_018.jpg", "f_023.jpg")


def render_mesh_view(
    triangles: projection.TriangleSet,
    sheet_uvs: np.ndarray,
    sheet: np.ndarray,
    camera: common.Camera,
) -> tuple[np.ndarray, np.ndarray]:
    width, height = camera.width, camera.height
    colour = np.zeros((height, width, 3), dtype=np.float64)
    depth_buffer = np.full((height, width), np.inf, dtype=np.float64)
    coverage = np.zeros((height, width), dtype=bool)
    sheet_height, sheet_width = sheet.shape[:2]
    pixels, camera_depth = camera.project(triangles.triangles.reshape(-1, 3))
    pixels = pixels.reshape(-1, 3, 2)
    camera_depth = camera_depth.reshape(-1, 3)
    for index in range(len(triangles.triangles)):
        z = camera_depth[index]
        if np.any(z <= 0.05):
            continue
        xy = pixels[index]
        minimum = np.floor(xy.min(axis=0)).astype(int)
        maximum = np.ceil(xy.max(axis=0)).astype(int)
        x0, y0 = max(minimum[0], 0), max(minimum[1], 0)
        x1, y1 = min(maximum[0], width - 1), min(maximum[1], height - 1)
        if x1 < x0 or y1 < y0:
            continue
        grid_x, grid_y = np.meshgrid(
            np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5
        )
        v0, v1, v2 = xy[0], xy[1], xy[2]
        denominator = (v1[1] - v2[1]) * (v0[0] - v2[0]) + (v2[0] - v1[0]) * (
            v0[1] - v2[1]
        )
        if abs(denominator) < 1e-9:
            continue
        w0 = (
            (v1[1] - v2[1]) * (grid_x - v2[0]) + (v2[0] - v1[0]) * (grid_y - v2[1])
        ) / denominator
        w1 = (
            (v2[1] - v0[1]) * (grid_x - v2[0]) + (v0[0] - v2[0]) * (grid_y - v2[1])
        ) / denominator
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -0.001) & (w1 >= -0.001) & (w2 >= -0.001)
        if not np.any(inside):
            continue
        inverse_z = w0 / z[0] + w1 / z[1] + w2 / z[2]
        interpolated = 1.0 / np.maximum(inverse_z, 1e-12)
        region = depth_buffer[y0 : y1 + 1, x0 : x1 + 1]
        update = inside & (interpolated < region)
        if not np.any(update):
            continue
        weights = np.stack(
            [
                w0 / z[0] * interpolated,
                w1 / z[1] * interpolated,
                w2 / z[2] * interpolated,
            ],
            axis=-1,
        )
        uv = (
            weights[..., 0, None] * sheet_uvs[index, 0]
            + weights[..., 1, None] * sheet_uvs[index, 1]
            + weights[..., 2, None] * sheet_uvs[index, 2]
        )
        sample_pixels = np.stack(
            [uv[..., 0] * (sheet_width - 1), uv[..., 1] * (sheet_height - 1)], axis=-1
        )
        sampled = common.bilinear_sample(sheet, sample_pixels)
        region[update] = interpolated[update]
        colour_region = colour[y0 : y1 + 1, x0 : x1 + 1]
        colour_region[update] = sampled[update]
        coverage_region = coverage[y0 : y1 + 1, x0 : x1 + 1]
        coverage_region[update] = True
    return colour, coverage


def masked_hf_metrics(
    reference: np.ndarray, test: np.ndarray, mask: np.ndarray
) -> dict:
    reference_grey = common.luminance(reference)
    test_grey = common.luminance(test)
    reference_hp = ladder_common.high_pass(reference_grey)[mask]
    test_hp = ladder_common.high_pass(test_grey)[mask]
    reference_energy = float(np.mean(reference_hp * reference_hp))
    test_energy = float(np.mean(test_hp * test_hp))
    if reference_energy <= 0.0 or test_energy <= 0.0:
        correlation = 0.0
    else:
        correlation = float(np.corrcoef(reference_hp, test_hp)[0, 1])
        if not np.isfinite(correlation):
            correlation = 0.0
    explained = correlation * correlation
    return {
        "pixels": int(mask.sum()),
        "hf_energy_reference": round(reference_energy, 6),
        "hf_energy_test": round(test_energy, 6),
        "hf_energy_ratio": round(test_energy / reference_energy, 6)
        if reference_energy > 0
        else 0.0,
        "hf_correlation": round(correlation, 6),
        "hf_explained_fraction": round(explained, 6),
        "hf_invented_fraction": round(1.0 - explained, 6),
    }


def erode(mask: np.ndarray, radius: int = 3) -> np.ndarray:
    kernel = np.ones((2 * radius + 1, 2 * radius + 1), np.uint8)
    return cv2.erode(mask.astype(np.uint8), kernel, iterations=1).astype(bool)


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(arguments)
    common.ensure_runtime()
    mesh = common.read_json(common.DERIVED / "fields/loft_v2_mesh.json")
    surfaces = mesh["surfaces"]
    cameras = projection.load_cameras()
    by_name = {camera.name: camera for camera in cameras}
    images = projection.frame_images(cameras)
    gradients = {
        name: projection.gradient_magnitude(image) for name, image in images.items()
    }
    spec = common.read_json(common.BASE_ROOM / "geometry_spec.json")
    all_triangles = projection.TriangleSet(surfaces, ("floor", "lower", "upper"))
    depths = {
        camera.name: projection.rasterize_depth(all_triangles.triangles, camera)
        for camera in cameras
    }
    wall = projection.TriangleSet(surfaces, ("lower", "upper"))
    wall_sides = projection.assign_wall_sides(wall, spec)
    sheet_uvs = projection.side_split_uv(wall, wall_sides)
    base_wall = common.load_rgb(
        common.BASE_ROOM / "textures/wall_section_sheet.png"
    ).astype(np.float64)
    wall_fallback = np.concatenate([base_wall, base_wall], axis=1)

    records = []
    for held_out in HELD_OUT:
        fused = projection.bake(
            wall,
            cameras,
            images,
            gradients,
            depths,
            common.WALL_SHEET_PX,
            sheet_uvs=sheet_uvs,
            fallback=wall_fallback,
            exclude=held_out,
            fusion_mode="mean",
        )
        single = projection.bake(
            wall,
            cameras,
            images,
            gradients,
            depths,
            common.WALL_SHEET_PX,
            sheet_uvs=sheet_uvs,
            fallback=wall_fallback,
            exclude=held_out,
            fusion_mode="top1",
        )
        camera = by_name[held_out]
        frames_dir = Path(
            common.read_json(common.PROVENANCE / "sfm.json")["window"]["frames_dir"]
        )
        actual = common.load_rgb(frames_dir / held_out).astype(np.float64)
        fused_render, fused_mask = render_mesh_view(
            wall, sheet_uvs, fused["sheet"], camera
        )
        single_render, single_mask = render_mesh_view(
            wall, sheet_uvs, single["sheet"], camera
        )
        mask = erode(fused_mask & single_mask, 3)
        coverage = float(mask.mean())
        fused_metrics = masked_hf_metrics(actual, fused_render, mask)
        single_metrics = masked_hf_metrics(actual, single_render, mask)
        gain = (
            fused_metrics["hf_explained_fraction"]
            / single_metrics["hf_explained_fraction"]
            if single_metrics["hf_explained_fraction"] > 0
            else 0.0
        )
        common.save_rgb(
            common.DERIVED / f"fields/g7_{held_out.replace('.jpg', '')}_fused.png",
            fused_render,
        )
        common.save_rgb(
            common.DERIVED / f"fields/g7_{held_out.replace('.jpg', '')}_single.png",
            single_render,
        )
        records.append(
            {
                "held_out": held_out,
                "mesh_visible_fraction_of_frame": round(coverage, 6),
                "fused": fused_metrics,
                "single_view_per_face": single_metrics,
                "explained_gain": round(gain, 6),
                "gate_pass": bool(
                    gain >= 2.0 and 0.8 <= fused_metrics["hf_energy_ratio"] <= 1.3
                ),
            }
        )
    gains = [record["explained_gain"] for record in records]
    payload = {
        "schema_version": 1,
        "issue": 394,
        "status": "leave-one-view-out completed",
        "method": {
            "held_out_frames": list(HELD_OUT),
            "fused_arm": "top-4 per-face views, robust per-texel mean",
            "single_arm": "top-1 per-face view (Waechter-style view selection)",
            "render": "loft wall mesh rendered from the held-out frame's bridged pose",
            "mask": "rendered wall coverage eroded by 3 px",
            "metric": "#386 ladder_common high-pass, explained fraction on the mask",
        },
        "records": records,
        "summary": {
            "mean_explained_gain": round(float(np.mean(gains)), 6),
            "median_explained_gain": round(float(np.median(gains)), 6),
            "min_explained_gain": round(float(np.min(gains)), 6),
            "max_explained_gain": round(float(np.max(gains)), 6),
            "gate_g7_required_gain": 2.0,
            "gate_g7_pass": bool(
                np.mean(gains) >= 2.0
                and all(
                    0.8 <= record["fused"]["hf_energy_ratio"] <= 1.3
                    for record in records
                )
            ),
        },
        "caveat": (
            "absolute correlation carries the cross-canyon error because the mesh "
            "is the Antelope-derived loft. The gain compares fused and single-view "
            "arms on the same mask and the same mesh, so it isolates fusion."
        ),
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "leave_one_out.json", payload)
    print(
        f"G7_OK median_gain={payload['summary']['median_explained_gain']:.3f} "
        f"pass={payload['summary']['gate_g7_pass']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
