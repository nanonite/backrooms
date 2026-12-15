#!/usr/bin/env python3
"""Build the #412 runtime maze mod, world, textures and configs.

Writes only into the runtime directory:
  mods/maze/              mod source, generated textures, measured scenes
  worlds/maze/                   disposable world + worldmods/luanti_maze
  config/maze_*.conf             server/client configs
  maze_walk.sh                   operator GPU launch script
and the deterministic plan fixture under the evidence directory.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import sys
from pathlib import Path

from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = Path(__file__).resolve().parents[4]
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/luanti")
EVIDENCE = REPO_ROOT / "godot_walk/evidence/2026-12-14-luanti-maze-layer"
sys.path.insert(0, str(SCRIPT_DIR))

import generate_maze_plan as plan_gen

PORT = 31011


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def make_blank_texture() -> Image.Image:
    return Image.new("RGBA", (16, 16), (0, 0, 0, 0))


def make_portal_texture() -> Image.Image:
    frames = 8
    size = 16
    image = Image.new("RGBA", (size, size * frames), (0, 0, 0, 255))
    pixels = image.load()
    for frame in range(frames):
        phase = 2.0 * math.pi * frame / frames
        for y in range(size):
            for x in range(size):
                cx, cy = x - 7.5, y - 7.5
                radius = math.hypot(cx, cy)
                angle = math.atan2(cy, cx)
                swirl = 0.5 + 0.5 * math.sin(angle * 2.0 + radius * 1.15 - phase)
                ring = 0.5 + 0.5 * math.cos(radius * 1.6 - phase)
                value = int(60 + 165 * swirl * (0.55 + 0.45 * ring))
                value = max(0, min(255, value))
                pixels[x, frame * size + y] = (value, value, value, 255)
    return image


def make_door_texture(style: str) -> Image.Image:
    size = 32
    if style == "a":
        base, panel, trim, handle = (
            (58, 112, 118),
            (36, 78, 86),
            (22, 48, 54),
            (214, 190, 96),
        )
    else:
        base, panel, trim, handle = (
            (138, 96, 52),
            (104, 68, 34),
            (66, 42, 20),
            (226, 198, 120),
        )
    image = Image.new("RGBA", (size, size), (*base, 255))
    pixels = image.load()
    for y in range(size):
        for x in range(size):
            if x < 3 or x >= size - 3 or y < 3 or y >= size - 3:
                pixels[x, y] = (*trim, 255)
            elif 6 <= x < size - 6 and (6 <= y < 14 or 18 <= y < size - 6):
                pixels[x, y] = (*panel, 255)
    for y in range(13, 19):
        for x in range(size - 8, size - 4):
            pixels[x, y] = (*handle, 255)
    return image


def generate_textures(texture_dir: Path) -> dict:
    texture_dir.mkdir(parents=True, exist_ok=True)
    make_blank_texture().save(texture_dir / "maze_blank.png")
    make_portal_texture().save(texture_dir / "maze_portal.png")
    make_door_texture("a").save(texture_dir / "maze_door_a.png")
    make_door_texture("b").save(texture_dir / "maze_door_b.png")
    generated = {}
    for name in (
        "maze_blank.png",
        "maze_portal.png",
        "maze_door_a.png",
        "maze_door_b.png",
    ):
        path = texture_dir / name
        generated[name] = {"bytes": path.stat().st_size, "sha256": file_sha256(path)}
    return generated


def copy_mod_source(dest: Path) -> None:
    source = EVIDENCE / "fixture/mod_luanti_maze"
    for path in sorted(source.glob("*.lua")) + [source / "mod.conf"]:
        shutil.copy2(path, dest / path.name)


def prepare_mod(plan: dict) -> dict:
    mod_dir = RUNTIME / "mods/maze"
    if mod_dir.exists():
        shutil.rmtree(mod_dir)
    mod_dir.mkdir(parents=True)
    copy_mod_source(mod_dir)
    textures = generate_textures(mod_dir / "textures")
    copied = {}
    for name in ("voxel_white.png", "voxel_palette.png"):
        src = RUNTIME / "mods/cathedral_05m/textures" / name
        if not src.exists():
            raise FileNotFoundError(f"missing #410 texture {src}")
        shutil.copy2(src, mod_dir / "textures" / name)
        copied[name] = {
            "bytes": (mod_dir / "textures" / name).stat().st_size,
            "sha256": file_sha256(mod_dir / "textures" / name),
        }
    scenes_dir = mod_dir / "scenes"
    scenes_dir.mkdir()
    scene_sources = {}
    for room in plan["rooms"]:
        if room.get("kind") != "measured_voxel":
            continue
        module_id = room["module_id"]
        src = RUNTIME / "mods" / module_id / "scene.json"
        if not src.exists():
            raise FileNotFoundError(f"missing #410 scene {src}")
        shutil.copy2(src, scenes_dir / room["scene"])
        scene_sources[room["scene"]] = {
            "runtime_source": str(src),
            "bytes": src.stat().st_size,
            "sha256": file_sha256(src),
        }
    return {
        "generated_textures": textures,
        "copied_textures": copied,
        "scenes": scene_sources,
    }


def write_world(plan_path: Path) -> None:
    world_dir = RUNTIME / "worlds/maze"
    if world_dir.exists():
        shutil.rmtree(world_dir)
    (world_dir / "worldmods").mkdir(parents=True)
    (world_dir / "world.mt").write_text(
        "# Luanti maze world (issue #412). Disposable; runtime dir only.\n"
        "gameid = backroomtest\n"
        "world_name = maze\n"
        "backend = sqlite3\n"
        "player_backend = sqlite3\n"
        "auth_backend = sqlite3\n"
        "mod_storage_backend = sqlite3\n",
        encoding="utf-8",
    )
    shutil.copytree(RUNTIME / "mods/maze", world_dir / "worldmods/maze")
    shutil.copy2(plan_path, world_dir / "maze_plan.json")


def write_configs(plan_path: Path, metrics_path: Path) -> None:
    config_dir = RUNTIME / "config"
    server_base = f"""# Luanti maze server config (issue #412). Runtime dir only.
gameid = backroomtest
fixed_map_seed = 412
mg_name = v7
max_block_generate_distance = 3
enable_damage = false
creative_mode = false
time_speed = 0
server_name = backrooms luanti maze (issue 412)
server_announce = false
port = {PORT}
bind_address = 127.0.0.1
enable_client_modding = false
enable_console = false
secure.enable_security = false
server_map_save_interval = 5000
maze.plan_path = {plan_path}
maze.metrics_path = {metrics_path}
maze.place_on_join = true
"""
    (config_dir / "maze_measure.conf").write_text(
        server_base + "maze.mode = measure\nmaze.tour = false\n", encoding="utf-8"
    )
    (config_dir / "maze_serve.conf").write_text(
        server_base + "maze.mode = serve\nmaze.tour = true\n", encoding="utf-8"
    )
    (config_dir / "maze_operator.conf").write_text(
        server_base + "maze.mode = serve\nmaze.tour = false\n", encoding="utf-8"
    )
    client_template = """# Luanti maze client config (issue #412). GPU client via #411 overlays.
player_name = {name}
password = {password}
fullscreen = false
screen_w = 1280
screen_h = 720
autosave_screensize = false
enable_sound = false
viewing_range = 80
fov = 75
screenshot_path = {shot_dir}
screenshots_path = {shot_dir}
show_debug_info = false
profiler.load = false
texture_filter = nearest
display_gamma = 1.6
recent_chat_messages = 2
serverlist_url = servers.minetest.net
fps_max = {fps_max}
name = {name}
"""
    (config_dir / "maze_client_gpu.conf").write_text(
        client_template.format(
            name="maze",
            password="maze",
            shot_dir=str(RUNTIME / "screenshots/maze_gpu"),
            fps_max=60,
        ),
        encoding="utf-8",
    )
    (config_dir / "maze_client_gpu_uncapped.conf").write_text(
        client_template.format(
            name="maze",
            password="maze",
            shot_dir=str(RUNTIME / "screenshots/maze_gpu_uncapped"),
            fps_max=1000,
        ),
        encoding="utf-8",
    )
    (config_dir / "maze_client_operator.conf").write_text(
        client_template.format(
            name="operator",
            password="operator",
            shot_dir=str(RUNTIME / "screenshots/maze_operator"),
            fps_max=60,
        ).replace("display_gamma = 1.6", "display_gamma = 1.3"),
        encoding="utf-8",
    )


def write_walk_script() -> None:
    script = """#!/usr/bin/env bash
# Issue #412 operator walk: starts the CPU maze server and one GPU client
# using the #411 host NVIDIA/glvnd/X11 symlink overlays.  Run inside nix develop:
#   cd /mnt/sharedOs/backrooms-track-a-runtime/luanti
#   nix develop -c ./maze_walk.sh
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"
mkdir -p logs screenshots/maze_operator

if [ ! -e host-glvnd-libs/libGLX.so.0 ] || [ ! -e host-x11-libs/libX11.so.6 ]; then
  ./prepare_host_libs.sh
fi

# #346 guard: never override; stop if it fails.
python3 guard_precheck.py --out logs/operator_guard.json --applies-to "Luanti maze operator walk #412"

export LD_LIBRARY_PATH="$HERE/host-glvnd-libs:$HERE/host-x11-libs:/usr/local/cuda-12.4/lib64"
unset LIBGL_ALWAYS_SOFTWARE GALLIUM_DRIVER SDL_VIDEO_X11_FORCE_EGL __EGL_VENDOR_LIBRARY_FILENAMES
export __GLX_VENDOR_LIBRARY_NAME=nvidia
: "${DISPLAY:?operator walk only: set your own DISPLAY (agents use virtual_display.sh, never :1)}"

SERVER_PID=""
cleanup() {
  if [ -n "$SERVER_PID" ] && kill -0 "$SERVER_PID" 2>/dev/null; then
    kill "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT

./src/bin/luantiserver --config config/maze_operator.conf --world worlds/maze \\
  --gameid backroomtest --logfile logs/operator_server.log \\
  < /dev/null > logs/operator_server_stdout.log 2>&1 &
SERVER_PID=$!

for _ in $(seq 1 60); do
  if grep -q "\\[maze:place\\]" logs/operator_server.log 2>/dev/null; then
    break
  fi
  sleep 0.5
done

./src/bin/luanti --config config/maze_client_operator.conf --go \\
  --address 127.0.0.1 --port 31011 --name operator --password operator --verbose
"""
    path = RUNTIME / "maze_walk.sh"
    path.write_text(script, encoding="utf-8")
    path.chmod(0o755)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=412)
    parser.add_argument(
        "--plan-out", type=Path, default=RUNTIME / "logs/maze_plan_build.json"
    )
    parser.add_argument(
        "--fixture-plan-out",
        type=Path,
        default=EVIDENCE / "fixture/maze_plan.json",
    )
    args = parser.parse_args()

    RUNTIME.mkdir(parents=True, exist_ok=True)
    for folder in (
        "mods",
        "worlds",
        "config",
        "logs",
        "screenshots/maze_gpu",
        "screenshots/maze_gpu_uncapped",
    ):
        (RUNTIME / folder).mkdir(parents=True, exist_ok=True)
    import time

    plan_started = time.perf_counter()
    plan = plan_gen.generate_plan(plan_gen.CATALOG_PATH, RUNTIME / "mods", args.seed)
    plan_generation_ms = round((time.perf_counter() - plan_started) * 1000.0, 3)
    encoded = json.dumps(plan, indent=2, sort_keys=True) + "\n"
    args.plan_out.parent.mkdir(parents=True, exist_ok=True)
    args.plan_out.write_text(encoded, encoding="utf-8")
    args.fixture_plan_out.parent.mkdir(parents=True, exist_ok=True)
    args.fixture_plan_out.write_text(encoded, encoding="utf-8")
    plan_sha = file_sha256(args.plan_out)

    assets = prepare_mod(plan)
    write_world(args.plan_out)
    plan_path = RUNTIME / "worlds/maze/maze_plan.json"
    metrics_path = RUNTIME / "worlds/maze/maze_metrics.json"
    write_configs(plan_path, metrics_path)
    write_walk_script()

    # Copy the runtime scripts/configs into the evidence fixture for review.
    for rel in (
        "maze_walk.sh",
        "config/maze_measure.conf",
        "config/maze_serve.conf",
        "config/maze_operator.conf",
        "config/maze_client_gpu.conf",
        "config/maze_client_gpu_uncapped.conf",
        "config/maze_client_operator.conf",
    ):
        src = RUNTIME / rel
        dest = EVIDENCE / "fixture/runtime" / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)

    build_report = {
        "schema": "luanti-maze-build/1",
        "issue": 412,
        "seed": args.seed,
        "plan": {
            "runtime_path": str(plan_path),
            "fixture_path": str(args.fixture_plan_out),
            "bytes": args.plan_out.stat().st_size,
            "sha256": plan_sha,
            "generation_ms": plan_generation_ms,
            "counts": plan["counts"],
            "catalogue_counts": plan["catalogue_bridge"]["counts"],
        },
        "assets": assets,
        "configs_written": sorted(
            str(p.relative_to(RUNTIME))
            for p in (RUNTIME / "config").glob("maze_*.conf")
        ),
        "world": "worlds/maze",
    }
    out = EVIDENCE / "provenance/build_report.json"
    out.write_text(
        json.dumps(build_report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {"plan_sha256": plan_sha, "counts": plan["counts"], "seed": args.seed},
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
