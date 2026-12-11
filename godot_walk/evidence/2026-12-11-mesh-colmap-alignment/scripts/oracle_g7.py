#!/usr/bin/env python3
"""#398: re-run the G7 oracle instrument and G5 sizing on every loft arm.

The #397 oracle (the held-out frame texturing its own atlas, rendered from the
held-out pose) is the instrument ceiling for a given mesh.  Moving the mesh
toward the COLMAP points should raise it if the geometry was the limiter.  This
script rebuilds that arm for each candidate mesh at the *same* 3 520 x 384 atlas
so the comparison isolates geometry, and re-measures the G5 source density on
the candidate surface.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python oracle_g7.py [--arm baseline]
"""

from __future__ import annotations

import argparse

import numpy as np

import alignment_common as common

#: The #397 overlap-selected held-out frames.
HELD_OUT = (
    "frame_07_idx1060.png",
    "frame_08_idx1068.png",
    "frame_09_idx1076.png",
    "frame_10_idx1084.png",
    "frame_11_idx1092.png",
    "frame_12_idx1100.png",
)
WALL_SHEET_PX = (3520, 384)
#: #392 gate arm masks need at least this many pixels.
MIN_MASK_PIXELS = 20_000

ARMS = {
    "baseline": common.BASE_MESH,
    "fitted_vggt": common.RUNTIME / "fields/fitted_vggt_mesh.json",
    "sliced_colmap": common.RUNTIME / "fields/sliced_colmap_mesh.json",
    "fitted_scale": common.RUNTIME / "fields/fitted_scale_mesh.json",
    "sliced_scale": common.RUNTIME / "fields/sliced_scale_mesh.json",
    "scale_1.05": common.RUNTIME / "fields/scale_1.05_mesh.json",
    "scale_1.10": common.RUNTIME / "fields/scale_1.10_mesh.json",
    "scale_1.15": common.RUNTIME / "fields/scale_1.15_mesh.json",
    "scale_1.20": common.RUNTIME / "fields/scale_1.20_mesh.json",
    "scale_1.30": common.RUNTIME / "fields/scale_1.30_mesh.json",
}


def wall_fallback() -> np.ndarray:
    return np.concatenate(
        [common.match.common.base.load_rgb(common.match.SWATCH_WALL)] * 2, axis=1
    ).astype(np.float64)


def g5_receipt(wall, floor, cameras, depths) -> dict:
    measured = common.match.measure_source(wall, floor, cameras, depths)
    output = common.match.output_density(wall, WALL_SHEET_PX)
    classes = common.match.classify_faces(measured["wall"], output)
    receipt = common.match.density_receipt(wall, measured["wall"], output, classes)
    return {
        "wall_sheet_px": list(WALL_SHEET_PX),
        "sampled_area_fraction": round(
            float(receipt["sampled"]["area_m2"] / float(wall.areas.sum())), 6
        ),
        "sampled_source_over_output_min": receipt["sampled"][
            "source_over_output_worst_axis"
        ]["min"],
        "sampled_source_over_output_median": receipt["sampled"][
            "source_over_output_worst_axis"
        ]["median"],
        "masked_area_fraction": receipt["masked"]["area_fraction"],
        "gate_g5_sampled_pass": receipt["gate_g5_sampled_pass"],
    }


def oracle_arm(mesh_path, name: str) -> dict:
    mesh = common.read_json(mesh_path)
    wall = common.match.projection.TriangleSet(mesh["surfaces"], ("lower", "upper"))
    floor = common.match.projection.TriangleSet(mesh["surfaces"], ("floor",))
    all_triangles = common.match.projection.TriangleSet(
        mesh["surfaces"], ("floor", "lower", "upper")
    )
    cameras = common.match.load_cameras(
        common.match.bridge_path(), common.match.frames_dir()
    )
    images = common.match.frame_images(cameras, common.match.frames_dir())
    sharpness = common.match.frame_sharpness(images)
    gradients = {
        key: common.match.projection.gradient_magnitude(value)
        for key, value in images.items()
    }
    depths = {
        camera.name: common.match.projection.rasterize_depth(
            all_triangles.triangles, camera
        )
        for camera in cameras
    }
    measured = common.match.measure_source(wall, floor, cameras, depths)
    fallback = wall_fallback()
    by_name = {camera.name: camera for camera in cameras}
    records = []
    for held_out in HELD_OUT:
        camera = by_name[held_out]
        actual = common.match.common.base.load_rgb(
            common.match.frames_dir() / held_out
        ).astype(np.float64)
        oracle = common.match.bake_matched(
            wall,
            cameras,
            images,
            gradients,
            sharpness,
            depths,
            WALL_SHEET_PX,
            candidates=measured["wall_candidates"],
            fallback=fallback,
            single_camera=held_out,
            fusion_mode="top1",
            enforce_no_upsample=False,
        )
        render, _ = common.match.render_sheet_view(wall, oracle["sheet"], camera)
        mask_sheet = np.repeat(
            oracle["coverage"][..., None].astype(np.float64), 3, axis=2
        )
        valid_render, coverage = common.match.render_sheet_view(
            wall, mask_sheet, camera
        )
        validity = coverage & (common.match.common.base.luminance(valid_render) > 0.9)
        validity = common.match.erode(validity, 3)
        coverage = common.match.erode(coverage, 3)
        record = {
            "frame": held_out,
            "coverage_pixels": int(coverage.sum()),
            "valid_pixels": int(validity.sum()),
            "coverage_fraction": oracle["coverage_fraction"],
        }
        if int(validity.sum()) >= MIN_MASK_PIXELS:
            record["hf"] = common.match.hf_metrics(actual, render, validity)
        else:
            record["hf"] = {"skipped": True}
        records.append(record)
        print(
            f"ORACLE {name} {held_out} "
            f"explained={record['hf'].get('hf_explained_fraction')} "
            f"energy={record['hf'].get('hf_energy_ratio')}"
        )
    valid = [record["hf"] for record in records if "skipped" not in record["hf"]]
    g5 = g5_receipt(wall, floor, cameras, depths)
    return {
        "mesh": str(mesh_path),
        "atlas_px": list(WALL_SHEET_PX),
        "frames": records,
        "median_explained": round(
            float(np.median([value["hf_explained_fraction"] for value in valid])), 6
        )
        if valid
        else 0.0,
        "median_energy": round(
            float(np.median([value["hf_energy_ratio"] for value in valid])), 4
        )
        if valid
        else 0.0,
        "g5": g5,
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", default="all", choices=["all", *ARMS.keys()])
    options = parser.parse_args(arguments)
    common.match.ensure_runtime()
    names = list(ARMS) if options.arm == "all" else [options.arm]
    results = {}
    for name in names:
        results[name] = oracle_arm(ARMS[name], name)
    payload_path = common.PROVENANCE / "oracle_g7.json"
    existing = common.read_json(payload_path) if payload_path.exists() else {}
    arms = existing.get("arms", {})
    arms.update(results)
    payload = {
        "schema_version": 1,
        "issue": 398,
        "status": "G7 oracle instrument re-run on the alignment arms",
        "held_out_frames": list(HELD_OUT),
        "masks": "oracle coverage eroded 3 px; pixels whose atlas texel was genuinely sourced",
        "arms": arms,
        "operator_approved": False,
    }
    common.write_json(payload_path, payload)
    for name, record in results.items():
        print(
            f"ARM {name}: oracle explained={record['median_explained']} "
            f"energy={record['median_energy']} "
            f"g5_sampled={record['g5']['sampled_area_fraction']} "
            f"g5_pass={record['g5']['gate_g5_sampled_pass']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
