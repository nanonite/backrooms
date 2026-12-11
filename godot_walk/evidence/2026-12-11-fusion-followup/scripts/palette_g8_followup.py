#!/usr/bin/env python3
"""G8 follow-up: palette size and dither-aware quantisation (report only).

#396 measured a 16-entry RGB555 palette: 0.538 explained on the controlled
patch (bar 0.639) and a 5.68/255 mean RGB shift on the Cathedral wall. This
script asks whether a larger palette or error-diffusion dithering recovers the
high-frequency detail without moving the display colour further. It reports;
it does not claim a gate pass.

Variants:
* k-means RGB555 with 16, 32, 64 and 256 entries (#394 quantiser);
* Floyd-Steinberg error diffusion to the 16-entry palette;
* 4x4 Bayer ordered dither to the 16-entry palette.

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python palette_g8_followup.py
"""

from __future__ import annotations

import numpy as np

import fusion_match as match

FALLBACK = match.FALLBACK_SCRIPTS
import controlled_fusion
import palette

ENTRIES = (16, 32, 64, 256)
DITHER_ENTRIES = 16
BAYER_4 = (
    np.array(
        [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]],
        dtype=np.float64,
    )
    / 16.0
    - 0.5
)
FIELD_CROP = (640, 384)


def nearest(pixels: np.ndarray, entries: np.ndarray) -> np.ndarray:
    distances = np.sum((pixels[:, None, :] - entries[None, :, :]) ** 2, axis=2)
    return np.argmin(distances, axis=1)


def floyd_steinberg(image: np.ndarray, entries: np.ndarray) -> np.ndarray:
    """Error-diffuse an RGB image to a fixed palette."""
    work = np.clip(image, 0, 255).astype(np.float64).copy()
    height, width = work.shape[:2]
    output = np.zeros_like(work)
    flat_palette = entries.astype(np.float64)
    for y in range(height):
        row = work[y]
        for x in range(width):
            old = row[x]
            index = int(np.argmin(np.sum((flat_palette - old[None, :]) ** 2, axis=1)))
            new = flat_palette[index]
            output[y, x] = new
            error = old - new
            if x + 1 < width:
                row[x + 1] += error * (7.0 / 16.0)
            if y + 1 < height:
                if x > 0:
                    work[y + 1, x - 1] += error * (3.0 / 16.0)
                work[y + 1, x] += error * (5.0 / 16.0)
                if x + 1 < width:
                    work[y + 1, x + 1] += error * (1.0 / 16.0)
    return output


def ordered_dither(image: np.ndarray, entries: np.ndarray) -> np.ndarray:
    height, width = image.shape[:2]
    tile = np.tile(
        BAYER_4,
        (height // 4 + 1, width // 4 + 1),
    )[:height, :width, None]
    # Half an RGB555 step (8) is the classic ordered-dither amplitude.
    dithered = np.clip(image + tile * 8.0, 0, 255)
    pixels = dithered.reshape(-1, 3)
    labels = nearest(pixels, entries.astype(np.float64))
    return entries[labels].reshape(image.shape).astype(np.float64)


def metrics(reference: np.ndarray, test: np.ndarray) -> dict:
    return match.ladder_common.image_metrics(
        np.clip(np.rint(reference), 0, 255).astype(np.uint8),
        np.clip(np.rint(test), 0, 255).astype(np.uint8),
    )


def shift(original: np.ndarray, reconstructed: np.ndarray) -> float:
    return round(float(np.mean(np.abs(original - reconstructed))), 6)


def field_region(image: np.ndarray) -> tuple[np.ndarray, tuple[int, int]]:
    center = (image.shape[1] // 2, image.shape[0] // 2)
    half_width, half_height = FIELD_CROP[0] // 2, FIELD_CROP[1] // 2
    y0 = min(max(center[1] - half_height, 0), image.shape[0] - FIELD_CROP[1])
    x0 = min(max(center[0] - half_width, 0), image.shape[1] - FIELD_CROP[0])
    return image[y0 : y0 + FIELD_CROP[1], x0 : x0 + FIELD_CROP[0]], center


def main() -> int:
    match.ensure_runtime()
    patch, _ = controlled_fusion.load_source()
    truth, views = controlled_fusion.render_views(patch)
    fused, _ = controlled_fusion.fuse_views(views)
    fused_metrics = metrics(truth, fused)
    records = {
        "no_palette": {
            "metrics_vs_truth": fused_metrics,
            "mean_abs_rgb_shift": 0.0,
        }
    }
    patch_crops = {}
    for entries in ENTRIES:
        quantised, palette_entries, labels = palette.quantise(fused, entries=entries)
        record = {
            "metrics_vs_truth": metrics(truth, quantised),
            "mean_abs_rgb_shift": shift(fused, quantised),
            "entries_rgb": [[int(value) for value in row] for row in palette_entries],
            "histogram": [int(value) for value in np.bincount(labels)],
        }
        records[f"rgb555_{entries}"] = record
        if entries == DITHER_ENTRIES:
            fixed = palette_entries.astype(np.float64)
            fs = floyd_steinberg(fused, fixed)
            ordered = ordered_dither(fused, fixed)
            records["dither_fs_16"] = {
                "metrics_vs_truth": metrics(truth, fs),
                "mean_abs_rgb_shift": shift(fused, fs),
            }
            records["dither_ordered_16"] = {
                "metrics_vs_truth": metrics(truth, ordered),
                "mean_abs_rgb_shift": shift(fused, ordered),
            }
            patch_crops = {
                "fused": fused,
                "rgb555_16": quantised,
                "dither_fs_16": fs,
                "dither_ordered_16": ordered,
            }
    for label, image in patch_crops.items():
        match.save_crop(
            image,
            match.EVIDENCE / f"crops/g8_patch_{label}.jpg",
            size=(320, 180),
        )
    field = {}
    for surface, path in (
        ("wall", match.DERIVED / "sheets/wall_matched_3520x384.png"),
        ("floor", match.DERIVED / "sheets/floor_matched_1792x384.png"),
    ):
        if not path.exists():
            continue
        image = match.common.base.load_rgb(path).astype(np.float64)
        region, center = field_region(image)
        quantised, palette_entries, _ = palette.quantise(region, entries=DITHER_ENTRIES)
        fixed = palette_entries.astype(np.float64)
        fs = floyd_steinberg(region, fixed)
        ordered = ordered_dither(region, fixed)
        field[surface] = {
            "region_px": list(region.shape[1::-1]),
            "region_center": list(center),
            "rgb555_16": {
                "mean_abs_rgb_shift": shift(region, quantised),
                "hf": metrics(region, quantised),
            },
            "dither_fs_16": {
                "mean_abs_rgb_shift": shift(region, fs),
                "hf": metrics(region, fs),
            },
            "dither_ordered_16": {
                "mean_abs_rgb_shift": shift(region, ordered),
                "hf": metrics(region, ordered),
            },
        }
        match.save_crop(
            region,
            match.EVIDENCE / f"crops/g8_{surface}_region.jpg",
            size=(320, 180),
        )
        match.save_crop(
            fs,
            match.EVIDENCE / f"crops/g8_{surface}_region_dither.jpg",
            size=(320, 180),
        )
    best_label = max(
        (label for label in records if label != "no_palette"),
        key=lambda label: float(
            records[label]["metrics_vs_truth"]["hf_explained_fraction"]
        ),
    )
    best = records[best_label]["metrics_vs_truth"]
    payload = {
        "schema_version": 1,
        "issue": 397,
        "status": "palette size and dithering measured; report only",
        "palette": {
            "space": "RGB555",
            "seed": palette.SEED,
            "entries_tested": list(ENTRIES),
            "dither_entries": DITHER_ENTRIES,
            "dither_methods": ["floyd_steinberg", "bayer_4x4"],
        },
        "controlled_patch": {
            "no_palette": fused_metrics,
            "variants": records,
        },
        "field_crops": field,
        "display_presnap_reference_mean_rgb": [3.50, 3.62],
        "summary": {
            "best_variant": best_label,
            "best_explained": best["hf_explained_fraction"],
            "best_energy_ratio": best["hf_energy_ratio"],
            "g8_bar_explained": 0.639,
            "g8_bar_energy_ratio": [0.8, 1.3],
            "gate_g8_pass": bool(
                float(best["hf_explained_fraction"]) >= 0.639
                and 0.8 <= float(best["hf_energy_ratio"]) <= 1.3
            ),
            "note": (
                "reported, not claimed: the controlled G6 fusion itself misses the "
                "energy band, and the field shifts are measured on a 640x384 crop"
            ),
        },
        "operator_approved": False,
    }
    match.write_json(match.PROVENANCE / "palette_followup.json", payload)
    print(
        "G8_FOLLOWUP_OK "
        f"best={best_label} explained={best['hf_explained_fraction']} "
        f"energy={best['hf_energy_ratio']} "
        f"wall_shift_16={field.get('wall', {}).get('rgb555_16', {}).get('mean_abs_rgb_shift')} "
        f"pass={payload['summary']['gate_g8_pass']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
