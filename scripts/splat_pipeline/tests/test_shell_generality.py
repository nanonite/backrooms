#!/usr/bin/env python3
"""Tests for the authored-shell generality summary (#368).

The summary is the readable output of the route sweep, so the tests pin the two
facts a reviewer must not have to reconstruct by hand: whether authoring was
reached at all, and how much of the footprint came from the camera path it is
later scored against.
"""

from __future__ import annotations

import json
from pathlib import Path

import shell_generality as generality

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


def _write(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload))


def _benchmark(*, passed: bool = True, outside: int = 0, band_only: int = 0) -> dict:
    stations = [
        {
            "station": index,
            "label": "station %d" % index,
            "x_m": float(index),
            "z_m": 0.0,
            "inside_observed_bounds": index >= outside,
            "splat_floor_evidence": index >= band_only + outside,
            "splat_obstructed": False,
            "state": "covered",
        }
        for index in range(20)
    ]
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
    by_name["floor_supported"]["metrics"] = {
        "cameras": 20,
        "floor_supported": 20,
        "floor_support_fraction": 1.0,
    }
    by_name["room_not_filled"]["metrics"] = {"navigable_fraction": 0.675}
    if not passed:
        by_name["room_not_filled"]["passed"] = False
    return {
        "scene_id": "splat_route_test",
        "shell_authoring": {
            "details": {
                "footprint_cells": 1200,
                "footprint_area_m2": 75.0,
                "splat_open_columns": 900,
                "route_band_columns_added": 200,
                "hole_fill_cells": 4,
                "snap_cells_added": 40,
                "obstructed_columns_kept_solid": 30,
                "cells_dropped_as_islands": 2,
                "station_coverage": stations,
                "stations_without_floor_evidence": band_only + outside,
                "stations_outside_observed_bounds": outside,
                "stations_covered_by_route_band_only": band_only,
            }
        },
        "shell": {
            "spec": {
                "floor": {"surface_m": -0.78},
                "ceiling": {"surface_m": 1.56},
                "footprint": [{"x0": 0.0}],
            }
        },
        "verdict": {"passed": passed, "checks": checks},
    }


def _verification(*, alignment_ok: bool = True, collision_ok: bool = True) -> dict:
    steps = [
        {"stage": "alignment", "status": "ok" if alignment_ok else "failed", "detail": ""},
    ]
    if alignment_ok:
        steps.append(
            {
                "stage": "collision",
                "status": "ok" if collision_ok else "failed",
                "detail": "" if collision_ok else "ERROR: no footprint",
            }
        )
        if collision_ok:
            steps.extend(
                [
                    {"stage": "traversal_plan", "status": "ok"},
                    {"stage": "staging", "status": "ok"},
                    {"stage": "godot_import", "status": "ok"},
                    {"stage": "godot_load", "status": "ok"},
                    {"stage": "traversal_battery", "status": "ok"},
                    {"stage": "render_capture", "status": "ok"},
                ]
            )
    if not collision_ok:
        steps[-1]["detail"] = "ERROR: the shell author refused the evidence"
    return {
        "scene": "splat_route_test",
        "clip": "clip",
        "route": "vggt",
        "outcome": "walkable" if collision_ok else "stopped_at_collision",
        "steps": steps,
    }


def _route_dir(root: Path, name: str = "splat_route_test") -> Path:
    return root / "routes" / name


def test_summary_reads_footprint_circularity_and_gates(tmp_path: Path):
    root = tmp_path / "evidence"
    _write(root / "godot_verification.json", {"routes": [_verification()]})
    _write(_route_dir(root) / "collision_benchmark.json", _benchmark(band_only=2))
    _write(
        _route_dir(root) / "traversal_manifest.json",
        {
            "columns": {
                "tested_cells": 2000,
                "open_at_test_cells": 900,
                "walkable_cells": 600,
                "reachable_from_spawn_cells": 500,
            },
            "waypoints": [{"name": "spawn"}] * 10,
            "probes": [{"name": "wall"}],
            "opening_cells": [],
            "opening_note": "no opening",
            "low_clearance_m": 2.3,
        },
    )
    _write(
        _route_dir(root) / "godot_load.json",
        {
            "passed": True,
            "checks": [
                {"check": "spawn_floor_hit", "passed": True, "detail": "floor_y=-0.78"},
                {"check": "spawn_floor_body", "passed": True, "detail": "body=GeneratedCollision"},
                {
                    "check": "collision_transform_matches_manifest",
                    "passed": True,
                    "detail": "basis_delta=0.000000",
                },
            ],
        },
    )

    summary = generality.build_summary([root / "godot_verification.json"])
    route = summary["routes"][0]
    assert summary["counts"]["authoring_succeeded"] == 1
    assert route["authoring"]["footprint_cells"] == 1200
    assert route["authoring"]["route_band_share"] == 0.1667
    assert route["authoring"]["stations_covered_by_route_band_only"] == 2
    assert route["authoring"]["stations_outside_observed_bounds"] == 0
    assert route["circularity"]["rating"] == "partial"
    assert route["traversal"]["planned"] is True
    assert route["traversal"]["waypoints"] == 10
    assert route["godot"]["checks_passed"] == 3
    assert route["checks"]["passed"] == 10


def test_summary_marks_outside_grid_stations_as_dominant_circularity(tmp_path: Path):
    root = tmp_path / "evidence"
    _write(root / "godot_verification.json", {"routes": [_verification(collision_ok=False)]})
    _write(_route_dir(root) / "collision_benchmark.json", _benchmark(passed=False, outside=20))
    summary = generality.build_summary([root / "godot_verification.json"])
    route = summary["routes"][0]
    assert route["circularity"]["rating"] == "dominant"
    assert route["circularity"]["stations_outside_observed_bounds"] == 20
    assert route["checks"]["failed"] == ["room_not_filled"]
    assert "outside the measured column grid" in route["authoring"]["derivation_note"]


def test_summary_reports_where_authoring_was_never_reached(tmp_path: Path):
    root = tmp_path / "evidence"
    _write(root / "godot_verification.json", {"routes": [_verification(alignment_ok=False)]})
    summary = generality.build_summary([root / "godot_verification.json"])
    route = summary["routes"][0]
    assert route["authoring"]["attempted"] is False
    assert route["authoring"]["reached_stage"] == "alignment"
    assert route["reached_stage"] == "alignment"
    assert route["circularity"]["rating"] == "not-authored"
    assert route["checks"]["count"] == 0
    assert summary["counts"]["authoring_succeeded"] == 0


def test_summary_reports_an_authoring_refusal(tmp_path: Path):
    root = tmp_path / "evidence"
    _write(root / "godot_verification.json", {"routes": [_verification(collision_ok=False)]})
    summary = generality.build_summary([root / "godot_verification.json"])
    route = summary["routes"][0]
    assert route["authoring"]["attempted"] is True
    assert route["authoring"]["succeeded"] is False
    assert "refused" in route["authoring"]["reason"]
    assert route["checks"]["count"] == 0


def test_cli_writes_one_combined_summary(tmp_path: Path):
    root = tmp_path / "evidence"
    _write(root / "godot_verification.json", {"routes": [_verification()]})
    _write(_route_dir(root) / "collision_benchmark.json", _benchmark())
    out = tmp_path / "summary.json"
    status = generality.main(
        [
            "summary",
            "--verification",
            str(root / "godot_verification.json"),
            "--out",
            str(out),
        ]
    )
    assert status == 0
    payload = json.loads(out.read_text())
    assert payload["schema"] == generality.SCHEMA
    assert payload["routes"][0]["scene"] == "splat_route_test"
    assert payload["counts"]["python_checks"] == 10
