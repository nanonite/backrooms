#!/usr/bin/env python3
"""Solve the Cathedral sample-A frames with COLMAP for projection poses.

VGGT supplies the declared scale, width and height.  Its camera *path* has
enough frame-to-frame jitter that a ring swept through it folds, and a bridge to
a smoothed path loses the point-to-point alignment the held-out test needs.  A
20-frame COLMAP solve on the exact same decoded frames gives smooth poses in a
metric-consistent frame; a 3-D similarity to the VGGT centres supplies the
declared metre scale.  No new dependency and no GPU.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import fusion_common as common
import numpy as np

COLMAP = Path("/home/goya/anaconda3/envs/nerfstudio/bin/colmap")
FRAMES = common.DERIVED / "samples/A/chrono"
WORK = common.DERIVED / "work/colmap_cathedral_A"


def run(command: list[str], timeout: int = 1800) -> dict:
    completed = subprocess.run(
        command, capture_output=True, text=True, check=False, timeout=timeout
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"COLMAP failed: {command[1]} exit {completed.returncode}\n"
            + "\n".join(completed.stderr.splitlines()[-8:])
        )
    return {
        "command": " ".join(command),
        "exit": completed.returncode,
        "tail": "\n".join(completed.stderr.splitlines()[-4:]),
    }


def read_model(sparse: Path) -> dict:
    import pycolmap

    models = sorted(path for path in sparse.iterdir() if path.is_dir())
    if not models:
        raise RuntimeError("COLMAP wrote no reconstruction")
    reconstruction = max(
        (pycolmap.Reconstruction(path) for path in models),
        key=lambda item: item.num_images(),
    )
    camera = next(iter(reconstruction.cameras.values()))
    params = np.asarray(camera.params, dtype=np.float64)
    images = []
    for image in sorted(reconstruction.images.values(), key=lambda item: item.name):
        rotation_cam_to_world = image.cam_from_world.rotation.matrix().T
        images.append(
            {
                "name": image.name,
                "centre_sfm": image.projection_center().tolist(),
                "rotation_cam_to_world_sfm": rotation_cam_to_world.tolist(),
            }
        )
    return {
        "camera_model": str(camera.model).split(".")[-1],
        "width": int(camera.width),
        "height": int(camera.height),
        "params": params.tolist(),
        "focal_px": float(params[0]),
        "cx": float(params[1]),
        "cy": float(params[2]),
        "k1": float(params[3]) if params.size > 3 else 0.0,
        "num_images": int(reconstruction.num_images()),
        "num_points3d": int(reconstruction.num_points3D()),
        "mean_track_length": round(
            float(reconstruction.compute_mean_track_length()), 4
        ),
        "mean_reprojection_error_px": round(
            float(reconstruction.compute_mean_reprojection_error()), 4
        ),
        "images": images,
    }


def main() -> int:
    common.ensure_runtime()
    if WORK.exists():
        shutil.rmtree(WORK)
    database = WORK / "database/matches.db"
    sparse = WORK / "sparse"
    database.parent.mkdir(parents=True)
    sparse.mkdir(parents=True)
    commands = [
        run(
            [
                str(COLMAP),
                "feature_extractor",
                "--database_path",
                str(database),
                "--image_path",
                str(FRAMES),
                "--ImageReader.camera_model",
                "SIMPLE_RADIAL",
                "--ImageReader.single_camera",
                "1",
                "--SiftExtraction.use_gpu",
                "0",
                "--SiftExtraction.max_image_size",
                "1920",
            ]
        ),
        run(
            [
                str(COLMAP),
                "exhaustive_matcher",
                "--database_path",
                str(database),
                "--SiftMatching.use_gpu",
                "0",
            ]
        ),
        run(
            [
                str(COLMAP),
                "mapper",
                "--database_path",
                str(database),
                "--image_path",
                str(FRAMES),
                "--output_path",
                str(sparse),
                "--Mapper.ba_refine_principal_point",
                "0",
                "--Mapper.min_num_matches",
                "15",
            ]
        ),
    ]
    model = read_model(sparse)
    common.write_json(
        common.PROVENANCE / "sfm_cathedral_A.json",
        {
            "schema_version": 1,
            "issue": 396,
            "status": "COLMAP poses for the Cathedral sample-A frames",
            "frames_dir": str(FRAMES),
            "frames": [
                {"name": path.name, "sha256": common.sha256_file(path)}
                for path in sorted(FRAMES.glob("*.png"))
            ],
            "solver": {
                "colmap_version": subprocess.run(
                    [str(COLMAP), "-h"], capture_output=True, text=True, check=False
                ).stdout.splitlines()[0],
                "cpu_only": True,
                "commands": commands,
            },
            "reconstruction": {
                key: value for key, value in model.items() if key != "images"
            },
            "images": model["images"],
        },
    )
    print(
        f"SFM_CATHEDRAL images={model['num_images']} points={model['num_points3d']} "
        f"error={model['mean_reprojection_error_px']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
