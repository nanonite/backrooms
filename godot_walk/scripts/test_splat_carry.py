"""CPU tests for the splat-to-Godot carry (#352).

These cover the pure helpers the run depends on: route selection from `route.json`,
scene naming, outcome classification, and the candidate identity. The Godot and
collision stages themselves are exercised by the evidence run, not by pytest.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS.parents[1] / "scripts" / "splat_pipeline"))

import build_splat_candidate
import carry_splat_to_godot


def _route(status: str = "trained", route: str = "vggt") -> dict:
    return {
        "route": route,
        "status": status,
        "scene_ply": f"run/scenes/{route}/scene.ply",
        "sparse_model": f"run/scenes/{route}/sparse/0",
        "dataparser_transforms": "run/train/x/dataparser_transforms.json",
        "gaussian_count": 1000,
    }


def test_scene_name_carries_clip_and_route() -> None:
    assert (
        carry_splat_to_godot.scene_name("corridor_x", "colmap_sequential")
        == "splat_route_corridor_x_colmap_sequential"
    )


def test_trained_routes_skips_untrained_and_plyless_entries() -> None:
    record = {
        "routes": [
            _route("trained", "vggt"),
            _route("skipped", "colmap_sequential"),
            {"route": "colmap_exhaustive", "status": "trained", "scene_ply": None},
        ]
    }
    routes = carry_splat_to_godot.trained_routes(record)
    assert [route["route"] for route in routes] == ["vggt"]


def test_resolve_is_relative_to_the_stage_runtime_root(tmp_path: Path) -> None:
    route_runs = tmp_path / "splat-route-stage" / "2026-12-06-dual-route"
    route_runs.mkdir(parents=True)
    resolved = carry_splat_to_godot.resolve(
        route_runs, "2026-12-06-dual-route/clip/scene.ply"
    )
    assert (
        resolved == route_runs.parent / "2026-12-06-dual-route" / "clip" / "scene.ply"
    )


def test_benchmark_passed_reads_the_verdict_block(tmp_path: Path) -> None:
    """The collision report nests its verdict; a top-level read is always false.

    #355's routes were all recorded as `collision_passed: false` because the
    benchmark's `passed` lives under `verdict`, so a route that failed one check
    and a route that passed every check looked identical to the orchestrator.
    """
    report = tmp_path / "benchmark.json"
    report.write_text(json.dumps({"verdict": {"passed": True, "checks": []}}))
    assert carry_splat_to_godot._benchmark_passed(report) is True
    report.write_text(json.dumps({"verdict": {"passed": False, "checks": []}}))
    assert carry_splat_to_godot._benchmark_passed(report) is False
    report.write_text(json.dumps({"passed": True}))
    assert carry_splat_to_godot._benchmark_passed(report) is True


def test_outcome_names_the_first_failing_gate() -> None:
    assert carry_splat_to_godot._outcome({"loads": False}) == "loads_with_errors"
    assert (
        carry_splat_to_godot._outcome({"loads": True, "collision_passed": False})
        == "loaded_but_collision_failed"
    )
    assert (
        carry_splat_to_godot._outcome(
            {"loads": True, "collision_passed": True, "traversal_passed": False}
        )
        == "loaded_but_traversal_failed"
    )
    assert (
        carry_splat_to_godot._outcome(
            {"loads": True, "collision_passed": True, "traversal_passed": True}
        )
        == "walkable"
    )


def test_candidate_identity_is_deterministic_and_order_free() -> None:
    left = [
        {"path": "b", "sha256": "2", "role": "r"},
        {"path": "a", "sha256": "1", "role": "r"},
    ]
    right = list(reversed(left))
    assert build_splat_candidate.candidate_identity(
        left
    ) == build_splat_candidate.candidate_identity(right)
    assert build_splat_candidate.candidate_identity(
        left
    ) != build_splat_candidate.candidate_identity(
        [
            {"path": "b", "sha256": "3", "role": "r"},
            {"path": "a", "sha256": "1", "role": "r"},
        ]
    )


def test_candidate_record_never_admits_or_flips_layout() -> None:
    route = {
        "scene": "splat_route_corridor_x_colmap_sequential",
        "clip": "corridor_x",
        "route": "colmap_sequential",
        "run_id": "run",
        "source_id": "video-61b91dbeb9026dc7",
        "loads": True,
        "collision_passed": False,
        "traversal_passed": False,
        "steps": [{"stage": "alignment", "status": "ok", "detail": "", "log": ""}],
    }
    record = build_splat_candidate.build(route, Path("/nonexistent"))
    assert record["catalog_admission"] == "candidate_not_admitted"
    assert record["catalog_entry_written"] is False
    assert record["layout_eligible_changed"] is False
    assert record["validation"]["mechanical_status"] == "failed"
    assert record["operator_decision"]["status"] == "pending"


def test_measure_margin_rejects_degenerate_values() -> None:
    import measure_splat_frame
    import numpy as np

    assert (
        measure_splat_frame.margin_for(None).tolist()
        == measure_splat_frame.CORE_MARGIN.tolist()
    )
    assert measure_splat_frame.margin_for([5.0, 5.0, 3.3]).tolist() == [5.0, 5.0, 3.3]
    for bad in ([0.0, 1.0, 1.0], [-1.0, 1.0, 1.0], [1.0, 1.0, float("nan")]):
        with pytest.raises(SystemExit):
            measure_splat_frame.margin_for(np.asarray(bad))


def test_route_records_are_loaded_in_clip_order(tmp_path: Path) -> None:
    for clip in ("corridor_x", "corridor_corner"):
        directory = tmp_path / clip
        directory.mkdir()
        (directory / "route.json").write_text(json.dumps({"clip": clip, "routes": []}))
    records = carry_splat_to_godot.load_route_records(tmp_path)
    assert [record["clip"] for record in records] == ["corridor_corner", "corridor_x"]
    assert records[0]["_record_path"] == str(tmp_path / "corridor_corner" / "route.json")
