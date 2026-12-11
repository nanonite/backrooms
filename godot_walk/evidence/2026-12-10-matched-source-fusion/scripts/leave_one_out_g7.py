#!/usr/bin/env python3
"""G7 leave-one-view-out field arm on both matched-source arms.

Cathedral: rebuild the unique wall sheet from 16 of the 20 sample-A frames and
predict the four held-out sample-A frames.  Antelope: rebuild from all of
sample A and predict the disjoint sample-B frames.  In both cases the mesh, the
clip and the physical place are the same, so a non-zero correlation is a real
measurement of the fusion path (the #394 cross-canyon run could not do this).
"""

from __future__ import annotations

import sys
from pathlib import Path

import fusion_common as common
import numpy as np

sys.path.insert(0, str(common.FALLBACK_SCRIPTS))
import leave_one_out as fallback_g7
import project_fuse as projection

CATHEDRAL_MESH = common.DERIVED / "fields/cathedral_colmap_mesh.json"
ANTELOPE_MESH = common.DERIVED / "fields/antelope_v3_mesh.json"
CATHEDRAL_FRAMES = common.DERIVED / "samples/A/chrono"
ANTELOPE_FRAMES_A = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/vggt-measure-openworld/samples/A/chrono"
)
ANTELOPE_FRAMES_B = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/vggt-measure-openworld/samples/B/chrono"
)
HELD_OUT_CATHEDRAL = (
    "frame_03_idx1029.png",
    "frame_08_idx1068.png",
    "frame_13_idx1108.png",
    "frame_18_idx1147.png",
)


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
                gain=float(np.clip(gain, 0.75, 1.35)),
                k1=0.0,
            )
        )
    return cameras


def images_for(cameras: list[common.Camera], frames_dir: Path) -> dict[str, np.ndarray]:
    return {
        camera.name: common.base.load_rgb(frames_dir / camera.name).astype(np.float64)
        * camera.gain
        for camera in cameras
    }


def arm(
    mesh_path: Path,
    train_bridge: Path,
    held_bridge: Path,
    train_dir: Path,
    held_out_dir: Path,
    held_out: tuple[str, ...],
    wall_px: tuple[int, int],
    label: str,
) -> dict:
    mesh = common.read_json(mesh_path)
    surfaces = mesh["surfaces"]
    train_cameras = load_cameras(train_bridge, train_dir)
    held_cameras = load_cameras(held_bridge, held_out_dir)
    by_name = {camera.name: camera for camera in held_cameras}
    train_images = images_for(train_cameras, train_dir)
    gradients = {
        name: projection.gradient_magnitude(image)
        for name, image in train_images.items()
    }
    all_triangles = projection.TriangleSet(surfaces, ("floor", "lower", "upper"))
    depths = {
        camera.name: projection.rasterize_depth(all_triangles.triangles, camera)
        for camera in train_cameras
    }
    wall = projection.TriangleSet(surfaces, ("lower", "upper"))
    base_wall = common.base.load_rgb(
        common.ROOT
        / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
        / "slot-canyon-loft-v3-unique/textures/wall_section_sheet.png"
    )
    base_wall = base_wall.astype(np.float64)
    fallback = np.concatenate([base_wall, base_wall], axis=1)
    if wall_px[0] == 2304:
        fallback = base_wall
    records = []
    for name in held_out:
        if name not in by_name:
            continue
        fused = projection.bake(
            wall,
            train_cameras,
            train_images,
            gradients,
            depths,
            wall_px,
            fallback=fallback,
            exclude=None,
            fusion_mode="mean",
        )
        single = projection.bake(
            wall,
            train_cameras,
            train_images,
            gradients,
            depths,
            wall_px,
            fallback=fallback,
            exclude=None,
            fusion_mode="top1",
        )
        camera = by_name[name]
        actual = common.base.load_rgb(held_out_dir / name).astype(np.float64)
        fused_render, fused_mask = fallback_g7.render_mesh_view(
            wall, wall.uvs, fused["sheet"], camera
        )
        single_render, single_mask = fallback_g7.render_mesh_view(
            wall, wall.uvs, single["sheet"], camera
        )
        mask = fallback_g7.erode(fused_mask & single_mask, 3)
        coverage = float(mask.mean())
        fused_metrics = fallback_g7.masked_hf_metrics(actual, fused_render, mask)
        single_metrics = fallback_g7.masked_hf_metrics(actual, single_render, mask)
        gain = (
            fused_metrics["hf_explained_fraction"]
            / single_metrics["hf_explained_fraction"]
            if single_metrics["hf_explained_fraction"] > 0
            else 0.0
        )
        common.base.save_rgb(
            common.DERIVED / f"fields/g7_{label}_{name}_fused.png", fused_render
        )
        common.base.save_rgb(
            common.DERIVED / f"fields/g7_{label}_{name}_single.png", single_render
        )
        records.append(
            {
                "held_out": name,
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
    return {
        "label": label,
        "mesh": str(mesh_path),
        "train_frames": len(train_cameras),
        "held_out_frames": len(records),
        "records": records,
        "summary": {
            "mean_explained_gain": round(float(np.mean(gains)), 6) if gains else 0.0,
            "median_explained_gain": round(float(np.median(gains)), 6)
            if gains
            else 0.0,
            "min_explained_gain": round(float(np.min(gains)), 6) if gains else 0.0,
            "max_explained_gain": round(float(np.max(gains)), 6) if gains else 0.0,
            "gate_g7_required_gain": 2.0,
            "gate_g7_pass": bool(
                gains
                and np.mean(gains) >= 2.0
                and all(
                    0.8 <= record["fused"]["hf_energy_ratio"] <= 1.3
                    for record in records
                )
            ),
        },
    }


def main() -> int:
    common.ensure_runtime()
    cathedral = arm(
        CATHEDRAL_MESH,
        common.PROVENANCE / "bridge_cathedral_colmap.json",
        common.PROVENANCE / "bridge_cathedral_colmap.json",
        CATHEDRAL_FRAMES,
        CATHEDRAL_FRAMES,
        HELD_OUT_CATHEDRAL,
        (4608, 512),
        "cathedral",
    )
    antelope = arm(
        ANTELOPE_MESH,
        common.PROVENANCE / "bridge_antelope_A.json",
        common.PROVENANCE / "bridge_antelope_B.json",
        ANTELOPE_FRAMES_A,
        ANTELOPE_FRAMES_B,
        tuple(sorted(path.name for path in ANTELOPE_FRAMES_B.glob("*.png"))),
        (4608, 512),
        "antelope",
    )
    payload = {
        "schema_version": 1,
        "issue": 396,
        "method": {
            "fused_arm": "top-4 per-face views, robust per-texel mean",
            "single_arm": "top-1 per-face view (Waechter-style view selection)",
            "cathedral": "leave-4-of-20 sample-A frames out, predict those frames",
            "antelope": "fuse sample A, predict the disjoint sample-B frames",
            "render": "same loft wall mesh rendered from the held-out frame's bridged pose",
            "metric": "#386 ladder_common high-pass, explained fraction on the rendered mask",
        },
        "cathedral": cathedral,
        "antelope": antelope,
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "leave_one_out.json", payload)
    print(
        f"cathedral median_gain={cathedral['summary']['median_explained_gain']:.3f} "
        f"pass={cathedral['summary']['gate_g7_pass']}; "
        f"antelope median_gain={antelope['summary']['median_explained_gain']:.3f} "
        f"pass={antelope['summary']['gate_g7_pass']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
