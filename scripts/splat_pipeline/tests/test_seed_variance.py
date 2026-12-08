#!/usr/bin/env python3
"""Tests for the training-seed variance summary (#371).

The summary decides the task's question, so the tests pin the two readings a
reviewer must be able to check: whether outcomes separate by route label, and
where the as-built walk stopped when it did.
"""

from __future__ import annotations

import json
from pathlib import Path

import seed_variance as variance

CHECKS = (
    "stages_applied",
    "room_not_filled",
    "floor_supported",
    "walkway_covers_camera_path",
    "walls_block",
    "openings_preserved",
    "capsule_clearance",
    "mesh_watertight",
    "mesh_normals_face_walkable",
    "within_budget",
)
CLIP = "chevron_cross_corridor_z"


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload))


def _benchmark() -> dict:
    checks = [
        {"name": name, "passed": True, "detail": name, "metrics": {}}
        for name in CHECKS
    ]
    by_name = {check["name"]: check for check in checks}
    by_name["walkway_covers_camera_path"]["metrics"] = {
        "cameras": 20,
        "navigable": 19,
        "traversable_fraction": 0.95,
    }
    return {
        "verdict": {"passed": True, "checks": checks},
        "shell_authoring": {
            "details": {
                "footprint_cells": 1000,
                "footprint_area_m2": 62.5,
                "splat_open_columns": 900,
                "route_band_columns_added": 180,
                "station_coverage": [
                    {
                        "station": index,
                        "inside_observed_bounds": True,
                        "splat_floor_evidence": True,
                        "splat_obstructed": False,
                        "state": "covered",
                    }
                    for index in range(20)
                ],
                "stations_without_floor_evidence": 0,
                "stations_outside_observed_bounds": 0,
                "stations_covered_by_route_band_only": 0,
            }
        },
        "shell": {"spec": {"floor": {"surface_m": -0.78}, "footprint": []}},
    }


def _log(*, walkable: bool) -> str:
    if walkable:
        lines = [
            "    route_outbound: 9 legs, 8.74 m, floor support 100.0%",
            "    boundary_out: 30 legs, 14.73 m, floor support 100.0%",
            "    low_clearance: cell [0.0, 15.0], plan headroom 2.300 m",
            "    boundary_back: 30 legs, 14.67 m, floor support 100.0%",
            "    route_inbound: 9 legs, 8.42 m, floor support 100.0%",
            "    probe column: ran 0.25 m, stopped 0.123 m from the planned face",
        ]
    else:
        lines = [
            "  FAIL as_built: route_outbound: did not reach waypoint [37.0, 28.0] "
            "after 5.80 m of route (ticks=180 floor=100% path=5.80 m)",
            "  FAIL as_built: probe column came to rest 5.744 m from the planned stop",
        ]
    return "\n".join(["== as_built: the corridor as authored", *lines, ""])


def _seed_record(root: Path, scene: str, label: str, seed: int, psnr: float) -> Path:
    path = root / "seed_runs" / scene / "route.json"
    _write(
        path,
        {
            "task": "#371",
            "clip": CLIP,
            "seed": seed,
            "route_label": label,
            "input_evidence": {"identical_retained_set": True},
            "routes": [
                {
                    "route": scene,
                    "status": "trained",
                    "gaussian_count": 277000,
                    "eval": {
                        "aggregate": {"psnr": psnr, "ssim": 0.41},
                        "groups": {"near": {}, "far": {}},
                    },
                    "train": {"seconds": 70.0},
                }
            ],
        },
    )
    return path


def _route(
    root: Path, label: str, seed: int, *, walkable: bool, alignment_failed: bool = False
) -> dict:
    scene = f"splat_route_{CLIP}_{label}_seed{seed}"
    record = _seed_record(root, scene, label, seed, 18.5 + seed / 1000)
    (root / "routes" / scene).mkdir(parents=True, exist_ok=True)
    if alignment_failed:
        return {
            "scene": scene,
            "clip": CLIP,
            "route": f"{label}_seed{seed}",
            "outcome": "stopped_at_alignment",
            "route_record": str(record),
            "steps": [
                {
                    "stage": "alignment",
                    "status": "failed",
                    "detail": "surface mode peaks at only 6.80x the background density",
                }
            ],
        }
    _write(root / "routes" / scene / "collision_benchmark.json", _benchmark())
    _write(
        root / "routes" / scene / "traversal_manifest.json",
        {
            "columns": {
                "tested_cells": 2000,
                "open_at_test_cells": 960,
                "walkable_cells": 600,
                "reachable_from_spawn_cells": 550,
            },
            "waypoints": [{"name": "spawn"}] * 10,
            "probes": [{"name": "wall"}],
            "opening_cells": [],
            "opening_note": "no opening",
        },
    )
    _write(
        root / "routes" / scene / "godot_load.json",
        {
            "passed": True,
            "checks": [{"check": "spawn_floor_hit", "passed": True, "detail": "ok"}],
        },
    )
    (root / "routes" / scene).mkdir(parents=True, exist_ok=True)
    (root / "routes" / scene / "traversal_run.log").write_text(_log(walkable=walkable))
    return {
        "scene": scene,
        "clip": CLIP,
        "route": f"{label}_seed{seed}",
        "outcome": "walkable" if walkable else "loaded_but_traversal_failed",
        "route_record": str(record),
        "steps": [
            {"stage": "alignment", "status": "ok"},
            {"stage": "collision", "status": "ok"},
            {"stage": "traversal_plan", "status": "ok"},
            {"stage": "staging", "status": "ok"},
            {"stage": "godot_import", "status": "ok"},
            {"stage": "godot_load", "status": "ok"},
            {"stage": "traversal_battery", "status": "ok" if walkable else "checks_failed"},
            {"stage": "render_capture", "status": "ok"},
        ],
    }


def _summary(tmp_path: Path, outcomes: dict[tuple[str, int], bool | str]):
    root = tmp_path / "evidence"
    entries = []
    for (label, seed), outcome in outcomes.items():
        if outcome == "alignment":
            entries.append(
                _route(root, label, seed, walkable=False, alignment_failed=True)
            )
        else:
            entries.append(_route(root, label, seed, walkable=bool(outcome)))
    _write(root / "godot_verification.json", {"routes": entries})
    return variance.build_summary([root / "godot_verification.json"])


def test_outcomes_that_mix_within_a_label_are_scatter(tmp_path: Path):
    summary = _summary(
        tmp_path,
        {
            ("vggt", 42): False,
            ("vggt", 101): True,
            ("vggt_freeview", 42): False,
            ("vggt_freeview", 101): True,
        },
    )
    verdict = summary["verdict"]
    assert verdict["kind"] == "scatter"
    assert verdict["scatter"] is True
    assert verdict["separates_by_route"] is False
    assert summary["label_statistics"]["vggt"]["walkable"] == 1
    assert summary["label_statistics"]["vggt"]["failed"] == 1
    assert len(summary["paired"]) == 2
    assert all(pair["same_outcome"] for pair in summary["paired"])


def test_a_clean_split_is_a_route_effect(tmp_path: Path):
    summary = _summary(
        tmp_path,
        {
            ("vggt", 42): False,
            ("vggt", 101): False,
            ("vggt_freeview", 42): True,
            ("vggt_freeview", 101): True,
        },
    )
    verdict = summary["verdict"]
    assert verdict["kind"] == "separates_by_route"
    assert verdict["separates_by_route"] is True


def test_every_seed_walking_is_reported_as_all_walkable(tmp_path: Path):
    summary = _summary(
        tmp_path,
        {("vggt", 42): True, ("vggt_freeview", 42): True},
    )
    assert summary["verdict"]["kind"] == "all_walkable"


def test_battery_parses_the_failing_leg_and_distance(tmp_path: Path):
    summary = _summary(
        tmp_path,
        {("vggt", 42): False, ("vggt_freeview", 42): True},
    )
    failing = next(route for route in summary["routes"] if route["outcome"] != "walkable")
    battery = failing["battery"]
    assert battery["available"] is True
    assert battery["first_failure"] == "route_outbound"
    assert battery["legs"]["route_outbound"]["status"] == "failed"
    assert battery["legs"]["route_outbound"]["distance_m"] == 5.80

    passing = next(route for route in summary["routes"] if route["outcome"] == "walkable")
    assert passing["battery"]["legs"]["route_outbound"]["status"] == "passed"
    assert passing["battery"]["legs"]["route_outbound"]["distance_m"] == 8.74


def test_a_walk_failure_that_passed_checks_names_the_plan_to_walk_gap(tmp_path: Path):
    summary = _summary(
        tmp_path,
        {("vggt", 42): False, ("vggt_freeview", 42): False},
    )
    gap = summary["plan_to_walk_gap"]
    assert gap["applies"] is True
    assert len(gap["routes"]) == 2
    assert "off-axis corner" in gap["gap"]
    assert "voxel resolution" in gap["closed"]
    assert "capsule's cross-section" in gap["fix"]


def test_seeds_and_scores_are_read_from_the_route_record(tmp_path: Path):
    summary = _summary(
        tmp_path,
        {("vggt", 42): True, ("vggt_freeview", 101): True},
    )
    by_scene = {route["scene"]: route for route in summary["routes"]}
    vggt = by_scene["splat_route_%s_vggt_seed42" % CLIP]
    assert vggt["seed"] == 42
    assert vggt["route_label"] == "vggt"
    assert vggt["psnr"] is not None
    assert vggt["checks"]["passed"] == 10
    assert vggt["identical_inputs"] is True


def test_stage_scatter_is_reported_when_one_label_fails_twice_differently(
    tmp_path: Path,
):
    summary = _summary(
        tmp_path,
        {
            ("vggt", 42): "alignment",
            ("vggt", 101): False,
            ("vggt_freeview", 42): False,
            ("vggt_freeview", 101): False,
        },
    )
    verdict = summary["verdict"]
    assert verdict["kind"] == "all_fail"
    assert verdict["stage_scatter"] is True
    assert "stage a seed fails at scatters" in verdict["statement"]
    assert summary["label_statistics"]["vggt"]["stopped_at_alignment"] == 1
    assert summary["label_statistics"]["vggt"]["authored_but_unwalkable"] == 1


def test_label_effect_compares_between_label_gap_to_seed_spread(tmp_path: Path):
    summary = _summary(
        tmp_path,
        {
            ("vggt", 42): False,
            ("vggt", 404): False,
            ("vggt_freeview", 42): False,
            ("vggt_freeview", 404): False,
        },
    )
    effect = summary["label_effect"]
    assert effect["applies"] is True
    # Both labels hold the same seed values here, so their means coincide while
    # the seed-to-seed spread inside a label is 0.362 dB.
    assert effect["psnr_between_label_delta"] == 0
    assert effect["psnr_within_label_spread"] > 0
    assert effect["within_over_between"] is None
