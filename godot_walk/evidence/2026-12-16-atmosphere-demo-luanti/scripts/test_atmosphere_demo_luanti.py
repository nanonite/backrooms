#!/usr/bin/env python3
"""Tests for the #418 Luanti atmosphere demo scene and evidence.

Run: python3 -m pytest godot_walk/evidence/2026-12-16-atmosphere-demo-luanti/scripts -q
Runtime world/mod live outside the repo under
/mnt/sharedOs/backrooms-track-a-runtime/luanti/.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
EVIDENCE = SCRIPT_DIR.parent
REPO = EVIDENCE.parents[2]
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/luanti")
PROFILE_PATH = (
    REPO
    / "godot_walk/evidence/2026-12-16-aesthetic-capture/profile/aesthetic_profile_v0.1.0.json"
)
sys.path.insert(0, str(SCRIPT_DIR))

import build_atmosphere_demo as build
import demo_audio
import demo_geometry as geo
import demo_visuals as vis
import measure_atmosphere_demo as measure


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class TestGeometry:
    def test_funnel_layout_invariants(self) -> None:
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
        assert validation["merge_room"] == "merge_m1"
        assert validation["spawn_room"] == "entry"
        assert validation["rooms"] == 17
        assert validation["flicker_lamps"] == 7
        assert validation["lamps"] == 53
        assert 0.12 <= validation["flicker_share"] <= 0.15
        assert validation["path_lengths_m"]["merge_m1"] > 0
        assert validation["interior_area_m2"] > 500

    def test_nodes_lights_and_flicker_are_deterministic_and_consistent(self) -> None:
        nodes_a, bounds_a, lights_a, patterns_a = geo.build_nodes()
        nodes_b, bounds_b, lights_b, patterns_b = geo.build_nodes()
        assert nodes_a == nodes_b
        assert bounds_a == bounds_b
        assert lights_a == lights_b
        assert patterns_a == patterns_b
        assert len(nodes_a) == 3052
        assert len(lights_a) == 53
        assert len(patterns_a) == 7
        _cell_room, cells = geo.build_interior_cells()
        for light in lights_a:
            x, y, z = light["position"]
            assert y == geo.CELL_CEILING_Y
            assert (x, z) in cells
            assert light["light_source"] == geo.MATERIAL_LIGHT_LEVELS[light["material"]]
            if light["flicker"]:
                pattern = light["flicker_pattern"]
                assert len(pattern) == 32
                assert set(pattern) <= {0, 1}
                assert 3 <= sum(pattern) <= 15
                assert light["flicker_dim_material"] == "lamp_warm_dim"
        overall_dim_rate = sum(sum(p) for p in patterns_a.values()) / (32.0 * len(patterns_a))
        assert 0.18 <= overall_dim_rate <= 0.38
        assert set(geo.MATERIAL_LIGHT_LEVELS) == {
            "lamp_warm_lit",
            "lamp_warm_dim",
            "lamp_warm_dead",
            "lamp_guide",
            "lamp_landmark",
            "lamp_threshold",
            "lamp_dark",
            "lamp_rest",
        }
        assert geo.MATERIAL_LIGHT_LEVELS["lamp_threshold"] == 14
        assert geo.MATERIAL_LIGHT_LEVELS["lamp_guide"] == 10
        assert geo.MATERIAL_LIGHT_LEVELS["lamp_warm_lit"] == 6
        assert geo.MATERIAL_LIGHT_LEVELS["lamp_rest"] == 3
        assert geo.MATERIAL_LIGHT_LEVELS["lamp_warm_dead"] == 0
        assert {entry[3] for entry in nodes_a} <= set(vis.TEXTURE_BASES)
        for _view_id, position, _target, room in geo.VIEW_SPECS:
            assert (round(position[0]), round(position[2])) in cells
            assert room in geo.ROOM_RECTS
        edges = geo._dedupe_edges(geo.GRAPH_EDGES)
        assert all(edge["one_way"] is False for edge in edges)
        symmetric = {(edge["from"], edge["to"]) for edge in edges}
        assert ("lane_a", "crosslink_ab") in symmetric
        assert ("crosslink_ab", "lane_b") in symmetric
        assert ("lane_b", "merge_m1") in symmetric
        assert ("lane_c", "merge_m1") in symmetric
        assert ("merge_m1", "threshold_alcove") in symmetric
        # Dark gaps and rest alcoves return to their lane (no dead-end traps).
        assert ("lane_a", "dark_alcove") in symmetric
        assert ("lane_c", "rest_alcove_c") in symmetric

    def test_light_source_mapping_and_geometry_height(self) -> None:
        for room_id, spec in geo.ROOM_RECTS.items():
            x0, x1, z0, z1 = spec["rect"]
            assert x1 > x0 and z1 > z0, room_id
            assert geo.CELL_CEILING_Y - geo.CELL_FLOOR_Y - 1 in geo.CELL_AIR_Y


class TestVisuals:
    def test_textures_are_deterministic_and_small(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            first_dir = Path(tmp) / "a"
            second_dir = Path(tmp) / "b"
            materials_a, files_a = vis.generate_textures(first_dir, build.DEFAULT_TUNING)
            materials_b, files_b = vis.generate_textures(second_dir, build.DEFAULT_TUNING)
            assert materials_a == materials_b
            assert files_a == files_b
            assert set(materials_a) == set(vis.TEXTURE_BASES)
            for name, record in files_a.items():
                image = Image.open(first_dir / record["file"])
                assert image.size == (16, 16)
                assert image.mode == "RGB"
                assert record["sha256"] == sha256_file(first_dir / record["file"])
                assert record["sha256"] == sha256_file(second_dir / record["file"])
                if record["class"] == "lamp":
                    assert materials_a[name]["light_source"] in {0, 1, 3, 6, 10, 14}
            assert materials_a["lamp_guide"]["light_source"] == 10
            assert materials_a["lamp_threshold"]["light_source"] == 14

    def test_shader_grade_uses_profile_values(self) -> None:
        profile = load_json(PROFILE_PATH)
        engine_shader = RUNTIME / "src/client/shaders/second_stage/opengl_fragment.glsl"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "second_stage/opengl_fragment.glsl"
            info = vis.generate_shader(engine_shader, out, profile, build.DEFAULT_TUNING)
            text = out.read_text(encoding="utf-8")
            assert "ATMO_DEMO_PROFILE_GRADE_BEGIN" in text
            assert "ATMO_DEMO_PROFILE_GRADE_END" in text
            assert "ATMO_DEMO_PROFILE_GRADE_APPLIED" in text
            assert f"{profile['grade']['chroma_gain']:.8f}" in text
            assert f"{profile['grade']['bias_a']:.8f}" in text
            assert f"{profile['grade']['bias_b']:.8f}" in text
            assert profile["fog"]["color_hex"] == "#716d69"
            assert info["grade_params"]["tone_input_anchors"] == profile["grade"]["tone_curve"]["input_anchors"]
            assert info["grade_params"]["tone_output_anchors"] == profile["grade"]["tone_curve"]["output_anchors"]
            assert info["profile_id"] == profile["profile_id"]
            assert info["sha256"] == sha256_file(out)


class TestAudio:
    def test_original_bed_and_cue_match_s1_profile(self) -> None:
        bed, bed_desc = demo_audio.synthesize_bed()
        cue, cue_desc = demo_audio.synthesize_hum_cue()
        bed_metrics = demo_audio.analyze_audio(bed)
        cue_metrics = demo_audio.analyze_audio(cue)
        assert bed.shape[1] == 2
        assert bed_metrics["channels"] == 2
        assert bed_metrics["duration_seconds"] == 48.0
        assert abs(bed_metrics["integrated_lufs"] - (-30.0)) < 0.5
        assert bed_metrics["spectral_centroid_hz"] < 150.0
        assert bed_metrics["band_shares"]["lt_120_hz"] > 0.9
        assert bed_metrics["band_shares"]["ge_2000_hz"] == 0.0
        assert bed_metrics["stereo_correlation"] > 0.95
        assert bed_metrics["clipping_samples"] == 0
        assert bed_metrics["loop_boundary_step"] < 0.005
        assert bed_desc["bloom_times_seconds"] == [17.0, 39.0]
        assert cue.ndim == 1
        assert cue_metrics["channels"] == 1
        assert cue_metrics["duration_seconds"] == 6.0
        assert cue_metrics["clipping_samples"] == 0
        assert abs(cue_metrics["integrated_lufs"] - (-20.0)) < 0.5
        assert cue_metrics["stereo_correlation"] == 1.0
        assert cue_desc["channels_planned"] == 1

    def test_no_audio_files_or_reference_assets_are_committed_in_evidence(self) -> None:
        assert not list(EVIDENCE.rglob("*.ogg"))
        assert not list(EVIDENCE.rglob("*.wav"))
        audio = load_json(EVIDENCE / "provenance/audio_metrics.json")
        assert "original" in audio["origin"].lower()
        assert "no third-party or reference audio" in audio["origin"].lower()
        mod_sounds = RUNTIME / "mods/atmosphere_demo/sounds"
        assert sha256_file(mod_sounds / "atmo_s1_bed.ogg") == audio["bed"]["ogg_sha256"]
        assert sha256_file(mod_sounds / "atmo_s1_hum_cue.ogg") == audio["cue"]["ogg_sha256"]


class TestEvidence:
    def test_build_metrics_and_frozen_hashes(self) -> None:
        build_metrics = load_json(EVIDENCE / "provenance/build_metrics.json")
        profile = load_json(PROFILE_PATH)
        assert build_metrics["issue"] == 418
        assert build_metrics["profile"]["profile_sha256"] == sha256_file(PROFILE_PATH)
        assert build_metrics["profile"]["profile_id"] == profile["profile_id"]
        assert build_metrics["profile"]["profile_version"] == profile["profile_version"]
        assert build_metrics["geometry"]["valid"] is True
        assert build_metrics["geometry"]["entry_exit_count"] == 3
        assert build_metrics["geometry"]["one_way_edges"] == 0
        assert build_metrics["geometry"]["locked_gates"] == 0
        assert build_metrics["scene"]["nodes"] == 3052
        assert build_metrics["scene"]["lights"] == 53
        assert build_metrics["mission_checks"]["frozen_files_touched"] is False
        assert build_metrics["mission_checks"]["catalog_entries_added"] == 0
        assert build_metrics["mission_checks"]["claude_md_edited"] is False
        assert build_metrics["mission_checks"]["ambient_audio_original"] is True
        runtime_plan = RUNTIME / "worlds/atmosphere_demo_luanti/worldmods/atmosphere_demo/scene.json"
        assert runtime_plan.is_file()
        plan = load_json(runtime_plan)
        assert build_metrics["plan"]["plan_sha256"] == plan["plan_sha256"]
        atmosphere_sound = plan["atmosphere"]["sound"]
        assert atmosphere_sound["ambient_bed"]["name"] == "atmo_s1_bed"
        assert atmosphere_sound["cues"][0]["name"] == "atmo_s1_hum_cue"
        assert atmosphere_sound["ambient_bed"]["file"] == "atmo_s1_bed.ogg"
        assert atmosphere_sound["cues"][0]["max_hear_distance_m"] == 48.0
        assert plan["sky"]["fog"]["fog_color"] == profile["fog"]["color_hex"]
        assert plan["flashlight"]["implementation"].startswith("air-like")
        shader_path = Path(build_metrics["shader"]["path"])
        assert shader_path.is_file()
        assert sha256_file(shader_path) == build_metrics["shader"]["sha256"]
        for label, record in build_metrics["runtime_copies"].items():
            directory = Path(build_metrics["runtime_paths"]["worldmod" if label == "worldmods" else "mod"])
            assert sha256_file(directory / "scene.json") == record["scene.json"]["sha256"]
        manifest = load_json(EVIDENCE / "provenance/manifest.json")
        for relative, expected in manifest["frozen_files_untouched"].items():
            assert sha256_file(REPO / relative) == expected["sha256"]
        for relative, expected in manifest["evidence_files"].items():
            if relative == "provenance/manifest.json":
                continue
            assert sha256_file(EVIDENCE / relative) == expected["sha256"], relative

    def test_pass_records_and_final_metrics(self) -> None:
        passes = load_json(EVIDENCE / "passes/passes.json")
        assert passes["selected_tuning"] == "pass8"
        assert passes["final_capture"] == "final"
        tags = [item["tag"] for item in passes["passes"]]
        assert tags == [f"pass{i}" for i in range(1, 9)] + ["final"]
        for tag in tags:
            assert (EVIDENCE / "passes" / tag / "summary.json").is_file()
            assert (EVIDENCE / "passes" / tag / "tuning.json").is_file()
            assert (EVIDENCE / "passes" / tag / "changes.md").is_file()
            assert (EVIDENCE / "measurements" / tag / "metrics.json").is_file()
            assert (EVIDENCE / "measurements" / tag / "frames.csv").is_file()
        final = load_json(EVIDENCE / "measurements/final/summary.json")
        ours = final["ours_summary"]
        assert 0.20 <= ours["mean_luma"] <= 0.25
        assert 0.011 <= ours["oklab_chroma_mean"] <= 0.017
        assert 0.25 <= ours["saturation_mean"] <= 0.33
        assert 4800 <= ours["cct_kelvin_median"] <= 5900
        assert 0.05 <= ours["warm_cool_index"] <= 0.14
        assert 0.16 <= ours["contrast_std"] <= 0.21
        assert 0.20 <= ours["vignette_index"] <= 0.30
        assert 0.012 <= ours["grain_sigma"] <= 0.018
        assert 0.17 <= ours["bloom_halo"] <= 0.29
        assert ours["bright_fraction"] >= 0.03
        distances = final["distances"]["per_metric"]
        for key in measure.REFERENCE_CONTENT_TARGETS:
            assert key in distances
            assert distances[key]["abs_distance"] is not None
        assert len(final["distances"]["largest_gaps"]) == len(measure.REFERENCE_CONTENT_TARGETS)
        # The bounded iterations improved the major original gaps materially.
        pass1 = load_json(EVIDENCE / "measurements/pass1/summary.json")
        gaps1 = {item["metric"]: item["relative"] for item in pass1["distances"]["largest_gaps"]}
        gapsf = {item["metric"]: item["relative"] for item in final["distances"]["largest_gaps"]}
        for metric in ("mean_luma", "contrast_std", "vignette_index", "grain_sigma", "oklab_chroma_mean"):
            assert gapsf[metric] < gaps1[metric], metric

    def test_final_server_metrics_lighting_flicker_sound_flashlight_walk(self) -> None:
        final = load_json(EVIDENCE / "measurements/final/summary.json")
        server = final["server_metrics"]
        assert server["errors"] in (None, [], {})
        assert server["tour"]["completed"] is True
        assert len(server["tour"]["views"]) == 11
        assert [view["id"] for view in server["tour"]["views"]] == [
            "spawn_entry",
            "entry_look_north",
            "entry_look_south",
            "lane_a_dim",
            "crosslink_ab",
            "landmark_b",
            "lane_c_loop",
            "rest_alcove_c",
            "lane_c_east",
            "merge_m1",
            "merge_look_back",
        ]
        assert len(final["captured_frames"]) == 12
        assert server["walk"]["moved"] is True
        assert server["walk"]["stayed_on_floor"] is True
        assert server["walk"]["horizontal_displacement_m"] > 5.0
        assert server["walk"]["max_dy"] <= 0.08
        assert server["flicker"]["lamps"] == 7
        assert server["flicker"]["swaps"] > 0
        assert server["flicker"]["steps"] == 32
        assert server["flicker"]["step_seconds"] == 0.125
        assert server["flicker"]["events"] > 200
        assert len(server["flicker"]["by_lamp"]) == 7
        for lamp_id, record in server["flicker"]["by_lamp"].items():
            assert record["dim_swaps"] > 0, lamp_id
            assert record["lit_swaps"] > 0, lamp_id
        assert server["flashlight"]["enabled_default"] is True
        assert server["flashlight"]["states"]["atmo"] is True
        assert server["flashlight"]["placements"] > 0
        assert server["sound"]["bed_handles"]["atmo"] >= 0
        assert server["sound"]["cue_plays"] >= 2
        assert all(event["ok"] for event in server["sound"]["cue_events"])
        assert all(event["handle"] is not None and event["handle"] >= 0 for event in server["sound"]["cue_events"])
        assert "NVIDIA" in final["renderer"]
        assert "during" in final["vram_records"]
        player = server["player"]["atmosphere"]
        assert player["sky_applied"] is True
        assert player["lighting_applied"] is True
        assert player["effective"]["fog_color"] == "#716d69"
        assert player["effective"]["flash_light_source"] == 10
        assert player["effective"]["tier"] == "dim"

    def test_provenance_guards_displays_captures_and_reference_limits(self) -> None:
        manifest = load_json(EVIDENCE / "provenance/manifest.json")
        for name, guard in manifest["guards"].items():
            assert guard["ok"] is True, name
            assert guard["free_vram_gib"] >= 8.0
            assert guard["total_available_gib"] >= 32.0
            assert guard["gpu_processes_of_ours"] <= 1
        for name, display in manifest["virtual_displays"].items():
            assert display["backend"] == "offscreen-egl"
            assert display["display"] is None
            if "compile_failed" not in name:
                assert display["guard_status"] == "ok"
                assert display["exit_code"] == 0
        renders = load_json(EVIDENCE / "captures/luanti_demo/capture_manifest.json")
        assert len(renders["renders"]) == 12
        for item in renders["renders"]:
            path = EVIDENCE / "captures/luanti_demo" / item["file"]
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
            assert path.is_file()
            assert item["sha256"] == sha256_file(path)
            with Image.open(path) as image:
                assert image.width <= 320
                assert item["width"] == image.width
        for path in (EVIDENCE / "captures/reference_fugue_in_void").glob("*"):
            if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
                with Image.open(path) as image:
                    assert image.width <= 320
        launcher = (EVIDENCE / "fixture/runtime/atmosphere_walk.sh").read_text(encoding="utf-8")
        assert "OPERATOR_WINDOW=1" in launcher
        assert "virtual_display.sh" in launcher
        assert "DISPLAY=:1" not in launcher
        lua_text = "\n".join(
            path.read_text(encoding="utf-8")
            for path in (EVIDENCE / "fixture/mod_atmosphere_demo").glob("*.lua")
        )
        assert 'util.log("serve", "ready")' in lua_text
        assert "flashlight" in lua_text
        assert manifest["constraints"]["frozen_files_edited"] is False
        assert manifest["constraints"]["catalog_entries_added"] == 0
        assert manifest["constraints"]["claude_md_edited"] is False
        assert manifest["constraints"]["reference_assets_in_repo_or_scene"] is False
        assert manifest["constraints"]["ambient_audio_original_procedural"] is True


def test_evidence_reference_targets_are_complete() -> None:
    assert len(measure.REFERENCE_CONTENT_TARGETS) == 20
    assert measure.VIEW_ORDER[-1] == "walk_end"
    assert len(measure.VIEW_ORDER) == 12
    assert measure.compute_distances(
        {"mean_luma": 0.2}, {"mean_luma": 0.25}
    )["per_metric"]["mean_luma"]["abs_distance"] == 0.05
