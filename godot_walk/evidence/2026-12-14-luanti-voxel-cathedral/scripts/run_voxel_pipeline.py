#!/usr/bin/env python3
"""Build the deterministic Luanti voxel scenes for issue #410.

Writes only into the runtime directory:
  mods/<scene>/                        mod source, textures, scene.json
  worlds/voxel_<scene>/                disposable world + worldmods copy
  config/voxel_*.conf                  server/client configs
and writes small provenance JSON into the evidence provenance directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import sys
import time
from pathlib import Path

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import mesh_voxelizer as mv

REPO_ROOT = Path(__file__).resolve().parents[4]
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/luanti")
EVIDENCE = REPO_ROOT / "godot_walk/evidence/2026-12-14-luanti-voxel-cathedral"
ASSETS = RUNTIME / "assets"
SOURCE_LIBRARY = REPO_ROOT / "godot_walk/source_library/sources"

CATHEDRAL_TEX = (
    SOURCE_LIBRARY / "video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/textures"
)
HALL_TEX = (
    SOURCE_LIBRARY / "video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v2/textures"
)

MESH_CONFIGS = {
    "cathedral": {
        "obj": ASSETS / "cathedral_loft_aligned.obj",
        "spec": REPO_ROOT
        / "godot_walk/evidence/2026-12-11-mesh-colmap-alignment/rooms/cathedral-aligned/geometry_spec_aligned.json",
        "textures": {
            0: CATHEDRAL_TEX / "floor_sheet.png",
            1: CATHEDRAL_TEX / "wall_section_sheet.png",
            2: CATHEDRAL_TEX / "wall_section_sheet.png",
        },
        "path_key": "position",
        "inset_m": 0.0,
        "resolutions": [1.0, 0.5, 0.25],
        "views": ["spawn_up_corridor", "bend_mid"],
        "walk_start_m": 1.0,
        "walk_length_m": 4.0,
        "measured_spec_clearance_m": None,
    },
    "hall_v2": {
        "obj": ASSETS / "hall_v2.obj",
        "spec": REPO_ROOT
        / "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v2/geometry_spec.json",
        "textures": {
            0: HALL_TEX / "floor_sheet.png",
            1: HALL_TEX / "wall_section_sheet.png",
            2: HALL_TEX / "wall_section_sheet.png",
            3: HALL_TEX / "ceiling_sheet.png",
            4: HALL_TEX / "wall_section_sheet.png",
        },
        "path_key": "path_position_m",
        "inset_m": 0.75,
        "resolutions": [1.0, 0.5, 0.25],
        "views": ["spawn_up_hall", "walk_01_forward"],
        "walk_start_m": 2.0,
        "walk_length_m": 5.0,
        "measured_spec_clearance_m": 2.7648,
    },
}


def resolution_tag(resolution: float) -> str:
    if abs(resolution - 1.0) < 1e-9:
        return "1m"
    if abs(resolution - 0.5) < 1e-9:
        return "05m"
    if abs(resolution - 0.25) < 1e-9:
        return "025m"
    raise ValueError(f"unsupported resolution {resolution}")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def path_centres_from_spec(spec: dict, key: str) -> np.ndarray:
    return np.array(
        [[station[key][0], station[key][1]] for station in spec["stations"]],
        dtype=np.float64,
    )


def make_views(spec: dict, view_ids: list[str]) -> list[dict]:
    poses = {pose["id"]: pose for pose in spec.get("matched_poses", [])}
    views = []
    for view_id in view_ids:
        pose = poses[view_id]
        position = pose["position"]
        target = pose["target"]
        views.append(
            {
                "id": view_id,
                "camera_m": [position[0], position[1] + 0.5, position[2]],
                "target_m": [target[0], target[1], target[2]],
            }
        )
    return views


def point_along_path(path_centres: np.ndarray, distance_m: float) -> np.ndarray:
    starts = path_centres[:-1]
    ends = path_centres[1:]
    lengths = np.linalg.norm(ends - starts, axis=1)
    cumulative = np.concatenate([[0.0], np.cumsum(lengths)])
    total = float(cumulative[-1])
    distance = max(0.0, min(distance_m, total))
    segment = 0
    while segment < len(lengths) - 1 and distance > cumulative[segment + 1]:
        segment += 1
    weight = (
        0.0
        if lengths[segment] == 0
        else (distance - cumulative[segment]) / lengths[segment]
    )
    return starts[segment] * (1.0 - weight) + ends[segment] * weight


def make_walk(path_centres: np.ndarray, config: dict) -> dict:
    start = point_along_path(path_centres, config["walk_start_m"])
    target = point_along_path(
        path_centres, config["walk_start_m"] + config["walk_length_m"]
    )
    return {
        "start_m": [round(float(start[0]), 4), 0.0, round(float(start[1]), 4)],
        "target_m": [round(float(target[0]), 4), 0.0, round(float(target[1]), 4)],
    }


def make_lights(
    path_centres: np.ndarray, occupied_nodes: set[tuple[int, int, int]]
) -> list[list[int]]:
    """Place invisible light nodes in completely empty 1 m air cells near the centreline."""
    starts = path_centres[:-1]
    ends = path_centres[1:]
    lengths = np.linalg.norm(ends - starts, axis=1)
    total = float(np.sum(lengths))
    target_count = max(1, round(total / 4.0))
    lights: list[list[int]] = []
    seen: set[tuple[int, int, int]] = set()
    attempts = max(target_count * 4, 12)
    for step in range(attempts):
        if len(lights) >= target_count:
            break
        distance = total * (step + 0.5) / attempts
        centre = point_along_path(path_centres, distance)
        for height in (2.5, 2.0, 3.0, 1.5, 3.5):
            key = (
                math.floor(centre[0]) + 1,
                math.floor(height) + 1,
                math.floor(centre[1]) + 1,
            )
            if key in occupied_nodes or key in seen:
                continue
            seen.add(key)
            lights.append([key[0], key[1], key[2]])
            break
    return lights


def registration_sensitivity(
    mesh: mv.Mesh,
    images: dict[int, np.ndarray],
    resolution: float,
    name: str,
    obj_path: Path,
    base_result: dict,
    path_centres: np.ndarray,
    inset_m: float,
    base_clearance: dict,
) -> dict:
    shift = np.array([0.05, 0.0, 0.0])
    shifted_mesh = mv.Mesh(
        triangles=mesh.triangles + shift,
        uvs=mesh.uvs,
        surface_ids=mesh.surface_ids,
        normals=mesh.normals,
    )
    shifted_result = mv.voxelise(
        shifted_mesh, images, resolution, name + "_shift", obj_path
    )
    base_cells = {
        tuple(
            int(v) for v in (row + np.array(base_result["index_min"], dtype=np.int32))
        )
        for row in np.argwhere(base_result["solid_mask"])
    }
    shifted_cells = {
        tuple(
            int(v)
            for v in (row + np.array(shifted_result["index_min"], dtype=np.int32))
        )
        for row in np.argwhere(shifted_result["solid_mask"])
    }
    symmetric_difference = len(base_cells ^ shifted_cells)
    shifted_path = mv.resample_path(path_centres + shift[:2], 0.5, inset_m)
    shifted_clearance = mv.clearance_metrics(
        shifted_mesh,
        shifted_result["solid_mask"],
        shifted_result["index_min"],
        resolution,
        shifted_path,
    )
    base_voxel_min = base_clearance["voxel_capsule_clearance"].get("min_m")
    shifted_voxel_min = shifted_clearance["voxel_capsule_clearance"].get("min_m")
    return {
        "shift_m": [0.05, 0.0, 0.0],
        "direction_note": "mesh translated +0.05 m in x relative to the fixed lattice",
        "solid_voxels_base": len(base_cells),
        "solid_voxels_shifted": len(shifted_cells),
        "solid_voxel_symmetric_difference": symmetric_difference,
        "symmetric_difference_fraction_of_solid": round(
            symmetric_difference / max(1, len(base_cells)), 4
        ),
        "surface_deviation_shifted": shifted_result["surface_deviation"],
        "voxel_capsule_clearance_shifted_min_m": shifted_voxel_min,
        "voxel_capsule_clearance_change_m": (
            round(shifted_voxel_min - base_voxel_min, 4)
            if base_voxel_min is not None and shifted_voxel_min is not None
            else None
        ),
        "centreline_blocked_shifted": shifted_clearance["centreline_blocked_samples"],
    }


def write_runtime_configs() -> None:
    config_dir = RUNTIME / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    measure = """# Luanti voxel scene server config (issue #410). Runtime dir only.
gameid = backroomtest
fixed_map_seed = 410
mg_name = v7
max_block_generate_distance = 2
enable_damage = false
creative_mode = false
time_speed = 0
server_name = backrooms luanti voxel (issue 410)
server_announce = false
port = 31010
bind_address = 127.0.0.1
enable_client_modding = false
enable_console = false
server_map_save_interval = 5000
voxel.mode = measure
"""
    serve = measure.replace("voxel.mode = measure", "voxel.mode = serve")
    client = """# Luanti voxel client config (issue #410). Xvfb + llvmpipe capture only.
player_name = voxel
password = voxel
fullscreen = false
screen_w = 1280
screen_h = 720
autosave_screensize = false
enable_sound = false
viewing_range = 80
fov = 75
screenshot_path = /mnt/sharedOs/backrooms-track-a-runtime/luanti/screenshots/voxel
screenshots_path = /mnt/sharedOs/backrooms-track-a-runtime/luanti/screenshots/voxel
show_debug_info = false
recent_chat_messages = 2
display_gamma = 1.6
profiler.load = false
texture_filter = nearest
serverlist_url = servers.minetest.net
fps_max = 60
name = voxel
"""
    (config_dir / "voxel_measure.conf").write_text(measure, encoding="utf-8")
    (config_dir / "voxel_serve.conf").write_text(serve, encoding="utf-8")
    (config_dir / "voxel_client.conf").write_text(client, encoding="utf-8")


def write_mod_and_world(scene_name: str, scene: dict, temp_dir: Path) -> None:
    mod_source = EVIDENCE / "fixture/mod_luanti_voxel"
    mod_dir = RUNTIME / "mods" / scene_name
    if mod_dir.exists():
        shutil.rmtree(mod_dir)
    (mod_dir / "textures").mkdir(parents=True)
    shutil.copy2(mod_source / "init.lua", mod_dir / "init.lua")
    (mod_dir / "mod.conf").write_text(
        f"name = luanti_voxel\n"
        f"title = Voxel scene {scene_name} (issue #410)\n"
        f"description = Deterministic voxelised measured room; runtime-only world.\n"
        f"depends =\noptional_depends =\n",
        encoding="utf-8",
    )
    (mod_dir / "scene.json").write_text(
        json.dumps(scene, separators=(",", ":"), sort_keys=True),
        encoding="utf-8",
    )
    mv.white_texture().save(mod_dir / "textures/voxel_white.png")
    mv.palette_image().save(mod_dir / "textures/voxel_palette.png")

    world_dir = RUNTIME / "worlds" / f"voxel_{scene_name}"
    if world_dir.exists():
        shutil.rmtree(world_dir)
    worldmods_dir = world_dir / "worldmods"
    worldmods_dir.mkdir(parents=True)
    (world_dir / "world.mt").write_text(
        f"# Luanti voxel world {scene_name} (issue #410). Disposable; runtime dir only.\n"
        f"gameid = backroomtest\n"
        f"world_name = voxel_{scene_name}\n"
        f"backend = sqlite3\n"
        f"player_backend = sqlite3\n"
        f"auth_backend = sqlite3\n"
        f"mod_storage_backend = sqlite3\n",
        encoding="utf-8",
    )
    shutil.copytree(mod_dir, worldmods_dir / "luanti_voxel")
    (temp_dir / f"config_voxel_{scene_name}.json").write_text(
        json.dumps({"scene": scene_name}, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=EVIDENCE / "provenance/voxel_metrics.json",
    )
    parser.add_argument(
        "--scenes",
        nargs="*",
        default=None,
        help="optional subset of scene names to build",
    )
    args = parser.parse_args()

    RUNTIME.mkdir(parents=True, exist_ok=True)
    (RUNTIME / "mods").mkdir(exist_ok=True)
    (RUNTIME / "worlds").mkdir(exist_ok=True)
    (RUNTIME / "logs").mkdir(exist_ok=True)
    (RUNTIME / "screenshots/voxel").mkdir(parents=True, exist_ok=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    temp_dir = RUNTIME / "logs/voxel_manifest_tmp"
    temp_dir.mkdir(parents=True, exist_ok=True)
    write_runtime_configs()

    combined = {
        "schema": "luanti-voxel-python-metrics/1",
        "issue": 410,
        "date": "2026-12-14",
        "note": "Python voxeliser measurements; server/capture metrics are merged from the Luanti runs.",
        "scenes": {},
    }
    mesh_cache: dict[str, tuple[mv.Mesh, dict[int, np.ndarray], dict, np.ndarray]] = {}

    for mesh_name, config in MESH_CONFIGS.items():
        spec = json.loads(config["spec"].read_text(encoding="utf-8"))
        path_centres = path_centres_from_spec(spec, config["path_key"])
        images = mv.load_surface_images(config["textures"])
        mesh = mv.orient_normals_inward(mv.load_mesh(config["obj"]), path_centres)
        mesh_cache[mesh_name] = (mesh, images, spec, path_centres)
        for resolution in config["resolutions"]:
            scene_name = f"{mesh_name}_{resolution_tag(resolution)}"
            if args.scenes and scene_name not in args.scenes:
                continue
            started = time.perf_counter()
            result = mv.voxelise(
                mesh,
                images,
                resolution,
                scene_name,
                config["obj"],
                seed=410,
            )
            voxelise_ms = round((time.perf_counter() - started) * 1000.0, 3)
            sample_path = mv.resample_path(path_centres, 0.5, config["inset_m"])
            clearance = mv.clearance_metrics(
                mesh,
                result["solid_mask"],
                result["index_min"],
                resolution,
                sample_path,
            )
            scene = result["scene"]
            scene["mesh"] = mesh_name
            scene["views"] = make_views(spec, config["views"])
            scene["walk"] = make_walk(path_centres, config)
            occupied_nodes = {(node[0], node[1], node[2]) for node in scene["nodes"]}
            scene["lights"] = make_lights(path_centres, occupied_nodes)
            scene["clear_bbox_min"] = [value - 1 for value in scene["node_bbox_min"]]
            scene["clear_bbox_max"] = [value + 1 for value in scene["node_bbox_max"]]
            scene["views_eye_height_m"] = 1.1
            scene["luanti_player_collision_height_m"] = 2.21
            scene["measured_spec_clearance_m"] = config["measured_spec_clearance_m"]
            write_mod_and_world(scene_name, scene, temp_dir)

            sensitivity = registration_sensitivity(
                mesh,
                images,
                resolution,
                scene_name,
                config["obj"],
                result,
                path_centres,
                config["inset_m"],
                clearance,
            )
            metrics = {
                "scene": scene_name,
                "mesh": mesh_name,
                "resolution_m": resolution,
                "inputs": {
                    "obj": str(config["obj"]),
                    "obj_sha256": file_sha256(config["obj"]),
                    "spec": str(config["spec"]),
                    "spec_sha256": file_sha256(config["spec"]),
                    "textures": {
                        str(surface_id): {
                            "path": str(texture_path),
                            "sha256": file_sha256(texture_path),
                        }
                        for surface_id, texture_path in config["textures"].items()
                    },
                },
                "mesh_triangles": result["mesh_triangles"],
                "voxels": result["voxels"],
                "surface_deviation": result["surface_deviation"],
                "clearance": clearance,
                "measured_spec_clearance_m": config["measured_spec_clearance_m"],
                "clearance_inset_m": config["inset_m"],
                "clearance_samples": int(sample_path.shape[0]),
                "registration_shift_0_05_m": sensitivity,
                "timing": {
                    "python_voxelise_wall_ms": voxelise_ms,
                    "python_voxelise_metrics_only_ms": result["voxelise_metrics_ms"],
                },
            }
            combined["scenes"][scene_name] = metrics
            print(
                scene_name,
                "nodes",
                metrics["voxels"]["luanti_nodes"],
                "solid",
                metrics["voxels"]["solid_cells"],
                "dev_mean",
                metrics["surface_deviation"]["mean_m"],
                "dev_max",
                metrics["surface_deviation"]["max_m"],
                "clr",
                clearance["voxel_capsule_clearance"].get("min_m"),
                "shift_sym",
                sensitivity["solid_voxel_symmetric_difference"],
                "ms",
                voxelise_ms,
            )

    if args.out.exists() and args.scenes:
        previous = json.loads(args.out.read_text(encoding="utf-8"))
        previous_scenes = previous.get("scenes", {})
        previous_scenes.update(combined["scenes"])
        combined["scenes"] = previous_scenes
    args.out.write_text(
        json.dumps(combined, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
