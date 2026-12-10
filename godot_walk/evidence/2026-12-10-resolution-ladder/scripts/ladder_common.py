#!/usr/bin/env python3
"""Shared helpers for the #386 resolution-ladder research.

Everything here is measurement code: image loading, deterministic resampling,
PSNR/SSIM, a high-frequency "detail" decomposition and SHA-256 helpers.  No
model weights are used and nothing here writes into a library room or a frozen
file.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/resolution-ladder")
DERIVED = RUNTIME / "derived"

#: Linear RGB luminance weights (Rec. 709) used for every high-frequency metric.
LUMINANCE = np.array([0.2126, 0.7152, 0.0722], dtype=np.float64)

#: Gaussian sigma of the high-pass split, in output pixels.
HIGH_PASS_SIGMA = 1.0


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_array(array: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def load_rgb(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"))


def resize_rgb(array: np.ndarray, size: int, method: int = Image.LANCZOS) -> np.ndarray:
    """Resize a uint8 RGB array to ``size x size`` with the chosen PIL filter."""
    image = Image.fromarray(array, mode="RGB")
    return np.asarray(image.resize((size, size), method))


def to_uint8(array: np.ndarray) -> np.ndarray:
    return np.floor(np.clip(array, 0.0, 255.0) + 0.5).astype(np.uint8)


def luminance(rgb: np.ndarray) -> np.ndarray:
    return rgb.astype(np.float64) @ LUMINANCE


def high_pass(gray: np.ndarray) -> np.ndarray:
    blur = cv2.GaussianBlur(gray, (0, 0), HIGH_PASS_SIGMA)
    return gray - blur


def psnr(reference: np.ndarray, test: np.ndarray) -> float:
    difference = reference.astype(np.float64) - test.astype(np.float64)
    mse = float(np.mean(difference * difference))
    if mse <= 0.0:
        return float("inf")
    return round(10.0 * float(np.log10((255.0 * 255.0) / mse)), 4)


def ssim(reference: np.ndarray, test: np.ndarray) -> float:
    return round(
        float(
            structural_similarity(
                reference,
                test,
                data_range=255,
                channel_axis=2,
            )
        ),
        6,
    )


def high_frequency_metrics(reference: np.ndarray, test: np.ndarray) -> dict:
    """Compare the high-frequency content of a recovered image with the truth.

    ``hf_explained_fraction`` is the squared Pearson correlation between the two
    high-pass images: the share of the recovered high-frequency energy that is
    linearly explained by the ground truth.  ``hf_invented_fraction`` is the
    rest.  It is a conservative proxy for hallucination because a shifted but
    real texture also scores as invented.
    """
    reference_hp = high_pass(luminance(reference)).ravel()
    test_hp = high_pass(luminance(test)).ravel()
    reference_energy = float(np.mean(reference_hp * reference_hp))
    test_energy = float(np.mean(test_hp * test_hp))
    if reference_energy <= 0.0 or test_energy <= 0.0:
        correlation = 0.0
    else:
        correlation = float(np.corrcoef(reference_hp, test_hp)[0, 1])
        if not np.isfinite(correlation):
            correlation = 0.0
    explained = correlation * correlation
    return {
        "hf_energy_reference": round(reference_energy, 6),
        "hf_energy_test": round(test_energy, 6),
        "hf_energy_ratio": round(test_energy / reference_energy, 6)
        if reference_energy > 0.0
        else 0.0,
        "hf_correlation": round(correlation, 6),
        "hf_explained_fraction": round(explained, 6),
        "hf_invented_fraction": round(1.0 - explained, 6),
    }


def image_metrics(reference: np.ndarray, test: np.ndarray) -> dict:
    return {
        "psnr_db": psnr(reference, test),
        "ssim": ssim(reference, test),
        **high_frequency_metrics(reference, test),
    }


def save_jpeg(array: np.ndarray, path: Path, quality: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(array, mode="RGB").save(path, format="JPEG", quality=quality)


def save_png(array: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(array, mode="RGB").save(path, format="PNG")
