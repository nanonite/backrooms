#!/usr/bin/env python3
"""Shared plumbing for the #400 scorer controls.

The #397 fusion metric is the squared Pearson correlation of two sigma-1.0
high-pass luminance images inside a mask (``ladder_common.high_pass``).  This
module imports that exact implementation rather than restating it, adds the
masked wrapper, and holds the paths and deterministic helpers shared by the
plane-control and geometry scripts.

Everything here is measurement code.  Full synthetic renders and derivative
textures stay under the runtime directory; the repository receives metrics,
manifests, hashes and 320 x 180 review crops only.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

EVIDENCE = Path(__file__).resolve().parents[1]
ROOT = EVIDENCE.parents[2]
PROVENANCE = EVIDENCE / "provenance"
CROPS = EVIDENCE / "crops"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/scorer-controls")
DERIVED = RUNTIME / "derived"

LADDER_SCRIPTS = ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder/scripts"
if str(LADDER_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(LADDER_SCRIPTS))
import ladder_common

POLYHAVEN = Path("/mnt/sharedOs/backrooms-track-a-runtime/resolution-ladder/polyhaven")
ROCK_TEXTURE = POLYHAVEN / "red_sandstone_wall_diff_8k.jpg"

#: The #397 wall atlas density; the plane controls sample at this density.
SOURCE_PX_PER_M = 132.342
#: Bridge focal length and the illustrative control depth, both from #397/#398.
FOCAL_PX = 920.3658
PLANE_DEPTH_M = 5.0
#: The G7 held-out frames see the wall at 0.5-1.3 m separation; sweep around it.
BASELINES_M = (0.10, 0.25, 0.50, 1.00, 1.50)
#: Displacements required by the issue, plus a sign control.
DISPLACEMENTS_M = (0.0, 0.02, 0.05, 0.10, 0.20, -0.05)
#: Deliberate null: shuffle square blocks of the real texture.
NULL_BLOCK_PX = (16, 32, 64)
NULL_SHUFFLES = 48
NULL_SEED = 400
#: Review crop size and the input texture extent used in the receipt.
CROP_PX = (320, 180)


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text())


def write_json(path: Path, payload: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ensure_runtime() -> None:
    for relative in ("planes", "textures"):
        (DERIVED / relative).mkdir(parents=True, exist_ok=True)
    CROPS.mkdir(parents=True, exist_ok=True)


def luminance(rgb: np.ndarray) -> np.ndarray:
    return rgb.astype(np.float64) @ ladder_common.LUMINANCE


def masked_hf_metrics(
    reference: np.ndarray, test: np.ndarray, mask: np.ndarray
) -> dict:
    """The #386/#397 high-pass scorer, restricted to a boolean mask."""
    reference_hp = ladder_common.high_pass(luminance(reference))[mask]
    test_hp = ladder_common.high_pass(luminance(test))[mask]
    reference_energy = float(np.mean(reference_hp * reference_hp))
    test_energy = float(np.mean(test_hp * test_hp))
    correlation = 0.0
    if reference_energy > 0.0 and test_energy > 0.0:
        correlation = float(np.corrcoef(reference_hp, test_hp)[0, 1])
        if not np.isfinite(correlation):
            correlation = 0.0
    return {
        "pixels": int(mask.sum()),
        "hf_energy_reference": round(reference_energy, 6),
        "hf_energy_test": round(test_energy, 6),
        "hf_energy_ratio": round(test_energy / reference_energy, 6)
        if reference_energy > 0.0
        else 0.0,
        "hf_correlation": round(correlation, 6),
        "hf_explained_fraction": round(correlation * correlation, 6),
        "hf_invented_fraction": round(1.0 - correlation * correlation, 6),
    }


def erode(mask: np.ndarray, radius: int = 3) -> np.ndarray:
    kernel = np.ones((2 * radius + 1, 2 * radius + 1), np.uint8)
    return cv2.erode(mask.astype(np.uint8), kernel, iterations=1).astype(bool)


def load_rgb(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"))


def load_rock_texture(px_per_m: float = SOURCE_PX_PER_M) -> tuple[np.ndarray, dict]:
    """Crop the CC0 8K sandstone still to a 132 px/m square patch."""
    full = load_rgb(ROCK_TEXTURE)
    side = round(1024 * px_per_m / SOURCE_PX_PER_M)
    side = max(128, min(side, min(full.shape[:2])))
    y0 = (full.shape[0] - side) // 2
    x0 = (full.shape[1] - side) // 2
    crop = full[y0 : y0 + side, x0 : x0 + side]
    texture = np.asarray(
        Image.fromarray(crop, mode="RGB").resize((side, side), Image.LANCZOS)
    )
    return texture.astype(np.float64), {
        "path": str(ROCK_TEXTURE),
        "sha256": sha256_file(ROCK_TEXTURE),
        "licence": "CC0 (Poly Haven)",
        "crop_px": [side, side],
        "texture_extent_m": round(side / px_per_m, 4),
    }


def save_crop(
    rgb: np.ndarray,
    path: Path,
    size: tuple[int, int] = CROP_PX,
    quality: int = 90,
    center: tuple[int, int] | None = None,
) -> None:
    height, width = rgb.shape[:2]
    crop_width = min(size[0], width)
    crop_height = min(size[1], height)
    center_x = width // 2 if center is None else center[0]
    center_y = height // 2 if center is None else center[1]
    y0 = min(max(center_y - crop_height // 2, 0), max(height - crop_height, 0))
    x0 = min(max(center_x - crop_width // 2, 0), max(width - crop_width, 0))
    crop = np.clip(np.rint(rgb[y0 : y0 + crop_height, x0 : x0 + crop_width]), 0, 255)
    cv2.imwrite(
        str(path),
        cv2.cvtColor(crop.astype(np.uint8), cv2.COLOR_RGB2BGR),
        [cv2.IMWRITE_JPEG_QUALITY, quality],
    )


def save_runtime_png(rgb: np.ndarray, name: str) -> Path:
    path = DERIVED / "planes" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(np.rint(rgb), 0, 255).astype(np.uint8), mode="RGB").save(
        path
    )
    return path


def deterministic_rng(seed: int = NULL_SEED) -> np.random.Generator:
    return np.random.default_rng(seed)


__all__ = [
    "BASELINES_M",
    "CROPS",
    "CROP_PX",
    "DERIVED",
    "DISPLACEMENTS_M",
    "EVIDENCE",
    "FOCAL_PX",
    "NULL_BLOCK_PX",
    "NULL_SEED",
    "NULL_SHUFFLES",
    "PLANE_DEPTH_M",
    "POLYHAVEN",
    "PROVENANCE",
    "ROCK_TEXTURE",
    "ROOT",
    "RUNTIME",
    "SOURCE_PX_PER_M",
    "deterministic_rng",
    "ensure_runtime",
    "erode",
    "load_rock_texture",
    "luminance",
    "masked_hf_metrics",
    "read_json",
    "save_crop",
    "save_runtime_png",
    "sha256_file",
    "write_json",
]
