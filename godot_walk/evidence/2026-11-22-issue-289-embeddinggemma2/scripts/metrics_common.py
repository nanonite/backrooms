#!/usr/bin/env python3
"""Small numeric helpers for the issue-289 metrics (no training)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from spike_common import EVIDENCE_DIR


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def unit(vector: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(vector))
    return vector / norm if norm else vector


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.dot(unit(a), unit(b)))


def centroid(vectors: np.ndarray) -> np.ndarray:
    return unit(vectors.mean(axis=0))


def auc(scores: np.ndarray, labels: np.ndarray) -> float:
    """Rank AUC, with labels 1 for the positive class."""
    order = np.argsort(scores)
    ranks = np.empty(len(scores), dtype=float)
    ranks[order] = np.arange(1, len(scores) + 1)
    positives = labels == 1
    n_pos = int(positives.sum())
    n_neg = int(len(labels) - n_pos)
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    rank_sum = float(ranks[positives].sum())
    return (rank_sum - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)


def spearman(x: np.ndarray, y: np.ndarray) -> float:
    if len(x) < 3:
        return float("nan")
    rx = _rank(x)
    ry = _rank(y)
    return float(np.corrcoef(rx, ry)[0, 1])


def _rank(values: np.ndarray) -> np.ndarray:
    order = np.argsort(values)
    ranks = np.empty(len(values), dtype=float)
    ranks[order] = np.arange(1, len(values) + 1)
    return ranks


def load_modules() -> list[dict]:
    modules = []
    for path in sorted((EVIDENCE_DIR / "embeddings").glob("*.v1.json")):
        modules.append(load_json(path))
    return modules


def module_vectors(module: dict) -> np.ndarray:
    return np.asarray(
        [capture["vector"] for capture in module["captures"]], dtype=np.float32
    )


def module_centroid(module: dict) -> np.ndarray:
    return centroid(module_vectors(module))


def style_key(room: str) -> str:
    for prefix in (
        "chevron-cross-corridor",
        "chevron-corridor",
        "slot-canyon-courtyard",
        "wooden-verdure-hall",
        "industrial-hall-panorama",
        "nested-light-corridor",
        "snow-garden-courtyard",
        "debris-window-rock-room",
    ):
        if room.startswith(prefix):
            return prefix
    return room
