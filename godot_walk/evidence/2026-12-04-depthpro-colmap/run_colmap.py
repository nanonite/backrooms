#!/usr/bin/env python3
"""Run one COLMAP arm for a clip and record registration metrics.

Two arms differ only in the camera intrinsic prior handed to COLMAP:
  default  no prior; COLMAP starts from its 1.2 * max(width, height) guess.
  prior    SIMPLE_RADIAL with f = median Depth Pro 2 focal, cx/cy = image centre.

Two mapper protocols are run per arm:
  strict   stock COLMAP mapper thresholds.
  relaxed  lower initial triangulation angle / inlier floors, because the
           short synthetic pans contain little baseline (see REPORT.md).

Example:
    uv run --project tools/depthpro-colmap python \
        godot_walk/evidence/2026-12-04-depthpro-colmap/run_colmap.py \
        --clip corridor_corner --images /tmp/depthpro340/clips/corridor_corner \
        --prior-focal 1229.225 --workdir /tmp/depthpro340/colmap/corridor_corner
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import time
from pathlib import Path

import pycolmap
from PIL import Image

COLMAP = Path("/home/goya/anaconda3/envs/nerfstudio/bin/colmap")
DEFAULT_SEED = "1"  # fixed RANSAC / initial-pair choice so repeats are comparable
ARMS = ("default", "prior")
PROTOCOLS = {
    "strict": [],
    "relaxed": [
        "--Mapper.init_min_tri_angle",
        "2",
        "--Mapper.init_min_num_inliers",
        "30",
        "--Mapper.abs_pose_min_num_inliers",
        "15",
    ],
}


def run(command: list[str], log, check: bool = True) -> None:
    """Run a command, echoing it to the JSON-lines command log."""
    log.write(json.dumps(command) + "\n")
    log.flush()
    subprocess.run(command, check=check, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)


def image_size(images: Path) -> tuple[int, int]:
    """Return (width, height) of the clip's first image."""
    first = min(p for p in images.iterdir() if p.suffix.lower() in {".png", ".jpg", ".jpeg"})
    with Image.open(first) as handle:
        return handle.size


def model_metrics(model_dir: Path) -> dict:
    """Read one COLMAP sub-model and return its registration metrics."""
    reconstruction = pycolmap.Reconstruction(model_dir)
    cameras = list(reconstruction.cameras.values())
    return {
        "path": str(model_dir),
        "registered_images": int(reconstruction.num_reg_images()),
        "image_names": sorted(image.name for image in reconstruction.images.values()),
        "points": int(reconstruction.num_points3D()),
        "mean_reprojection_error_px": (
            float(reconstruction.compute_mean_reprojection_error())
            if reconstruction.num_reg_images()
            else None
        ),
        "cameras": [
            {
                "model": camera.model_name,
                "width": int(camera.width),
                "height": int(camera.height),
                "focal_px": float(camera.params[0]) if len(camera.params) else None,
                "params": [float(value) for value in camera.params],
            }
            for camera in cameras
        ],
    }


def run_arm(
    images: Path,
    prior_focal: float,
    arm: str,
    protocol: str,
    arm_dir: Path,
    seed: str,
    log,
) -> dict:
    """Run feature extraction, matching and mapping for one arm/protocol."""
    if arm_dir.exists():
        shutil.rmtree(arm_dir)
    (arm_dir / "sparse").mkdir(parents=True)
    database = arm_dir / "database.db"

    width, height = image_size(images)
    extract = [
        str(COLMAP),
        "feature_extractor",
        "--database_path",
        str(database),
        "--image_path",
        str(images),
        "--ImageReader.single_camera",
        "1",
        "--ImageReader.camera_model",
        "SIMPLE_RADIAL",
        "--SiftExtraction.use_gpu",
        "1",
    ]
    if arm == "prior":
        extract += [
            "--ImageReader.camera_params",
            f"{prior_focal:.6f},{width / 2:.6f},{height / 2:.6f},0",
        ]
    run(extract, log)
    run(
        [
            str(COLMAP),
            "exhaustive_matcher",
            "--database_path",
            str(database),
            "--SiftMatching.use_gpu",
            "1",
            "--random_seed",
            seed,
        ],
        log,
    )
    run(
        [
            str(COLMAP),
            "mapper",
            "--database_path",
            str(database),
            "--image_path",
            str(images),
            "--output_path",
            str(arm_dir / "sparse"),
            "--random_seed",
            seed,
            *PROTOCOLS[protocol],
        ],
        log,
        check=False,
    )

    sub_models = sorted(
        path for path in (arm_dir / "sparse").iterdir() if (path / "cameras.bin").exists()
    )
    models = [model_metrics(path) for path in sub_models]
    models.sort(key=lambda item: item["registered_images"], reverse=True)
    unique_names = {name for model in models for name in model["image_names"]}
    num_input = len([p for p in images.iterdir() if p.suffix.lower() in {".png", ".jpg", ".jpeg"}])
    return {
        "arm": arm,
        "protocol": protocol,
        "seed": seed,
        "initial_focal_px": prior_focal if arm == "prior" else 1.2 * max(width, height),
        "sub_models": len(models),
        "splits": len(models) > 1,
        "registered_total": sum(item["registered_images"] for item in models),
        "registered_unique": len(unique_names),
        "unregistered_unique": num_input - len(unique_names),
        "best": models[0] if models else None,
        "all_models": models,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clip", required=True)
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--prior-focal", type=float, required=True)
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("--seed", default=DEFAULT_SEED)
    args = parser.parse_args()

    run_dir = args.workdir / f"seed{args.seed}"
    run_dir.mkdir(parents=True, exist_ok=True)
    commands_path = run_dir / "commands.jsonl"
    started = time.time()
    results = []
    with commands_path.open("w") as log:
        for protocol in PROTOCOLS:
            for arm in ARMS:
                results.append(
                    run_arm(
                        args.images,
                        args.prior_focal,
                        arm,
                        protocol,
                        run_dir / f"{arm}_{protocol}",
                        args.seed,
                        log,
                    )
                )
    payload = {
        "clip": args.clip,
        "images": str(args.images),
        "num_input_images": len(
            [p for p in args.images.iterdir() if p.suffix.lower() in {".png", ".jpg", ".jpeg"}]
        ),
        "colmap_binary": str(COLMAP),
        "random_seed": args.seed,
        "elapsed_seconds": round(time.time() - started, 1),
        "runs": results,
    }
    (run_dir / "metrics.json").write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
