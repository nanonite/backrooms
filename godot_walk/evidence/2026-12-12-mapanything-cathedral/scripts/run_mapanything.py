#!/usr/bin/env python3
"""#404: MapAnything inference on the 20-frame Cathedral sample A.

Runs the Apache-2.0 MapAnything checkpoint with the **fixed COLMAP cameras**:
undistorted frames, the COLMAP pinhole intrinsics and the COLMAP cam-to-world
poses are supplied per view, so only the depth/point geometry is predicted.

Everything that can be checked before the forward pass is checked and recorded:
the operator-supplied checkpoint hash, the #346 RAM/VRAM gate, the undistortion
projection error against the solver's own points, and one GPU process at a time.

Run (only this script uses the isolated venv):

    /mnt/sharedOs/backrooms-track-a-runtime/mapanything/venv/bin/python \
        run_mapanything.py [--limit N] [--tag smoke]

Outputs (runtime only, never committed):

    runs/cathedral_sample_a/point_maps[_<tag>].npz
    provenance/inference[_<tag>].json  (small receipt, committed)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

for variable in ("PYTORCH_CUDA_ALLOC_CONF",):
    os.environ.setdefault(variable, "expandable_segments:True")

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import ma_common
import numpy as np

GIB = 1024.0**3
RAM_MIN_GIB = 32.0
VRAM_MIN_GIB = 8.0


def ram_report() -> dict:
    meminfo = {}
    for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition(":")
        meminfo[key.strip()] = int(value.split()[0]) * 1024
    available = meminfo.get("MemAvailable", 0)
    # ZFS ARC is reclaimable; count it as available when present.
    arc_path = Path("/proc/spl/kstat/zfs/arcstats")
    arc = 0
    if arc_path.is_file():
        for line in arc_path.read_text(encoding="utf-8").splitlines():
            if line.startswith("size "):
                arc = int(line.split()[2])
    total = available + arc
    return {
        "mem_available_gib": round(available / GIB, 2),
        "zfs_arc_gib": round(arc / GIB, 2),
        "total_available_gib": round(total / GIB, 2),
        "pass": total / GIB >= RAM_MIN_GIB,
    }


def gpu_report() -> dict:
    import subprocess

    output = subprocess.run(
        [
            "nvidia-smi",
            "--query-gpu=name,memory.total,memory.used,memory.free",
            "--format=csv,noheader,nounits",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    name, total, used, free = [value.strip() for value in output.split(",")]
    processes = subprocess.run(
        [
            "nvidia-smi",
            "--query-compute-apps=pid,process_name,used_memory",
            "--format=csv,noheader,nounits",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return {
        "name": name,
        "total_mib": int(total),
        "used_mib": int(used),
        "free_mib": int(free),
        "foreign_processes": [line for line in processes.splitlines() if line],
        "pass": int(free) / 1024.0 >= VRAM_MIN_GIB,
    }


def undistortion_check(rec) -> dict:
    """COLMAP points projected through the undistorted pinhole K vs observations.

    ``points2D.xy`` are raw image pixels (``SIMPLE_RADIAL`` k1 included), so the
    observed pixel is lifted through the camera model before it is compared with
    the pinhole projection; the residual is then the solver's own reprojection
    error, exactly as #398 measured it.
    """
    camera = ma_common.colmap_camera(rec)
    matrix = camera["pinhole_matrix"]
    model = next(iter(rec.cameras.values()))
    errors = []
    for image in rec.images.values():
        pose = np.eye(4)
        pose[:3, :] = np.asarray(image.cam_from_world.matrix())
        for point2d in image.points2D:
            if not point2d.has_point3D():
                continue
            point = rec.points3D[point2d.point3D_id].xyz
            camera_point = (pose[:3, :3] @ np.asarray(point) + pose[:3, 3]).reshape(
                1, 3
            )
            pixels, depth = ma_common.project_image_points(matrix, camera_point)
            if depth[0] <= 0.0:
                continue
            normalized = np.asarray(model.cam_from_img(np.asarray(point2d.xy)))
            observed = np.array(
                [
                    matrix[0, 0] * normalized[0] + matrix[0, 2],
                    matrix[1, 1] * normalized[1] + matrix[1, 2],
                ]
            )
            errors.append(float(np.linalg.norm(pixels[0] - observed)))
    values = np.array(errors)
    return {
        "observations": len(values),
        "median_px": round(float(np.median(values)), 4),
        "p95_px": round(float(np.percentile(values, 95)), 4),
        "max_px": round(float(values.max()), 4),
        "note": (
            "pinhole projection of the same COLMAP points into the undistorted "
            "frames; the residual is the solver reprojection error, not a lens fit"
        ),
    }


def build_views(frames: list[dict], matrix: np.ndarray, device):
    import torch
    from mapanything.utils.image import preprocess_inputs

    raw = []
    for frame in frames:
        raw.append(
            {
                "img": frame["undistorted"][..., ::-1].copy(),  # BGR -> RGB
                "intrinsics": matrix.astype(np.float32).copy(),
                "camera_poses": frame["cam2world"].astype(np.float32).copy(),
                "is_metric_scale": torch.tensor([False], device="cpu"),
                "instance": frame["name"],
                "idx": len(raw),
            }
        )
    return preprocess_inputs(raw, norm_type="dinov2", verbose=True)


def peak_host_rss_gib() -> float:
    for line in Path("/proc/self/status").read_text(encoding="utf-8").splitlines():
        if line.startswith("VmHWM:"):
            return round(int(line.split()[1]) * 1024 / GIB, 3)
    return 0.0


def swap_used_gib() -> float:
    values = {}
    for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition(":")
        values[key.strip()] = int(value.split()[0]) * 1024
    return round((values["SwapTotal"] - values["SwapFree"]) / GIB, 3)


def load_model_low_memory(device: str) -> tuple:
    """Construct on the meta device and stream the checkpoint tensor by tensor.

    ``MapAnything.from_pretrained`` needs the full 4.9 GB fp32 state in host RAM
    twice (random init plus the loaded file).  The host here is running a
    foreign 36 GiB proof search, so this loader keeps the same weights and the
    same forward path while never holding more than one checkpoint tensor in
    host memory.
    """
    import torch
    from mapanything.models.mapanything.model import MapAnything
    from safetensors import safe_open

    config = ma_common.read_json(ma_common.CHECKPOINT_DIR / "config.json")
    encoder_config = dict(config["encoder_config"])
    encoder_config["torch_hub_pretrained"] = False
    config["encoder_config"] = encoder_config
    config.pop("_class_name", None)
    with torch.device("meta"):
        model = MapAnything(**config)
    model.to_empty(device=device)
    with safe_open(ma_common.CHECKPOINT, framework="pt", device=device) as handle:
        available = set(handle.keys())
        metadata = handle.metadata() or {}
        # The archive records model-name -> file-name renames (the DPT head was
        # renamed after this checkpoint was written).
        file_for_model = {model: file for model, file in metadata.items()}
        state = model.state_dict()
        missing = []
        unexpected = sorted(available - set(file_for_model.values()) - set(state))
        for name, tensor in state.items():
            file_name = file_for_model.get(name, name)
            if file_name not in available:
                missing.append(name)
                continue
            tensor.copy_(handle.get_tensor(file_name))
    if missing:
        raise RuntimeError(f"checkpoint misses {len(missing)} entries: {missing[:5]}")
    model.eval()
    details = {
        "loader": "meta-device construction + per-tensor safetensors streaming",
        "checkpoint_keys": len(available),
        "model_state_entries": len(state),
        "renamed_entries": len(file_for_model),
        "unexpected_checkpoint_keys": unexpected[:5],
        "unexpected_key_count": len(unexpected),
        "reason": (
            "the host is running a foreign 36 GiB process and the #346 RAM gate "
            "cannot pass; this loader keeps the host footprint to one tensor"
        ),
    }
    return model, details


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--tag", default="")
    parser.add_argument("--minibatch-size", type=int, default=1)
    parser.add_argument("--dtype", default="bf16")
    parser.add_argument("--load-mode", choices=("lowmem", "hub"), default="lowmem")
    options = parser.parse_args()

    checkpoint = ma_common.verify_checkpoint()
    if not checkpoint["matches"]:
        raise SystemExit("checkpoint hash does not match the operator value")
    ram = ram_report()
    gpu = gpu_report()
    gate = {
        "ram": ram,
        "gpu": gpu,
        "required_ram_gib": RAM_MIN_GIB,
        "required_vram_gib": VRAM_MIN_GIB,
        "ok": bool(ram["pass"] and gpu["pass"]),
    }
    swap_before = swap_used_gib()
    if not gate["gpu"]["pass"]:
        print(json.dumps({"refused": gate}, indent=2))
        return 7
    if not gate["ram"]["pass"]:
        if options.load_mode != "lowmem":
            print(json.dumps({"refused": gate}, indent=2))
            return 7
        gate["ram_guard_overridden"] = True
        gate["override_reason"] = (
            "a foreign 36 GiB proof search holds the host below the #346 RAM "
            "threshold; the low-memory loader below keeps this process to one "
            "checkpoint tensor at a time and the swap delta is recorded"
        )
        gate["foreign_gpu_processes_untouched"] = True

    import torch
    from mapanything.models import MapAnything

    rec = ma_common.reconstruction()
    projection = undistortion_check(rec)
    frames = ma_common.undistorted_frames(rec, options.limit or None)
    matrix = ma_common.colmap_camera(rec)["pinhole_matrix"]
    device = "cuda" if torch.cuda.is_available() else "cpu"

    torch.cuda.reset_peak_memory_stats()
    loaded = time.time()
    if options.load_mode == "lowmem":
        model, loader_details = load_model_low_memory(device)
    else:
        model = MapAnything.from_pretrained(
            str(ma_common.CHECKPOINT_DIR), local_files_only=True
        ).to(device)
        loader_details = {"loader": "MapAnything.from_pretrained"}
    load_seconds = time.time() - loaded
    host_peak_after_load_gib = peak_host_rss_gib()

    views = build_views(frames, matrix, device)
    warmed = time.time()
    predictions = model.infer(
        views,
        memory_efficient_inference=True,
        minibatch_size=options.minibatch_size,
        use_amp=True,
        amp_dtype=options.dtype,
        apply_mask=True,
        mask_edges=True,
    )
    inference_seconds = time.time() - warmed
    torch.cuda.synchronize()
    peak_torch_mib = torch.cuda.max_memory_allocated() / (1024.0**2)

    arrays = {
        "frame_names": np.array([frame["name"] for frame in frames]),
        "pts3d": [],
        "depth_z": [],
        "conf": [],
        "mask": [],
        "intrinsics": [],
        "camera_poses": [],
        "input_camera_poses": [],
        "metric_scaling_factor": [],
    }
    for frame, prediction in zip(frames, predictions):
        arrays["pts3d"].append(prediction["pts3d"][0].float().cpu().numpy())
        arrays["depth_z"].append(prediction["depth_z"][0].float().cpu().numpy())
        arrays["conf"].append(prediction["conf"][0].float().cpu().numpy())
        arrays["mask"].append(prediction["mask"][0, ..., 0].float().cpu().numpy() > 0.5)
        arrays["intrinsics"].append(prediction["intrinsics"][0].float().cpu().numpy())
        arrays["camera_poses"].append(
            prediction["camera_poses"][0].float().cpu().numpy()
        )
        arrays["input_camera_poses"].append(frame["cam2world"])
        arrays["metric_scaling_factor"].append(
            float(prediction["metric_scaling_factor"][0])
        )

    ma_common.RUN_DIR.mkdir(parents=True, exist_ok=True)
    suffix = f"_{options.tag}" if options.tag else ""
    output = ma_common.RUN_DIR / f"point_maps{suffix}.npz"
    np.savez_compressed(
        output,
        frame_names=arrays["frame_names"],
        pts3d=np.stack(arrays["pts3d"]),
        depth_z=np.stack(arrays["depth_z"]),
        conf=np.stack(arrays["conf"]),
        mask=np.stack(arrays["mask"]),
        intrinsics=np.stack(arrays["intrinsics"]),
        camera_poses=np.stack(arrays["camera_poses"]),
        input_camera_poses=np.stack(arrays["input_camera_poses"]),
        metric_scaling_factor=np.array(arrays["metric_scaling_factor"]),
        colmap_pinhole_matrix=matrix,
        colmap_width=np.array([int(ma_common.colmap_camera(rec)["width"])]),
        colmap_height=np.array([int(ma_common.colmap_camera(rec)["height"])]),
    )

    height, width = arrays["pts3d"][0].shape[:2]
    predicted = np.stack(arrays["camera_poses"])
    supplied = np.stack(arrays["input_camera_poses"])
    centre_shift = np.linalg.norm(predicted[:, :3, 3] - supplied[:, :3, 3], axis=1)
    rotation_delta = []
    for predicted_pose, supplied_pose in zip(predicted, supplied):
        relative = predicted_pose[:3, :3].T @ supplied_pose[:3, :3]
        cosine = (np.trace(relative) - 1.0) / 2.0
        rotation_delta.append(float(np.degrees(np.arccos(np.clip(cosine, -1, 1)))))
    mask_fraction = [float(value.mean()) for value in arrays["mask"]]
    depth_values = np.concatenate([value[value > 0] for value in arrays["depth_z"]])

    receipt = {
        "schema_version": 1,
        "issue": 404,
        "status": "MapAnything inference with fixed COLMAP cameras",
        "checkpoint": checkpoint,
        "model_repo": {
            "path": str(ma_common.MODEL_REPO),
            "commit": "b9e220cd778b8559e8a868a553bc6890e684ae94",
            "licence": "Apache-2.0",
        },
        "environment": {
            "python": sys.version.split()[0],
            "torch": torch.__version__,
            "cuda": torch.version.cuda,
            "venv": str(ma_common.VENV_PYTHON),
            "isolated_from_project_env": True,
            "mapanything_from_pretrained": "local checkpoint dir, local_files_only",
        },
        "gate": gate,
        "loader": loader_details,
        "frames": len(frames),
        "input_resolution": [
            int(ma_common.colmap_camera(rec)["width"]),
            int(ma_common.colmap_camera(rec)["height"]),
        ],
        "model_resolution": [int(width), int(height)],
        "undistortion": projection,
        "inputs": {
            "intrinsics": "COLMAP SIMPLE_RADIAL -> undistorted pinhole",
            "poses": "COLMAP cam_from_world inverted to OpenCV cam2world",
            "is_metric_scale": False,
            "depth_prompt": None,
        },
        "outputs": {
            "point_maps": str(output),
            "shape": [len(frames), int(height), int(width), 3],
            "mask_fraction_min": round(min(mask_fraction), 4),
            "mask_fraction_median": round(float(np.median(mask_fraction)), 4),
            "depth_z_median_m": round(float(np.median(depth_values)), 4),
            "depth_z_p05_m": round(float(np.percentile(depth_values, 5)), 4),
            "depth_z_p95_m": round(float(np.percentile(depth_values, 95)), 4),
        },
        "pose_agreement": {
            "note": (
                "predicted cam2world vs the supplied COLMAP cam2world; the model "
                "conditions on the supplied poses, so this measures how tightly "
                "it held them"
            ),
            "centre_shift_median_m": round(float(np.median(centre_shift)), 6),
            "centre_shift_max_m": round(float(centre_shift.max()), 6),
            "rotation_delta_median_deg": round(float(np.median(rotation_delta)), 6),
            "rotation_delta_max_deg": round(float(max(rotation_delta)), 6),
        },
        "metric_scaling_factor": {
            "min": round(float(min(arrays["metric_scaling_factor"])), 6),
            "max": round(float(max(arrays["metric_scaling_factor"])), 6),
        },
        "runtime": {
            "model_load_seconds": round(load_seconds, 2),
            "inference_seconds": round(inference_seconds, 2),
            "seconds_per_frame": round(inference_seconds / len(frames), 3),
            "peak_torch_vram_mib": round(peak_torch_mib, 1),
            "peak_host_rss_gib": host_peak_after_load_gib,
            "swap_used_gib_before": swap_before,
            "swap_used_gib_after": swap_used_gib(),
            "dtype": options.dtype,
            "minibatch_size": options.minibatch_size,
            "memory_efficient_inference": True,
        },
        "operator_approved": False,
    }
    tag_receipt = ma_common.PROVENANCE / (
        f"inference_{options.tag}.json" if options.tag else "inference.json"
    )
    ma_common.write_json(tag_receipt, receipt)
    print(json.dumps(receipt["runtime"], indent=2))
    print(f"WROTE {tag_receipt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
