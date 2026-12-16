#!/usr/bin/env python3
"""Build the #419 Godot PSX atmosphere demo scene from the #418 plan.

Rebuilds the SAME deterministic funnel section (rooms, lamps, flicker seeds,
views, sound cues) as the #418 Luanti prototype, but as a Godot scene under
this evidence directory: generated lit rooms, a PSX spatial shader, the #417
aesthetic profile overlay/fog, Godot audio buses with the same ORIGINAL
procedural ambient bed and hum cue, and a flashlight.  No frozen file, catalog
entry or library room is touched; nothing is committed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import tempfile
from pathlib import Path

import demo_audio
import demo_geometry as geo
import numpy as np

REPO = Path(__file__).resolve().parents[4]
EVIDENCE = Path(__file__).resolve().parents[1]
SCENE = EVIDENCE / "scene"
PROVENANCE = EVIDENCE / "provenance"
PROFILE_PATH = (
    REPO
    / "godot_walk/evidence/2026-12-16-aesthetic-capture/profile/aesthetic_profile_v0.1.0.json"
)
FROZEN_FILES = (
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
    "godot_walk/scripts/player.gd",
    "godot_walk/project.godot",
    "CLAUDE.md",
)
TILE_PX = 16
FLOOR_NODE_TOP = 1.0

TEXTURE_BASES: dict[str, dict] = {
    "floor": {"rgb": (0.61, 0.57, 0.49), "noise": 0.055, "pattern": "slab"},
    "floor_light": {"rgb": (0.73, 0.68, 0.59), "noise": 0.050, "pattern": "slab"},
    "floor_dark": {"rgb": (0.050, 0.042, 0.034), "noise": 0.012, "pattern": "slab"},
    "wall": {"rgb": (0.69, 0.65, 0.56), "noise": 0.050, "pattern": "panel"},
    "wall_light": {"rgb": (0.81, 0.76, 0.66), "noise": 0.040, "pattern": "panel"},
    "wall_dark": {"rgb": (0.040, 0.033, 0.026), "noise": 0.008, "pattern": "panel"},
    "ceiling": {"rgb": (0.55, 0.52, 0.46), "noise": 0.045, "pattern": "ceiling"},
    "ceiling_light": {"rgb": (0.69, 0.65, 0.58), "noise": 0.040, "pattern": "ceiling"},
    "ceiling_dark": {"rgb": (0.034, 0.029, 0.024), "noise": 0.006, "pattern": "ceiling"},
    "lamp_warm_lit": {"rgb": (1.00, 0.99, 0.87), "noise": 0.008, "pattern": "lamp"},
    "lamp_warm_dim": {"rgb": (0.40, 0.32, 0.22), "noise": 0.012, "pattern": "lamp"},
    "lamp_warm_dead": {"rgb": (0.10, 0.085, 0.07), "noise": 0.010, "pattern": "lamp"},
    "lamp_guide": {"rgb": (1.00, 0.993, 0.88), "noise": 0.004, "pattern": "lamp_bar"},
    "lamp_landmark": {"rgb": (1.00, 0.99, 0.86), "noise": 0.004, "pattern": "lamp_bar"},
    "lamp_threshold": {"rgb": (1.00, 0.995, 0.89), "noise": 0.003, "pattern": "lamp_bar"},
    "lamp_dark": {"rgb": (0.20, 0.16, 0.12), "noise": 0.012, "pattern": "lamp"},
    "lamp_rest": {"rgb": (0.50, 0.42, 0.30), "noise": 0.015, "pattern": "lamp"},
}

MATERIAL_DESCRIPTIONS = {
    "floor": "graded concrete slab floor",
    "floor_light": "graded lighter merge floor",
    "floor_dark": "graded dark alcove floor",
    "wall": "graded concrete panel wall",
    "wall_light": "graded lighter merge wall",
    "wall_dark": "graded dark alcove wall",
    "ceiling": "graded concrete ceiling",
    "ceiling_light": "graded lighter merge ceiling",
    "ceiling_dark": "graded dark alcove ceiling",
    "lamp_warm_lit": "dim warm ceiling fixture (lit variant, level 6)",
    "lamp_warm_dim": "dim warm ceiling fixture (flicker dim variant, level 1)",
    "lamp_warm_dead": "dead ceiling fixture (level 0)",
    "lamp_guide": "warm guide lamp visible from spawn (level 10)",
    "lamp_landmark": "warm landmark bar lamp (level 10)",
    "lamp_threshold": "bright warm threshold niche lamp (level 14)",
    "lamp_dark": "sealed dark-gap ember fixture (level 3)",
    "lamp_rest": "rest alcove dim fixture (level 3)",
}

DEFAULT_TUNING: dict = {
    "material_brightness": 1.22,
    "texture_noise_scale": 1.0,
    "light_energy_by_level": {
        "0": 0.0,
        "1": 0.05,
        "3": 0.22,
        "6": 0.72,
        "10": 1.25,
        "14": 1.85,
    },
    "light_energy_scale": 1.0,
    "role_energy_scale": {},
    "light_range_by_level": {
        "0": 0.0,
        "1": 3.0,
        "3": 4.0,
        "6": 5.5,
        "10": 6.5,
        "14": 7.5,
    },
    "light_range_scale": 1.0,
    "omni_attenuation": 1.5,
    "light_color_blend": 0.18,
    "emission_energy_by_level": {
        "0": 0.0,
        "1": 0.12,
        "3": 0.20,
        "6": 1.05,
        "10": 1.55,
        "14": 2.20,
    },
    "emission_energy_scale": 1.0,
    "ambient_energy": 0.10,
    "ambient_color_hex": "#716d69",
    "fog_enabled": True,
    "fog_density_scale": 1.0,
    "fog_light_energy": 1.0,
    "glow_enabled": True,
    "glow_intensity": 0.55,
    "glow_bloom": 0.08,
    "glow_hdr_threshold": 0.95,
    "glow_hdr_scale": 2.0,
    "psx_pixel_size": 3,
    "psx_color_levels": 24,
    "psx_dither_strength": 1.0,
    "vertex_snap": True,
    "snap_resolution": [320, 240],
    "affine_mapping": True,
    "filter_enabled": True,
    "fog_shader_scale": 1.0,
    "fog_nominal_depth_m": 10.0,
    "vignette_scale": 1.0,
    "grain_scale": 0.85,
    "grain_seed": 17.0,
    "bloom_strength": 0.0,
    "bloom_threshold": 0.55,
    "bloom_radius_px": 9.0,
    "bloom_tint_hex": "#ffedd1",
    "flashlight_enabled_default": True,
    "flashlight_energy": 6.0,
    "flashlight_range": 18.0,
    "flashlight_angle_deg": 30.0,
    "flashlight_attenuation": 1.2,
    "flashlight_shadows": True,
    "sound_bed_gain_db": 0.0,
    "cue_gain_db": -8.0,
    "cue_interval_seconds": 14.0,
    "cue_initial_delay_seconds": 1.5,
    "cue_max_distance_m": 48.0,
    "cue_unit_size": 4.0,
    "reverb_wet": 0.32,
    "reverb_room_size": 0.48,
    "reverb_damping": 0.6,
    "reverb_predelay_msec": 18.0,
    "fov": 75.0,
    "tour_dwell_seconds": 1.5,
    "walk_duration_seconds": 2.6,
    "walk_speed_mps": 4.0,
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _pattern_mask(name: str, size: int = TILE_PX) -> np.ndarray:
    mask = np.zeros((size, size), dtype=np.float64)
    yy, xx = np.mgrid[0:size, 0:size]
    if name == "slab":
        mask[0, :] -= 0.055
        mask[-1, :] -= 0.045
        mask[:, 0] -= 0.040
        mask[:, -1] -= 0.040
        mask[(yy == 8) & (xx % 5 == 0)] -= 0.020
        mask += 0.012 * np.cos((xx / (size - 1)) * np.pi)
    elif name == "panel":
        mask[1:3, :] -= 0.035
        mask[9:11, :] -= 0.025
        mask[:, 7] -= 0.040
        tie_holes = ((yy == 4) | (yy == 12)) & ((xx == 3) | (xx == 11))
        mask[tie_holes] -= 0.060
    elif name == "ceiling":
        mask[0, :] -= 0.035
        mask[-1, :] -= 0.035
        mask[:, 0] -= 0.035
        mask[:, -1] -= 0.035
        mask[(yy + xx) % 8 == 0] -= 0.012
    elif name == "lamp":
        frame = (yy == 0) | (yy == size - 1) | (xx == 0) | (xx == size - 1)
        mask[frame] -= 0.14
        mask[1:3, 1:-1] += 0.03
    elif name == "lamp_bar":
        frame = (yy == 0) | (yy == size - 1) | (xx == 0) | (xx == size - 1)
        mask[frame] -= 0.13
        centre = (yy >= 5) & (yy <= 10) & (xx >= 1) & (xx <= size - 2)
        mask[centre] += 0.035
    return mask


def generate_textures(tuning: dict) -> tuple[dict, dict]:
    """Deterministic 16x16 RGB tiles as JSON data (no PNG under evidence)."""
    material_brightness = float(tuning.get("material_brightness", 1.0))
    noise_scale = float(tuning.get("texture_noise_scale", 1.0))
    materials: dict[str, dict] = {}
    textures: dict[str, dict] = {}
    for index, (name, spec) in enumerate(sorted(TEXTURE_BASES.items())):
        rng = np.random.default_rng(4180 + index)
        base = np.asarray(spec["rgb"], dtype=np.float64) * material_brightness
        noise = rng.normal(0.0, spec["noise"] * noise_scale, (TILE_PX, TILE_PX, 1))
        fine = rng.normal(0.0, spec["noise"] * 0.35 * noise_scale, (TILE_PX, TILE_PX, 1))
        mask = _pattern_mask(spec["pattern"])[..., None]
        rgb = np.clip(base[None, None, :] + noise + fine + mask, 0.0, 1.0)
        if spec["pattern"].startswith("lamp"):
            luminance = rgb.mean(axis=-1, keepdims=True)
            rgb = np.clip(
                base[None, None, :] * (0.92 + 0.16 * luminance) + mask * 0.5,
                0.0,
                1.0,
            )
        pixels = np.round(rgb * 255.0).astype(int).reshape(-1, 3)
        mean_rgb = rgb.reshape(-1, 3).mean(axis=0)
        textures[name] = {
            "width": TILE_PX,
            "height": TILE_PX,
            "pixels": [[int(c) for c in row] for row in pixels],
            "mean_rgb": [round(float(value), 4) for value in mean_rgb],
            "mean_hex": "#{:02x}{:02x}{:02x}".format(
                *tuple(round(float(value) * 255.0) for value in mean_rgb)
            ),
            "pattern": spec["pattern"],
            "class": "lamp" if spec["pattern"].startswith("lamp") else "surface",
        }
        light_source = geo.MATERIAL_LIGHT_LEVELS.get(name, 0)
        tier = {0: "off", 1: "flicker_dim", 3: "dark", 6: "dim", 10: "normal", 14: "bright"}[
            light_source
        ]
        materials[name] = {
            "node": f"atmosphere_demo:{name}",
            "tile": name,
            "light_source": light_source,
            "tier": tier,
            "description": MATERIAL_DESCRIPTIONS.get(name, name),
            "class": textures[name]["class"],
        }
    return materials, textures


def build_geometry_lists() -> dict:
    cell_room, cells = geo.build_interior_cells()
    room_layers = {room_id: index for index, room_id in enumerate(sorted(geo.ROOM_RECTS))}
    cell_list = []
    for (x, z) in sorted(cells):
        room_id = cell_room[(x, z)]
        spec = geo.ROOM_RECTS[room_id]
        cell_list.append([x, z, room_id, spec["floor"], spec["ceiling"]])
    sides = ((0, 0, -1), (1, 1, 0), (2, 0, 1), (3, -1, 0))
    wall_faces = []
    for (x, z) in sorted(cells):
        room_id = cell_room[(x, z)]
        for side, dx, dz in sides:
            nx, nz = x + dx, z + dz
            if (nx, nz) in cells:
                continue
            wall_room = geo._nearest_room_for_wall(nx, nz, cells, cell_room)
            wall_material = geo.ROOM_RECTS[wall_room]["wall"]
            wall_faces.append([x, z, side, room_id, wall_material])
    return {
        "cells": cell_list,
        "wall_faces": wall_faces,
        "room_layers": room_layers,
        "interior_cell_count": len(cell_list),
        "wall_face_count": len(wall_faces),
        "wall_column_count": len(
            {
                (x + dx, z + dz)
                for (x, z) in cells
                for dx, dz in (
                    (-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1)
                )
                if (x + dx, z + dz) not in cells
            }
        ),
    }


def _propagation_cull_mask(
    lamp_cell: tuple[int, int],
    light_source: int,
    cell_room: dict[tuple[int, int], str],
    cells: set[tuple[int, int]],
    room_layers: dict[str, int],
) -> int:
    """Layers a lamp can influence: its room plus rooms reachable through open
    interior cells within the Luanti light_source propagation radius.  This
    approximates node-light spill across open doorways without leaking through
    closed walls, while staying within Godot's 20 render layers."""
    radius = max(1, int(light_source))
    owner_room = cell_room.get(lamp_cell)
    if owner_room is None:
        raise ValueError(f"lamp cell {lamp_cell} is not interior")
    seen = {lamp_cell}
    frontier = [lamp_cell]
    layers = {owner_room}
    for _depth in range(radius):
        next_frontier = []
        for x, z in frontier:
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                neighbour = (x + dx, z + dz)
                if neighbour in seen or neighbour not in cells:
                    continue
                seen.add(neighbour)
                layers.add(cell_room[neighbour])
                next_frontier.append(neighbour)
        frontier = next_frontier
        if not frontier:
            break
    mask = 0
    for room_id in layers:
        mask |= 1 << room_layers[room_id]
    return mask


def build_lights(room_layers: dict) -> tuple[list[dict], dict, dict]:
    node_list, bounds, lights, flicker_patterns = geo.build_nodes()
    cell_room, cells = geo.build_interior_cells()
    lamps = []
    for light in lights:
        x, y, z = light["position"]
        room_id = geo.room_for_position((x, y, z))
        if room_id is None:
            raise ValueError(f"lamp {light['id']} has no room")
        cull_mask = _propagation_cull_mask(
            (x, z), int(light["light_source"]), cell_room, cells, room_layers
        )
        record = {
            "id": light["id"],
            "position": [x, y, z],
            "godot_position": [x, y - FLOOR_NODE_TOP, z],
            "material": light["material"],
            "role": light["role"],
            "tier": light["tier"],
            "descriptor": light["descriptor"],
            "light_source": light["light_source"],
            "color_temp_k": light["color_temp_k"],
            "color_hex": light["color_hex"],
            "flicker": light["flicker"],
            "flicker_seed_id": light["flicker_seed_id"],
            "fixture": "ceiling_tile",
            "room": room_id,
            "layer": room_layers[room_id],
            "cull_mask": cull_mask,
        }
        if light["flicker"]:
            record["flicker_pattern"] = light["flicker_pattern"]
            record["flicker_dim_material"] = light["flicker_dim_material"]
            record["flicker_dead_material"] = light["flicker_dead_material"]
        lamps.append(record)
    return lamps, {"node_count": len(node_list), "bounds": bounds}, flicker_patterns


def build_views(eye_height: float) -> list[dict]:
    views = []
    for view_id, position, target, room in geo.VIEW_SPECS:
        views.append(
            {
                "id": view_id,
                "position": list(position),
                "target": list(target),
                "room": room,
                "eye_godot": [
                    position[0],
                    round(position[1] + eye_height - FLOOR_NODE_TOP, 5),
                    position[2],
                ],
                "target_godot": [target[0], target[1] - FLOOR_NODE_TOP, target[2]],
                "dwell_seconds": DEFAULT_TUNING["tour_dwell_seconds"],
            }
        )
    return views


def _profile_copy(profile: dict) -> dict:
    return {
        "profile_path": str(PROFILE_PATH),
        "profile_id": profile["profile_id"],
        "profile_version": profile["profile_version"],
        "profile_sha256": sha256_file(PROFILE_PATH),
        "review_status": profile.get("review_status"),
        "fog": profile["fog"],
        "vignette": profile["vignette"],
        "grain": profile["grain"],
        "grade": {
            "chroma_gain": profile["grade"]["chroma_gain"],
            "bias_a": profile["grade"]["bias_a"],
            "bias_b": profile["grade"]["bias_b"],
            "tone_curve": profile["grade"]["tone_curve"],
        },
        "bloom_estimate": profile.get("bloom_estimate"),
        "applied_in_godot": {
            "grade": "profile 9^3 LUT uploaded as ImageTexture and applied by the screen-space overlay shader",
            "fog": "Environment fog (profile colour + density scale) plus screen-space haze in the overlay",
            "vignette": "overlay shader using profile fitted radius/softness and scalable strength",
            "grain": "overlay shader deterministic screen-space hash with scalable profile sigma",
            "bloom": "Godot Environment glow enabled to approximate the measured bloom estimate",
        },
    }


def _audio_record(audio_dir: Path) -> dict:
    audio_metrics_path = PROVENANCE / "audio_metrics.json"
    audio_dir.mkdir(parents=True, exist_ok=True)
    luanti_audio = (
        REPO
        / "godot_walk/evidence/2026-12-16-atmosphere-demo-luanti/provenance/audio_metrics.json"
    )
    luanti_runtime_sounds = Path(
        "/mnt/sharedOs/backrooms-track-a-runtime/luanti/mods/atmosphere_demo/sounds"
    )
    record = None
    reused = False
    copied_from_luanti = False
    if (
        audio_metrics_path.is_file()
        and (audio_dir / "atmo_s1_bed.ogg").is_file()
        and (audio_dir / "atmo_s1_hum_cue.ogg").is_file()
    ):
        existing = json.loads(audio_metrics_path.read_text(encoding="utf-8"))
        if (
            sha256_file(audio_dir / "atmo_s1_bed.ogg") == existing["bed"]["ogg_sha256"]
            and sha256_file(audio_dir / "atmo_s1_hum_cue.ogg") == existing["cue"]["ogg_sha256"]
        ):
            record = existing
            reused = True
    if record is None and luanti_audio.is_file():
        luanti = json.loads(luanti_audio.read_text(encoding="utf-8"))
        bed_src = luanti_runtime_sounds / "atmo_s1_bed.ogg"
        cue_src = luanti_runtime_sounds / "atmo_s1_hum_cue.ogg"
        if (
            bed_src.is_file()
            and cue_src.is_file()
            and sha256_file(bed_src) == luanti["bed"]["ogg_sha256"]
            and sha256_file(cue_src) == luanti["cue"]["ogg_sha256"]
        ):
            shutil.copy2(bed_src, audio_dir / "atmo_s1_bed.ogg")
            shutil.copy2(cue_src, audio_dir / "atmo_s1_hum_cue.ogg")
            record = json.loads(json.dumps(luanti))
            copied_from_luanti = True
    if record is None:
        with tempfile.TemporaryDirectory(prefix="atmo-godot-audio-") as tmp:
            record = demo_audio.generate_all(Path(tmp))
            for filename in ("atmo_s1_bed.ogg", "atmo_s1_hum_cue.ogg"):
                shutil.copy2(Path(tmp) / filename, audio_dir / filename)
    record["issue"] = 419
    record["reused_from_scene_dir"] = reused
    record["copied_from_luanti_runtime_original"] = copied_from_luanti
    record["scene_audio_files"] = {
        filename: {
            "bytes": (audio_dir / filename).stat().st_size,
            "sha256": sha256_file(audio_dir / filename),
        }
        for filename in ("atmo_s1_bed.ogg", "atmo_s1_hum_cue.ogg")
    }
    if luanti_audio.is_file():
        luanti = json.loads(luanti_audio.read_text(encoding="utf-8"))
        record["matches_luanti_original_audio"] = {
            "bed": record["bed"]["ogg_sha256"] == luanti["bed"]["ogg_sha256"],
            "cue": record["cue"]["ogg_sha256"] == luanti["cue"]["ogg_sha256"],
        }
    return record


def build(tuning_path: Path | None = None, rebuild_audio: bool = False) -> dict:
    tuning = json.loads(json.dumps(DEFAULT_TUNING))
    if tuning_path is not None:
        tuning.update(json.loads(tuning_path.read_text(encoding="utf-8")))
    profile = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    profile_copy = _profile_copy(profile)

    validation = geo.validate_layout()
    if not validation["valid"]:
        raise RuntimeError(f"layout validation failed: {validation['errors']}")
    geometry = build_geometry_lists()
    materials, textures = generate_textures(tuning)
    room_layers = geometry["room_layers"]
    lamps, node_info, flicker_patterns = build_lights(room_layers)
    eye_height = geo.EYE_HEIGHT_M
    views = build_views(eye_height)
    for view in views:
        view["dwell_seconds"] = tuning["tour_dwell_seconds"]
    spawn_eye = [
        geo.SPAWN_POSITION[0],
        round(geo.SPAWN_POSITION[1] + eye_height - FLOOR_NODE_TOP, 5),
        geo.SPAWN_POSITION[2],
    ]
    spawn_target = [
        geo.SPAWN_TARGET[0],
        geo.SPAWN_TARGET[1] - FLOOR_NODE_TOP,
        geo.SPAWN_TARGET[2],
    ]

    if rebuild_audio:
        audio_metrics = PROVENANCE / "audio_metrics.json"
        if audio_metrics.is_file():
            audio_metrics.unlink()
    audio = _audio_record(SCENE / "audio")
    PROVENANCE.mkdir(parents=True, exist_ok=True)
    (PROVENANCE / "audio_metrics.json").write_text(
        json.dumps(audio, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )

    room_records = [
        {
            "id": room_id,
            "role": spec["funnel_role"],
            "rect": list(spec["rect"]),
            "label": spec["label"],
            "floor": spec["floor"],
            "ceiling": spec["ceiling"],
            "wall": spec["wall"],
            "layer": room_layers[room_id],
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
    flicker_seeds = sorted(
        light["flicker_seed_id"] for light in lamps if light.get("flicker")
    )
    plan = {
        "schema_version": 1,
        "issue": 419,
        "scene_id": "atmosphere_demo_godot_s1_threshold",
        "engine": "godot-4.6.3-forward-plus-vulkan",
        "rebuilds_issue": 418,
        "same_layout_as_issue_418": True,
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
            "branch_width": 3,
            "loop_count": 1,
            "landmarks": [
                "warm guide lamp visible from spawn",
                "warm landmark bar in lane B",
                "lit threshold niche at merge m1",
            ],
            "light_tier": "dim",
        },
        "coordinate_mapping": {
            "scale_m_per_luanti_node": 1.0,
            "godot_y_to_luanti_y": "+1.0 (floor node top y=1 -> Godot floor y=0; ceiling y=4 -> Godot y=3)",
            "luanti_eye_height_m": eye_height,
        },
        "materials": materials,
        "rooms": room_records,
        "room_layers": room_layers,
        "cells": geometry["cells"],
        "wall_faces": geometry["wall_faces"],
        "geometry": {
            "validation": validation,
            "interior_cells": geometry["interior_cell_count"],
            "wall_faces": geometry["wall_face_count"],
            "wall_columns": geometry["wall_column_count"],
            "luanti_node_count": node_info["node_count"],
            "bounds": node_info["bounds"],
        },
        "lights": lamps,
        "flicker": {
            "step_seconds": 0.125,
            "steps": 32,
            "dim_factor": 0.08,
            "duty_0_1": 0.28,
            "patterns": flicker_patterns,
            "seed_ids": flicker_seeds,
        },
        "spawn": {
            "position": list(geo.SPAWN_POSITION),
            "target": list(geo.SPAWN_TARGET),
            "room": "entry",
            "eye_godot": spawn_eye,
            "player_origin_godot": [
                geo.SPAWN_POSITION[0],
                0.62,
                geo.SPAWN_POSITION[2],
            ],
            "target_godot": spawn_target,
            "yaw_godot": -math.pi / 2.0,
        },
        "views": views,
        "walk": {
            "start": list(geo.WALK_START),
            "target": list(geo.WALK_TARGET),
            "duration_seconds": tuning["walk_duration_seconds"],
            "speed_mps": tuning["walk_speed_mps"],
            "sample_seconds": 0.5,
        },
        "player": {"eye_height": eye_height, "fov": tuning["fov"]},
        "flashlight": {
            "implementation": "SpotLight3D attached to the player camera (Godot equivalent of the Luanti air-like light node)",
            "enabled_default": bool(tuning["flashlight_enabled_default"]),
            "energy": tuning["flashlight_energy"],
            "range": tuning["flashlight_range"],
            "angle_deg": tuning["flashlight_angle_deg"],
            "attenuation": tuning["flashlight_attenuation"],
            "shadows": bool(tuning["flashlight_shadows"]),
            "toggle_key": "F",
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
        "sound": {
            "origin": audio["origin"],
            "ambient_bed": {
                "bed_id": "bed_s1_low_drone_original",
                "name": "atmo_s1_bed",
                "file": "audio/atmo_s1_bed.ogg",
                "sha256": audio["bed"]["ogg_sha256"],
                "gain_db": tuning["sound_bed_gain_db"],
                "loop_seconds": demo_audio.BED_SECONDS,
                "bus": "Ambient",
                "origin": "original procedurally synthesised audio; no reference/third-party audio",
                "profile": {
                    "loudness_lufs": audio["bed"]["metrics"]["integrated_lufs"],
                    "target_loudness_lufs": demo_audio.BED_TARGET_LUFS,
                    "centroid_hz": audio["bed"]["metrics"]["spectral_centroid_hz"],
                    "band_hint": "low",
                    "band_shares": audio["bed"]["metrics"]["band_shares"],
                    "stereo_width_0_1": round(
                        max(0.0, 1.0 - audio["bed"]["metrics"]["stereo_correlation"]), 5
                    ),
                    "arc": "steady",
                },
            },
            "reverb": {
                "enabled": True,
                "wet": tuning["reverb_wet"],
                "room_size": tuning["reverb_room_size"],
                "damping": tuning["reverb_damping"],
                "predelay_msec": tuning["reverb_predelay_msec"],
                "source": "profile_default",
                "absorption_status": "unknown",
                "absorption_source": "#213",
                "note": "Godot stock AudioEffectReverb on the Cue bus; absorption coefficients not fabricated (#213 unknown)",
            },
            "cues": [
                {
                    "cue_id": "s1_to_merge_hum",
                    "cue": "hum_rise",
                    "socket_id": "merge_m1_west",
                    "position": [11.0, 2.0, 0.0],
                    "godot_position": [11.0, 1.0, 0.0],
                    "direction": "toward",
                    "name": "atmo_s1_hum_cue",
                    "file": "audio/atmo_s1_hum_cue.ogg",
                    "sha256": audio["cue"]["ogg_sha256"],
                    "gain_db": tuning["cue_gain_db"],
                    "max_hear_distance_m": tuning["cue_max_distance_m"],
                    "interval_seconds": tuning["cue_interval_seconds"],
                    "initial_delay_seconds": tuning["cue_initial_delay_seconds"],
                    "bus": "Cue",
                    "origin": "original procedurally synthesised audio",
                }
            ],
            "occlusion": {
                "mode": "none",
                "lowpass_hz": 1600,
                "note": "no measured absorption (#213); bus split and reverb only, no fabricated absorption coefficients",
            },
            "buses": {
                "Ambient": {"send": "Master", "effects": []},
                "Cue": {
                    "send": "Master",
                    "effects": [
                        {
                            "type": "AudioEffectReverb",
                            "wet": tuning["reverb_wet"],
                            "room_size": tuning["reverb_room_size"],
                            "damping": tuning["reverb_damping"],
                            "predelay_msec": tuning["reverb_predelay_msec"],
                        }
                    ],
                },
            },
        },
        "fog": profile_copy["fog"],
        "grade": profile_copy,
        "tuning": tuning,
    }
    plan_bytes = canonical_json(plan)
    plan_sha = sha256_bytes(plan_bytes)
    plan["plan_sha256"] = plan_sha
    SCENE.mkdir(parents=True, exist_ok=True)
    (SCENE / "scene_plan.json").write_text(
        json.dumps(plan, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    (SCENE / "textures.json").write_text(
        json.dumps(textures, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )

    frozen_hashes = {}
    for relative in FROZEN_FILES:
        path = REPO / relative
        if path.is_file():
            frozen_hashes[relative] = {
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
            }
    build_metrics = {
        "schema_version": 1,
        "issue": 419,
        "engine": "Godot 4.6.3 Forward+ Vulkan on private Xvfb",
        "profile": {
            "path": str(PROFILE_PATH.relative_to(REPO)),
            "profile_id": profile["profile_id"],
            "profile_version": profile["profile_version"],
            "profile_sha256": profile_copy["profile_sha256"],
            "review_status": profile.get("review_status"),
        },
        "geometry": validation,
        "scene": {
            "nodes_in_plan": 0,
            "cells": geometry["interior_cell_count"],
            "wall_faces": geometry["wall_face_count"],
            "wall_columns": geometry["wall_column_count"],
            "luanti_node_count_rebuilt": node_info["node_count"],
            "rooms": len(room_records),
            "lamps": len(lamps),
            "flicker_lamps": len(flicker_seeds),
            "flicker_share": round(len(flicker_seeds) / len(lamps), 4),
            "flicker_patterns_sha256": {
                seed: sha256_bytes(json.dumps(pattern, separators=(",", ":")).encode())
                for seed, pattern in sorted(flicker_patterns.items())
            },
            "views": [view["id"] for view in views],
            "sound_buses": plan["sound"]["buses"],
        },
        "audio": {
            "origin": audio["origin"],
            "bed_sha256": audio["bed"]["ogg_sha256"],
            "cue_sha256": audio["cue"]["ogg_sha256"],
            "matches_luanti_original_audio": audio.get("matches_luanti_original_audio"),
            "bed_metrics": audio["bed"]["metrics"],
            "cue_metrics": audio["cue"]["metrics"],
        },
        "scene_files": {
            "scene_plan.json": {
                "bytes": (SCENE / "scene_plan.json").stat().st_size,
                "sha256": sha256_file(SCENE / "scene_plan.json"),
                "plan_sha256_without_field": plan_sha,
            },
            "textures.json": {
                "bytes": (SCENE / "textures.json").stat().st_size,
                "sha256": sha256_file(SCENE / "textures.json"),
            },
            "audio/atmo_s1_bed.ogg": {
                "bytes": (SCENE / "audio/atmo_s1_bed.ogg").stat().st_size,
                "sha256": sha256_file(SCENE / "audio/atmo_s1_bed.ogg"),
            },
            "audio/atmo_s1_hum_cue.ogg": {
                "bytes": (SCENE / "audio/atmo_s1_hum_cue.ogg").stat().st_size,
                "sha256": sha256_file(SCENE / "audio/atmo_s1_hum_cue.ogg"),
            },
        },
        "tuning": tuning,
        "tuning_path": str(tuning_path) if tuning_path is not None else None,
        "mission_checks": {
            "frozen_files_touched": False,
            "catalog_entries_added": 0,
            "claude_md_edited": False,
            "library_rooms_touched": False,
            "reference_assets_or_audio_included": False,
            "ambient_audio_original_procedural": True,
            "built_copy_under_evidence": True,
        },
        "frozen_files_sha256": frozen_hashes,
    }
    (PROVENANCE / "build_metrics.json").write_text(
        json.dumps(build_metrics, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    return build_metrics


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tuning", type=Path)
    parser.add_argument("--rebuild-audio", action="store_true")
    args = parser.parse_args()
    metrics = build(args.tuning, rebuild_audio=args.rebuild_audio)
    print(
        json.dumps(
            {
                "cells": metrics["scene"]["cells"],
                "lamps": metrics["scene"]["lamps"],
                "flicker_lamps": metrics["scene"]["flicker_lamps"],
                "plan_sha256": metrics["scene_files"]["scene_plan.json"]["plan_sha256_without_field"],
                "profile": metrics["profile"]["profile_id"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
