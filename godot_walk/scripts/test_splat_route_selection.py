"""GPU-free tests for the Godot-end selection rule (#353)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from splat_route_selection import (
    GATE_ORDER,
    INCONCLUSIVE_PSNR_DB,
    LOAD_CHECKS,
    build_recommendation,
    gate_of,
    load_receipts_for,
    select_clip,
    sha256_file,
    write_recommendation,
)


def _receipt(
    *,
    spawn_floor_hit: bool = True,
    failed_load_check: str | None = None,
) -> dict:
    checks = [
        {"check": name, "passed": name != failed_load_check} for name in LOAD_CHECKS
    ]
    checks.append({"check": "spawn_floor_hit", "passed": spawn_floor_hit})
    return {"checks": checks, "passed": spawn_floor_hit and failed_load_check is None}


def _route(
    scene: str,
    *,
    clip: str = "corridor_x",
    route_name: str = "vggt",
    psnr: float | None = 20.0,
    ssim: float | None = 0.6,
    far_psnr: float | None = 19.0,
    near_psnr: float | None = 21.0,
    loads: bool = False,
    collision_passed: bool = False,
    traversal_passed: bool = False,
    alignment_status: str = "ok",
    extra_steps: list[dict] | None = None,
) -> dict:
    steps = [{"stage": "alignment", "status": alignment_status}]
    steps.extend(extra_steps or [])
    route = {
        "scene": scene,
        "clip": clip,
        "route": route_name,
        "source_id": "video-test",
        "route_record": f"runtime/{clip}/route.json",
        "outcome": "test",
        "loads": loads,
        "collision_passed": collision_passed,
        "traversal_passed": traversal_passed,
        "steps": steps,
        "failed_checks": [],
    }
    if psnr is not None:
        route["eval"] = {
            "aggregate": {"psnr": psnr, "ssim": ssim},
            "groups": {
                "far": {"psnr": far_psnr},
                "near": {"psnr": near_psnr},
            },
        }
    return route


def _evaluate(route: dict, receipt: dict | None = None) -> dict:
    verification = {"run_id": "test", "routes": [route]}
    record = build_recommendation(
        verification, {route["scene"]: receipt} if receipt else {}
    )
    return record["clips"][0]["routes"][0]


class GateTests(unittest.TestCase):
    def test_gate_order_is_loads_then_walkable_then_traversal(self) -> None:
        self.assertEqual(GATE_ORDER, ("loads", "walkable", "traversal"))

    def test_all_three_checks_pass(self) -> None:
        route = _route("scene", collision_passed=True, traversal_passed=True)
        gate = gate_of(route, _receipt())
        self.assertTrue(gate["passed"])
        self.assertIsNone(_evaluate(route, _receipt())["blocker"])

    def test_failed_traversal_is_the_blocker_when_load_and_walkable_pass(self) -> None:
        route = _route("scene", collision_passed=True, traversal_passed=False)
        evaluated = _evaluate(route, _receipt())
        self.assertFalse(evaluated["gate_passed"])
        self.assertEqual(evaluated["blocker"], "traversal")

    def test_failed_collision_is_the_blocker(self) -> None:
        route = _route("scene", collision_passed=False, traversal_passed=True)
        evaluated = _evaluate(route, _receipt())
        self.assertEqual(evaluated["blocker"], "collision")

    def test_failed_structural_load_check_is_the_blocker(self) -> None:
        route = _route("scene", collision_passed=True, traversal_passed=True)
        evaluated = _evaluate(route, _receipt(failed_load_check="scene_loads"))
        self.assertFalse(evaluated["gate"]["loads"])
        self.assertEqual(evaluated["blocker"], "load")

    def test_spawn_floor_failure_blocks_walkable_not_loads(self) -> None:
        route = _route("scene", collision_passed=True)
        gate = gate_of(route, _receipt(spawn_floor_hit=False))
        self.assertTrue(gate["loads"])
        self.assertFalse(gate["walkable"])
        self.assertEqual(
            _evaluate(route, _receipt(spawn_floor_hit=False))["blocker"], "collision"
        )

    def test_alignment_failure_is_named_before_the_gate_dimensions(self) -> None:
        route = _route("scene", alignment_status="failed")
        evaluated = _evaluate(route, None)
        self.assertEqual(evaluated["blocker"], "alignment")
        self.assertIsNone(evaluated["reached_stage"])


class SelectionTests(unittest.TestCase):
    def test_gate_passing_route_beats_a_higher_quality_blocked_route(self) -> None:
        blocked = _route("blocked_high_quality", psnr=24.5)
        passing = _route(
            "passing_low_quality",
            psnr=20.0,
            collision_passed=True,
            traversal_passed=True,
        )
        clip = select_clip(
            "corridor_x",
            [
                _evaluate(blocked),
                _evaluate(passing, _receipt()),
            ],
        )
        self.assertEqual(clip["status"], "recommended")
        self.assertEqual(clip["recommended_scene"], "passing_low_quality")

    def test_quality_breaks_ties_among_passing_routes(self) -> None:
        lower_ssim = _route(
            "a_scene",
            psnr=22.0,
            ssim=0.60,
            collision_passed=True,
            traversal_passed=True,
        )
        higher_ssim = _route(
            "b_scene",
            psnr=22.0,
            ssim=0.66,
            collision_passed=True,
            traversal_passed=True,
        )
        clip = select_clip(
            "corridor_x",
            [
                _evaluate(lower_ssim, _receipt()),
                _evaluate(higher_ssim, _receipt()),
            ],
        )
        self.assertEqual(clip["recommended_scene"], "b_scene")

    def test_inconclusive_when_both_routes_are_poor(self) -> None:
        vggt = _route("splat_vggt", route_name="vggt", psnr=11.92)
        colmap = _route("splat_colmap", route_name="colmap_sequential", psnr=12.27)
        clip = select_clip("gopro_fpv", [_evaluate(vggt), _evaluate(colmap)])
        self.assertEqual(clip["status"], "inconclusive")
        self.assertIsNone(clip["recommended_scene"])
        self.assertTrue(clip["quality_poor"])

    def test_one_poor_measured_route_is_blocked_not_inconclusive(self) -> None:
        only = _route("splat_vggt", psnr=11.92)
        clip = select_clip("gopro_fpv", [_evaluate(only)])
        self.assertEqual(clip["status"], "blocked")
        self.assertFalse(clip["quality_poor"])

    def test_route_worth_tuning_prefers_furthest_stage_then_quality(self) -> None:
        stopped = _route("stopped", psnr=25.0)
        reached = _route(
            "reached",
            psnr=24.35,
            extra_steps=[{"stage": "render_capture", "status": "ok"}],
        )
        best_quality = _route(
            "best_quality",
            psnr=24.45,
            extra_steps=[{"stage": "render_capture", "status": "ok"}],
        )
        clip = select_clip(
            "corridor_x",
            [
                _evaluate(stopped),
                _evaluate(reached),
                _evaluate(best_quality),
            ],
        )
        self.assertEqual(clip["route_worth_tuning"], "best_quality")

    def test_tuning_survives_a_checks_failed_stage(self) -> None:
        checks_failed = _route(
            "checks_failed",
            psnr=22.0,
            extra_steps=[{"stage": "godot_load", "status": "checks_failed"}],
        )
        clip = select_clip("corridor_x", [_evaluate(checks_failed)])
        self.assertEqual(clip["route_worth_tuning"], "checks_failed")

    def test_threshold_is_documented_and_above_the_gopro_floor(self) -> None:
        self.assertGreater(INCONCLUSIVE_PSNR_DB, 12.27)
        self.assertLess(INCONCLUSIVE_PSNR_DB, 19.82)


class RecordTests(unittest.TestCase):
    def test_record_never_accepts_or_touches_the_catalogue(self) -> None:
        verification = {
            "run_id": "test",
            "routes": [_route("scene", collision_passed=True, traversal_passed=True)],
        }
        record = build_recommendation(verification, {"scene": _receipt()})
        decision = record["operator_decision"]
        self.assertEqual(decision["status"], "pending")
        self.assertFalse(decision["accepted"])
        self.assertFalse(decision["walked"])
        self.assertFalse(decision["catalog_entry_written"])
        self.assertFalse(decision["layout_eligible_changed"])
        self.assertEqual(record["schema"], "splat_route_recommendation_v1")

    def test_writes_a_record_that_can_be_read_back(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            evidence = root / "evidence"
            route_dir = evidence / "routes" / "scene"
            route_dir.mkdir(parents=True)
            (route_dir / "godot_load.json").write_text(json.dumps(_receipt()))
            verification_path = evidence / "godot_verification.json"
            verification_path.write_text(
                json.dumps(
                    {
                        "run_id": "test",
                        "routes": [
                            _route(
                                "scene",
                                collision_passed=True,
                                traversal_passed=True,
                            )
                        ],
                    }
                )
            )
            out = write_recommendation(
                verification_path.resolve(),
                evidence,
                evidence / "route_recommendation.json",
            )
            record = json.loads(out.read_text())
            self.assertEqual(record["recommendation"]["status"], "recommended")
            self.assertEqual(
                record["recommendation"]["recommended_scenes"][0]["scene"], "scene"
            )
            self.assertEqual(
                record["source_verification"]["sha256"],
                sha256_file(verification_path.resolve()),
            )


class CommittedEvidenceTests(unittest.TestCase):
    """Pin the rule to the #352 run that this task reports on."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.evidence = (
            Path(__file__).resolve().parents[1] / "evidence" / "2026-12-06-splat-godot"
        )
        cls.verification_path = cls.evidence / "godot_verification.json"

    def setUp(self) -> None:
        if not self.verification_path.is_file():
            self.skipTest("committed #352 verification is not present")

    def test_no_route_is_walkable_and_collision_is_the_blocker(self) -> None:
        verification = json.loads(self.verification_path.read_text())
        record = build_recommendation(
            verification,
            load_receipts_for(self.evidence, verification),
            verification_path=self.verification_path,
        )
        recommendation = record["recommendation"]
        self.assertEqual(recommendation["status"], "blocked")
        self.assertEqual(recommendation["blocker"], "collision")
        self.assertEqual(recommendation["recommended_scenes"], [])
        self.assertEqual(
            recommendation["route_worth_tuning"]["scene"],
            "splat_route_corridor_x_colmap_sequential",
        )
        self.assertEqual(
            [option["id"] for option in recommendation["options"]],
            [
                "authored_collision",
                "carve_walkway_from_voxel_mesh",
                "walking_baseline_capture",
            ],
        )

    def test_every_clip_names_its_own_blocker(self) -> None:
        verification = json.loads(self.verification_path.read_text())
        record = build_recommendation(
            verification,
            load_receipts_for(self.evidence, verification),
        )
        blockers = {clip["clip"]: clip["blocker"] for clip in record["clips"]}
        self.assertEqual(
            blockers,
            {
                "corridor_corner": "alignment",
                "corridor_x": "collision",
                "corridor_straight": "alignment",
            },
        )

    def test_colmap_routes_load_but_fail_the_walkable_gate(self) -> None:
        verification = json.loads(self.verification_path.read_text())
        record = build_recommendation(
            verification,
            load_receipts_for(self.evidence, verification),
        )
        routes = {
            route["scene"]: route
            for clip in record["clips"]
            for route in clip["routes"]
        }
        for scene in (
            "splat_route_corridor_x_colmap_sequential",
            "splat_route_corridor_x_colmap_exhaustive",
        ):
            route = routes[scene]
            self.assertTrue(route["gate"]["loads"])
            self.assertFalse(route["gate"]["walkable"])
            self.assertFalse(route["gate"]["traversal"])
            self.assertFalse(route["gate"]["spawn_floor_hit"])
        self.assertFalse(record["operator_decision"]["accepted"])


if __name__ == "__main__":
    unittest.main()
