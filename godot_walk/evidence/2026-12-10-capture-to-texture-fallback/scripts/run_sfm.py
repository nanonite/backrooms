#!/usr/bin/env python3
"""Stage B (perspective-only): extract the 4 s window and solve it with COLMAP.

CPU only. The clip is the already-local 1080p CC BY-SA 4.0
``slot-canyon-cathedral-gorge.mp4``; frames and the COLMAP database stay in the
runtime directory. This script writes only metrics, commands and hashes to the
evidence tree.

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python run_sfm.py
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture_common as common


def ffprobe(path: Path) -> dict:
    command = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height,r_frame_rate,avg_frame_rate,nb_frames,duration,codec_name",
        "-of",
        "default=nw=1",
        str(path),
    ]
    completed = subprocess.run(command, capture_output=True, text=True, check=True)
    values: dict[str, str] = {}
    for line in completed.stdout.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    return values


def extract_frames(frames_dir: Path, force: bool) -> list[Path]:
    frames_dir.mkdir(parents=True, exist_ok=True)
    if force and frames_dir.exists():
        shutil.rmtree(frames_dir)
        frames_dir.mkdir(parents=True)
    if not list(frames_dir.glob("*.jpg")):
        command = [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            str(common.WINDOW_START_S),
            "-t",
            str(common.WINDOW_DURATION_S),
            "-i",
            str(common.CLIP),
            "-vf",
            f"fps={common.FRAME_FPS}",
            "-q:v",
            "2",
            str(frames_dir / "f_%03d.jpg"),
            "-y",
        ]
        subprocess.run(command, check=True)
    return sorted(frames_dir.glob("*.jpg"))


def run_colmap(frames_dir: Path, work: Path, force: bool) -> dict:
    database = work / "database/matches.db"
    sparse = work / "sparse"
    if force:
        for path in (database.parent, sparse):
            if path.exists():
                shutil.rmtree(path)
    database.parent.mkdir(parents=True, exist_ok=True)
    sparse.mkdir(parents=True, exist_ok=True)
    commands = [
        [
            str(common.COLMAP),
            "feature_extractor",
            "--database_path",
            str(database),
            "--image_path",
            str(frames_dir),
            "--ImageReader.camera_model",
            "SIMPLE_RADIAL",
            "--ImageReader.single_camera",
            "1",
            "--SiftExtraction.use_gpu",
            "0",
            "--SiftExtraction.max_image_size",
            "1920",
        ],
        [
            str(common.COLMAP),
            "exhaustive_matcher",
            "--database_path",
            str(database),
            "--SiftMatching.use_gpu",
            "0",
        ],
        [
            str(common.COLMAP),
            "mapper",
            "--database_path",
            str(database),
            "--image_path",
            str(frames_dir),
            "--output_path",
            str(sparse),
            "--Mapper.ba_refine_principal_point",
            "0",
            "--Mapper.min_num_matches",
            "15",
        ],
    ]
    outputs = []
    for command in commands:
        completed = subprocess.run(
            command, capture_output=True, text=True, check=False, timeout=1800
        )
        outputs.append(
            {
                "command": " ".join(command),
                "exit": completed.returncode,
                "tail": "\n".join(completed.stderr.splitlines()[-4:]),
            }
        )
        if completed.returncode != 0:
            raise RuntimeError(
                f"COLMAP failed: {command[1]} exit {completed.returncode}"
            )
    return {"commands": outputs}


def colmap_version() -> str:
    completed = subprocess.run(
        [str(common.COLMAP), "-h"], capture_output=True, text=True, check=False
    )
    return (completed.stdout or completed.stderr).splitlines()[0]


def read_model(sparse: Path) -> dict:
    import pycolmap

    models = sorted(path for path in sparse.iterdir() if path.is_dir())
    if not models:
        raise RuntimeError("COLMAP wrote no reconstruction")
    best = None
    for model_path in models:
        reconstruction = pycolmap.Reconstruction(model_path)
        if best is None or reconstruction.num_images() > best[0].num_images():
            best = (reconstruction, model_path)
    reconstruction, model_path = best
    if reconstruction.num_images() < 2:
        raise RuntimeError("COLMAP largest model has fewer than two images")
    camera = next(iter(reconstruction.cameras.values()))
    params = np.asarray(camera.params, dtype=np.float64)
    focal = float(params[0])
    cx, cy = float(params[1]), float(params[2])
    k1 = float(params[3]) if params.size > 3 else 0.0
    images = []
    for image in sorted(reconstruction.images.values(), key=lambda item: item.name):
        rotation_cam_to_world = image.cam_from_world.rotation.matrix().T
        images.append(
            {
                "name": image.name,
                "centre_sfm": image.projection_center().tolist(),
                "rotation_cam_to_world_sfm": rotation_cam_to_world.tolist(),
                "num_points2d": int(image.num_points2D()),
            }
        )
    return {
        "model_path": str(model_path),
        "camera_model": str(camera.model).split(".")[-1],
        "width": int(camera.width),
        "height": int(camera.height),
        "params": params.tolist(),
        "focal_px": focal,
        "cx": cx,
        "cy": cy,
        "k1": k1,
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


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true")
    options = parser.parse_args(arguments)
    common.ensure_runtime()
    work = common.DERIVED / "work/win44_48"
    frames_dir = work / "frames"
    frames = extract_frames(frames_dir, options.force)
    probe = ffprobe(common.CLIP)
    frame_hashes = [
        {
            "name": path.name,
            "bytes": path.stat().st_size,
            "sha256": common.sha256_file(path),
        }
        for path in frames
    ]
    colmap_log = run_colmap(frames_dir, work, options.force)
    model = read_model(work / "sparse")
    payload = {
        "schema_version": 1,
        "issue": 394,
        "status": "perspective-only SfM completed",
        "clip": {
            "path": str(common.CLIP),
            "sha256": common.sha256_file(common.CLIP),
            "licence": "CC BY-SA 4.0 (see peertube/PROVENANCE.json)",
            "probe": probe,
        },
        "window": {
            "start_s": common.WINDOW_START_S,
            "duration_s": common.WINDOW_DURATION_S,
            "fps": common.FRAME_FPS,
            "frame_count": len(frames),
            "frames_dir": str(frames_dir),
            "frames": frame_hashes,
            "selection": (
                "fixed 44.0-48.0 s window chosen before solving; the probe frames "
                "showed a textured narrow section with translatory coverage; no "
                "window was chosen after seeing SfM quality"
            ),
        },
        "solver": {
            "colmap_version": colmap_version(),
            "cpu_only": True,
            "camera_model": "SIMPLE_RADIAL, one shared camera",
            "log": colmap_log,
        },
        "reconstruction": {
            key: value for key, value in model.items() if key != "images"
        },
        "images": model["images"],
        "no_gpu": True,
        "no_network": True,
    }
    common.write_json(common.PROVENANCE / "sfm.json", payload)
    print(
        f"SFM_OK images={model['num_images']} points={model['num_points3d']} "
        f"track={model['mean_track_length']:.2f} "
        f"error={model['mean_reprojection_error_px']:.3f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
