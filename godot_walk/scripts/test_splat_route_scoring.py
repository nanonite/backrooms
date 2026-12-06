"""GPU-free tests for dual-route scoring and route records (#351)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

from splat_route_scoring import (
    FAR_GROUP,
    NEAR_GROUP,
    FrameSpec,
    RouteScoringError,
    ViewScore,
    build_route_record,
    compare_routes,
    frame_set_sha256,
    group_summary,
    plan_frames,
    preferred_route,
    psnr,
    registration_fraction,
    score_montages,
    split_montage,
    ssim,
    summarize_views,
)


def _image(value: int, size: int = 32) -> np.ndarray:
    return np.full((size, size, 3), value, dtype=np.uint8)


class FramePlanTests(unittest.TestCase):
    def test_plan_orders_each_group_and_names_the_split(self) -> None:
        frames = plan_frames([10, 0], [25], [40, 35])
        self.assertEqual(
            [spec.filename for spec in frames],
            [
                "train_00_idx0000.png",
                "train_01_idx0010.png",
                "evalnear_00_idx0025.png",
                "evalfar_00_idx0035.png",
                "evalfar_01_idx0040.png",
            ],
        )
        self.assertEqual(
            [spec.group for spec in frames],
            ["train", "train", NEAR_GROUP, FAR_GROUP, FAR_GROUP],
        )

    def test_plan_rejects_empty_groups_and_duplicates(self) -> None:
        with self.assertRaises(RouteScoringError):
            plan_frames([0], [], [5])
        with self.assertRaises(RouteScoringError):
            plan_frames([0], [0], [5])

    def test_frame_hash_is_stable_and_order_independent(self) -> None:
        first = plan_frames([0, 5], [10], [15])
        second = plan_frames([5, 0], [10], [15])
        self.assertEqual(frame_set_sha256(first), frame_set_sha256(second))

    def test_frame_spec_rejects_unknown_group(self) -> None:
        with self.assertRaises(RouteScoringError):
            FrameSpec(0, "test", 0)


class ImageMetricTests(unittest.TestCase):
    def test_psnr_is_finite_for_identical_images(self) -> None:
        image = _image(40)
        self.assertEqual(psnr(image, image), 99.0)

    def test_psnr_matches_mean_squared_error(self) -> None:
        truth = _image(0)
        prediction = _image(10)
        self.assertAlmostEqual(
            psnr(truth, prediction), 20.0 * np.log10(255.0 / 10.0), places=6
        )

    def test_ssim_is_one_for_identical_images_and_lower_for_noise(self) -> None:
        rng = np.random.default_rng(7)
        truth = rng.integers(0, 256, (32, 32, 3), dtype=np.uint8)
        noise = np.clip(truth.astype(int) + rng.integers(-40, 41, truth.shape), 0, 255)
        self.assertAlmostEqual(ssim(truth, truth), 1.0, places=9)
        self.assertLess(ssim(truth, noise.astype(np.uint8)), 0.99)

    def test_split_montage_returns_ground_truth_and_prediction(self) -> None:
        truth = _image(20)
        prediction = _image(80)
        montage = np.concatenate([truth, prediction], axis=1)
        left, right = split_montage(montage)
        np.testing.assert_array_equal(left, truth)
        np.testing.assert_array_equal(right, prediction)

    def test_split_montage_rejects_odd_width(self) -> None:
        with self.assertRaises(RouteScoringError):
            split_montage(np.zeros((8, 9, 3), dtype=np.uint8))


class GroupSummaryTests(unittest.TestCase):
    def test_near_far_and_population_std(self) -> None:
        scores = [
            ViewScore("evalfar_00.png", FAR_GROUP, 22.253, 0.5793),
            ViewScore("evalfar_01.png", FAR_GROUP, 22.424, 0.5425),
            ViewScore("evalfar_02.png", FAR_GROUP, 21.840, 0.4991),
            ViewScore("evalnear_00.png", NEAR_GROUP, 23.380, 0.6365),
            ViewScore("evalnear_01.png", NEAR_GROUP, 22.000, 0.6000),
        ]
        summary = group_summary(scores)
        self.assertAlmostEqual(summary["far"]["psnr"], 22.1723, places=3)
        self.assertAlmostEqual(summary["far"]["psnr_std"], 0.245, places=3)
        self.assertAlmostEqual(summary[NEAR_GROUP]["psnr"], 22.69, places=3)
        self.assertEqual(summary[FAR_GROUP]["frames"], 3)

    def test_summary_rejects_missing_heldout_group(self) -> None:
        with self.assertRaises(RouteScoringError):
            group_summary([ViewScore("evalfar_00.png", FAR_GROUP, 20.0, 0.5)])

    def test_summarize_views_exposes_aggregate_groups_and_frames(self) -> None:
        scores = [
            ViewScore("evalfar_00.png", FAR_GROUP, 20.0, 0.5),
            ViewScore("evalnear_00.png", NEAR_GROUP, 24.0, 0.7),
        ]
        summary = summarize_views(scores)
        self.assertEqual(summary["aggregate"]["frames"], 2)
        self.assertAlmostEqual(summary["aggregate"]["psnr"], 22.0)
        self.assertIn("per_frame", summary)


class MontageScoringTests(unittest.TestCase):
    def test_montages_are_matched_to_eval_frame_names_and_groups(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            images = root / "images"
            renders = root / "renders"
            images.mkdir()
            renders.mkdir()
            far = np.tile(np.arange(32, dtype=np.uint8)[None, :, None], (32, 1, 3))
            near = np.full((32, 32, 3), 200, dtype=np.uint8)
            Image.fromarray(far).save(images / "evalfar_00_idx0090.png")
            Image.fromarray(near).save(images / "evalnear_00_idx0080.png")
            Image.fromarray(np.concatenate([far, far], axis=1)).save(
                renders / "eval_img_0000.png"
            )
            Image.fromarray(np.concatenate([near, _image(200)], axis=1)).save(
                renders / "eval_img_0001.png"
            )
            scores = score_montages(renders, images)
            self.assertEqual(
                [score.frame for score in scores],
                [
                    "evalfar_00_idx0090.png",
                    "evalnear_00_idx0080.png",
                ],
            )
            self.assertEqual([score.group for score in scores], [FAR_GROUP, NEAR_GROUP])
            self.assertEqual(scores[0].psnr, 99.0)
            self.assertAlmostEqual(scores[1].ssim, 1.0, places=9)


class RegistrationAndSelectionTests(unittest.TestCase):
    def test_registration_fraction(self) -> None:
        self.assertEqual(registration_fraction(20, 20), 1.0)
        self.assertAlmostEqual(registration_fraction(2, 20), 0.1)
        with self.assertRaises(RouteScoringError):
            registration_fraction(21, 20)

    def test_guard_prefers_sequential_then_exhaustive_then_vggt(self) -> None:
        routes = [
            {"route": "vggt", "registration_fraction": 1.0},
            {"route": "colmap_sequential", "registration_fraction": 0.5},
            {"route": "colmap_exhaustive", "registration_fraction": 0.85},
        ]
        self.assertEqual(preferred_route(routes), "colmap_exhaustive")
        routes[2]["registration_fraction"] = 0.2
        self.assertEqual(preferred_route(routes), "vggt")

    def test_comparison_records_best_routes_and_inconclusive_boundary(self) -> None:
        routes = [
            {
                "route": "vggt",
                "status": "trained",
                "registration_fraction": 1.0,
                "eval": {
                    "aggregate": {"psnr": 20.0},
                    "groups": {FAR_GROUP: {"psnr": 19.0}},
                },
            },
            {
                "route": "colmap_sequential",
                "status": "trained",
                "registration_fraction": 1.0,
                "eval": {
                    "aggregate": {"psnr": 24.0},
                    "groups": {FAR_GROUP: {"psnr": 23.0}},
                },
            },
        ]
        comparison = compare_routes(routes)
        self.assertEqual(comparison["best_by_aggregate_psnr"], "colmap_sequential")
        self.assertEqual(comparison["best_by_far_psnr"], "colmap_sequential")
        self.assertFalse(comparison["inconclusive"])
        routes[1]["eval"]["aggregate"]["psnr"] = 12.0
        routes[0]["eval"]["aggregate"]["psnr"] = 11.0
        self.assertTrue(compare_routes(routes)["inconclusive"])


class RouteRecordTests(unittest.TestCase):
    def test_record_carries_source_frames_guard_routes_and_comparison(self) -> None:
        frames = plan_frames([0], [5], [10])
        record = build_route_record(
            source_id="video-" + "a" * 16,
            source_path="data/videos/clip.mp4",
            source_sha256="a" * 64,
            source_manifest_sha256="b" * 64,
            extraction_manifest_sha256="c" * 64,
            run_id="run",
            frames=frames,
            guard={"ok": True},
            routes=[{"route": "vggt", "status": "failed"}],
            created_at_utc="2026-12-06T00:00:00+00:00",
        )
        self.assertEqual(record["frame_set"]["count"], 3)
        self.assertEqual(record["frame_set"]["frames"][0]["source_index"], 0)
        self.assertEqual(record["comparison"]["guard_preferred_route"], "vggt")
        self.assertTrue(record["comparison"]["inconclusive"])
        json.dumps(record)


if __name__ == "__main__":
    unittest.main()
