#!/usr/bin/env python3
"""Fast unit tests for the issue-289 spike helpers (no model, no GPU)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from build_manifest import acceptance_of, module_text
from metrics_common import auc, centroid, cosine, style_key


class CosineTests(unittest.TestCase):
    def test_identical_is_one(self) -> None:
        self.assertAlmostEqual(
            cosine(np.array([1.0, 2.0]), np.array([1.0, 2.0])), 1.0, places=6
        )

    def test_orthogonal_is_zero(self) -> None:
        self.assertAlmostEqual(
            cosine(np.array([1.0, 0.0]), np.array([0.0, 1.0])), 0.0, places=6
        )

    def test_centroid_is_unit(self) -> None:
        self.assertAlmostEqual(
            float(np.linalg.norm(centroid(np.array([[1.0, 1.0], [2.0, 2.0]])))),
            1.0,
            places=6,
        )


class AucTests(unittest.TestCase):
    def test_perfect_separation(self) -> None:
        scores = np.array([0.9, 0.8, 0.1, 0.0])
        labels = np.array([1, 1, 0, 0])
        self.assertEqual(auc(scores, labels), 1.0)

    def test_rank_order_separation(self) -> None:
        scores = np.array([0.9, 0.1, 0.8, 0.0])
        labels = np.array([1, 1, 0, 0])
        self.assertEqual(auc(scores, labels), 0.75)


class StyleTests(unittest.TestCase):
    def test_cross_corridor_wins_over_plain(self) -> None:
        self.assertEqual(
            style_key("chevron-cross-corridor-v1"), "chevron-cross-corridor"
        )

    def test_unknown_room_is_itself(self) -> None:
        self.assertEqual(style_key("some-new-room"), "some-new-room")


class AcceptanceTests(unittest.TestCase):
    def _room(self, root: Path, name: str) -> Path:
        room = root / name
        room.mkdir(parents=True)
        return room

    def test_operator_review_accepts(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            room = self._room(Path(temp), "room-a")
            (room / "operator_review.json").write_text(
                json.dumps({"decision": "accepted"}), encoding="utf-8"
            )
            self.assertEqual(acceptance_of(room)[0], "operator_accepted")

    def test_accepted_bundle_accepts(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            room = self._room(Path(temp), "room-b")
            (room / "adaptation_standalone_accepted_v1.json").write_text(
                json.dumps({"status": "accepted_reference"}), encoding="utf-8"
            )
            self.assertEqual(acceptance_of(room)[0], "operator_accepted")

    def test_pending_without_record(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            room = self._room(Path(temp), "room-c")
            self.assertEqual(acceptance_of(room)[0], "pending_review")

    def test_task_designated_room(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            room = self._room(Path(temp), "slot-canyon-courtyard-v2")
            self.assertEqual(acceptance_of(room)[0], "task_designated_accepted")


class ModuleTextTests(unittest.TestCase):
    def test_text_uses_candidate_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            room = Path(temp) / "wooden-verdure-hall-v1"
            room.mkdir()
            candidate = {
                "adaptation_id": "wooden-verdure-hall-v1",
                "source_observations": {
                    "video": {"path": "data/videos/verdure.mp4", "sha256": "a" * 64},
                    "suitability": {"rationale": ["Operator selected a frame."]},
                    "frames": [
                        {"crops": [{"role": "floor_surface"}, {"role": "wall_surface"}]}
                    ],
                },
            }
            (room / "adaptation_candidate.json").write_text(
                json.dumps(candidate), encoding="utf-8"
            )
            text, provenance = module_text(room)
            self.assertIn("wooden-verdure-hall-v1", text)
            self.assertIn("floor_surface", text)
            self.assertEqual(
                provenance["crop_roles"], ["floor_surface", "wall_surface"]
            )


if __name__ == "__main__":
    unittest.main()
