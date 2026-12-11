#!/usr/bin/env python3
"""Project and fuse the matched-source frames onto one unique texture sheet.

This is #394's projection/fusion implementation, unchanged, driven by the
bridged same-source cameras of this run.  Wall and floor are baked separately
into the loft's own UVs; the unique layout needs no side split because u already
separates the two walls.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import fusion_common as common
import numpy as np

FALLBACK = (
    common.ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-v3-unique/textures"
)
FALLBACK_SCRIPTS = common.FALLBACK_SCRIPTS
sys.path.insert(0, str(FALLBACK_SCRIPTS))
import project_fuse as projection

WALL_PX = (4608, 512)
SWATCH_WALL_PX = (2304, 512)
FLOOR_PX = (2048, 448)


def load_cameras(bridge_path: Path, frames_dir: Path) -> list[common.Camera]:
    document = common.read_json(bridge_path)
    brightness = []
    for record in document["cameras"]:
        image = common.base.load_rgb(frames_dir / record["name"])
        brightness.append(float(np.median(common.base.luminance(image))))
    target = float(np.median(brightness))
    cameras = []
    for record, luminance in zip(document["cameras"], brightness):
        gain = 1.0 if luminance <= 0 else target / luminance
        gain = float(np.clip(gain, 0.75, 1.35))
        cameras.append(
            common.Camera(
                name=record["name"],
                rotation_cam_to_world=np.array(record["rotation_cam_to_world_godot"]),
                centre_world=np.array(record["centre_godot"]),
                focal_px=float(record["focal_px"]),
                cx=float(record["width"]) / 2.0,
                cy=float(record["height"]) / 2.0,
                width=int(record["width"]),
                height=int(record["height"]),
                gain=gain,
                k1=0.0,
            )
        )
    return cameras


def frame_images(
    cameras: list[common.Camera], frames_dir: Path
) -> dict[str, np.ndarray]:
    return {
        camera.name: common.base.load_rgb(frames_dir / camera.name).astype(np.float64)
        * camera.gain
        for camera in cameras
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arm", required=True, choices=["cathedral", "antelope"])
    parser.add_argument("--mesh", type=Path, required=True)
    parser.add_argument("--bridge", type=Path, required=True)
    parser.add_argument("--frames-dir", type=Path, required=True)
    parser.add_argument("--out-prefix", required=True)
    parser.add_argument("--exclude", default=None)
    parser.add_argument("--uv-layout", choices=["unique", "swatch"], default="unique")
    options = parser.parse_args(arguments)

    common.ensure_runtime()
    mesh = common.read_json(options.mesh)
    surfaces = mesh["surfaces"]
    cameras = load_cameras(options.bridge, options.frames_dir)
    images = frame_images(cameras, options.frames_dir)
    gradients = {
        name: projection.gradient_magnitude(image) for name, image in images.items()
    }
    all_triangles = projection.TriangleSet(surfaces, ("floor", "lower", "upper"))
    depths = {
        camera.name: projection.rasterize_depth(all_triangles.triangles, camera)
        for camera in cameras
    }
    wall = projection.TriangleSet(surfaces, ("lower", "upper"))
    floor = projection.TriangleSet(surfaces, ("floor",))
    wall_px = WALL_PX if options.uv_layout == "unique" else SWATCH_WALL_PX
    base_wall = common.base.load_rgb(FALLBACK / "wall_section_sheet.png").astype(
        np.float64
    )
    base_floor = common.base.load_rgb(FALLBACK / "floor_sheet.png").astype(np.float64)
    wall_fallback = (
        np.concatenate([base_wall, base_wall], axis=1)
        if options.uv_layout == "unique"
        else base_wall
    )
    wall_bake = projection.bake(
        wall,
        cameras,
        images,
        gradients,
        depths,
        wall_px,
        fallback=wall_fallback,
        exclude=options.exclude,
        fusion_mode="mean",
    )
    floor_bake = projection.bake(
        floor,
        cameras,
        images,
        gradients,
        depths,
        FLOOR_PX,
        fallback=base_floor,
        exclude=options.exclude,
        fusion_mode="mean",
    )
    sheet_dir = common.DERIVED / "sheets"
    sheet_dir.mkdir(parents=True, exist_ok=True)
    wall_path = sheet_dir / f"{options.out_prefix}_wall.png"
    floor_path = sheet_dir / f"{options.out_prefix}_floor.png"
    common.base.save_rgb(wall_path, wall_bake["sheet"])
    common.base.save_rgb(floor_path, floor_bake["sheet"])
    wall_density = projection.density_receipt(wall, wall_bake["candidates"], wall_px)
    floor_density = projection.density_receipt(
        floor, floor_bake["candidates"], FLOOR_PX
    )
    payload = {
        "schema_version": 1,
        "issue": 396,
        "arm": options.arm,
        "uv_layout": options.uv_layout,
        "wall_sheet_px": list(wall_px),
        "floor_sheet_px": list(FLOOR_PX),
        "cameras": len(cameras),
        "excluded": options.exclude,
        "wall": {
            "coverage_fraction": wall_bake["coverage_fraction"],
            "holes": wall_bake["holes"],
            "mean_hits_per_covered_texel": wall_bake["mean_hits_per_covered_texel"],
            "density": wall_density,
            "sheet_sha256": common.sha256_file(wall_path),
            "chosen_histogram": wall_bake["chosen_histogram"],
        },
        "floor": {
            "coverage_fraction": floor_bake["coverage_fraction"],
            "holes": floor_bake["holes"],
            "mean_hits_per_covered_texel": floor_bake["mean_hits_per_covered_texel"],
            "density": floor_density,
            "sheet_sha256": common.sha256_file(floor_path),
        },
        "wall_sheet": str(wall_path),
        "floor_sheet": str(floor_path),
        "gate_g5_pass": bool(
            wall_density["gate_g5_pass"] and floor_density["gate_g5_pass"]
        ),
        "registration_accepted": False,
        "scale_calibrated": False,
        "operator_approved": False,
    }
    common.write_json(
        common.PROVENANCE / f"projection_{options.out_prefix}.json", payload
    )
    print(
        json.dumps(
            {
                "prefix": options.out_prefix,
                "wall_coverage": payload["wall"]["coverage_fraction"],
                "wall_holes": payload["wall"]["holes"]["hole_fraction"],
                "wall_g5": payload["wall"]["density"]["source_px_per_output_texel"],
                "floor_coverage": payload["floor"]["coverage_fraction"],
                "writes": [str(wall_path), str(floor_path)],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
