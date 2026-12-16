#!/usr/bin/env python3
"""Tests for the #419 Godot PSX atmosphere demo scene and evidence.

Run with:
  python3 -m pytest -q godot_walk/evidence/2026-12-16-atmosphere-demo-godot/scripts
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
EVIDENCE = SCRIPT_DIR.parent
REPO = EVIDENCE.parents[2]
SCENE = EVIDENCE / "scene"
PROFILE_PATH = (
    REPO
    / "godot_walk/evidence/2026-12-16-aesthetic-capture/profile/aesthetic_profile_v0.1.0.json"
)
LUANTI_BUILD = (
    REPO / "godot_walk/evidence/2026-12-16-atmosphere-demo-luanti/provenance/build_metrics.json"
)
LUANTI_PLAN = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/luanti/worlds/atmosphere_demo_luanti/worldmods/atmosphere_demo/scene.json"
)
RUNTIME_CAPTURE = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/atmosphere-demo-godot/captures/final"
)
sys.path.insert(0, str(SCRIPT_DIR))

import build_atmosphere_demo_godot as build
import demo_geometry as geo
import measure_atmosphere_demo_godot as measure


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class TestGeometryAndLayout:
    def test_funnel_layout_matches_step_1(self) -> None:
        validation = geo.validate_layout()
        assert validation["valid"] is True
        assert validation["errors"] == []
        assert validation["entry_exit_count"] == 3
        assert sorted(item["side"] for item in validation["entry_exits"]) == [
            "east",
            "north",
            "south",
        ]
        assert validation["one_way_edges"] == 0
        assert validation["locked_gates"] == 0
        assert validation["rooms"] == 17
        assert validation["lamps"] == 53
        assert validation["flicker_lamps"] == 7
        assert 0.12 <= validation["flicker_share"] <= 0.15
        assert validation["interior_area_m2"] == 736
        assert validation["merge_room"] == "merge_m1"
        assert validation["spawn_room"] == "entry"
        nodes, bounds, lights, patterns = geo.build_nodes()
        assert len(nodes) == 3052
        assert len(lights) == 53
        assert len(patterns) == 7
        assert bounds["min"][1] == -1
        assert all(len(pattern) == 32 for pattern in patterns.values())
        assert all(set(pattern) <= {0, 1} for pattern in patterns.values())

    def test_scene_plan_rebuilds_same_scene_in_godot_coordinates(self) -> None:
        plan = load_json(SCENE / "scene_plan.json")
        assert plan["issue"] == 419
        assert plan["rebuilds_issue"] == 418
        assert plan["same_layout_as_issue_418"] is True
        assert plan["geometry"]["validation"]["valid"] is True
        assert len(plan["rooms"]) == 17
        assert len(plan["cells"]) == 736
        assert len(plan["wall_faces"]) > 0
        assert len(plan["lights"]) == 53
        assert len(plan["views"]) == 11
        assert [view["id"] for view in plan["views"]] == [
            view_id for view_id, _p, _t, _r in geo.VIEW_SPECS
        ]
        for view in plan["views"]:
            assert abs(view["eye_godot"][1] - 1.12) < 1e-6
            assert abs(view["target_godot"][1] - (view["target"][1] - 1.0)) < 1e-6
        for light in plan["lights"]:
            own_bit = 1 << plan["room_layers"][light["room"]]
            assert light["cull_mask"] & own_bit, light["id"]
            assert light["cull_mask"] > 0
            assert light["position"][1] == geo.CELL_CEILING_Y
            if light["flicker"]:
                assert len(light["flicker_pattern"]) == 32
                assert set(light["flicker_pattern"]) <= {0, 1}
        assert plan["flicker"]["steps"] == 32
        assert plan["flicker"]["step_seconds"] == 0.125
        assert len(plan["flicker"]["seed_ids"]) == 7
        assert plan["flashlight"]["enabled_default"] is True
        assert plan["flashlight"]["implementation"].startswith("SpotLight3D")
        assert plan["sound"]["ambient_bed"]["bus"] == "Ambient"
        assert plan["sound"]["cues"][0]["bus"] == "Cue"
        assert plan["sound"]["reverb"]["enabled"] is True
        assert plan["sound"]["reverb"]["absorption_status"] == "unknown"
        assert plan["grade"]["profile_id"] == "aesthetic_profile_v0_1_0"
        assert plan["fog"]["color_hex"] == "#716d69"
        if LUANTI_BUILD.is_file():
            luanti = load_json(LUANTI_BUILD)
            assert plan["geometry"]["validation"]["interior_cells"] == luanti["geometry"]["interior_cells"]
            assert plan["geometry"]["validation"]["lamps"] == luanti["geometry"]["lamps"]
            assert plan["geometry"]["validation"]["flicker_lamps"] == luanti["geometry"]["flicker_lamps"]
            for seed, expected in luanti["scene"]["flicker_pattern_sha256"].items():
                local = hashlib.sha256(
                    json.dumps(plan["flicker"]["patterns"][seed], separators=(",", ":")).encode()
                ).hexdigest()
                assert local == expected, seed
        if LUANTI_PLAN.is_file():
            luanti_plan = load_json(LUANTI_PLAN)
            assert [list(r["rect"]) for r in plan["rooms"]] == [
                list(r["rect"]) for r in luanti_plan["rooms"]
            ]
            assert [
                (l["id"], l["position"], l["material"], l["flicker_seed_id"])
                for l in plan["lights"]
            ] == [
                (l["id"], l["position"], l["material"], l["flicker_seed_id"])
                for l in luanti_plan["lights"]
            ]
            assert [view["id"] for view in plan["views"]] == [
                view["id"] for view in luanti_plan["views"]
            ]

    def test_plan_hash_and_build_metrics(self) -> None:
        plan = load_json(SCENE / "scene_plan.json")
        canonical = dict(plan)
        expected_sha = canonical.pop("plan_sha256")
        assert build.sha256_bytes(build.canonical_json(canonical)) == expected_sha
        metrics = load_json(EVIDENCE / "provenance/build_metrics.json")
        assert metrics["issue"] == 419
        assert metrics["scene"]["cells"] == 736
        assert metrics["scene"]["lamps"] == 53
        assert metrics["scene"]["flicker_lamps"] == 7
        assert metrics["scene"]["luanti_node_count_rebuilt"] == 3052
        assert metrics["scene_files"]["scene_plan.json"]["plan_sha256_without_field"] == expected_sha
        assert metrics["scene_files"]["scene_plan.json"]["sha256"] == sha256_file(SCENE / "scene_plan.json")
        assert metrics["profile"]["profile_sha256"] == sha256_file(PROFILE_PATH)
        assert metrics["mission_checks"]["frozen_files_touched"] is False
        assert metrics["mission_checks"]["catalog_entries_added"] == 0
        assert metrics["mission_checks"]["claude_md_edited"] is False
        assert metrics["mission_checks"]["reference_assets_or_audio_included"] is False
        assert metrics["mission_checks"]["ambient_audio_original_procedural"] is True
        assert metrics["mission_checks"]["built_copy_under_evidence"] is True
        for relative, expected in metrics["frozen_files_sha256"].items():
            assert sha256_file(REPO / relative) == expected["sha256"], relative


class TestSceneAssets:
    def test_scene_files_and_shaders_are_under_evidence_not_library(self) -> None:
        for name in (
            "atmosphere_demo_godot.tscn",
            "atmosphere_demo_room.gd",
            "aesthetic_filter_overlay.gd",
            "aesthetic_filter.gdshader",
            "psx_lit_spatial.gdshader",
            "scene_plan.json",
            "textures.json",
            "operator_walk.sh",
        ):
            assert (SCENE / name).is_file(), name
        description = (SCENE / "atmosphere_demo_godot.tscn").read_text(encoding="utf-8")
        assert "res://evidence/2026-12-16-atmosphere-demo-godot/scene/atmosphere_demo_room.gd" in description
        assert "room_catalog" not in description
        room_script = (SCENE / "atmosphere_demo_room.gd").read_text(encoding="utf-8")
        for token in (
            "AudioEffectReverb",
            '"Ambient"',
            '"Cue"',
            "SpotLight3D",
            "AudioStreamOggVorbis",
            "psx_lit_spatial.gdshader",
            "aesthetic_filter_overlay.gd",
            "TONE_MAPPER_LINEAR",
        ):
            assert token in room_script, token
        assert "room_catalog" not in room_script
        psx = (SCENE / "psx_lit_spatial.gdshader").read_text(encoding="utf-8")
        for token in ("vertex_snap", "affine_mapping", "diffuse_lambert", "EMISSION", "filter_nearest"):
            assert token in psx, token
        overlay = (SCENE / "aesthetic_filter.gdshader").read_text(encoding="utf-8")
        for token in ("lut_texture", "fog_alpha", "vignette_strength", "grain_sigma", "bloom_strength"):
            assert token in overlay, token
        overlay_script = (SCENE / "aesthetic_filter_overlay.gd").read_text(encoding="utf-8")
        assert "aesthetic_profile_v0.1.0.json" in room_script
        assert "profile_id" in overlay_script
        textures = load_json(SCENE / "textures.json")
        assert len(textures) == 17
        for record in textures.values():
            assert record["width"] == 16 and record["height"] == 16
            assert len(record["pixels"]) == 256
            assert all(0 <= channel <= 255 for pixel in record["pixels"] for channel in pixel)
        assert not list(SCENE.rglob("*.png"))
        assert not list(SCENE.rglob("*.jpg"))
        assert not list(SCENE.rglob("*.mp4"))

    def test_original_audio_files_and_buses(self) -> None:
        audio = load_json(EVIDENCE / "provenance/audio_metrics.json")
        assert "original" in audio["origin"].lower()
        assert "no third-party or reference audio" in audio["origin"].lower()
        bed = SCENE / "audio/atmo_s1_bed.ogg"
        cue = SCENE / "audio/atmo_s1_hum_cue.ogg"
        assert sha256_file(bed) == audio["bed"]["ogg_sha256"]
        assert sha256_file(cue) == audio["cue"]["ogg_sha256"]
        assert audio["scene_audio_files"]["atmo_s1_bed.ogg"]["sha256"] == sha256_file(bed)
        assert audio["scene_audio_files"]["atmo_s1_hum_cue.ogg"]["sha256"] == sha256_file(cue)
        assert audio["bed"]["metrics"]["duration_seconds"] == 48.0
        assert abs(audio["bed"]["metrics"]["integrated_lufs"] - (-30.0)) < 0.5
        assert audio["bed"]["metrics"]["band_shares"]["lt_120_hz"] > 0.9
        assert audio["cue"]["metrics"]["duration_seconds"] == 6.0
        assert abs(audio["cue"]["metrics"]["integrated_lufs"] - (-20.0)) < 0.5
        if LUANTI_BUILD.is_file():
            luanti_audio = load_json(
                REPO
                / "godot_walk/evidence/2026-12-16-atmosphere-demo-luanti/provenance/audio_metrics.json"
            )
            assert sha256_file(bed) == luanti_audio["bed"]["ogg_sha256"]
            assert sha256_file(cue) == luanti_audio["cue"]["ogg_sha256"]
        oggs = sorted(path.name for path in SCENE.rglob("*.ogg"))
        assert oggs == ["atmo_s1_bed.ogg", "atmo_s1_hum_cue.ogg"]
        wavs = list(SCENE.rglob("*.wav"))
        assert wavs == []


class TestPassesAndFinalMetrics:
    def test_passes_recorded_and_improved(self) -> None:
        passes = load_json(EVIDENCE / "passes/passes.json")
        assert passes["selected_tuning"] == "pass11"
        assert passes["final_capture"] == "final"
        tags = [item["tag"] for item in passes["passes"]]
        assert tags == [f"pass{i}" for i in range(1, 12)] + ["final"]
        for tag in tags:
            for relative in (
                f"passes/{tag}/changes.md",
                f"passes/{tag}/tuning.json",
                f"passes/{tag}/summary.json",
                f"measurements/{tag}/metrics.json",
                f"measurements/{tag}/frames.csv",
                f"measurements/{tag}/summary.json",
            ):
                assert (EVIDENCE / relative).is_file(), relative
        pass1 = load_json(EVIDENCE / "measurements/pass1/summary.json")
        final = load_json(EVIDENCE / "measurements/final/summary.json")
        comp1 = pass1["comparison_godot_vs_luanti"]
        compf = final["comparison_godot_vs_luanti"]
        assert compf["mean_relative_gap_godot"] < comp1["mean_relative_gap_godot"]
        assert compf["godot_win_count"] >= comp1["godot_win_count"]
        assert compf["godot_win_count"] >= 8
        final_tuning = load_json(EVIDENCE / "passes/final/tuning.json")
        assert final_tuning == load_json(EVIDENCE / "passes/pass11/tuning.json")
        assert final_tuning == load_json(SCENE / "scene_plan.json")["tuning"]

    def test_final_summary_reference_and_luanti_distances(self) -> None:
        final = load_json(EVIDENCE / "measurements/final/summary.json")
        ours = final["ours_summary"]
        assert 0.19 <= ours["mean_luma"] <= 0.23
        assert 0.27 <= ours["saturation_mean"] <= 0.32
        assert 0.014 <= ours["oklab_chroma_mean"] <= 0.018
        assert 0.15 <= ours["contrast_std"] <= 0.20
        assert 0.45 <= ours["contrast_p95_p5"] <= 0.58
        assert 0.50 <= ours["luminance_p95"] <= 0.68
        assert 5000 <= ours["cct_kelvin_median"] <= 5600
        assert 0.09 <= ours["warm_cool_index"] <= 0.14
        assert 0.24 <= ours["vignette_index"] <= 0.34
        assert 0.013 <= ours["grain_sigma"] <= 0.017
        assert 0.20 <= ours["bloom_halo"] <= 0.33
        distances = final["distances"]["per_metric"]
        assert len(distances) == 20
        for key in measure.REFERENCE_CONTENT_TARGETS:
            assert key in distances
            assert distances[key]["abs_distance"] is not None
        luanti_distances = final["distances_to_luanti_prototype"]["per_metric"]
        assert len(luanti_distances) == 20
        for key in measure.REFERENCE_CONTENT_TARGETS:
            assert key in luanti_distances
            assert luanti_distances[key]["abs_distance"] is not None
        assert final["luanti_prototype"]["source"]["kind"].startswith("issue #418")
        assert len(final["distances"]["largest_gaps"]) == 20
        assert len(final["comparison_godot_vs_luanti"]["per_metric"]) == 20

    def test_final_runtime_metrics_lighting_flicker_audio_flashlight_walk(self) -> None:
        final = load_json(EVIDENCE / "measurements/final/summary.json")
        runtime = final["runtime"]
        assert runtime["resolution"] == [1280, 720]
        assert len(runtime["views"]) == 12
        assert [view["label"] for view in runtime["views"]] == measure.VIEW_ORDER
        room = runtime["room_metrics"]
        assert room["errors"] == []
        assert "NVIDIA" in room["renderer"]["adapter"]
        assert room["renderer"]["driver"] == "vulkan"
        assert room["renderer"]["method"] == "forward_plus"
        assert room["plan"]["plan_sha256"] == load_json(SCENE / "scene_plan.json")["plan_sha256"]
        assert room["plan"]["profile_sha256"] == sha256_file(PROFILE_PATH)
        walk = runtime["walk"]
        assert walk["moved"] is True
        assert walk["stayed_on_floor"] is True
        assert walk["on_floor"] is True
        assert walk["horizontal_displacement_m"] > 5.0
        assert walk["max_dy"] <= 0.08
        flicker = room["flicker"]
        assert flicker["lamps"] == 7
        assert flicker["steps"] == 32
        assert flicker["step_seconds"] == 0.125
        assert flicker["swaps"] > 0
        assert flicker["events"] > 100
        assert len(flicker["by_lamp"]) == 7
        for lamp_id, record in flicker["by_lamp"].items():
            assert record["dim_swaps"] > 0, lamp_id
            assert record["lit_swaps"] > 0, lamp_id
        flashlight = room["flashlight"]
        assert flashlight["enabled_default"] is True
        assert flashlight["states"]["player"] is True
        assert flashlight["placements"] > 0
        assert flashlight["implementation"].startswith("SpotLight3D")
        audio = room["audio"]
        buses = {bus["name"]: bus for bus in audio["buses"]}
        assert "Master" in buses and "Ambient" in buses and "Cue" in buses
        assert "AudioEffectReverb" in buses["Cue"]["effects"]
        assert buses["Ambient"]["send"] == "Master"
        assert buses["Cue"]["send"] == "Master"
        assert audio["bed"]["stream_loaded"] is True
        assert audio["bed"]["playing"] is True
        assert audio["bed"]["loop"] is True
        assert audio["bed"]["bus"] == "Ambient"
        assert audio["bed"]["length_seconds"] == 48.0
        assert audio["bed"]["sha256"] == sha256_file(SCENE / "audio/atmo_s1_bed.ogg")
        assert audio["cue"]["stream_loaded"] is True
        assert audio["cue"]["bus"] == "Cue"
        assert audio["cue"]["length_seconds"] == 6.0
        assert audio["cue"]["max_distance"] == 48.0
        assert audio["cue"]["interval_seconds"] == 14.0
        assert audio["cue"]["sha256"] == sha256_file(SCENE / "audio/atmo_s1_hum_cue.ogg")
        assert audio["cue_plays"] >= 2
        assert len(audio["cue_events"]) >= 2
        assert all(event["ok"] and event["playing"] for event in audio["cue_events"])
        overlay = room["overlay"]
        assert overlay["loaded"] is True
        assert overlay["profile_id"] == "aesthetic_profile_v0_1_0"
        assert overlay["profile_version"] == "0.1.0"
        assert overlay["applied"]["fog_alpha"] > 0
        environment = room["environment"]
        assert environment["fog_enabled"] is True
        assert environment["fog_color"] == "#716d69"
        assert environment["glow_enabled"] is True
        assert environment["psx_pixel_size"] == 3
        assert environment["psx_color_levels"] == 24


class TestProvenanceAndRules:
    def test_manifest_guards_displays_and_constraints(self) -> None:
        manifest = load_json(EVIDENCE / "provenance/manifest.json")
        for name, guard in manifest["guards"].items():
            assert guard["ok"] is True, name
            assert guard["free_vram_gib"] >= 8.0, name
            assert guard["total_available_gib"] >= 32.0, name
            assert guard["gpu_processes_of_ours"] <= 1, name
        for name, display in manifest["virtual_displays"].items():
            assert display["backend"] == "xvfb", name
            assert display["guard_status"] == "ok", name
            if "compile_failed" not in name and "smoke1" not in name:
                assert display["exit_code"] == 0, name
            if display["display"] is not None:
                assert int(display["display"].lstrip(":")) >= 90, name
        constraints = manifest["constraints"]
        assert constraints["frozen_files_edited"] is False
        assert constraints["catalog_entries_added"] == 0
        assert constraints["claude_md_edited"] is False
        assert constraints["operator_display_used"] is False
        assert constraints["reference_assets_in_repo_or_scene"] is False
        assert constraints["third_party_or_reference_audio_in_scene"] is False
        assert constraints["ambient_audio_original_procedural"] is True
        assert constraints["scene_copy_under_evidence"] is True
        for relative, expected in manifest["frozen_files_untouched"].items():
            assert sha256_file(REPO / relative) == expected["sha256"], relative
        for relative, expected in manifest["evidence_files"].items():
            if relative == "provenance/manifest.json":
                continue
            assert sha256_file(EVIDENCE / relative) == expected["sha256"], relative

    def test_renders_reference_limits_and_operator_command(self) -> None:
        renders = load_json(EVIDENCE / "captures/godot_demo/capture_manifest.json")
        assert len(renders["renders"]) == 12
        for item in renders["renders"]:
            path = EVIDENCE / "captures/godot_demo" / item["file"]
            assert path.is_file()
            assert item["sha256"] == sha256_file(path)
            with Image.open(path) as image:
                assert image.width <= 1280 and image.height <= 720
        reference = load_json(
            EVIDENCE / "captures/reference_fugue_in_void/provenance.json"
        )
        assert reference["thumbnail_max_width_px"] == 320
        assert len(reference["thumbnails"]) == 6
        for item in reference["thumbnails"]:
            path = EVIDENCE / "captures/reference_fugue_in_void" / item["file"]
            assert item["sha256"] == sha256_file(path)
            with Image.open(path) as image:
                assert image.width <= 320
        launcher = (SCENE / "operator_walk.sh").read_text(encoding="utf-8")
        assert "OPERATOR_WINDOW=1" in launcher
        assert "godot4" in launcher
        assert "atmosphere_demo_godot.tscn" in launcher
        assert "DISPLAY=:1" not in launcher
        capture_script = (SCRIPT_DIR / "capture_atmosphere_demo.sh").read_text(encoding="utf-8")
        assert "virtual_display" in capture_script
        assert "VIRTUAL_DISPLAY_ACTIVE" in capture_script
        assert "DISPLAY=:1" not in capture_script
        plan = load_json(SCENE / "scene_plan.json")
        meta = plan["section"]
        assert meta["section_id"] == "s1_threshold"
        assert meta["funnel_role"] == "entry"
        assert "library" not in plan["scene_id"]

    def test_luanti_prototype_metrics_copied(self) -> None:
        copied = load_json(EVIDENCE / "provenance/luanti_prototype_metrics.json")
        assert copied["source_issue"] == 418
        assert copied["luanti_prototype_summary"]["mean_luma"] == 0.22424
        assert "issue #418" in copied["note"].lower()


def test_measure_distances_helper() -> None:
    result = measure.compute_distances(
        {"mean_luma": 0.2, "haze_rgb": [0.5, 0.5, 0.5]},
        {"mean_luma": 0.25, "haze_rgb": [0.4, 0.5, 0.6]},
    )
    assert result["per_metric"]["mean_luma"]["abs_distance"] == 0.05
    assert result["per_metric"]["haze_rgb"]["abs_distance"] == 0.1
    assert len(measure.VIEW_ORDER) == 12
    assert measure.VIEW_ORDER[-1] == "walk_end"
