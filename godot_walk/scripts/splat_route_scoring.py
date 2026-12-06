"""Scoring and route records for the dual-route splat stage (#351).

The dual-route stage runs VGGT and COLMAP on the *same* frame set and trains the
same short Splatfacto budget from every route that clears the registration guard.
This module holds the parts that must not depend on a GPU:

* the frame plan and the ``train_*/evalnear_*/evalfar_*`` file names that make
  nerfstudio's ``--eval-mode filename`` split deterministic;
* registration-fraction and route-selection rules from #348;
* near/far held-out scoring from the ``GT|prediction`` montages ``ns-eval``
  writes, using the same 11x11 Gaussian SSIM as ``pytorch_msssim``;
* assembly of the ``route.json`` record.

Keeping the scoring here means the stage can re-score an existing runtime run
without touching CUDA.
"""

from __future__ import annotations

import hashlib
import json
import math
import statistics
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from scipy.signal import convolve2d

TRAIN_GROUP = "train"
NEAR_GROUP = "near"
FAR_GROUP = "far"
HELDOUT_GROUPS = (NEAR_GROUP, FAR_GROUP)
FRAME_GROUPS = (TRAIN_GROUP, NEAR_GROUP, FAR_GROUP)

#: #348's registration guard: a COLMAP model below this fraction is not trained.
DEFAULT_MIN_COVERAGE = 0.8

#: Below this aggregate PSNR a trained route is not evidence of a usable splat.
INCONCLUSIVE_PSNR = 18.0

#: pytorch_msssim's default SSIM window (11x11 Gaussian, sigma 1.5, valid pad).
SSIM_WINDOW = 11
SSIM_SIGMA = 1.5
SSIM_C1 = 0.01**2
SSIM_C2 = 0.03**2

_GROUP_PREFIX = {TRAIN_GROUP: "train", NEAR_GROUP: "evalnear", FAR_GROUP: "evalfar"}


class RouteScoringError(ValueError):
    """The frame plan, metrics or route record is inconsistent."""


@dataclass(frozen=True)
class FrameSpec:
    """One extracted source frame and the split slot it fills."""

    source_index: int
    group: str
    order: int

    def __post_init__(self) -> None:
        if self.group not in FRAME_GROUPS:
            raise RouteScoringError(f"unknown frame group: {self.group}")
        if self.source_index < 0:
            raise RouteScoringError("source index must be zero-based and non-negative")
        if self.order < 0:
            raise RouteScoringError("order must be non-negative")

    @property
    def filename(self) -> str:
        prefix = _GROUP_PREFIX[self.group]
        return f"{prefix}_{self.order:02d}_idx{self.source_index:04d}.png"

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_index": self.source_index,
            "group": self.group,
            "order": self.order,
            "filename": self.filename,
        }


def plan_frames(
    train_indices: Sequence[int],
    near_indices: Sequence[int],
    far_indices: Sequence[int],
) -> tuple[FrameSpec, ...]:
    """Build the deterministic frame plan for both routes.

    Every group keeps source order. Near and far are both required because the
    stage scores both, and a split where one is empty would hide the failure mode
    that matters at the Godot end.
    """
    groups = (
        (TRAIN_GROUP, train_indices),
        (NEAR_GROUP, near_indices),
        (FAR_GROUP, far_indices),
    )
    for name, indices in groups:
        if not indices:
            raise RouteScoringError(f"{name} group must not be empty")
        if any(not isinstance(index, int) for index in indices):
            raise RouteScoringError(f"{name} indices must be integers")
    all_indices = [index for _, indices in groups for index in indices]
    if len(set(all_indices)) != len(all_indices):
        raise RouteScoringError("frame indices must be unique across train/near/far")
    specs: list[FrameSpec] = []
    for name, indices in groups:
        for order, index in enumerate(sorted(indices)):
            specs.append(FrameSpec(index, name, order))
    return tuple(specs)


def frame_set_sha256(frames: Iterable[FrameSpec]) -> str:
    """Stable hash of the frame plan, independent of wall-clock ordering."""
    payload = [
        spec.to_dict() for spec in sorted(frames, key=lambda item: item.filename)
    ]
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def registration_fraction(registered: int, extracted: int) -> float:
    """Registered frames as a fraction of the frames the routes were given."""
    if extracted <= 0:
        raise RouteScoringError("extracted frame count must be positive")
    if registered < 0 or registered > extracted:
        raise RouteScoringError("registered frame count is outside the frame set")
    return registered / extracted


def preferred_route(
    routes: Sequence[dict[str, Any]], min_coverage: float = DEFAULT_MIN_COVERAGE
) -> str:
    """#348's guard: sequential, then exhaustive, then VGGT."""
    by_name = {str(route.get("route")): route for route in routes}
    for candidate in ("colmap_sequential", "colmap_exhaustive"):
        route = by_name.get(candidate)
        if (
            route is not None
            and float(route.get("registration_fraction", 0.0)) >= min_coverage
        ):
            return candidate
    return "vggt"


def _mean_std(values: Sequence[float]) -> tuple[float, float]:
    if not values:
        raise RouteScoringError("cannot summarise an empty metric list")
    mean = statistics.fmean(values)
    std = statistics.pstdev(values) if len(values) > 1 else 0.0
    return mean, std


@dataclass(frozen=True)
class ViewScore:
    """Held-out PSNR/SSIM for one rendered eval view."""

    frame: str
    group: str
    psnr: float
    ssim: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "frame": self.frame,
            "group": self.group,
            "psnr": round(self.psnr, 4),
            "ssim": round(self.ssim, 4),
        }


def group_summary(scores: Sequence[ViewScore]) -> dict[str, Any]:
    """Aggregate plus near/far PSNR and SSIM, with population std like #348."""
    if not scores:
        raise RouteScoringError("at least one view score is required")
    result: dict[str, Any] = {"frames": len(scores)}
    psnr, psnr_std = _mean_std([score.psnr for score in scores])
    ssim, ssim_std = _mean_std([score.ssim for score in scores])
    result["psnr"] = round(psnr, 4)
    result["psnr_std"] = round(psnr_std, 4)
    result["ssim"] = round(ssim, 4)
    result["ssim_std"] = round(ssim_std, 4)
    for group in HELDOUT_GROUPS:
        members = [score for score in scores if score.group == group]
        if not members:
            raise RouteScoringError(f"missing {group} held-out scores")
        group_psnr, group_psnr_std = _mean_std([score.psnr for score in members])
        group_ssim, group_ssim_std = _mean_std([score.ssim for score in members])
        result[group] = {
            "frames": len(members),
            "psnr": round(group_psnr, 4),
            "psnr_std": round(group_psnr_std, 4),
            "ssim": round(group_ssim, 4),
            "ssim_std": round(group_ssim_std, 4),
        }
    return result


def summarize_views(scores: Sequence[ViewScore]) -> dict[str, Any]:
    """The ``metrics.json``-shaped near/far block for one trained route."""
    aggregate = group_summary(scores)
    return {
        "aggregate": {
            "frames": aggregate["frames"],
            "psnr": aggregate["psnr"],
            "ssim": aggregate["ssim"],
        },
        "groups": {
            NEAR_GROUP: aggregate[NEAR_GROUP],
            FAR_GROUP: aggregate[FAR_GROUP],
        },
        "per_frame": [score.to_dict() for score in scores],
    }


def _gaussian_window() -> np.ndarray:
    coordinates = np.arange(SSIM_WINDOW, dtype=np.float64) - SSIM_WINDOW // 2
    kernel = np.exp(-(coordinates**2) / (2.0 * SSIM_SIGMA**2))
    kernel /= kernel.sum()
    return np.outer(kernel, kernel)


_WINDOW = _gaussian_window()


def psnr(truth: np.ndarray, prediction: np.ndarray) -> float:
    """PSNR in dB for uint8 RGB arrays, matching ns-eval's RGB convention."""
    if truth.shape != prediction.shape:
        raise RouteScoringError(
            f"image shapes differ: {truth.shape} vs {prediction.shape}"
        )
    difference = truth.astype(np.float64) - prediction.astype(np.float64)
    mse = float(np.mean(difference**2)) / (255.0**2)
    if mse == 0.0:
        return 99.0
    return float(10.0 * math.log10(1.0 / mse))


def ssim(truth: np.ndarray, prediction: np.ndarray) -> float:
    """Mean SSIM matching ``pytorch_msssim``'s default window and constants."""
    if truth.shape != prediction.shape:
        raise RouteScoringError(
            f"image shapes differ: {truth.shape} vs {prediction.shape}"
        )
    left = truth.astype(np.float64) / 255.0
    right = prediction.astype(np.float64) / 255.0
    channels = 1 if left.ndim == 2 else left.shape[2]
    if channels == 1:
        left = left[..., None]
        right = right[..., None]
    values: list[float] = []
    for channel in range(channels):
        first = left[..., channel]
        second = right[..., channel]
        mu_first = convolve2d(first, _WINDOW, mode="valid")
        mu_second = convolve2d(second, _WINDOW, mode="valid")
        var_first = convolve2d(first * first, _WINDOW, mode="valid") - mu_first**2
        var_second = convolve2d(second * second, _WINDOW, mode="valid") - mu_second**2
        covariance = (
            convolve2d(first * second, _WINDOW, mode="valid") - mu_first * mu_second
        )
        numerator = (2.0 * mu_first * mu_second + SSIM_C1) * (
            2.0 * covariance + SSIM_C2
        )
        denominator = (mu_first**2 + mu_second**2 + SSIM_C1) * (
            var_first + var_second + SSIM_C2
        )
        values.append(float(np.mean(numerator / denominator)))
    return float(np.mean(values))


def split_montage(image: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Split ``[GT | prediction]`` along the width axis."""
    if image.ndim != 3 or image.shape[2] != 3:
        raise RouteScoringError(f"montage must be HxWx3, got {image.shape}")
    width = image.shape[1]
    if width < 2 or width % 2 != 0:
        raise RouteScoringError(f"montage width must be even, got {width}")
    half = width // 2
    return image[:, :half], image[:, half:]


def _read_rgb(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"))


def _resize_to(image: np.ndarray, height: int, width: int) -> np.ndarray:
    if image.shape[:2] == (height, width):
        return image
    resized = Image.fromarray(image).resize((width, height), Image.BILINEAR)
    return np.asarray(resized.convert("RGB"))


def _nearest_eval_frame(
    truth: np.ndarray, candidates: Sequence[tuple[str, np.ndarray]]
) -> str:
    if not candidates:
        raise RouteScoringError("no eval frames are available to match a montage")
    height, width = truth.shape[:2]
    best_name = ""
    best_error = math.inf
    for name, candidate in candidates:
        comparison = _resize_to(candidate, height, width).astype(np.float64)
        error = float(np.mean((comparison - truth.astype(np.float64)) ** 2))
        if error < best_error:
            best_error = error
            best_name = name
    return best_name


def _group_from_name(name: str) -> str:
    if name.startswith("evalnear"):
        return NEAR_GROUP
    if name.startswith("evalfar"):
        return FAR_GROUP
    raise RouteScoringError(f"eval frame name has no near/far group: {name}")


def eval_frame_paths(images_dir: Path) -> list[Path]:
    """Held-out images in a staged dataset, sorted by name."""
    if not images_dir.is_dir():
        raise RouteScoringError(f"dataset images directory not found: {images_dir}")
    paths = sorted(
        path
        for path in images_dir.iterdir()
        if path.is_file()
        and path.name.startswith("eval")
        and path.suffix.lower() in {".png", ".jpg", ".jpeg"}
    )
    if not paths:
        raise RouteScoringError(f"no eval frames in {images_dir}")
    return paths


def score_montages(renders_dir: Path, images_dir: Path) -> list[ViewScore]:
    """Score every ``eval_img_*.png`` montage against the staged eval frames.

    The montage left half is the ground truth and the right half is the
    prediction, exactly as ``Splatfacto.get_image_metrics_and_images`` writes it.
    The matching frame is recovered by nearest image, so the result does not
    depend on the dataloader's image order.
    """
    montages = sorted(renders_dir.glob("eval_img_*.png"))
    if not montages:
        raise RouteScoringError(f"no eval montages in {renders_dir}")
    candidates = [(path.name, _read_rgb(path)) for path in eval_frame_paths(images_dir)]
    scores: list[ViewScore] = []
    for montage in montages:
        truth, prediction = split_montage(_read_rgb(montage))
        frame = _nearest_eval_frame(truth, candidates)
        scores.append(
            ViewScore(
                frame=frame,
                group=_group_from_name(frame),
                psnr=psnr(truth, prediction),
                ssim=ssim(truth, prediction),
            )
        )
    return scores


def compare_routes(
    routes: Sequence[dict[str, Any]],
    min_coverage: float = DEFAULT_MIN_COVERAGE,
    inconclusive_psnr: float = INCONCLUSIVE_PSNR,
) -> dict[str, Any]:
    """Record which route the registration guard prefers and which scores best."""
    trained = [
        route
        for route in routes
        if route.get("status") == "trained" and route.get("eval") is not None
    ]
    comparison: dict[str, Any] = {
        "guard_preferred_route": preferred_route(routes, min_coverage),
        "best_by_aggregate_psnr": None,
        "best_by_far_psnr": None,
        "inconclusive": not trained,
    }
    if not trained:
        comparison["reason"] = "no route reached a trained, scored state"
        return comparison

    def aggregate(route: dict[str, Any]) -> float:
        return float(route["eval"]["aggregate"]["psnr"])

    def far(route: dict[str, Any]) -> float:
        return float(route["eval"]["groups"][FAR_GROUP]["psnr"])

    best_aggregate = max(trained, key=aggregate)
    best_far = max(trained, key=far)
    comparison["best_by_aggregate_psnr"] = best_aggregate.get("route")
    comparison["best_by_far_psnr"] = best_far.get("route")
    if aggregate(best_aggregate) < inconclusive_psnr:
        comparison["inconclusive"] = True
        comparison["reason"] = (
            f"best aggregate PSNR {aggregate(best_aggregate):.2f} dB is below "
            f"{inconclusive_psnr:.1f} dB"
        )
    return comparison


def build_route_record(
    *,
    source_id: str,
    source_path: str,
    source_sha256: str,
    source_manifest_sha256: str,
    extraction_manifest_sha256: str,
    run_id: str,
    frames: Sequence[FrameSpec],
    guard: dict[str, Any],
    routes: Sequence[dict[str, Any]],
    min_coverage: float = DEFAULT_MIN_COVERAGE,
    created_at_utc: str,
) -> dict[str, Any]:
    """Assemble the small, source-scoped record the next stages consume."""
    if not frames:
        raise RouteScoringError("route record needs a frame plan")
    return {
        "schema_version": 1,
        "task": "#351",
        "run_id": run_id,
        "created_at_utc": created_at_utc,
        "source": {
            "source_id": source_id,
            "source_path": source_path,
            "source_sha256": source_sha256,
            "source_manifest_sha256": source_manifest_sha256,
            "extraction_manifest_sha256": extraction_manifest_sha256,
        },
        "frame_set": {
            "count": len(frames),
            "frame_set_sha256": frame_set_sha256(frames),
            "frames": [spec.to_dict() for spec in frames],
        },
        "guard": guard,
        "min_coverage": min_coverage,
        "routes": list(routes),
        "comparison": compare_routes(routes, min_coverage),
    }
