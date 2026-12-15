#!/usr/bin/env python3
"""Build the #413 textured 0.5 m Luanti voxel scenes in the runtime directory.

Writes only into the runtime directory:
  mods/textured_<scene>/       mod source, fused_atlas.png, scene.json
  worlds/voxel_textured_<scene>/
  config/textured_*.conf
and writes small provenance JSON into this evidence directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(
    0,
    str(
        Path(__file__).resolve().parents[1]
        / "../2026-12-14-luanti-voxel-cathedral/scripts"
    ),
)

import mesh_voxelizer as mv
import textured_voxelizer as tv

REPO_ROOT = Path(__file__).resolve().parents[4]
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/luanti")
EVIDENCE = REPO_ROOT / "godot_walk/evidence/2026-12-14-luanti-textured-voxel"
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
        "views": [
            "spawn_up_corridor",
            "west_wall_strata",
            "bend_mid",
            "bend_exit",
        ],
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
        "views": [
            "spawn_up_hall",
            "walk_01_forward",
            "east_wall_detail",
            "hall_exit",
        ],
        "walk_start_m": 2.0,
        "walk_length_m": 5.0,
        "measured_spec_clearance_m": 2.7648,
    },
}

RESOLUTION = 0.5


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
                int(np.floor(centre[0])) + 1,
                int(np.floor(height)) + 1,
                int(np.floor(centre[1])) + 1,
            )
            if key in occupied_nodes or key in seen:
                continue
            seen.add(key)
            lights.append([key[0], key[1], key[2]])
            break
    return lights


def write_runtime_configs() -> None:
    config_dir = RUNTIME / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    measure = """# Luanti textured voxel server config (issue #413). Runtime dir only.
gameid = backroomtest
fixed_map_seed = 413
mg_name = v7
max_block_generate_distance = 2
enable_damage = false
creative_mode = false
time_speed = 0
server_name = backrooms luanti textured voxel (issue 413)
server_announce = false
port = 31012
bind_address = 127.0.0.1
enable_client_modding = false
enable_console = false
server_map_save_interval = 5000
textured.mode = measure
"""
    serve = measure.replace("textured.mode = measure", "textured.mode = serve")
    client = """# Luanti textured voxel client config (issue #413). Virtual display only.
player_name = texvox
password = texvox
fullscreen = false
screen_w = 1280
screen_h = 720
autosave_screensize = false
enable_sound = false
viewing_range = 80
fov = 75
screenshot_path = /mnt/sharedOs/backrooms-track-a-runtime/luanti/screenshots/textured
screenshots_path = /mnt/sharedOs/backrooms-track-a-runtime/luanti/screenshots/textured
show_debug_info = false
recent_chat_messages = 2
display_gamma = 1.6
profiler.load = false
texture_filter = nearest
serverlist_url = servers.minetest.net
fps_max = 60
name = texvox
"""
    operator = serve.replace("port = 31012", "port = 31013").replace(
        "textured.mode = serve",
        "textured.mode = serve\ntextured.tour = false",
    )
    operator_client = (
        client.replace("player_name = texvox", "player_name = operator")
        .replace("password = texvox", "password = operator")
        .replace("name = texvox", "name = operator")
    )
    (config_dir / "textured_measure.conf").write_text(measure, encoding="utf-8")
    (config_dir / "textured_serve.conf").write_text(serve, encoding="utf-8")
    (config_dir / "textured_operator.conf").write_text(operator, encoding="utf-8")
    (config_dir / "textured_client.conf").write_text(client, encoding="utf-8")
    (config_dir / "textured_client_operator.conf").write_text(
        operator_client, encoding="utf-8"
    )
    launcher = EVIDENCE / "fixture/runtime/textured_walk.sh"
    target = RUNTIME / "textured_walk.sh"
    if launcher.exists():
        shutil.copy2(launcher, target)
        target.chmod(0o755)


def write_mod_and_world(scene_name: str, scene: dict, atlas, temp_dir: Path) -> dict:
    mod_source = EVIDENCE / "fixture/mod_luanti_textured"
    mod_dir = RUNTIME / "mods" / f"textured_{scene_name}"
    if mod_dir.exists():
        shutil.rmtree(mod_dir)
    (mod_dir / "textures").mkdir(parents=True)
    shutil.copy2(mod_source / "init.lua", mod_dir / "init.lua")
    (mod_dir / "mod.conf").write_text(
        f"name = luanti_textured\n"
        f"title = Textured voxel scene {scene_name} (issue #413)\n"
        f"description = Textured 0.5 m voxelised measured room from the fused atlas; runtime-only world.\n"
        f"depends =\noptional_depends =\n",
        encoding="utf-8",
    )
    scene_path = mod_dir / "scene.json"
    scene_text = json.dumps(scene, separators=(",", ":"), sort_keys=True)
    scene_path.write_text(scene_text, encoding="utf-8")
    atlas_path = mod_dir / "textures/fused_atlas.png"
    atlas.save(atlas_path, "PNG", optimize=True)
    white_path = mod_dir / "textures/voxel_white.png"
    mv.white_texture().save(white_path, "PNG", optimize=True)

    world_dir = RUNTIME / "worlds" / f"voxel_textured_{scene_name}"
    if world_dir.exists():
        shutil.rmtree(world_dir)
    worldmods_dir = world_dir / "worldmods"
    worldmods_dir.mkdir(parents=True)
    (world_dir / "world.mt").write_text(
        f"# Luanti textured voxel world {scene_name} (issue #413). Disposable; runtime dir only.\n"
        f"gameid = backroomtest\n"
        f"world_name = voxel_textured_{scene_name}\n"
        f"backend = sqlite3\n"
        f"player_backend = sqlite3\n"
        f"auth_backend = sqlite3\n"
        f"mod_storage_backend = sqlite3\n",
        encoding="utf-8",
    )
    shutil.copytree(mod_dir, worldmods_dir / "luanti_textured")
    (temp_dir / f"config_textured_{scene_name}.json").write_text(
        json.dumps({"scene": scene_name}, indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "mod_dir": str(mod_dir),
        "world_dir": str(world_dir),
        "scene_json_bytes": scene_path.stat().st_size,
        "scene_json_sha256": file_sha256(scene_path),
        "atlas_bytes": atlas_path.stat().st_size,
        "atlas_sha256": file_sha256(atlas_path),
        "atlas_resolution": list(atlas.size),
        "white_texture_bytes": white_path.stat().st_size,
        "total_media_bytes": (
            scene_path.stat().st_size
            + atlas_path.stat().st_size
            + white_path.stat().st_size
        ),
        "mod_bytes": sum(
            path.stat().st_size for path in mod_dir.rglob("*") if path.is_file()
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=EVIDENCE / "provenance/textured_python_metrics.json",
    )
    args = parser.parse_args()

    RUNTIME.mkdir(parents=True, exist_ok=True)
    (RUNTIME / "mods").mkdir(exist_ok=True)
    (RUNTIME / "worlds").mkdir(exist_ok=True)
    (RUNTIME / "logs").mkdir(exist_ok=True)
    (RUNTIME / "screenshots/textured").mkdir(parents=True, exist_ok=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    temp_dir = RUNTIME / "logs/textured_manifest_tmp"
    temp_dir.mkdir(parents=True, exist_ok=True)
    write_runtime_configs()

    combined = {
        "schema": "luanti-textured-python-metrics/1",
        "issue": 413,
        "date": "2026-12-15",
        "note": (
            "Python texture bake measurements; Luanti server/capture metrics are "
            "merged by collect_provenance.py."
        ),
        "scenes": {},
    }

    for mesh_name, config in MESH_CONFIGS.items():
        spec = json.loads(config["spec"].read_text(encoding="utf-8"))
        path_centres = path_centres_from_spec(spec, config["path_key"])
        images = mv.load_surface_images(config["textures"])
        mesh = mv.orient_normals_inward(mv.load_mesh(config["obj"]), path_centres)
        scene_name = f"{mesh_name}_05m"
        result = tv.bake_textured_scene(
            mesh,
            images,
            RESOLUTION,
            scene_name,
            config["obj"],
            seed=410,
        )
        scene = result["scene"]
        scene["mesh"] = mesh_name
        scene["issue"] = 413
        scene["views"] = make_views(spec, config["views"])
        scene["walk"] = make_walk(path_centres, config)
        occupied_nodes = {
            (node[0], node[1], node[2]) for node in result["scene"]["nodes"]
        }
        scene["lights"] = make_lights(path_centres, occupied_nodes)
        scene["clear_bbox_min"] = [value - 1 for value in scene["node_bbox_min"]]
        scene["clear_bbox_max"] = [value + 1 for value in scene["node_bbox_max"]]
        scene["views_eye_height_m"] = 1.1
        scene["luanti_player_collision_height_m"] = 2.21
        scene["measured_spec_clearance_m"] = config["measured_spec_clearance_m"]
        runtime = write_mod_and_world(scene_name, scene, result["atlas"], temp_dir)

        metrics = result["metrics"]
        metrics.update(runtime)
        metrics["view_ids"] = config["views"]
        metrics["inputs"] = {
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
        }
        combined["scenes"][scene_name] = metrics
        print(
            scene_name,
            "nodes",
            metrics["nodes"],
            "defs",
            metrics["node_definitions"],
            "tiles",
            metrics["unique_tiles"],
            "atlas",
            metrics["atlas_pixels"],
            "media_bytes",
            metrics["total_media_bytes"],
            "bake_ms",
            metrics["texture_bake_ms"],
        )

    args.out.write_text(
        json.dumps(combined, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
