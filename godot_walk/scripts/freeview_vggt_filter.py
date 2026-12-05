"""FreeView dual-cue view filtering for VGGT feature collections.

This module is the GPU-free scoring half of the recreate-FreeView pilot
(arXiv 2610.33656). It implements the three pieces the paper adds on top of
RobustVGGT:

1. Consensus reference selection: the reference is the view with the highest
   mean DINOv2 similarity to its ``K = max(3, N // 3)`` nearest neighbours.
2. Adaptive per-collection rejection thresholds: appearance and geometry
   relevance are split with an Otsu-style boundary computed for that
   collection, not a fixed constant.
3. Dual-cue rejection: a view is rejected only when *both* the appearance cue
   and the VGGT-derived geometry cue put it below their adaptive thresholds.

Nothing here reads images or runs a model, so the decision contract can be
unit-tested without a GPU. The runner supplies the DINOv2 CLS embeddings and
the VGGT patch-token features.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
from freeview_consensus import (
    SCORE_DIGITS,
    local_consensus_scores,
    unit_embeddings,
)

SCENE_ROLE = "scene"
DISTRACTOR_ROLE = "distractor"
K_FLOOR = 3
ROBUST_FIXED_THRESHOLD = 0.4
MIN_OTSU_VIEWS = 3
MIN_CLASS_SEPARATION = 0.15
KEEP_DECISION = "keep"
REJECT_DECISION = "reject"
REFERENCE_REASON = "reference"
DUAL_CUE_REASON = "both_cues_below_threshold"
SINGLE_CUE_REASON = "at_least_one_cue_supports_view"


class FreeViewError(ValueError):
    """Inputs violate the FreeView scoring contract."""


def freeview_k(view_count: int) -> int:
    """Neighbourhood size the paper uses: ``max(3, floor(N / 3))``."""
    if not isinstance(view_count, int) or isinstance(view_count, bool):
        raise FreeViewError("view_count must be an integer")
    if view_count < 1:
        raise FreeViewError("view_count must be positive")
    return max(K_FLOOR, view_count // K_FLOOR)


def consensus_reference(
    embeddings: Sequence[Sequence[float]] | np.ndarray,
    frame_ids: Sequence[str] | None = None,
) -> tuple[int, list[float], int]:
    """Return the reference index, consensus scores and the k used.

    Ties break on frame ID so the result never depends on input order.
    """
    matrix = unit_embeddings(embeddings)
    count = matrix.shape[0]
    if frame_ids is None:
        identifiers = [f"view_{index:04d}" for index in range(count)]
    else:
        if len(frame_ids) != count:
            raise FreeViewError("Every frame ID must have exactly one embedding")
        if len(set(frame_ids)) != count:
            raise FreeViewError("Frame IDs must be unique")
        identifiers = list(frame_ids)
    k = freeview_k(count)
    scores = local_consensus_scores(matrix, k)
    reference = min(
        range(count), key=lambda index: (-scores[index], identifiers[index])
    )
    return reference, scores, k


def appearance_relevance(
    embeddings: Sequence[Sequence[float]] | np.ndarray,
    reference_index: int,
) -> list[float]:
    """Cosine similarity of every DINOv2 descriptor to the reference."""
    matrix = unit_embeddings(embeddings)
    _require_index(reference_index, matrix.shape[0])
    reference = matrix[reference_index]
    return [
        round(float(matrix[index] @ reference), SCORE_DIGITS)
        for index in range(matrix.shape[0])
    ]


def geometry_descriptors(
    patch_features: Sequence[Sequence[Sequence[float]]] | np.ndarray,
) -> np.ndarray:
    """Image-level descriptor from VGGT patch tokens.

    Each token is L2-normalised, normalised tokens are averaged over the
    spatial grid, and the average is L2-normalised again (paper Eq. 8).
    """
    array = np.asarray(patch_features, dtype=np.float64)
    if array.ndim != 3:
        raise FreeViewError("patch_features must have shape (views, tokens, dim)")
    if array.shape[0] == 0 or array.shape[1] == 0 or array.shape[2] == 0:
        raise FreeViewError("patch_features must not be empty")
    if not np.isfinite(array).all():
        raise FreeViewError("patch_features must contain only finite values")
    norms = np.linalg.norm(array, axis=2, keepdims=True)
    if np.any(norms <= 0.0):
        raise FreeViewError("VGGT produced a zero patch token")
    averaged = (array / norms).mean(axis=1)
    return unit_embeddings(averaged)


def geometry_relevance(
    patch_features: Sequence[Sequence[Sequence[float]]] | np.ndarray,
    reference_index: int,
) -> list[float]:
    """Cosine similarity of every geometry descriptor to the reference."""
    descriptors = geometry_descriptors(patch_features)
    _require_index(reference_index, descriptors.shape[0])
    reference = descriptors[reference_index]
    return [
        round(float(descriptors[index] @ reference), SCORE_DIGITS)
        for index in range(descriptors.shape[0])
    ]


def adaptive_threshold(scores: Sequence[float]) -> float | None:
    """Otsu boundary computed independently for one collection.

    The paper applies Otsu's criterion to each relevance distribution and
    rejects nothing only when the distribution has no meaningful split. We
    guard with a minimum class separation instead of the seed-review module's
    explained-variance floor: on a real 23-view pilot collection the floor
    suppressed the appearance split (explained variance 0.79) and let every
    distractor through, which defeats the dual-cue design.
    """
    values = np.sort(np.asarray(scores, dtype=np.float64))
    if values.size < MIN_OTSU_VIEWS or not np.isfinite(values).all():
        return None
    total_variance = float(np.var(values))
    if total_variance <= 0.0:
        return None
    best_between = -1.0
    best_separation = 0.0
    best_threshold = 0.0
    count = values.size
    for split in range(1, count):
        low = values[:split]
        high = values[split:]
        separation = float(high.mean() - low.mean())
        weight = (split / count) * ((count - split) / count)
        between = weight * separation**2
        if between > best_between:
            best_between = between
            best_separation = separation
            best_threshold = float((values[split - 1] + values[split]) / 2.0)
    if best_separation < MIN_CLASS_SEPARATION:
        return None
    return round(best_threshold, SCORE_DIGITS)


def decide_views(
    visual_relevance: Sequence[float],
    geometry_relevance_scores: Sequence[float],
    reference_index: int,
    visual_threshold: float | None,
    geometry_threshold: float | None,
) -> list[dict[str, Any]]:
    """Reject only when both cues are below their thresholds."""
    if len(visual_relevance) != len(geometry_relevance_scores):
        raise FreeViewError("Both cue vectors must have the same length")
    count = len(visual_relevance)
    _require_index(reference_index, count)
    decisions: list[dict[str, Any]] = []
    for index in range(count):
        visual_rejects = (
            visual_threshold is not None
            and float(visual_relevance[index]) < visual_threshold
        )
        geometry_rejects = (
            geometry_threshold is not None
            and float(geometry_relevance_scores[index]) < geometry_threshold
        )
        if index == reference_index:
            decision, reason = KEEP_DECISION, REFERENCE_REASON
        elif visual_rejects and geometry_rejects:
            decision, reason = REJECT_DECISION, DUAL_CUE_REASON
        else:
            decision, reason = KEEP_DECISION, SINGLE_CUE_REASON
        decisions.append(
            {
                "index": index,
                "decision": decision,
                "reason": reason,
                "appearance_rejects": bool(visual_rejects),
                "geometry_rejects": bool(geometry_rejects),
            }
        )
    return decisions


def evaluate_freeview(
    frame_ids: Sequence[str],
    visual_embeddings: Sequence[Sequence[float]] | np.ndarray,
    geometry_patch_features: Sequence[Sequence[Sequence[float]]] | np.ndarray,
    reference_frame_id: str,
) -> dict[str, Any]:
    """Full FreeView decision report for one collection.

    ``geometry_patch_features`` must already come from a VGGT pass in which
    ``reference_frame_id`` was the first input view, as the paper requires.
    """
    if len(frame_ids) != len(visual_embeddings):
        raise FreeViewError("Every frame ID must have exactly one embedding")
    if len(frame_ids) != len(geometry_patch_features):
        raise FreeViewError("Every frame ID must have exactly one VGGT feature")
    if reference_frame_id not in frame_ids:
        raise FreeViewError("reference_frame_id is not in the collection")
    reference_index = list(frame_ids).index(reference_frame_id)
    visual = appearance_relevance(visual_embeddings, reference_index)
    geometry = geometry_relevance(geometry_patch_features, reference_index)
    visual_threshold = adaptive_threshold(_non_reference(visual, reference_index))
    geometry_threshold = adaptive_threshold(_non_reference(geometry, reference_index))
    decisions = decide_views(
        visual, geometry, reference_index, visual_threshold, geometry_threshold
    )
    views = [
        {
            "frame_id": frame_ids[index],
            "appearance_relevance": visual[index],
            "geometry_relevance": geometry[index],
            **decisions[index],
        }
        for index in range(len(frame_ids))
    ]
    return {
        "algorithm": "freeview",
        "reference_frame_id": reference_frame_id,
        "k": freeview_k(len(frame_ids)),
        "appearance_threshold": visual_threshold,
        "geometry_threshold": geometry_threshold,
        "rejected_frame_ids": sorted(
            view["frame_id"] for view in views if view["decision"] == REJECT_DECISION
        ),
        "views": views,
    }


def evaluate_robust(
    frame_ids: Sequence[str],
    geometry_patch_features: Sequence[Sequence[Sequence[float]]] | np.ndarray,
    reference_frame_id: str,
    threshold: float = ROBUST_FIXED_THRESHOLD,
) -> dict[str, Any]:
    """RobustVGGT-style fixed-threshold patch-cosine baseline.

    Computes the mean patch-token cosine similarity against the reference
    view, then rejects every non-reference view below one fixed threshold.
    """
    array = _validated_patch_features(geometry_patch_features)
    if len(frame_ids) != array.shape[0]:
        raise FreeViewError("Every frame ID must have exactly one VGGT feature")
    if reference_frame_id not in frame_ids:
        raise FreeViewError("reference_frame_id is not in the collection")
    reference_index = list(frame_ids).index(reference_frame_id)
    scores = patch_cosine_scores(array, reference_index)
    views = []
    for index, frame_id in enumerate(frame_ids):
        if index == reference_index:
            decision = KEEP_DECISION
        elif scores[index] < threshold:
            decision = REJECT_DECISION
        else:
            decision = KEEP_DECISION
        views.append(
            {
                "frame_id": frame_id,
                "robust_score": scores[index],
                "decision": decision,
            }
        )
    return {
        "algorithm": "robust_vggt_fixed",
        "reference_frame_id": reference_frame_id,
        "threshold": float(threshold),
        "rejected_frame_ids": sorted(
            view["frame_id"] for view in views if view["decision"] == REJECT_DECISION
        ),
        "views": views,
    }


def patch_cosine_scores(
    patch_features: Sequence[Sequence[Sequence[float]]] | np.ndarray,
    reference_index: int,
) -> list[float]:
    """Mean patch-to-patch cosine similarity against the reference view."""
    array = _validated_patch_features(patch_features)
    _require_index(reference_index, array.shape[0])
    norms = np.linalg.norm(array, axis=2, keepdims=True)
    unit = array / norms
    reference = unit[reference_index]
    scores = []
    for index in range(array.shape[0]):
        similarity = unit[index] @ reference.T
        scores.append(round(float(similarity.mean()), SCORE_DIGITS))
    return scores


def decision_metrics(
    views: Sequence[Mapping[str, Any]], roles: Mapping[str, str]
) -> dict[str, Any]:
    """Retention and rejection rates for labelled scene/distractor roles."""
    scene_total = sum(
        1
        for frame_id, role in roles.items()
        if role == SCENE_ROLE and _known(frame_id, views)
    )
    distractor_total = sum(
        1
        for frame_id, role in roles.items()
        if role == DISTRACTOR_ROLE and _known(frame_id, views)
    )
    by_id = {str(view["frame_id"]): view for view in views}
    scene_kept = sum(
        1
        for frame_id, role in roles.items()
        if role == SCENE_ROLE
        and frame_id in by_id
        and by_id[frame_id]["decision"] == KEEP_DECISION
    )
    distractor_rejected = sum(
        1
        for frame_id, role in roles.items()
        if role == DISTRACTOR_ROLE
        and frame_id in by_id
        and by_id[frame_id]["decision"] == REJECT_DECISION
    )
    rejected_total = sum(1 for view in views if view["decision"] == REJECT_DECISION)
    scene_rejected = scene_total - scene_kept
    return {
        "scene_count": scene_total,
        "distractor_count": distractor_total,
        "scene_kept": scene_kept,
        "distractor_rejected": distractor_rejected,
        "scene_keep_rate": _rate(scene_kept, scene_total),
        "distractor_rejection_rate": _rate(distractor_rejected, distractor_total),
        "rejection_precision": _rate(distractor_rejected, rejected_total),
        "rejection_recall": _rate(distractor_rejected, distractor_total),
        "false_rejections": scene_rejected,
        "rejected_total": rejected_total,
    }


def _validated_patch_features(
    patch_features: Sequence[Sequence[Sequence[float]]] | np.ndarray,
) -> np.ndarray:
    array = np.asarray(patch_features, dtype=np.float64)
    if array.ndim != 3:
        raise FreeViewError("patch_features must have shape (views, tokens, dim)")
    if array.shape[0] == 0 or array.shape[1] == 0 or array.shape[2] == 0:
        raise FreeViewError("patch_features must not be empty")
    if not np.isfinite(array).all():
        raise FreeViewError("patch_features must contain only finite values")
    if np.any(np.linalg.norm(array, axis=2) <= 0.0):
        raise FreeViewError("VGGT produced a zero patch token")
    return array


def _non_reference(values: Sequence[float], reference_index: int) -> list[float]:
    return [
        float(value) for index, value in enumerate(values) if index != reference_index
    ]


def _require_index(index: int, count: int) -> None:
    if not isinstance(index, int) or isinstance(index, bool):
        raise FreeViewError("Reference index must be an integer")
    if index < 0 or index >= count:
        raise FreeViewError("Reference index is outside the collection")


def _known(frame_id: str, views: Sequence[Mapping[str, Any]]) -> bool:
    return any(str(view["frame_id"]) == frame_id for view in views)


def _rate(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return round(numerator / denominator, SCORE_DIGITS)
