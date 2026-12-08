"""CPU tests for the open-world sampling plans (no ffmpeg, no video)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from prepare_open_world_samples import sample_indices, sample_plan


class SamplePlanTest(unittest.TestCase):
    def test_plan_is_twenty_frames_with_the_15_2_3_split(self) -> None:
        plan = sample_plan("A")
        groups = [spec.group for spec in plan]
        self.assertEqual(groups.count("train"), 15)
        self.assertEqual(groups.count("near"), 2)
        self.assertEqual(groups.count("far"), 3)
        self.assertEqual(len(plan), 20)

    def test_samples_are_disjoint(self) -> None:
        left = {spec.source_index for spec in sample_plan("A")}
        right = {spec.source_index for spec in sample_plan("B")}
        self.assertFalse(left & right)

    def test_indices_stay_inside_the_declared_segment(self) -> None:
        for label in ("A", "B"):
            indices = [spec.source_index for spec in sample_plan(label)]
            self.assertGreaterEqual(min(indices), 941)
            self.assertLessEqual(max(indices), 1229)

    def test_indices_are_ordered_and_inclusive(self) -> None:
        indices = sample_indices(10, 20, 3)
        self.assertEqual(indices, [10, 15, 20])

    def test_rejects_too_few_frames(self) -> None:
        with self.assertRaises(ValueError):
            sample_indices(0, 10, 2)

    def test_rejects_unknown_label(self) -> None:
        with self.assertRaises(ValueError):
            sample_plan("Z")


if __name__ == "__main__":
    unittest.main()
