#!/usr/bin/env python3
"""FreeView pilot runner: VGGT features, pose baseline and RAM/VRAM guard.

The script is meant to be launched with ``python -I`` (isolated mode) because
it reads downloaded, untrusted images. It inserts its own directory and the
VGGT checkout on ``sys.path`` explicitly, so isolation does not break imports.

Commands
--------
precheck   RAM (including reclaimable ZFS ARC) and free VRAM gate. Exits 7 on
           refusal; the caller must stop rather than retry.
features   One GPU process: DINOv2 CLS embeddings plus VGGT patch tokens.
           With ``--reference-mode consensus`` the DINOv2 consensus reference
           is moved to input position 0 before the VGGT pass, as FreeView
           requires. Long collections may be split into chunks that each
           prepend the reference view.
evaluate   CPU-only application of the RobustVGGT or FreeView decision rule
           to a saved feature bundle.
poses      VGGT camera-head poses for the clean subset, for pose comparison.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import numpy as np

VGGT_RESOLUTION = 518
RAM_MIN_GIB = 32.0
VRAM_MIN_GIB = 8.0
GIB = 1024.0**3
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}
DTYPES = {"bf16": "bfloat16", "fp16": "float16", "fp32": "float32"}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("precheck", help="check RAM and VRAM before any GPU run")

    features = sub.add_parser("features", help="extract DINOv2 and VGGT features")
    _gpu_arguments(features)
    features.add_argument("--images-dir", type=Path, required=True)
    features.add_argument("--manifest", type=Path, required=True)
    features.add_argument("--output", type=Path, required=True)
    features.add_argument(
        "--reference-mode", choices=("first", "consensus"), default="consensus"
    )
    features.add_argument("--chunk-size", type=int, default=0)
    features.add_argument("--max-frames", type=int, default=0)

    evaluate = sub.add_parser("evaluate", help="apply a decision rule to features")
    evaluate.add_argument("--features", type=Path, required=True)
    evaluate.add_argument("--algorithm", choices=("robust", "freeview"), required=True)
    evaluate.add_argument("--threshold", type=float, default=0.4)
    evaluate.add_argument("--output", type=Path, required=True)

    poses = sub.add_parser("poses", help="run VGGT camera head on clean frames")
    _gpu_arguments(poses)
    poses.add_argument("--images-dir", type=Path, required=True)
    poses.add_argument("--output", type=Path, required=True)
    poses.add_argument("--max-frames", type=int, default=12)
    return parser.parse_args(argv)


def _gpu_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--vggt-root", type=Path, required=True)
    parser.add_argument("--model-path", type=Path, required=True)
    parser.add_argument("--dino-model-dir", type=Path)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--dtype", choices=sorted(DTYPES), default="bf16")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.command == "precheck":
        return _precheck()
    if args.command == "evaluate":
        return _evaluate(args)
    if args.command == "poses":
        return _poses(args)
    return _features(args)


def _precheck() -> int:
    report = memory_report()
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["ok"] else 7


def memory_report() -> dict[str, object]:
    ram = _ram_report()
    gpu = _gpu_report()
    ok = bool(
        ram["total_available_gib"] >= RAM_MIN_GIB
        and gpu["free_gib"] is not None
        and gpu["free_gib"] >= VRAM_MIN_GIB
    )
    return {
        "ok": ok,
        "required_ram_gib": RAM_MIN_GIB,
        "required_vram_gib": VRAM_MIN_GIB,
        "ram": ram,
        "gpu": gpu,
    }


def _ram_report() -> dict[str, object]:
    meminfo = {}
    for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition(":")
        meminfo[key] = int(value.strip().split()[0]) * 1024
    mem_available = meminfo.get("MemAvailable", 0)
    arc_size = arc_min = 0
    arcstats = Path("/proc/spl/kstat/zfs/arcstats")
    if arcstats.is_file():
        for line in arcstats.read_text(encoding="utf-8").splitlines():
            fields = line.split()
            if len(fields) == 3 and fields[0] in ("size", "c_min"):
                if fields[0] == "size":
                    arc_size = int(fields[2])
                else:
                    arc_min = int(fields[2])
    arc_reclaimable = max(0, arc_size - arc_min)
    total = mem_available + arc_reclaimable
    return {
        "mem_available_gib": round(mem_available / GIB, 2),
        "zfs_arc_size_gib": round(arc_size / GIB, 2),
        "zfs_arc_min_gib": round(arc_min / GIB, 2),
        "zfs_arc_reclaimable_gib": round(arc_reclaimable / GIB, 2),
        "total_available_gib": round(total / GIB, 2),
    }


def _gpu_report() -> dict[str, object]:
    import subprocess

    command = [
        "nvidia-smi",
        "--query-gpu=name,memory.total,memory.free",
        "--format=csv,noheader,nounits",
    ]
    try:
        completed = subprocess.run(
            command, capture_output=True, text=True, check=True, timeout=20
        )
    except (OSError, subprocess.SubprocessError) as error:
        return {"error": str(error), "free_gib": None}
    first = completed.stdout.strip().splitlines()[0]
    name, total, free = [part.strip() for part in first.split(",")]
    return {
        "name": name,
        "total_gib": round(float(total) / 1024.0, 2),
        "free_gib": round(float(free) / 1024.0, 2),
    }


def _features(args: argparse.Namespace) -> int:
    from freeview_vggt_filter import consensus_reference

    manifest = _load_manifest(args.manifest)
    selected = _select_images(args.images_dir, args.max_frames)
    by_name = {path.name: path for path in selected}
    frame_ids = [
        entry["name"] for entry in manifest["entries"] if entry["name"] in by_name
    ]
    if not frame_ids:
        raise SystemExit("No manifest entries match the image directory")
    roles = {entry["name"]: entry["role"] for entry in manifest["entries"]}
    paths = [by_name[name] for name in frame_ids]
    dino = _dino_embeddings(paths, args.dino_model_dir, args.device, args.dtype)
    if args.reference_mode == "consensus":
        reference_index, consensus, k = consensus_reference(dino, frame_ids)
    else:
        reference_index, consensus, k = 0, [0.0] * len(frame_ids), 0
    order = [reference_index] + [
        index for index in range(len(frame_ids)) if index != reference_index
    ]
    ordered_paths = [paths[index] for index in order]
    peaks = []
    started = time.time()
    patch_features = _vggt_patch_features(ordered_paths, args, peaks)
    elapsed = time.time() - started
    payload = {
        "frame_ids": np.asarray([frame_ids[index] for index in order]),
        "roles": np.asarray([roles[frame_ids[index]] for index in order]),
        "dino_embeddings": dino[np.asarray(order)],
        "patch_features": patch_features.astype(np.float16),
        "reference_frame_id": np.asarray([frame_ids[reference_index]]),
        "consensus_scores": np.asarray(consensus, dtype=np.float64),
        "k": np.asarray([k]),
        "elapsed_seconds": np.asarray([elapsed]),
        "peak_vram_mib": np.asarray([max(peaks) if peaks else 0.0]),
        "dtype": np.asarray([args.dtype]),
        "chunk_size": np.asarray([args.chunk_size]),
        "input_count": np.asarray([len(order)]),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.output, **payload)
    print(
        json.dumps(
            {
                "output": args.output.as_posix(),
                "frames": len(order),
                "reference_frame_id": frame_ids[reference_index],
                "k": k,
                "elapsed_seconds": round(elapsed, 2),
                "peak_vram_mib": payload["peak_vram_mib"].tolist()[0],
            }
        )
    )
    return 0


def _vggt_patch_features(
    paths: list[Path], args: argparse.Namespace, peaks: list[float]
) -> np.ndarray:
    import torch

    _ensure_vggt_importable(args.vggt_root)
    from vggt.models.vggt import VGGT

    dtype = _torch_dtype(torch, args.dtype)
    model = _load_vggt(torch, VGGT, args.model_path, args.device, with_camera=False)
    batches = _chunk_indices(len(paths), args.chunk_size)
    collected: dict[int, np.ndarray] = {}
    for chunk in batches:
        indices = [0] + [index for index in chunk if index != 0]
        images = _load_images([paths[index] for index in indices], torch, args.device)
        with torch.inference_mode(), torch.autocast(device_type="cuda", dtype=dtype):
            tokens_list, patch_start = model.aggregator(images[None])
        tokens = tokens_list[-1][0, :, patch_start:, :].float().cpu().numpy()
        for position, index in enumerate(indices):
            collected[index] = tokens[position]
        peaks.append(torch.cuda.max_memory_allocated() / (1024.0**2))
        torch.cuda.reset_peak_memory_stats()
    ordered = [collected[index] for index in range(len(paths))]
    return np.stack(ordered)


def _load_vggt(torch, model_class, model_path: Path, device: str, with_camera: bool):
    model = model_class(
        enable_camera=with_camera,
        enable_point=False,
        enable_depth=False,
        enable_track=False,
    )
    state = torch.load(model_path, map_location="cpu", weights_only=True)
    missing, unexpected = model.load_state_dict(state, strict=False)
    optional_prefixes = ("point_head", "depth_head", "track_head")
    required_missing = [
        key
        for key in missing
        if not key.startswith(optional_prefixes)
        and not (not with_camera and key.startswith("camera_head"))
    ]
    if required_missing:
        raise SystemExit(f"VGGT checkpoint is missing weights: {required_missing[:5]}")
    allowed_unexpected = optional_prefixes + (() if with_camera else ("camera_head",))
    unexpected = [key for key in unexpected if not key.startswith(allowed_unexpected)]
    if unexpected:
        raise SystemExit(f"VGGT checkpoint has unexpected weights: {unexpected[:5]}")
    model.eval()
    return model.to(device)


def _ensure_vggt_importable(vggt_root: Path) -> None:
    root = str(vggt_root.resolve())
    if root not in sys.path:
        sys.path.insert(0, root)


def _chunk_indices(count: int, chunk_size: int) -> list[list[int]]:
    if chunk_size <= 0 or chunk_size >= count:
        return [list(range(count))]
    body = list(range(1, count))
    return [
        list(range(count))[0:1] + body[start : start + chunk_size]
        for start in range(0, len(body), chunk_size)
    ]


def _load_images(paths: list[Path], torch, device: str):
    from PIL import Image

    frames = []
    for path in paths:
        with Image.open(path) as image:
            rgb = image.convert("RGB").resize(
                (VGGT_RESOLUTION, VGGT_RESOLUTION), resample=Image.Resampling.BILINEAR
            )
            array = np.asarray(rgb, dtype=np.float32) / 255.0
        frames.append(np.transpose(array, (2, 0, 1)))
    return torch.from_numpy(np.stack(frames)).to(device)


def _torch_dtype(torch, name: str):
    return getattr(torch, DTYPES[name])


def _dino_embeddings(
    paths: list[Path], model_dir: Path | None, device: str, dtype_name: str
) -> np.ndarray:
    if model_dir is None:
        raise SystemExit("--dino-model-dir is required for feature extraction")
    import torch
    from freeview_embeddings import preprocess_frame
    from transformers import Dinov2Model

    network = Dinov2Model.from_pretrained(model_dir.as_posix(), local_files_only=True)
    dtype = _torch_dtype(torch, dtype_name)
    network.eval().to(device=device, dtype=dtype)
    batch = np.stack([preprocess_frame(path) for path in paths])
    tensor = torch.from_numpy(batch).to(device)
    embeddings = []
    for start in range(0, len(paths), 8):
        chunk = tensor[start : start + 8]
        with torch.inference_mode():
            output = network(pixel_values=chunk.to(dtype))
        embeddings.append(output.last_hidden_state[:, 0, :].float().cpu())
    matrix = torch.cat(embeddings).numpy()
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return (matrix / norms).astype(np.float32)


def _evaluate(args: argparse.Namespace) -> int:
    from freeview_vggt_filter import (
        decision_metrics,
        evaluate_freeview,
        evaluate_robust,
    )

    bundle = np.load(args.features, allow_pickle=False)
    frame_ids = [str(value) for value in bundle["frame_ids"]]
    roles = {
        str(frame_id): str(role)
        for frame_id, role in zip(frame_ids, bundle["roles"], strict=True)
    }
    reference = str(bundle["reference_frame_id"][0])
    patch = bundle["patch_features"].astype(np.float64)
    if args.algorithm == "robust":
        report = evaluate_robust(frame_ids, patch, reference, args.threshold)
    else:
        report = evaluate_freeview(
            frame_ids, bundle["dino_embeddings"], patch, reference
        )
    report["metrics"] = decision_metrics(report["views"], roles)
    report["roles"] = roles
    report["runtime"] = {
        "elapsed_seconds": float(bundle["elapsed_seconds"][0]),
        "peak_vram_mib": float(bundle["peak_vram_mib"][0]),
        "dtype": str(bundle["dtype"][0]),
        "chunk_size": int(bundle["chunk_size"][0]),
        "input_count": int(bundle["input_count"][0]),
        "k": int(bundle["k"][0]),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True), encoding="utf-8"
    )
    print(json.dumps({"output": args.output.as_posix(), "metrics": report["metrics"]}))
    return 0


def _poses(args: argparse.Namespace) -> int:
    import torch

    _ensure_vggt_importable(args.vggt_root)
    from vggt.models.vggt import VGGT
    from vggt.utils.pose_enc import pose_encoding_to_extri_intri

    paths = _select_images(args.images_dir, args.max_frames)
    dtype = _torch_dtype(torch, args.dtype)
    model = _load_vggt(torch, VGGT, args.model_path, args.device, with_camera=True)
    images = _load_images(paths, torch, args.device)
    started = time.time()
    with torch.inference_mode(), torch.autocast(device_type="cuda", dtype=dtype):
        tokens_list, _ = model.aggregator(images[None])
    with torch.inference_mode():
        pose_enc = model.camera_head(tokens_list)[-1]
        extrinsic, intrinsic = pose_encoding_to_extri_intri(pose_enc, images.shape[-2:])
    elapsed = time.time() - started
    peak = torch.cuda.max_memory_allocated() / (1024.0**2)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        args.output,
        frame_ids=np.asarray([path.name for path in paths]),
        extrinsics=extrinsic.float().cpu().numpy(),
        intrinsics=intrinsic.float().cpu().numpy(),
        elapsed_seconds=np.asarray([elapsed]),
        peak_vram_mib=np.asarray([peak]),
    )
    print(
        json.dumps(
            {
                "output": args.output.as_posix(),
                "frames": len(paths),
                "elapsed_seconds": round(elapsed, 2),
                "peak_vram_mib": peak,
            }
        )
    )
    return 0


def _load_manifest(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _select_images(images_dir: Path, max_frames: int) -> list[Path]:
    paths = sorted(
        path
        for path in images_dir.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    )
    if not paths:
        raise SystemExit(f"No images in {images_dir}")
    if max_frames and len(paths) > max_frames:
        indices = np.linspace(0, len(paths) - 1, max_frames).round().astype(int)
        paths = [paths[index] for index in indices]
    return paths


if __name__ == "__main__":
    raise SystemExit(main())
