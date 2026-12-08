#!/usr/bin/env python3
"""VGGT -> gsplat pilot runner for task #347.

The script keeps the GPU work in one place and makes the COLMAP export
auditable:

``precheck``   RAM/VRAM gate from the FreeView pilot (#346).
``export``     One VGGT pass with the dense depth head, then a COLMAP binary
               model (``sparse/0``) and ``points.ply`` for the splat pipeline.
``measure``    Run a command while sampling GPU memory, and write a JSON record.

Run GPU commands with ``python -I`` and one process at a time, as the earlier
pilot established.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import numpy as np
from vggt_colmap_export import (
    VGGT_MODEL_RESOLUTION,
    ExportFrame,
    confidence_summary,
    select_dense_points,
    write_colmap_model,
    write_points_ply,
)

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}
DTYPES = {"bf16": "bfloat16", "fp16": "float16", "fp32": "float32"}
DEFAULT_MAX_POINTS = 150_000


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("precheck", help="check RAM and VRAM before a GPU run")

    export = sub.add_parser("export", help="run VGGT and write a COLMAP model")
    export.add_argument("--vggt-root", type=Path, required=True)
    export.add_argument("--model-path", type=Path, required=True)
    export.add_argument("--images-dir", type=Path, required=True)
    export.add_argument("--output-dir", type=Path, required=True)
    export.add_argument("--device", default="cuda")
    export.add_argument("--dtype", choices=sorted(DTYPES), default="bf16")
    export.add_argument("--max-points", type=int, default=DEFAULT_MAX_POINTS)
    export.add_argument(
        "--depth-chunk",
        type=int,
        default=4,
        help="frames per depth-head chunk (lower uses less VRAM)",
    )
    export.add_argument(
        "--save-dense",
        action="store_true",
        help="also save the per-frame depth, confidence and colour maps",
    )

    measure = sub.add_parser(
        "measure", help="sample GPU memory while running a command"
    )
    measure.add_argument("--label", required=True)
    measure.add_argument("--output", type=Path, required=True)
    measure.add_argument("remainder", nargs=argparse.REMAINDER)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.command == "precheck":
        return _precheck()
    if args.command == "measure":
        return _measure(args)
    return _export(args)


def _precheck() -> int:
    from run_freeview_vggt_pilot import memory_report

    report = memory_report()
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["ok"] else 7


def _image_paths(images_dir: Path) -> list[Path]:
    if not images_dir.is_dir():
        raise SystemExit(f"images directory not found: {images_dir}")
    paths = sorted(
        path
        for path in images_dir.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    )
    if not paths:
        raise SystemExit(f"no images found in {images_dir}")
    return paths


def _export(args: argparse.Namespace) -> int:
    import torch
    from torch.nn import functional

    _ensure_vggt_importable(args.vggt_root)
    from vggt.models.vggt import VGGT
    from vggt.utils.geometry import unproject_depth_map_to_point_map
    from vggt.utils.load_fn import load_and_preprocess_images_square
    from vggt.utils.pose_enc import pose_encoding_to_extri_intri

    paths = _image_paths(args.images_dir)
    dtype = getattr(torch, DTYPES[args.dtype])
    padded, original_coords = load_and_preprocess_images_square(
        [path.as_posix() for path in paths], 1024
    )
    resized = functional.interpolate(
        padded,
        size=(VGGT_MODEL_RESOLUTION, VGGT_MODEL_RESOLUTION),
        mode="bilinear",
        align_corners=False,
    )
    colors = resized.clamp(0.0, 1.0).mul(255.0).byte().permute(0, 2, 3, 1).cpu().numpy()
    images = resized.to(args.device)
    model = _load_model(VGGT, args.model_path, args.device)

    started = time.time()
    with torch.inference_mode(), torch.autocast(device_type="cuda", dtype=dtype):
        tokens, patch_start = model.aggregator(images[None])
        pose_encoding = model.camera_head(tokens)[-1]
        extrinsics, intrinsics = pose_encoding_to_extri_intri(
            pose_encoding, images.shape[-2:]
        )
        depth, confidence = model.depth_head(
            tokens, images[None], patch_start, frames_chunk_size=args.depth_chunk
        )
    elapsed = time.time() - started
    peak_vram = torch.cuda.max_memory_allocated() / (1024.0**2)

    extrinsics = np.asarray(
        extrinsics[0 if extrinsics.ndim == 4 else ...].float().cpu()
    )
    intrinsics = np.asarray(
        intrinsics[0 if intrinsics.ndim == 4 else ...].float().cpu()
    )
    depth = np.asarray(depth[0 if depth.ndim == 5 else ...].float().cpu())
    confidence = np.asarray(
        confidence[0 if confidence.ndim == 4 else ...].float().cpu()
    )
    if depth.ndim == 3:
        depth = depth[..., None]
    points = unproject_depth_map_to_point_map(depth, extrinsics, intrinsics)

    sizes = [
        (round(float(row[4])), round(float(row[5])))
        for row in original_coords.cpu().numpy()
    ]
    valid = _original_area_mask(original_coords.cpu().numpy(), points.shape[:3]) & (
        depth[..., 0] > 0.0
    )
    xyz, rgb, frame_index, pixel_xy = select_dense_points(
        points, confidence, colors, valid, args.max_points
    )

    frames = [
        ExportFrame(
            name=path.name,
            world_to_camera=extrinsics[index],
            camera_matrix=intrinsics[index],
            width=sizes[index][0],
            height=sizes[index][1],
        )
        for index, path in enumerate(paths)
    ]
    output = args.output_dir.resolve()
    write_colmap_model(output / "sparse" / "0", frames, xyz, rgb)
    write_points_ply(output / "sparse" / "points.ply", xyz, rgb)

    reprojection = _reprojection_error(
        xyz, frame_index, pixel_xy, extrinsics, intrinsics
    )
    metadata = {
        "images": [path.name for path in paths],
        "frame_count": len(paths),
        "image_sizes": sizes,
        "dtype": args.dtype,
        "depth_chunk": args.depth_chunk,
        "elapsed_seconds": round(elapsed, 2),
        "peak_vram_mib": round(peak_vram, 1),
        "points": len(xyz),
        "points_per_frame": np.bincount(frame_index, minlength=len(paths))
        .astype(int)
        .tolist(),
        "confidence": {
            "min": float(np.min(confidence)),
            "median": float(np.median(confidence)),
            "max": float(np.max(confidence)),
        },
        "per_frame_confidence": confidence_summary(confidence),
        "reprojection_error_px": reprojection,
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "export_meta.json").write_text(
        json.dumps(metadata, indent=2, sort_keys=True), encoding="utf-8"
    )
    np.savez_compressed(
        output / "vggt_geometry.npz",
        names=np.asarray([path.name for path in paths]),
        extrinsics=extrinsics.astype(np.float32),
        intrinsics=intrinsics.astype(np.float32),
        points=xyz.astype(np.float32),
        colors=rgb.astype(np.uint8),
        frame_index=frame_index,
        pixel_xy=pixel_xy,
    )
    if args.save_dense:
        depth_map = depth[..., 0] if depth.ndim == 4 else depth
        confidence_map = confidence[..., 0] if confidence.ndim == 4 else confidence
        np.savez_compressed(
            output / "vggt_dense.npz",
            names=np.asarray([path.name for path in paths]),
            depth=np.asarray(depth_map, dtype=np.float32),
            confidence=np.asarray(confidence_map, dtype=np.float32),
            colors=colors.astype(np.uint8),
            original_coords=original_coords.cpu().numpy().astype(np.float32),
        )
    print(json.dumps(metadata, sort_keys=True))
    return 0


def _load_model(model_class, model_path: Path, device: str):
    import torch

    model = model_class(
        enable_camera=True,
        enable_point=False,
        enable_depth=True,
        enable_track=False,
    )
    state = torch.load(model_path, map_location="cpu", weights_only=True)
    missing, unexpected = model.load_state_dict(state, strict=False)
    optional = ("point_head", "track_head")
    required_missing = [key for key in missing if not key.startswith(optional)]
    if required_missing:
        raise SystemExit(f"VGGT checkpoint is missing weights: {required_missing[:5]}")
    unexpected = [key for key in unexpected if not key.startswith(optional)]
    if unexpected:
        raise SystemExit(f"VGGT checkpoint has unexpected weights: {unexpected[:5]}")
    model.eval()
    return model.to(device)


def _original_area_mask(
    original_coords: np.ndarray, shape: tuple[int, int, int]
) -> np.ndarray:
    """True for pixels that fall inside the unpadded original image."""
    frame_count, height, width = shape
    scale = VGGT_MODEL_RESOLUTION / 1024.0
    mask = np.zeros((frame_count, height, width), dtype=bool)
    grid_x = np.arange(width, dtype=np.float32) + 0.5
    grid_y = np.arange(height, dtype=np.float32) + 0.5
    for index in range(frame_count):
        x1, y1, x2, y2 = (float(value) * scale for value in original_coords[index, :4])
        inside_x = (grid_x >= x1) & (grid_x < x2)
        inside_y = (grid_y >= y1) & (grid_y < y2)
        mask[index] = inside_y[:, None] & inside_x[None, :]
    return mask


def _reprojection_error(
    xyz: np.ndarray,
    frame_index: np.ndarray,
    pixel_xy: np.ndarray,
    extrinsics: np.ndarray,
    intrinsics: np.ndarray,
) -> dict[str, float]:
    pose = extrinsics[frame_index]
    camera = np.einsum("nij,nj->ni", pose[:, :3, :3], xyz) + pose[:, :3, 3]
    depth = camera[:, 2]
    safe = np.where(np.abs(depth) < 1e-6, 1e-6, depth)
    pixels = (
        intrinsics[frame_index][:, :2, :2]
        @ np.stack([camera[:, 0] / safe, camera[:, 1] / safe], axis=1)[..., None]
    )
    projected = pixels[..., 0] + intrinsics[frame_index][:, :2, 2]
    error = np.linalg.norm(projected - pixel_xy, axis=1)
    return {
        "median": round(float(np.median(error)), 4),
        "p95": round(float(np.percentile(error, 95)), 4),
        "max": round(float(np.max(error)), 4),
    }


def _ensure_vggt_importable(vggt_root: Path) -> None:
    root = str(vggt_root.resolve())
    if root not in sys.path:
        sys.path.insert(0, root)


class _GpuSampler:
    def __init__(self) -> None:
        self.peak_mib = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._stop.set()
        self._thread.join(timeout=5)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                completed = subprocess.run(
                    [
                        "nvidia-smi",
                        "--query-gpu=memory.used",
                        "--format=csv,noheader,nounits",
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                    timeout=10,
                )
                used = int(completed.stdout.strip().splitlines()[0])
                self.peak_mib = max(self.peak_mib, used)
            except (OSError, subprocess.SubprocessError, ValueError, IndexError):
                pass
            self._stop.wait(0.5)


def _measure(args: argparse.Namespace) -> int:
    command = list(args.remainder)
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        raise SystemExit("measure requires a command after --")
    started = time.time()
    with _GpuSampler() as sampler:
        completed = subprocess.run(command, check=False)
    record = {
        "label": args.label,
        "command": command,
        "exit_code": completed.returncode,
        "elapsed_seconds": round(time.time() - started, 2),
        "peak_vram_mib": sampler.peak_mib,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(record, indent=2, sort_keys=True), encoding="utf-8"
    )
    print(json.dumps(record, sort_keys=True))
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
