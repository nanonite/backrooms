"""Section cut detection and per-section aggregation for #417.

Cuts are detected from frame-to-frame appearance change (mean luma difference
plus OKLab mean shift).  The tool never edits captured frames; sections are
labelled from 0 in time order so reports can cite section ids.
"""

from __future__ import annotations

import statistics
from typing import Any

import numpy as np
from aesthetic_oklab import weighted_kmeans_oklab

CUT_ABSOLUTE_SCORE = 0.035
CUT_MAD_FACTOR = 5.0
CUT_MEDIAN_FACTOR = 2.5
OKLAB_DELTA_WEIGHT = 0.5


def _oklab_delta(current: dict, previous: dict) -> float:
    a = np.asarray(current.get("oklab_mean", [0.0, 0.0, 0.0]))
    b = np.asarray(previous.get("oklab_mean", [0.0, 0.0, 0.0]))
    return float(np.linalg.norm(a - b))


def cut_scores(frames: list[dict]) -> list[float]:
    scores = [0.0]
    for index in range(1, len(frames)):
        score = float(frames[index].get("frame_diff", 0.0)) + (
            OKLAB_DELTA_WEIGHT * _oklab_delta(frames[index], frames[index - 1])
        )
        scores.append(score)
    return scores


def detect_boundaries(
    frames: list[dict],
    fps: float,
    min_section_seconds: float = 3.0,
    explicit_seconds: list[float] | None = None,
) -> list[int]:
    """Return frame indices where sections start, always including 0 and len."""
    count = len(frames)
    if count == 0:
        return []
    if explicit_seconds:
        indices = {0, count}
        for value in explicit_seconds:
            index = round(value * fps)
            if 0 < index < count:
                indices.add(index)
        return sorted(indices)
    if count < 3 or fps <= 0:
        return [0, count]
    scores = np.asarray(cut_scores(frames), dtype=np.float64)
    median = float(np.median(scores))
    mad = float(1.4826 * np.median(np.abs(scores - median)))
    threshold = max(
        CUT_ABSOLUTE_SCORE,
        median * CUT_MEDIAN_FACTOR,
        median + CUT_MAD_FACTOR * max(mad, 1e-4),
    )
    candidates = [
        index
        for index in range(1, count)
        if scores[index] >= threshold
    ]
    min_gap = max(1, round(min_section_seconds * fps))
    selected: list[int] = []
    for index in sorted(candidates, key=lambda i: -scores[i]):
        if index < min_gap or (count - index) < min_gap:
            continue
        if all(abs(index - chosen) >= min_gap for chosen in selected):
            selected.append(index)
    return [0, *sorted(selected), count]


def _mean(frame_list: list[dict], key: str) -> float | None:
    values = [float(frame[key]) for frame in frame_list if frame.get(key) is not None]
    if not values:
        return None
    return round(float(np.mean(values)), 5)


def _median(frame_list: list[dict], key: str) -> float | None:
    values = [float(frame[key]) for frame in frame_list if frame.get(key) is not None]
    if not values:
        return None
    return round(float(np.median(values)), 5)


def _mean_percentiles(frame_list: list[dict]) -> dict[str, float]:
    keys = ("p05", "p25", "p50", "p75", "p95")
    result = {}
    for key in keys:
        values = [
            float(frame["luminance_percentiles"][key])
            for frame in frame_list
            if "luminance_percentiles" in frame
        ]
        result[key] = round(float(np.mean(values)), 5) if values else 0.0
    return result


def _pooled_palette(frame_list: list[dict], k: int = 10) -> dict:
    points: list[list[float]] = []
    weights: list[float] = []
    for frame in frame_list:
        for swatch in frame.get("palette", {}).get("swatches", []):
            points.append(swatch["oklab"])
            weights.append(float(swatch["weight"]))
    if not points:
        return {"k": 0, "swatches": [], "iterations": 0}
    return weighted_kmeans_oklab(
        np.asarray(points), np.asarray(weights), k=k, seed=417
    )


def _section_hue(frame_list: list[dict]) -> float | None:
    hues = [
        float(frame["dominant_hue_degrees"])
        for frame in frame_list
        if frame.get("dominant_hue_degrees") is not None
    ]
    chroma = [
        float(frame.get("oklab_chroma_mean", 0.0))
        for frame in frame_list
        if frame.get("dominant_hue_degrees") is not None
    ]
    if not hues:
        return None
    radians = np.radians(hues)
    x = float(np.sum(np.cos(radians) * chroma))
    y = float(np.sum(np.sin(radians) * chroma))
    if abs(x) < 1e-12 and abs(y) < 1e-12:
        return None
    return round(float(np.degrees(np.arctan2(y, x)) % 360.0), 3)


def aggregate_sections(
    frames: list[dict], boundaries: list[int], fps: float
) -> list[dict[str, Any]]:
    sections: list[dict[str, Any]] = []
    previous_hue: float | None = None
    for index in range(len(boundaries) - 1):
        start, end = boundaries[index], boundaries[index + 1]
        if end <= start:
            continue
        subset = frames[start:end]
        hue = _section_hue(subset)
        hue_shift = None
        if hue is not None and previous_hue is not None:
            hue_shift = round(((hue - previous_hue + 180.0) % 360.0) - 180.0, 3)
        ccts = [
            frame["cct"]["cct_kelvin"]
            for frame in subset
            if frame.get("cct", {}).get("cct_kelvin") is not None
        ]
        sections.append(
            {
                "section_id": f"s{index}",
                "start_frame": start,
                "end_frame": end,
                "start_seconds": round(start / fps, 3),
                "end_seconds": round(end / fps, 3),
                "frame_count": len(subset),
                "palette": _pooled_palette(subset),
                "mean_luma": _mean(subset, "mean_luma"),
                "mean_linear_luminance": _mean(subset, "mean_linear_luminance"),
                "luminance_percentiles": _mean_percentiles(subset),
                "black_fraction": _mean(subset, "black_fraction"),
                "saturation_mean": _mean(subset, "saturation_mean"),
                "oklab_chroma_mean": _mean(subset, "oklab_chroma_mean"),
                "contrast_std": _mean(subset, "contrast_std"),
                "contrast_p95_p5": _mean(subset, "contrast_p95_p5"),
                "cct_kelvin_median": round(float(statistics.median(ccts)), 1) if ccts else None,
                "warm_cool_index": _mean(subset, "warm_cool_index"),
                "vignette_index": _mean(subset, "vignette_index"),
                "outer_to_center_ratio": _mean(subset, "outer_to_center_ratio"),
                "grain_sigma": _mean(subset, "grain_sigma"),
                "bloom_halo": _mean(subset, "bloom_halo"),
                "bright_fraction": _mean(subset, "bright_fraction"),
                "frame_diff_mean": _mean(subset, "frame_diff"),
                "dominant_hue_degrees": hue,
                "dominant_hue_shift_degrees": hue_shift,
            }
        )
        previous_hue = hue if hue is not None else previous_hue
    return sections
