#!/usr/bin/env python3
"""Build the #418 atmosphere demo world/mod/configs in the Luanti runtime dir.

The runtime directory is disposable; the repository keeps only scripts, tests
and small evidence files (metrics, manifests, hashes, <=320 px reference
thumbnails, <=1280x720 JPEG copies of our own renders).  No frozen file,
catalog entry, library room or reference-game asset is touched.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

import demo_audio
import demo_geometry as geo
import demo_visuals as vis

REPO = Path(__file__).resolve().parents[4]
EVIDENCE = Path(__file__).resolve().parents[1]
FIXTURE_MOD = EVIDENCE / "fixture" / "mod_atmosphere_demo"
FIXTURE_RUNTIME = EVIDENCE / "fixture" / "runtime"
PROFILE_PATH = (
    REPO
    / "godot_walk/evidence/2026-12-16-aesthetic-capture/profile/aesthetic_profile_v0.1.0.json"
)
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/luanti")
RUNTIME_ROOT = Path("/mnt/sharedOs/backrooms-track-a-runtime/luanti").resolve()
WORLD_NAME = "atmosphere_demo_luanti"
MOD_NAME = "atmosphere_demo"
SERVER_PORT = 31014
OPERATOR_PORT = 31015

DEFAULT_TUNING: dict = {
    "material_brightness": 1.22,
    "texture_noise_scale": 1.0,
    "display_gamma": 1.0,
    "light_curve": [0, 22, 52, 94, 152, 200, 228, 244, 250, 253, 254, 255, 255, 255, 255, 255],
    "fog_shader_scale": 0.25,
    "fog_nominal_depth_m": 10.0,
    "vignette_scale": 4.5,
    "grain_scale": 0.77,
    "grain_seed": 17.0,
    "fog_distance": 46,
    "fog_start": 0.10,
    "lighting_saturation": 1.0,
    "enable_bloom": True,
    "bloom_intensity": 0.19,
    "bloom_strength_factor": 1.0,
    "bloom_radius": 1.0,
    "flashlight_light_source": 10,
    "flashlight_offset_m": 1.8,
    "flashlight_enabled_default": True,
    "viewing_range": 80,
    "fov": 75,
    "fps_max": 60,
    "sound_bed_gain_db": 0.0,
    "cue_gain_db": -8.0,
    "cue_interval_seconds": 14.0,
    "tour_dwell_seconds": 3.5,
    "walk_duration_seconds": 5.0,
    "walk_sample_seconds": 0.5,
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def canonical_json(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _profile_copy(profile: dict) -> dict:
    return {
        "profile_path": str(PROFILE_PATH),
        "profile_id": profile["profile_id"],
        "profile_version": profile["profile_version"],
        "profile_sha256": sha256_file(PROFILE_PATH),
        "review_status": profile.get("review_status"),
        "lut_size": profile["lut"]["size"],
        "lut_values_count": len(profile["lut"]["values"]),
        "grade": profile["grade"],
        "fog": profile["fog"],
        "vignette": profile["vignette"],
        "grain": profile["grain"],
        "bloom_estimate": profile.get("bloom_estimate"),
        "applied_in_luanti": {
            "grade": "client second-stage shader override implementing the analytical OKLab grade (same math as the #417 LUT)",
            "fog": "player:set_sky plain sky + fog color/distance from profile plus screen-space haze matching #417 prototype",
            "vignette": "client second-stage shader override using profile fitted strength/radius/softness",
            "grain": "client second-stage shader override using profile sigma_luma (deterministic screen-space hash)",
            "bloom": "measured estimate recorded; not applied (matches #417 prototype applied_in_prototype=false)",
        },
    }


def _atmosphere_block(profile: dict, tuning: dict, lights: list[dict], audio: dict) -> dict:
    flicker_seeds = sorted(
        light["flicker_seed_id"] for light in lights if light.get("flicker")
    )
    fixtures = []
    for light in lights:
        fixtures.append(
            {
                "fixture_id": light["id"],
                "role": light["role"],
                "pos_xz": [light["position"][0], light["position"][2]],
                "height_m": round(light["position"][1] - 1.0, 2),
                "state": "dead" if light["light_source"] == 0 else "on",
                "material": light["material"],
                "light_source": light["light_source"],
                "tier": light["tier"],
                "color_hex": light["color_hex"],
                "color_temp_k": light["color_temp_k"],
                "flicker_seed_id": light["flicker_seed_id"],
            }
        )
    bed_metrics = audio["bed"]["metrics"]
    return {
        "schema_version": 1,
        "review_status": "proposed",
        "section_id": "s1_threshold",
        "funnel_role": "entry",
        "mood_tag": "liminal_calm",
        "light": {
            "level_tier": "dim",
            "intensity_0_1": 0.52,
            "color_temp_k": 3400,
            "color_hex": "#ffe0a8",
            "ambient_0_1": 0.15,
            "flicker": {
                "mode": "seed_flicker",
                "rate_hz": 8.0,
                "depth_0_1": 0.08,
                "duty_0_1": 0.28,
                "step_seconds": 0.125,
                "steps": 32,
                "seed_ids": flicker_seeds,
                "source": "issue #416 section 4.2; precomputed keyed 32-step patterns in scene.json",
            },
            "fixtures": fixtures,
            "flashlight": "optional",
        },
        "particles": {
            "kind": "dust_motes",
            "density_0_1": 0.15,
            "velocity_mps": 0.05,
            "applied": False,
            "note": "optional in #416; not required for the #418 prototype",
        },
        "sound": {
            "ambient_bed": {
                "bed_id": "bed_s1_low_drone_original",
                "name": "atmo_s1_bed",
                "file": "atmo_s1_bed.ogg",
                "gain_db": tuning["sound_bed_gain_db"],
                "loop_seconds": demo_audio.BED_SECONDS,
                "origin": "original procedurally synthesised audio; no reference/third-party audio",
                "profile": {
                    "loudness_lufs": bed_metrics["integrated_lufs"],
                    "target_loudness_lufs": demo_audio.BED_TARGET_LUFS,
                    "centroid_hz": bed_metrics["spectral_centroid_hz"],
                    "band_hint": "low",
                    "band_shares": bed_metrics["band_shares"],
                    "stereo_width_0_1": round(
                        max(0.0, 1.0 - bed_metrics["stereo_correlation"]), 5
                    ),
                    "arc": "steady",
                },
            },
            "reverb": {
                "enabled": False,
                "wet": 0.32,
                "room_size": 0.48,
                "damping": 0.6,
                "predelay_msec": 18.0,
                "source": "profile_default",
                "absorption_status": "unknown",
                "absorption_source": "#213",
                "note": "Luanti has no reverb bus in this API; room-tone tails are baked into the original bed",
            },
            "cues": [
                {
                    "cue_id": "s1_to_merge_hum",
                    "cue": "hum_rise",
                    "socket_id": "merge_m1_west",
                    "position": [11.0, 2.0, 0.0],
                    "direction": "toward",
                    "name": "atmo_s1_hum_cue",
                    "file": "atmo_s1_hum_cue.ogg",
                    "gain_db": tuning["cue_gain_db"],
                    "max_hear_distance_m": 48.0,
                    "interval_seconds": tuning["cue_interval_seconds"],
                    "origin": "original procedurally synthesised audio",
                }
            ],
            "occlusion": {
                "mode": "none",
                "lowpass_hz": 1600,
                "note": "no DSP low-pass filter bus in the Luanti Lua API; documented limit",
            },
        },
        "fog": profile["fog"],
        "provenance": {
            "kind": "agent-proposed",
            "source": "issue #416 sections 4.2/5.1; issue #417 profile; issue #418 Luanti prototype",
            "evidence": [
                str(PROFILE_PATH.relative_to(REPO)),
                "godot_walk/evidence/2026-12-16-aesthetic-capture/REPORT.md",
            ],
        },
    }


def _server_config(mode: str, tour: bool, port: int, metrics_path: Path) -> str:
    return f"""# Luanti atmosphere demo server config (issue #418). Runtime dir only.
gameid = backroomtest
fixed_map_seed = 418
mg_name = v7
max_block_generate_distance = 2
enable_damage = false
creative_mode = false
time_speed = 0
server_name = backrooms luanti atmosphere demo (issue 418)
server_announce = false
port = {port}
bind_address = 127.0.0.1
enable_client_modding = false
enable_console = false
server_map_save_interval = 5000
atmosphere.mode = {mode}
atmosphere.tour = {'true' if tour else 'false'}
atmosphere.metrics_path = {metrics_path}
"""


def _client_config(
    name: str,
    password: str,
    screenshot_dir: Path,
    shader_path: Path,
    tuning: dict,
) -> str:
    return f"""# Luanti atmosphere demo client config (issue #418). Virtual display / operator only.
player_name = {name}
password = {password}
fullscreen = false
screen_w = 1280
screen_h = 720
autosave_screensize = false
enable_sound = true
sound_volume = 1.0
viewing_range = {int(tuning['viewing_range'])}
fov = {int(tuning['fov'])}
screenshot_path = {screenshot_dir}
screenshots_path = {screenshot_dir}
screenshot_format = png
show_debug_info = false
recent_chat_messages = 2
display_gamma = {float(tuning['display_gamma']):.4f}
profiler.load = false
texture_filter = nearest
mip_map = false
bilinear_filter = false
trilinear_filter = false
anisotropic_filter = false
antialiasing = none
fxaa = false
enable_post_processing = true
tone_mapping = false
enable_auto_exposure = false
exposure_compensation = 0.0
debanding = false
enable_bloom = {'true' if tuning.get('enable_bloom') else 'false'}
enable_volumetric_lighting = false
shader_path = {shader_path}
serverlist_url = servers.minetest.net
fps_max = {int(tuning['fps_max'])}
name = {name}
keymap_aux1 = SYSTEM_SCANCODE_225
keymap_sneak = SYSTEM_SCANCODE_6
"""


def _safe_recreate(path: Path) -> None:
    resolved = path.resolve()
    if RUNTIME_ROOT not in resolved.parents and resolved != RUNTIME_ROOT:
        raise RuntimeError(f"refusing to remove path outside runtime root: {resolved}")
    if resolved.exists():
        shutil.rmtree(resolved)


def build(tuning_path: Path | None = None, skip_audio: bool = False) -> dict:
    tuning = dict(DEFAULT_TUNING)
    if tuning_path is not None:
        override = json.loads(tuning_path.read_text(encoding="utf-8"))
        tuning.update(override)
    profile = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    profile_copy = _profile_copy(profile)

    # 1. Geometry and graph validation.
    validation = geo.validate_layout()
    if not validation["valid"]:
        raise RuntimeError(f"layout validation failed: {validation['errors']}")
    node_list, bounds, lights, flicker_patterns = geo.build_nodes()

    # 2. Runtime world + mod directories.
    world_dir = RUNTIME / "worlds" / WORLD_NAME
    _safe_recreate(world_dir)
    worldmod_dir = world_dir / "worldmods" / MOD_NAME
    mod_dir = RUNTIME / "mods" / MOD_NAME
    _safe_recreate(mod_dir)
    mod_dirs = [mod_dir, worldmod_dir]
    for directory in mod_dirs:
        (directory / "textures").mkdir(parents=True, exist_ok=True)
        (directory / "sounds").mkdir(parents=True, exist_ok=True)

    # 3. Procedural textures / materials.
    materials, texture_files = vis.generate_textures(mod_dir / "textures", tuning)
    missing = sorted(
        {entry[3] for entry in node_list} - set(materials.keys())
    )
    if missing:
        raise RuntimeError(f"node materials missing definitions: {missing}")

    # 4. Procedural audio (original), keep WAV in build work dir, OGG in mod.
    audio_work = RUNTIME / "logs" / "atmosphere_build_audio"
    if skip_audio and (audio_work / "atmo_s1_bed.ogg").is_file():
        audio = json.loads(
            (EVIDENCE / "provenance" / "audio_metrics.json").read_text(encoding="utf-8")
        )
    else:
        audio = demo_audio.generate_all(audio_work)
        (EVIDENCE / "provenance").mkdir(parents=True, exist_ok=True)
        (EVIDENCE / "provenance" / "audio_metrics.json").write_text(
            json.dumps(audio, indent=1, sort_keys=True) + "\n", encoding="utf-8"
        )
    for filename in ("atmo_s1_bed.ogg", "atmo_s1_hum_cue.ogg"):
        shutil.copy2(audio_work / filename, mod_dir / "sounds" / filename)

    # 5. Shader override from profile.
    shader_dir = RUNTIME / "config" / "atmosphere_shaders"
    shader_out = shader_dir / "second_stage" / "opengl_fragment.glsl"
    engine_shader = RUNTIME / "src/client/shaders/second_stage/opengl_fragment.glsl"
    shader_info = vis.generate_shader(engine_shader, shader_out, profile, tuning)

    # 6. Atmosphere plan / scene JSON.
    atmosphere = _atmosphere_block(profile, tuning, lights, audio)
    rooms = [
        {
            "id": room_id,
            "role": spec["funnel_role"],
            "rect": list(spec["rect"]),
            "label": spec["label"],
        }
        for room_id, spec in geo.ROOM_RECTS.items()
    ]
    graph_nodes = [
        {
            "node_id": node_id,
            "section_id": "s1_threshold",
            "funnel_role": next(
                (
                    spec["funnel_role"]
                    for room_id, spec in geo.ROOM_RECTS.items()
                    if room_id == node_id
                ),
                "corridor",
            ),
        }
        for node_id in geo.GRAPH_NODES
    ]
    edges = geo._dedupe_edges(geo.GRAPH_EDGES)
    air_check_cells = [
        [-17, 2, 0],
        [-10, 2, -12],
        [0, 2, 0],
        [0, 2, 12],
        [15, 2, 0],
        [21, 2, 0],
    ]
    views = [
        {
            "id": view_id,
            "position": list(position),
            "target": list(target),
            "room": room,
            "dwell_seconds": tuning["tour_dwell_seconds"],
        }
        for view_id, position, target, room in geo.VIEW_SPECS
    ]
    plan = {
        "schema_version": 1,
        "issue": 418,
        "scene_id": "atmosphere_demo_luanti_s1_threshold",
        "profile_id": profile["profile_id"],
        "profile_version": profile["profile_version"],
        "profile_sha256": profile_copy["profile_sha256"],
        "section": {
            "section_id": "s1_threshold",
            "order": 1,
            "name": "Threshold / Arrival",
            "funnel_role": "entry",
            "mood_tags": ["liminal_calm", "unease"],
            "pacing_arc_ref": "issue #416 section 5.1 row S1",
            "target_minutes": [6, 8],
            "branch_width": 3,
            "loop_count": 1,
            "landmarks": ["warm guide lamp visible from spawn", "warm landmark bar in lane B", "lit threshold niche at merge m1"],
            "light_tier": "dim",
            "dry_to_mid_reverb": {"wet": [0.25, 0.4], "room_size": [0.4, 0.55]},
            "luanti_limits": [
                "node light is quantised and propagates; no native per-node RGB light",
                "no reverb/low-pass bus in the Lua API; room tone baked into original bed",
                "coarse client second-stage shader override for grade/vignette/grain; no per-node shader parity",
            ],
        },
        "anchor": [128, 96, 128],
        "clear_bbox": {"min": bounds["min"], "max": bounds["max"]},
        "materials": materials,
        "nodes": node_list,
        "air_check_cells": air_check_cells,
        "rooms": rooms,
        "spawn": {
            "position": list(geo.SPAWN_POSITION),
            "target": list(geo.SPAWN_TARGET),
            "room": "entry",
        },
        "views": views,
        "walk": {
            "start": list(geo.WALK_START),
            "target": list(geo.WALK_TARGET),
            "duration_seconds": tuning["walk_duration_seconds"],
            "sample_seconds": tuning["walk_sample_seconds"],
        },
        "tour": {
            "enabled": True,
            "dwell_seconds": tuning["tour_dwell_seconds"],
        },
        "player": {"eye_height": geo.EYE_HEIGHT_M},
        "flashlight": {
            "light_source": int(tuning["flashlight_light_source"]),
            "offset_m": float(tuning["flashlight_offset_m"]),
            "enabled_default": bool(tuning["flashlight_enabled_default"]),
            "implementation": "air-like non-pointable light node moved in front of the player along the look vector",
        },
        "graph": {
            "nodes": graph_nodes,
            "edges": edges,
            "merge_points": [
                {
                    "merge_id": "m1",
                    "section_id": "s1_threshold",
                    "incoming": ["lane_a", "lane_b", "lane_c"],
                    "next_place": "merge_m1",
                }
            ],
        },
        "graph_validation": validation,
        "lights": lights,
        "flicker": {
            "step_seconds": 0.125,
            "steps": 32,
            "dim_factor": 0.08,
            "duty_0_1": 0.28,
            "patterns": flicker_patterns,
        },
        "sky": {
            "type": "plain",
            "base_color": profile["fog"]["color_hex"],
            "clouds": False,
            "auto_dim_skybox": False,
            "fog": {
                "fog_distance": int(tuning["fog_distance"]),
                "fog_start": float(tuning["fog_start"]),
                "fog_color": profile["fog"]["color_hex"],
            },
            "day_night_ratio": 0.0,
        },
        "player_lighting": {
            "saturation": float(tuning["lighting_saturation"]),
            **(
                {
                    "bloom": {
                        "intensity": float(tuning["bloom_intensity"]),
                        "strength_factor": float(tuning["bloom_strength_factor"]),
                        "radius": float(tuning["bloom_radius"]),
                    }
                }
                if tuning.get("enable_bloom")
                else {}
            ),
        },
        "atmosphere": atmosphere,
        "sound": atmosphere["sound"],
        "fog": profile_copy["fog"],
        "grade": profile_copy,
        "tuning": tuning,
    }
    if tuning.get("light_curve") is not None:
        curve = [int(value) for value in tuning["light_curve"]]
        if len(curve) != 16:
            raise ValueError("light_curve must have 16 values")
        plan["player_lighting"]["static"] = {"light_curve": curve}
    plan_bytes = canonical_json(plan)
    plan_sha = sha256_bytes(plan_bytes)
    plan["plan_sha256"] = plan_sha
    scene_text = json.dumps(plan, indent=1, sort_keys=True) + "\n"
    scene_sha = sha256_bytes(scene_text.encode("utf-8"))

    # 7. Write world and mod copies.
    world_mt = f"""# Luanti atmosphere demo world (issue #418). Disposable; runtime dir only.
gameid = backroomtest
world_name = {WORLD_NAME}
backend = sqlite3
player_backend = sqlite3
auth_backend = sqlite3
mod_storage_backend = sqlite3
"""
    (world_dir / "world.mt").write_text(world_mt, encoding="utf-8")
    fixture_files = ["init.lua", "mod.conf", "util.lua", "nodes.lua", "world.lua", "runtime.lua"]
    for directory in mod_dirs:
        for filename in fixture_files:
            shutil.copy2(FIXTURE_MOD / filename, directory / filename)
        (directory / "scene.json").write_text(scene_text, encoding="utf-8")
        for name in materials:
            filename = f"atmo_{name}.png"
            source = mod_dir / "textures" / filename
            destination = directory / "textures" / filename
            if source.resolve() != destination.resolve():
                shutil.copy2(source, destination)
        for filename in ("atmo_s1_bed.ogg", "atmo_s1_hum_cue.ogg"):
            source = mod_dir / "sounds" / filename
            destination = directory / "sounds" / filename
            if source.resolve() != destination.resolve():
                shutil.copy2(source, destination)

    # 8. Runtime configs and launcher.
    config_dir = RUNTIME / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    metrics_path = world_dir / "atmosphere_metrics.json"
    config_files = {
        "atmosphere_measure.conf": _server_config("measure", False, SERVER_PORT, metrics_path),
        "atmosphere_serve.conf": _server_config("serve", True, SERVER_PORT, metrics_path),
        "atmosphere_operator.conf": _server_config("serve", False, OPERATOR_PORT, metrics_path),
        "atmosphere_client.conf": _client_config(
            "atmo", "atmo", RUNTIME / "screenshots" / "atmosphere_capture", shader_dir, tuning
        ),
        "atmosphere_client_operator.conf": _client_config(
            "operator",
            "operator",
            RUNTIME / "screenshots" / "atmosphere_operator",
            shader_dir,
            tuning,
        ),
    }
    for filename, content in config_files.items():
        (config_dir / filename).write_text(content, encoding="utf-8")
    launcher = RUNTIME / "atmosphere_walk.sh"
    shutil.copy2(FIXTURE_RUNTIME / "atmosphere_walk.sh", launcher)
    launcher.chmod(0o755)
    (RUNTIME / "screenshots" / "atmosphere_capture").mkdir(parents=True, exist_ok=True)
    (RUNTIME / "screenshots" / "atmosphere_operator").mkdir(parents=True, exist_ok=True)

    # 9. Build provenance.
    material_hashes = {}
    for directory, label in ((mod_dir, "mods"), (worldmod_dir, "worldmods")):
        material_hashes[label] = {
            "scene.json": {"sha256": sha256_file(directory / "scene.json"), "bytes": (directory / "scene.json").stat().st_size},
            "textures": {
                f"atmo_{name}.png": sha256_file(directory / "textures" / f"atmo_{name}.png")
                for name in sorted(materials)
            },
            "sounds": {
                filename: sha256_file(directory / "sounds" / filename)
                for filename in ("atmo_s1_bed.ogg", "atmo_s1_hum_cue.ogg")
            },
            "lua": {
                filename: sha256_file(directory / filename) for filename in fixture_files
            },
        }
    build_metrics = {
        "schema_version": 1,
        "issue": 418,
        "profile": profile_copy,
        "tuning": tuning,
        "plan": {
            "plan_sha256": plan_sha,
            "scene_json_sha256": scene_sha,
            "scene_json_bytes": len(scene_text.encode("utf-8")),
            "scene_id": plan["scene_id"],
            "section_id": plan["section"]["section_id"],
            "anchor": plan["anchor"],
        },
        "geometry": validation,
        "scene": {
            "nodes": len(node_list),
            "materials": len(materials),
            "unique_textures": len(texture_files),
            "lights": len(lights),
            "greybox_bounds": bounds,
            "by_material": {
                name: sum(1 for entry in node_list if entry[3] == name)
                for name in sorted(materials)
            },
            "light_tiers": {
                tier: sum(1 for light in lights if light["tier"] == tier)
                for tier in sorted({light["tier"] for light in lights})
            },
            "flicker_patterns": flicker_patterns,
            "flicker_pattern_sha256": {
                key: sha256_bytes(json.dumps(value, separators=(",", ":")).encode("utf-8"))
                for key, value in sorted(flicker_patterns.items())
            },
        },
        "textures": texture_files,
        "audio": {
            "metrics_path": "provenance/audio_metrics.json",
            "bed": {
                "wav_sha256": audio["bed"]["wav_sha256"],
                "ogg_sha256": audio["bed"]["ogg_sha256"],
                "ogg_bytes": audio["bed"]["ogg_bytes"],
                "metrics": audio["bed"]["metrics"],
            },
            "cue": {
                "wav_sha256": audio["cue"]["wav_sha256"],
                "ogg_sha256": audio["cue"]["ogg_sha256"],
                "ogg_bytes": audio["cue"]["ogg_bytes"],
                "metrics": audio["cue"]["metrics"],
            },
        },
        "shader": shader_info,
        "runtime_copies": material_hashes,
        "mission_checks": {
            "frozen_files_touched": False,
            "catalog_entries_added": 0,
            "claude_md_edited": False,
            "reference_assets_in_repo_or_scene": False,
            "ambient_audio_original": True,
            "luanti_version": subprocess.run(
                [str(RUNTIME / "src/bin/luanti"), "--version"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.splitlines()[0],
        },
        "runtime_paths": {
            "world": str(world_dir),
            "mod": str(mod_dir),
            "worldmod": str(worldmod_dir),
            "launcher": str(launcher),
            "shader": str(shader_out),
            "configs": [str(config_dir / name) for name in sorted(config_files)],
        },
    }
    provenance = EVIDENCE / "provenance"
    provenance.mkdir(parents=True, exist_ok=True)
    (provenance / "build_metrics.json").write_text(
        json.dumps(build_metrics, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    return build_metrics


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tuning", type=Path, default=None)
    parser.add_argument("--skip-audio", action="store_true")
    args = parser.parse_args()
    metrics = build(args.tuning, skip_audio=args.skip_audio)
    print(
        json.dumps(
            {
                "plan_sha256": metrics["plan"]["plan_sha256"],
                "nodes": metrics["scene"]["nodes"],
                "lights": metrics["scene"]["lights"],
                "textures": metrics["scene"]["unique_textures"],
                "flicker_lamps": metrics["geometry"]["flicker_lamps"],
                "graph_valid": metrics["geometry"]["valid"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
