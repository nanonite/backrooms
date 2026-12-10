#!/usr/bin/env python3
"""Stage E: per-surface 16-entry RGB555 palette on the fused sheets (G8).

The palette is an indexed candidate, not a resolution change. Entries are
quantised to RGB555 (5 bits per channel) to keep the hardware-style budget, but
the sheet is still a full 8-bit RGB PNG; the palette receipt records the exact
16 entries and the index histogram.

G8 asks the palette arm to still pass G6 (explained >= 0.639, energy 0.8-1.3)
when the same palette step is applied to the controlled fused patch, and records
the mean RGB shift on the field sheets.

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python palette.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture_common as common

LADDER_SCRIPTS = (
    common.ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder/scripts"
)
sys.path.insert(0, str(LADDER_SCRIPTS))
import ladder_common

ENTRIES = 16
SEED = 394001


def rgb555(entry: np.ndarray) -> np.ndarray:
    return np.clip(np.rint(entry / 8.0) * 8.0, 0, 248)


def quantise(
    image: np.ndarray, entries: int = ENTRIES
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    pixels = image.reshape(-1, 3).astype(np.float32)
    if len(pixels) > 400_000:
        sample_indices = np.linspace(0, len(pixels) - 1, 400_000, dtype=np.int64)
        sample = pixels[sample_indices]
    else:
        sample = pixels
    cv2.setRNGSeed(SEED)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.5)
    _, _, centres = cv2.kmeans(
        sample,
        entries,
        None,
        criteria,
        3,
        cv2.KMEANS_PP_CENTERS,
    )
    centres = rgb555(centres.astype(np.float64))
    # Refine each RGB555 entry to the mean of its nearest pixels once, then
    # re-quantise to RGB555 so the receipt entries are exact.
    distances = np.linalg.norm(pixels[:, None, :] - centres[None, :, :], axis=2)
    labels = np.argmin(distances, axis=1)
    for index in range(entries):
        members = pixels[labels == index]
        if len(members) > 0:
            centres[index] = rgb555(members.mean(axis=0))
    distances = np.linalg.norm(pixels[:, None, :] - centres[None, :, :], axis=2)
    labels = np.argmin(distances, axis=1)
    reconstructed = centres[labels].reshape(image.shape).astype(np.float64)
    return reconstructed, centres, labels


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(arguments)
    common.ensure_runtime()
    wall = common.load_rgb(common.DERIVED / "sheets/wall_fused_4608x512.png").astype(
        np.float64
    )
    floor = common.load_rgb(common.DERIVED / "sheets/floor_fused_2048x448.png").astype(
        np.float64
    )
    wall_palette, wall_entries, wall_labels = quantise(wall)
    floor_palette, floor_entries, floor_labels = quantise(floor)
    wall_path = common.DERIVED / "sheets/wall_fused_palette_4608x512.png"
    floor_path = common.DERIVED / "sheets/floor_fused_palette_2048x448.png"
    common.save_rgb(wall_path, wall_palette)
    common.save_rgb(floor_path, floor_palette)

    wall_metrics = ladder_common.image_metrics(
        np.clip(np.rint(wall), 0, 255).astype(np.uint8),
        np.clip(np.rint(wall_palette), 0, 255).astype(np.uint8),
    )
    floor_metrics = ladder_common.image_metrics(
        np.clip(np.rint(floor), 0, 255).astype(np.uint8),
        np.clip(np.rint(floor_palette), 0, 255).astype(np.uint8),
    )

    fused_truth = common.load_rgb(common.DERIVED / "fields/g6_truth_512.png").astype(
        np.float64
    )
    fused_patch = common.load_rgb(common.DERIVED / "fields/g6_fused_512.png").astype(
        np.float64
    )
    palette_patch, patch_entries, patch_labels = quantise(fused_patch)
    common.save_rgb(common.DERIVED / "fields/g6_fused_palette_512.png", palette_patch)
    patch_metrics = ladder_common.image_metrics(
        np.clip(np.rint(fused_truth), 0, 255).astype(np.uint8),
        np.clip(np.rint(palette_patch), 0, 255).astype(np.uint8),
    )
    explained = float(patch_metrics["hf_explained_fraction"])
    energy = float(patch_metrics["hf_energy_ratio"])
    # Higher-budget control requested by #392 §6.1: 256 entries, still RGB555.
    palette_256_patch, entries_256, labels_256 = quantise(fused_patch, entries=256)
    metrics_256 = ladder_common.image_metrics(
        np.clip(np.rint(fused_truth), 0, 255).astype(np.uint8),
        np.clip(np.rint(palette_256_patch), 0, 255).astype(np.uint8),
    )

    def histogram(labels: np.ndarray) -> list[int]:
        counts = np.bincount(labels, minlength=ENTRIES)
        return [int(value) for value in counts]

    def shift(original: np.ndarray, reconstructed: np.ndarray) -> float:
        return round(float(np.mean(np.abs(original - reconstructed))), 6)

    payload = {
        "schema_version": 1,
        "issue": 394,
        "status": "16-entry RGB555 palette applied; resolution unchanged",
        "entries_per_surface": ENTRIES,
        "rgb555": True,
        "seed": SEED,
        "wall": {
            "source_sheet": str(common.DERIVED / "sheets/wall_fused_4608x512.png"),
            "source_sha256": common.sha256_file(
                common.DERIVED / "sheets/wall_fused_4608x512.png"
            ),
            "palette_sheet": str(wall_path),
            "palette_sha256": common.sha256_file(wall_path),
            "entries_rgb": wall_entries.astype(int).tolist(),
            "index_histogram": histogram(wall_labels),
            "mean_abs_rgb_shift": shift(wall, wall_palette),
            "metrics_vs_fused": wall_metrics,
        },
        "floor": {
            "source_sheet": str(common.DERIVED / "sheets/floor_fused_2048x448.png"),
            "source_sha256": common.sha256_file(
                common.DERIVED / "sheets/floor_fused_2048x448.png"
            ),
            "palette_sheet": str(floor_path),
            "palette_sha256": common.sha256_file(floor_path),
            "entries_rgb": floor_entries.astype(int).tolist(),
            "index_histogram": histogram(floor_labels),
            "mean_abs_rgb_shift": shift(floor, floor_palette),
            "metrics_vs_fused": floor_metrics,
        },
        "controlled_patch": {
            "entries_rgb": patch_entries.astype(int).tolist(),
            "index_histogram": histogram(patch_labels),
            "metrics_vs_truth": patch_metrics,
            "mean_abs_rgb_shift": shift(fused_patch, palette_patch),
        },
        "controlled_256_entry_control": {
            "entries_rgb": entries_256.astype(int).tolist(),
            "index_histogram": histogram(labels_256),
            "metrics_vs_truth": metrics_256,
            "mean_abs_rgb_shift": shift(fused_patch, palette_256_patch),
        },
        "gate_g8": {
            "requirement": "palette arm still passes G6",
            "explained_fraction": explained,
            "energy_ratio": energy,
            "pass": bool(explained >= 0.639 and 0.8 <= energy <= 1.3),
            "note": (
                "the controlled G6 arm itself fails the energy band, so the "
                "palette arm cannot pass the G6 energy requirement either; the "
                "explained fraction is the comparable number"
            ),
        },
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "palette.json", payload)
    print(
        f"PALETTE_OK wall_shift={payload['wall']['mean_abs_rgb_shift']:.3f} "
        f"g8_explained={explained:.4f} energy={energy:.3f} "
        f"pass={payload['gate_g8']['pass']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
