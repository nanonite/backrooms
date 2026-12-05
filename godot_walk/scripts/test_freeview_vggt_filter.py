"""GPU-free tests for the FreeView dual-cue scoring and decision contract."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from freeview_vggt_filter import (
    DISTRACTOR_ROLE,
    SCENE_ROLE,
    FreeViewError,
    adaptive_threshold,
    consensus_reference,
    decide_views,
    decision_metrics,
    evaluate_freeview,
    evaluate_robust,
    freeview_k,
    geometry_descriptors,
    geometry_relevance,
)

DIM = 8
TOKENS = 9


def _unit(vector: np.ndarray) -> np.ndarray:
    return vector / np.linalg.norm(vector)


def _collection(seed: int = 7) -> tuple[list[str], np.ndarray, np.ndarray]:
    """Six scene views around one direction, three distractors elsewhere."""
    rng = np.random.default_rng(seed)
    scene_base = _unit(rng.normal(size=DIM))
    embeddings = []
    frame_ids = []
    for index in range(6):
        noisy = _unit(scene_base + 0.02 * rng.normal(size=DIM))
        embeddings.append(noisy)
        frame_ids.append(f"scene_{index:02d}")
    for index in range(3):
        random = _unit(rng.normal(size=DIM))
        orthogonal = _unit(random - float(random @ scene_base) * scene_base)
        embeddings.append(orthogonal)
        frame_ids.append(f"distractor_{index:02d}")
    patch_features = []
    scene_token = _unit(rng.normal(size=DIM))
    for _ in range(6):
        patch_features.append(scene_token + 0.01 * rng.normal(size=(TOKENS, DIM)))
    for _ in range(3):
        token = _unit(rng.normal(size=DIM))
        orthogonal = _unit(token - float(token @ scene_token) * scene_token)
        patch_features.append(orthogonal + 0.01 * rng.normal(size=(TOKENS, DIM)))
    return frame_ids, np.asarray(embeddings), np.asarray(patch_features)


class FreeViewKTests(unittest.TestCase):
    def test_k_matches_paper_floor(self) -> None:
        self.assertEqual(freeview_k(1), 3)
        self.assertEqual(freeview_k(6), 3)
        self.assertEqual(freeview_k(9), 3)
        self.assertEqual(freeview_k(12), 4)
        self.assertEqual(freeview_k(23), 7)

    def test_k_rejects_non_positive(self) -> None:
        for value in (0, -1):
            with self.subTest(value=value), self.assertRaises(FreeViewError):
                freeview_k(value)


class ReferenceSelectionTests(unittest.TestCase):
    def test_reference_is_supported_by_scene_group(self) -> None:
        frame_ids, embeddings, _ = _collection()
        reference, scores, k = consensus_reference(embeddings, frame_ids)
        self.assertEqual(k, 3)
        self.assertLess(reference, 6)
        self.assertGreater(scores[reference], scores[-1])

    def test_tie_breaks_on_frame_id(self) -> None:
        embeddings = np.eye(3)
        reference, _, _ = consensus_reference(embeddings, ["b", "a", "c"])
        self.assertEqual(reference, 1)
        self.assertEqual(["b", "a", "c"][reference], "a")

    def test_length_mismatch_raises(self) -> None:
        with self.assertRaises(FreeViewError):
            consensus_reference(np.eye(3), ["only_one"])


class GeometryTests(unittest.TestCase):
    def test_descriptor_is_unit_length(self) -> None:
        _, _, patch_features = _collection()
        descriptors = geometry_descriptors(patch_features)
        norms = np.linalg.norm(descriptors, axis=1)
        np.testing.assert_allclose(norms, 1.0, atol=1e-9)

    def test_relevance_peaks_at_reference(self) -> None:
        _, _, patch_features = _collection()
        relevance = geometry_relevance(patch_features, 0)
        self.assertEqual(relevance[0], 1.0)
        self.assertGreater(max(relevance[:6]), max(relevance[6:]))

    def test_zero_token_raises(self) -> None:
        with self.assertRaises(FreeViewError):
            geometry_descriptors(np.zeros((2, TOKENS, DIM)))


class AdaptiveThresholdTests(unittest.TestCase):
    def test_separated_scores_get_a_boundary(self) -> None:
        threshold = adaptive_threshold([0.95] * 6 + [0.10] * 3)
        self.assertIsNotNone(threshold)
        assert threshold is not None
        self.assertGreater(threshold, 0.10)
        self.assertLess(threshold, 0.95)

    def test_flat_scores_have_no_boundary(self) -> None:
        self.assertIsNone(adaptive_threshold([0.5] * 6))

    def test_spread_out_scores_still_split(self) -> None:
        # Explained variance (0.79) is below the seed-review floor of 0.85,
        # but Otsu separation is clear, so FreeView must still split.
        scores = [
            0.99,
            0.97,
            0.95,
            0.91,
            0.86,
            0.80,
            0.73,
            0.70,
            0.64,
            0.55,
            0.46,
            0.29,
            0.17,
            0.04,
            0.03,
        ]
        threshold = adaptive_threshold(scores)
        self.assertIsNotNone(threshold)
        assert threshold is not None
        self.assertGreater(threshold, 0.46)
        self.assertLess(threshold, 0.55)

    def test_too_few_scores_have_no_boundary(self) -> None:
        self.assertIsNone(adaptive_threshold([0.9, 0.1]))


class DualCueDecisionTests(unittest.TestCase):
    def test_rejects_only_when_both_cues_reject(self) -> None:
        visual = [1.0, 0.2, 0.9, 0.1]
        geometry = [1.0, 0.9, 0.1, 0.1]
        decisions = decide_views(visual, geometry, 0, 0.5, 0.5)
        self.assertEqual(decisions[0]["decision"], "keep")
        self.assertEqual(decisions[0]["reason"], "reference")
        self.assertEqual(decisions[1]["decision"], "keep")
        self.assertEqual(decisions[2]["decision"], "keep")
        self.assertEqual(decisions[3]["decision"], "reject")
        self.assertTrue(decisions[3]["appearance_rejects"])
        self.assertTrue(decisions[3]["geometry_rejects"])

    def test_missing_threshold_disables_that_cue(self) -> None:
        decisions = decide_views([0.1, 0.1], [0.1, 0.1], 0, None, 0.5)
        self.assertEqual(decisions[1]["decision"], "keep")

    def test_reference_is_never_rejected(self) -> None:
        decisions = decide_views([0.0, 0.0], [0.0, 0.0], 0, 0.5, 0.5)
        self.assertEqual(decisions[0]["decision"], "keep")


class CollectionEvaluationTests(unittest.TestCase):
    def test_freeview_retains_scene_and_rejects_distractors(self) -> None:
        frame_ids, embeddings, patch_features = _collection()
        reference, _, _ = consensus_reference(embeddings, frame_ids)
        report = evaluate_freeview(
            frame_ids, embeddings, patch_features, frame_ids[reference]
        )
        roles = {
            frame_id: SCENE_ROLE if frame_id.startswith("scene") else DISTRACTOR_ROLE
            for frame_id in frame_ids
        }
        metrics = decision_metrics(report["views"], roles)
        self.assertEqual(metrics["scene_keep_rate"], 1.0)
        self.assertEqual(metrics["distractor_rejection_rate"], 1.0)
        self.assertEqual(metrics["false_rejections"], 0)

    def test_robust_baseline_rejects_geometry_outliers(self) -> None:
        frame_ids, _, patch_features = _collection()
        report = evaluate_robust(frame_ids, patch_features, frame_ids[0])
        rejected = set(report["rejected_frame_ids"])
        self.assertEqual(rejected, {f"distractor_{index:02d}" for index in range(3)})

    def test_reference_must_be_present(self) -> None:
        frame_ids, embeddings, patch_features = _collection()
        with self.assertRaises(FreeViewError):
            evaluate_freeview(frame_ids, embeddings, patch_features, "missing")

    def test_metrics_without_roles_are_none(self) -> None:
        frame_ids, embeddings, patch_features = _collection()
        report = evaluate_freeview(frame_ids, embeddings, patch_features, frame_ids[0])
        metrics = decision_metrics(report["views"], {})
        self.assertIsNone(metrics["scene_keep_rate"])


if __name__ == "__main__":
    unittest.main()
