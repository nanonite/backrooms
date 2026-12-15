#!/usr/bin/env python3
"""Tests for the Luanti maze layer evidence (#412).

Run:
  python3 -m pytest godot_walk/evidence/2026-12-14-luanti-maze-layer/scripts -q
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from collections import deque
from pathlib import Path

from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
EVIDENCE = SCRIPT_DIR.parent
REPO_ROOT = EVIDENCE.parents[2]
sys.path.insert(0, str(SCRIPT_DIR))

import generate_maze_plan as plan_gen

FIT_IDS = {
    "godot_later_bay_column_bounded_v1",
    "godot_early_pocket_single_west_v1",
    "godot_early_pocket_pass_through_v1",
    "godot_early_pocket_three_way_v1",
    "godot_source_textured_large_room_hall_end_v1",
    "video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1",
    "video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1",
    "video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1",
    "video_c9115d943f6c3fe4_wooden_verdure_hall_v2_north_south_socket_v1",
}
MISSING_IDS = {
    "godot_gopro_industrial_hall_frame1097_v1",
    "video_b9161c467ed2d30a_bill_viola_single_room_v1",
    "video_22909eb734e4d8e2_slot_canyon_courtyard_v1",
    "video_d92fc1fa764aa3a2_snow_garden_courtyard_v2",
    "video_102caf53423018b7_chevron_corridor_v1",
    "video_2671b32f256a4ee7_chevron_corridor_v1",
    "video_61b91dbeb9026dc7_chevron_cross_corridor_v1",
}
OVERFLOW_IDS = {
    "godot_source_textured_large_room_v1",
    "video_d857abe7a94da9d1_nested_light_corridor_v1",
    "video_d857abe7a94da9d1_nested_light_corridor_v2_north_south_socket_v1",
}


def load_plan() -> dict:
    return json.loads((EVIDENCE / "fixture/maze_plan.json").read_text(encoding="utf-8"))


def test_plan_is_deterministic_across_process_hash_seeds(tmp_path: Path) -> None:
    fixture = (EVIDENCE / "fixture/maze_plan.json").read_bytes()
    fixture_sha = hashlib.sha256(fixture).hexdigest()
    hashes = []
    for hash_seed in ("1", "2"):
        out = tmp_path / f"plan_{hash_seed}.json"
        env = dict(os.environ, PYTHONHASHSEED=hash_seed)
        subprocess.run(
            [
                sys.executable,
                str(SCRIPT_DIR / "generate_maze_plan.py"),
                "--out",
                str(out),
            ],
            check=True,
            capture_output=True,
            env=env,
        )
        hashes.append(hashlib.sha256(out.read_bytes()).hexdigest())
    assert hashes == [fixture_sha, fixture_sha]


def test_catalogue_bridge_counts_and_socket_overflow_handling() -> None:
    plan = load_plan()
    assert plan["catalogue_bridge"]["counts"] == {
        "fit": 9,
        "missing_socket": 7,
        "overflow": 3,
    }
    assert {item["id"] for item in plan["socket_handling"]["fit"]} == FIT_IDS
    assert {
        item["id"] for item in plan["socket_handling"]["missing_socket"]
    } == MISSING_IDS
    assert {item["id"] for item in plan["socket_handling"]["overflow"]} == OVERFLOW_IDS
    for item in plan["socket_handling"]["missing_socket"]:
        assert item["handling"] == "portal_only_level1_vault"
        assert item["socket_declared"] is False
    for item in plan["socket_handling"]["overflow"]:
        assert item["handling"] == "not_placed_overflow_20m_cell"
        assert item["reason"]


def test_rooms_place_all_fit_missing_and_no_overflow() -> None:
    plan = load_plan()
    shells = [room for room in plan["rooms"] if room["kind"] == "catalogue_shell"]
    vaults = [room for room in plan["rooms"] if room["kind"] == "catalogue_vault"]
    measured = [room for room in plan["rooms"] if room["kind"] == "measured_voxel"]
    gallery = [room for room in plan["rooms"] if room["kind"] == "gallery"]
    assert len(shells) == 16
    assert len(vaults) == 7
    assert len(measured) == 2
    assert len(gallery) == 1
    assert {room["module_id"] for room in shells} == FIT_IDS
    assert {room["module_id"] for room in vaults} == MISSING_IDS
    assert {room["module_id"] for room in measured} == {
        "cathedral_05m",
        "hall_v2_05m",
    }
    all_ids = {room.get("module_id") for room in plan["rooms"]}
    assert not (all_ids & OVERFLOW_IDS)
    assert all(room["level"] == 1 and not room["sockets"] for room in vaults)


def test_socket_tiling_connects_grid_and_measured_bays() -> None:
    plan = load_plan()
    counts = {"leaf": 0, "straight": 0, "tee": 0}
    for mask_row in plan["tiling_masks"]:
        for mask in mask_row:
            sides = {plan_gen.SIDES[i] for i in range(4) if mask & (1 << i)}
            counts[plan_gen.socket_shape(sides)] += 1
    assert counts == {"leaf": 5, "straight": 6, "tee": 5}

    # Every grid cell's socket sides must match its edge endpoints, and all
    # catalogue shells must use only declared socket sides from the bridge.
    bridges = {record["id"]: record for record in plan["catalogue_bridge"]["modules"]}
    for room in plan["rooms"]:
        if room["kind"] != "catalogue_shell":
            continue
        declared = set(bridges[room["module_id"]]["outward_sides"])
        rotation_steps = room["rotation_deg"] // 90
        expected = {plan_gen.rotate_side(side, rotation_steps) for side in declared}
        assert set(room["sockets"]) == expected

    nodes = {
        room["id"]
        for room in plan["rooms"]
        if room["kind"] in {"catalogue_shell", "measured_voxel"}
    }
    adjacency = {node: set() for node in nodes}
    for edge in plan["edges"]:
        adjacency[edge["a_room"]].add(edge["b_room"])
        adjacency[edge["b_room"]].add(edge["a_room"])
    seen = {next(iter(nodes))}
    queue = deque(seen)
    while queue:
        current = queue.popleft()
        for neighbour in adjacency[current]:
            if neighbour not in seen:
                seen.add(neighbour)
                queue.append(neighbour)
    assert seen == nodes
    assert len(plan["edges"]) == 17
    # Sockets present must equal edge endpoints (15 grid + 2 measured = 17 edges,
    # 30 cell-cell socket endpoints + 2 boundary bay connections + 2 measured ends).
    socket_endpoints = sum(
        len(room["sockets"])
        for room in plan["rooms"]
        if room["kind"] == "catalogue_shell"
    )
    assert socket_endpoints == 32
    assert plan["counts"]["doors"] == 5
    assert len(plan["doors"]) == 5


def test_portals_levels_and_random_sequence_are_consistent() -> None:
    plan = load_plan()
    pads = {pad["id"]: pad for pad in plan["pads"]}
    assert len(pads) == 19
    kinds = {}
    for pad in pads.values():
        kinds[pad["kind"]] = kinds.get(pad["kind"], 0) + 1
    assert kinds == {"pair": 16, "next": 2, "random": 1}
    assert [level["index"] for level in plan["levels"]] == [0, 1]
    for pad in pads.values():
        assert pad["node_size"][0] >= 1 and pad["node_size"][1] >= 1
        assert pad["level"] in {0, 1}
        if pad.get("linked_pad"):
            assert pad["linked_pad"] in pads
            assert pads[pad["linked_pad"]].get("linked_pad") == pad["id"]
    assert len(plan["random_sequence"]) == 16
    assert set(plan["random_sequence"]) <= set(pads)
    assert plan["spawn"]["level"] == 0


def test_all_geometry_is_on_the_half_metre_lattice() -> None:
    plan = load_plan()
    assert plan["lattice_m"] == 0.5
    assert plan["cell_size_m"] == 20
    for room in plan["rooms"]:
        for value in room.get("origin_plan_m", []):
            assert abs(value * 2 - round(value * 2)) < 1e-6
        for corridor in room.get("corridors", []):
            for box in corridor["carve_boxes_m"] + corridor["add_boxes_m"]:
                for value in box:
                    assert abs(value * 2 - round(value * 2)) < 1e-6
    for door in plan["doors"]:
        for value in door["center_plan"]:
            assert abs(value * 2 - round(value * 2)) < 1e-6
    for view in plan["views"]:
        for key in (
            "position_plan",
            "far_position_plan",
            "near_position_plan",
            "target_plan",
        ):
            if key in view:
                assert key != "target_plan" or view["id"] in {
                    "cathedral_spawn",
                    "door_closed",
                    "hall_v2",
                    "maze_room",
                    "level1_gallery",
                    "level1_vault",
                }


def test_attribution_and_no_backroomtest_media_in_mod_fixture() -> None:
    mod_dir = EVIDENCE / "fixture/mod_luanti_maze"
    assert {path.suffix for path in mod_dir.iterdir()} == {".lua", ".conf"}
    assert "backroomtest" in (mod_dir / "mod.conf").read_text(encoding="utf-8").lower()
    for name in ("doors.lua", "portals.lua"):
        text = (mod_dir / name).read_text(encoding="utf-8").lower()
        normalised = " ".join(text.replace("--", "").split())
        assert "backroomtest" in normalised
        assert "no backroomtest media" in normalised or "no cc-by media" in normalised
    assert "backroomtest" in (mod_dir / "init.lua").read_text(encoding="utf-8").lower()


def test_evidence_metrics_and_captures() -> None:
    metrics = json.loads(
        (EVIDENCE / "provenance/maze_metrics.json").read_text(encoding="utf-8")
    )
    assert metrics["schema"] == "luanti-maze-evidence-metrics/1"
    assert metrics["issue"] == 412
    assert metrics["seed"] == 412
    assert (
        metrics["plan"]["sha256"]
        == hashlib.sha256(
            (EVIDENCE / "fixture/maze_plan.json").read_bytes()
        ).hexdigest()
    )

    measure = metrics["generation"]["measure_run"]
    assert measure["generation"]["placement"]["readback"]["mismatches"] == 0
    assert measure["generation"]["placement"]["nodes_placed"] == 25546
    assert measure["generation"]["total_wall_ms"] < 5000
    assert measure["generation"]["portals"]["pads"] == 19

    for key in ("capped", "uncapped"):
        run = metrics["gpu_runs"][key]
        assert run["renderer"]["vendor_is_nvidia"] is True
        assert run["renderer"]["software_llvmpipe"] is False
        assert run["client_errors"] == 0
        assert run["server_errors"] == 0
        assert run["guard"]["ok"] is True
        assert run["guard"]["free_vram_gib"] >= 8.0
        assert run["guard"]["total_available_gib"] >= 32.0
        assert run["guard"]["gpu_processes_of_ours"] <= 1
        assert run["walk"]["moved"] is True
        assert run["walk"]["stayed_on_floor"] is True
        assert run["walk"]["horizontal_displacement_m"] > 5.0
        assert run["tour"]["tour_done"] is True
        assert run["vram"]["during_delta_mib"] > 0
        assert run["pmon_luanti_lines"]
        kinds = {
            t["kind"] for t in run["server_metrics_tour"]["portals"]["transitions"]
        }
        assert kinds == {"next", "pair", "random"}
        assert run["server_metrics_tour"]["portals"]["level_changes"] == 2
        assert run["server_metrics_tour"]["doors"]["opened_count"] == 1
    capped = metrics["gpu_runs"]["capped"]
    uncapped = metrics["gpu_runs"]["uncapped"]
    assert capped["debug_overlay"]["fps"] == 59
    assert uncapped["debug_overlay"]["fps"] == 999

    for name, capture in metrics["captures"].items():
        path = EVIDENCE / name
        assert path.is_file()
        assert hashlib.sha256(path.read_bytes()).hexdigest() == capture["sha256"]
        with Image.open(path) as image:
            size = image.size
        if name.endswith("fps_overlay_capped_uncapped_crop.jpg"):
            assert size == (1280, 124)
        else:
            assert size == (1280, 720)


def test_manifest_hashes_evidence_files() -> None:
    manifest = json.loads(
        (EVIDENCE / "provenance/manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["schema"] == "luanti-maze-manifest/1"
    assert "fixture/maze_plan.json" in manifest["evidence_files"]
    assert "provenance/maze_metrics.json" in manifest["evidence_files"]
    for rel in ("fixture/maze_plan.json", "provenance/maze_metrics.json"):
        actual = hashlib.sha256((EVIDENCE / rel).read_bytes()).hexdigest()
        assert manifest["evidence_files"][rel]["sha256"] == actual
    assert "worlds/maze/maze_plan.json" in manifest["runtime_files"]
    assert "mods/maze/init.lua" in manifest["runtime_files"]
