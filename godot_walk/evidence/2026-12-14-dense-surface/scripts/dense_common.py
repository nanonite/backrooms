#!/usr/bin/env python3
"""Shared, CPU-only plumbing for the #407 dense-surface study.

The inputs are the cached #404 MapAnything point maps plus the #400/#396
COLMAP solve.  Nothing here imports torch, MapAnything or VGGT: the CPU study
reuses the #400 labels, labels hash, projection rule, ray scorer and similarity
helper without changing any historical receipt.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import open3d as o3d

EVIDENCE = Path(__file__).resolve().parents[1]
ROOT = EVIDENCE.parents[2]
PROVENANCE = EVIDENCE / "provenance"
CROPS = EVIDENCE / "crops"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/dense-surface")
MAPANYTHING_EVIDENCE = ROOT / "godot_walk/evidence/2026-12-12-mapanything-cathedral"
MAPANYTHING_SCRIPTS = MAPANYTHING_EVIDENCE / "scripts"
sys.path.insert(0, str(ROOT / "godot_walk/evidence/2026-12-11-scorer-controls/scripts"))
sys.path.insert(
    0, str(ROOT / "godot_walk/evidence/2026-12-11-mesh-colmap-alignment/scripts")
)
sys.path.insert(
    0, str(ROOT / "godot_walk/evidence/2026-12-10-matched-source-fusion/scripts")
)
if str(MAPANYTHING_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(MAPANYTHING_SCRIPTS))
import geometry_common as geometry
import geometry_replacement as replacement
import ma_common

POINT_MAPS = ma_common.POINT_MAPS
BRIDGE = geometry.BRIDGE
SFM = geometry.SFM
SPARSE = geometry.SPARSE
FULL_WIDTH = 1920
FULL_HEIGHT = 1080
MODEL_WIDTH = 518
MODEL_HEIGHT = 294
GRID_STRIDE = 6
MAX_EDGE_M = 0.30
WALL_RADIUS_M = (0.6, 3.0)
WALL_RADIAL_DOT = 0.6
DEPTH_ORDER_TOLERANCE_M = 0.5
TRAINING_DEPTH_TOLERANCE_RANGE_M = (0.02, 0.05)
GIB = 1024.0**3


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def relative(path: Path) -> str:
    resolved = Path(path).resolve()
    try:
        return str(resolved.relative_to(ROOT))
    except ValueError:
        return str(resolved)


def load_bundle() -> dict:
    if not POINT_MAPS.is_file():
        raise RuntimeError(f"missing cached point maps: {POINT_MAPS}")
    with np.load(POINT_MAPS, allow_pickle=False) as archive:
        bundle = {key: archive[key] for key in archive.files}
    if bundle["pts3d"].shape[1:3] != (MODEL_HEIGHT, MODEL_WIDTH):
        raise RuntimeError(f"unexpected point-map shape {bundle['pts3d'].shape}")
    return bundle


def registration(bundle: dict) -> dict:
    """MapAnything predicted frame -> bridge room frame; #404 protocol."""
    fitted = ma_common.point_map_registration(bundle)
    colmap = ma_common.colmap_similarity()
    scale, rotation, translation, rms = (
        float(fitted["scale"]),
        fitted["rotation"],
        fitted["translation"],
        float(fitted["rms_m"]),
    )
    relative_rotation = rotation.T @ colmap["rotation"]
    angle = float(
        np.degrees(
            np.arccos(np.clip((np.trace(relative_rotation) - 1.0) / 2.0, -1.0, 1.0))
        )
    )
    return {
        "method": "MapAnything predicted camera centres -> bridge centre_godot",
        "scale": scale,
        "rotation": rotation,
        "translation": translation,
        "rms_m": rms,
        "colmap_scale": float(colmap["scale"]),
        "colmap_rms_m": float(colmap["rms_m"]),
        "relative_scale_predicted_to_supplied": float(scale / colmap["scale"]),
        "relative_rotation_deg": angle,
    }


def apply_similarity(points: np.ndarray, fitted: dict) -> np.ndarray:
    """Transform predicted-frame points to the room exactly once."""
    points = np.asarray(points, dtype=np.float64)
    return (
        fitted["scale"] * (points.reshape(-1, 3) @ fitted["rotation"].T)
        + fitted["translation"]
    ).reshape(points.shape)


def rotate_normals(normals: np.ndarray, fitted: dict) -> np.ndarray:
    """Rotate normals once; never scale or translate them."""
    rotated = np.asarray(normals, dtype=np.float64) @ fitted["rotation"].T
    length = np.linalg.norm(rotated, axis=-1, keepdims=True)
    return rotated / np.maximum(length, 1e-12)


def grid_adapter() -> dict:
    """Exact crop/resize adapter 1920x1080 -> 518x294 and back.

    MapAnything's fixed_mapping picks 518x294 for 16:9 and its rescale stage
    floors the intermediate width to 522 (scale_final 0.27222 while the actual
    horizontal ratio is 522/1920 = 0.271875), then crops two columns.  The
    exact pixel-centre affine map is anisotropic; using the single isotropic
    Kfor the crop would move the horizontal border by 0.33 px.
    """
    scale_final = max(MODEL_WIDTH / FULL_WIDTH, MODEL_HEIGHT / FULL_HEIGHT) + 1e-8
    resized_width = int(np.floor(FULL_WIDTH * scale_final))
    resized_height = int(np.floor(FULL_HEIGHT * scale_final))
    crop_left = (resized_width - MODEL_WIDTH) // 2
    crop_top = (resized_height - MODEL_HEIGHT) // 2
    return {
        "input_size": [FULL_WIDTH, FULL_HEIGHT],
        "model_size": [MODEL_WIDTH, MODEL_HEIGHT],
        "resized_size": [resized_width, resized_height],
        "scale_final": float(scale_final),
        "scale_x": float(resized_width / FULL_WIDTH),
        "scale_y": float(resized_height / FULL_HEIGHT),
        "crop_left": int(crop_left),
        "crop_top": int(crop_top),
    }


def full_to_grid_pixels(pixels: np.ndarray, adapter: dict) -> np.ndarray:
    pixels = np.asarray(pixels, dtype=np.float64)
    x = (pixels[..., 0] + 0.5) * adapter["scale_x"] - 0.5 - adapter["crop_left"]
    y = (pixels[..., 1] + 0.5) * adapter["scale_y"] - 0.5 - adapter["crop_top"]
    return np.stack([x, y], axis=-1)


def grid_to_full_pixels(pixels: np.ndarray, adapter: dict) -> np.ndarray:
    pixels = np.asarray(pixels, dtype=np.float64)
    x = (pixels[..., 0] + adapter["crop_left"] + 0.5) / adapter["scale_x"] - 0.5
    y = (pixels[..., 1] + adapter["crop_top"] + 0.5) / adapter["scale_y"] - 0.5
    return np.stack([x, y], axis=-1)


def adapter_intrinsics(full_matrix: np.ndarray, adapter: dict) -> np.ndarray:
    """Anisotropic pinhole K matching the exact resize/crop pixel map."""
    matrix = np.array(full_matrix, dtype=np.float64, copy=True)
    matrix[0, 0] *= adapter["scale_x"]
    matrix[1, 1] *= adapter["scale_y"]
    matrix[0, 2] = (
        (matrix[0, 2] + 0.5) * adapter["scale_x"] - 0.5 - adapter["crop_left"]
    )
    matrix[1, 2] = (matrix[1, 2] + 0.5) * adapter["scale_y"] - 0.5 - adapter["crop_top"]
    return matrix


def mapanything_crop_matrix(full_matrix: np.ndarray, adapter: dict) -> np.ndarray:
    """The single isotropic K MapAnything's crop helper produces."""
    matrix = np.array(full_matrix, dtype=np.float64, copy=True)
    scale = adapter["scale_final"]
    resized = np.array(adapter["resized_size"], dtype=np.float64)
    input_size = np.array(adapter["input_size"], dtype=np.float64)
    offset = 0.5 * (input_size * scale - resized)
    # OpenCV -> COLMAP (+0.5), scale, subtract offset, COLMAP -> OpenCV (-0.5).
    matrix[0, 2] += 0.5
    matrix[1, 2] += 0.5
    matrix[:2, :] *= scale
    matrix[0, 2] -= offset[0]
    matrix[1, 2] -= offset[1]
    matrix[0, 2] -= 0.5
    matrix[1, 2] -= 0.5
    margins = resized - np.array(adapter["model_size"], dtype=np.float64)
    crop_offset = 0.5 * margins
    matrix[0, 2] += 0.5
    matrix[1, 2] += 0.5
    matrix[0, 2] -= crop_offset[0]
    matrix[1, 2] -= crop_offset[1]
    matrix[0, 2] -= 0.5
    matrix[1, 2] -= 0.5
    return matrix


def pixel_grid_image_pixels(height: int, width: int) -> np.ndarray:
    grid_x, grid_y = np.meshgrid(
        np.arange(width, dtype=np.float64), np.arange(height, dtype=np.float64)
    )
    return np.stack([grid_x, grid_y], axis=-1)


def unit_ray_z_component(intrinsics: np.ndarray, pixels: np.ndarray) -> np.ndarray:
    """Convert a range along a unit ray to camera Z via the ray's z component."""
    inverse = np.linalg.inv(intrinsics)
    homogeneous = np.concatenate([pixels, np.ones_like(pixels[..., :1])], axis=-1)
    rays = homogeneous @ inverse.T
    length = np.linalg.norm(rays, axis=-1, keepdims=True)
    return (rays[..., 2:3] / np.maximum(length, 1e-12))[..., 0]


def range_to_z(ranges: np.ndarray, intrinsics: np.ndarray, pixels: np.ndarray):
    return ranges * unit_ray_z_component(intrinsics, pixels)


def z_to_range(depths_z: np.ndarray, intrinsics: np.ndarray, pixels: np.ndarray):
    z_component = unit_ray_z_component(intrinsics, pixels)
    return depths_z / np.maximum(z_component, 1e-12)


def unproject_world(
    depths_z: np.ndarray,
    intrinsics: np.ndarray,
    cam2world: np.ndarray,
    pixels: np.ndarray,
) -> np.ndarray:
    """OpenCV pinhole unprojection X = C + Rc2w Z K^-1 [u, v, 1]^T."""
    homogeneous = np.concatenate([pixels, np.ones_like(pixels[..., :1])], axis=-1)
    camera = depths_z[..., None] * (homogeneous @ np.linalg.inv(intrinsics).T)
    return camera @ cam2world[:3, :3].T + cam2world[:3, 3]


def project_camera(
    points: np.ndarray,
    intrinsics: np.ndarray,
    cam2world: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    offset = np.asarray(points) - cam2world[:3, 3]
    camera = offset @ cam2world[:3, :3]
    depth = camera[..., 2]
    safe = np.where(np.abs(depth) < 1e-9, 1e-9, depth)
    pixels = np.stack(
        [
            intrinsics[0, 0] * camera[..., 0] / safe + intrinsics[0, 2],
            intrinsics[1, 1] * camera[..., 1] / safe + intrinsics[1, 2],
        ],
        axis=-1,
    )
    return pixels, depth


def resource_precheck() -> dict:
    """Record the #346 guard inputs; this study performs no GPU inference."""
    meminfo = {}
    for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
        key, _, rest = line.partition(":")
        if key in {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"}:
            meminfo[key] = int(rest.strip().split()[0]) * 1024
    arc = {}
    arc_path = Path("/proc/spl/kstat/zfs/arcstats")
    if arc_path.is_file():
        for line in arc_path.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) == 3 and parts[0] in {"size", "c_min", "c_max"}:
                arc[parts[0]] = int(parts[2])
    reclaimable_arc = max(0, arc.get("size", 0) - arc.get("c_min", 0))
    available = (meminfo.get("MemAvailable", 0) + reclaimable_arc) / GIB
    gpu = subprocess.run(
        [
            "nvidia-smi",
            "--query-gpu=name,memory.total,memory.used",
            "--format=csv,noheader,nounits",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    name, total, used = [part.strip() for part in gpu.split(",")]
    processes = subprocess.run(
        [
            "nvidia-smi",
            "--query-compute-apps=pid,process_name,used_memory",
            "--format=csv,noheader",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    free_vram = (int(total) - int(used)) / 1024.0
    return {
        "applies_to": "#407 dense-surface Stage 0/1 CPU study",
        "required_ram_gib": 32.0,
        "required_vram_gib": 8.0,
        "ram": {
            "mem_available_gib": round(meminfo.get("MemAvailable", 0) / GIB, 3),
            "zfs_arc_reclaimable_gib": round(reclaimable_arc / GIB, 3),
            "total_available_gib": round(available, 3),
            "swap_used_gib": round(
                (meminfo.get("SwapTotal", 0) - meminfo.get("SwapFree", 0)) / GIB, 3
            ),
        },
        "gpu": {
            "name": name,
            "total_gib": round(int(total) / 1024.0, 3),
            "used_gib": round(int(used) / 1024.0, 3),
            "free_gib": round(free_vram, 3),
            "compute_processes": [
                line for line in processes.splitlines() if line.strip()
            ],
        },
        "gpu_processes_of_ours": 0,
        "inference_used": False,
        "note": (
            "CPU-only study over cached #404 point maps; guard recorded so no "
            "new GPU inference can occur covertly. No guard override."
        ),
        "ok": bool(available >= 32.0 and free_vram >= 8.0),
    }


def raycast_triangles(
    triangles: np.ndarray,
    origins: np.ndarray,
    directions: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """First-hit ray cast through Open3D's CPU Embree scene.

    trimesh's pyembree wrapper missed ~5-7% of hits on dense coplanar grids in
    this environment; Open3D returns the same coverage for stride 1 and 4.
    """
    if len(triangles) == 0:
        return np.full(len(directions), np.inf), np.full(len(directions), -1)
    flat = np.asarray(triangles, dtype=np.float32).reshape(-1, 3)
    faces = np.arange(len(flat), dtype=np.uint32).reshape(-1, 3)
    scene = o3d.t.geometry.RaycastingScene()
    mesh = o3d.t.geometry.TriangleMesh(o3d.core.Tensor(flat), o3d.core.Tensor(faces))
    scene.add_triangles(mesh)
    rays = np.concatenate(
        [
            np.asarray(origins, dtype=np.float32),
            np.asarray(directions, dtype=np.float32),
        ],
        axis=1,
    )
    answer = scene.cast_rays(o3d.core.Tensor(rays))
    distance = answer["t_hit"].numpy().astype(np.float64)
    primitive = answer["primitive_ids"].numpy().astype(np.int64)
    miss = ~np.isfinite(distance)
    distance[miss] = np.inf
    primitive[miss] = -1
    return distance, primitive


def summarise(values: np.ndarray) -> dict:
    finite = np.asarray(values)[np.isfinite(values)]
    if not len(finite):
        return {"points": 0}
    absolute = np.abs(finite)
    return {
        "points": len(finite),
        "median_signed_m": round(float(np.median(finite)), 4),
        "median_abs_m": round(float(np.median(absolute)), 4),
        "p25_m": round(float(np.quantile(finite, 0.25)), 4),
        "p75_m": round(float(np.quantile(finite, 0.75)), 4),
        "p95_abs_m": round(float(np.quantile(absolute, 0.95)), 4),
        "max_abs_m": round(float(absolute.max()), 4),
    }


__all__ = [
    "BRIDGE",
    "CROPS",
    "DEPTH_ORDER_TOLERANCE_M",
    "EVIDENCE",
    "FULL_HEIGHT",
    "FULL_WIDTH",
    "GIB",
    "GRID_STRIDE",
    "MAPANYTHING_EVIDENCE",
    "MAX_EDGE_M",
    "MODEL_HEIGHT",
    "MODEL_WIDTH",
    "POINT_MAPS",
    "PROVENANCE",
    "ROOT",
    "RUNTIME",
    "SFM",
    "SPARSE",
    "TRAINING_DEPTH_TOLERANCE_RANGE_M",
    "WALL_RADIAL_DOT",
    "WALL_RADIUS_M",
    "adapter_intrinsics",
    "apply_similarity",
    "full_to_grid_pixels",
    "geometry",
    "grid_adapter",
    "grid_to_full_pixels",
    "load_bundle",
    "ma_common",
    "mapanything_crop_matrix",
    "pixel_grid_image_pixels",
    "project_camera",
    "range_to_z",
    "read_json",
    "registration",
    "relative",
    "replacement",
    "resource_precheck",
    "rotate_normals",
    "sha256_file",
    "summarise",
    "unit_ray_z_component",
    "unproject_world",
    "write_json",
    "z_to_range",
]
