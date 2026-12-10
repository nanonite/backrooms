#!/usr/bin/env python3
"""Generate the #393 sparse connected strata-cluster wall sheet.

Reads the #385 canyon-wall sheet (the base swatch arm A) and the #387 canyon wall
sheet (the grain arm B), measures B's mean absolute change against A, then grows
the sparse band-aligned clusters of ``scripts/splat_pipeline/sparse_marks.py``
and scales the mark amplitude until arm C's sheet change matches B's.

Writes NEW sheet files into this evidence directory plus one receipt.  It never
edits a library room, the catalog, a frozen file or the #387 generator.

``--check`` regenerates in memory and compares the bytes with the committed
sheets and the receipt, so a drifted config, seed or grid fails loudly.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-sparse-marks"
SHEETS = EVIDENCE / "sheets"
SPEC_PATH = EVIDENCE / "sparse_marks_spec.json"
RECEIPT_PATH = EVIDENCE / "provenance/sparse_sheets.json"
PIPELINE = ROOT / "scripts/splat_pipeline"

sys.path.insert(0, str(PIPELINE))

import numpy as np
import pixel_detail
import sparse_marks
from PIL import Image

CANYON = ROOT / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
BASE_ROOM = CANYON / "slot-canyon-loft-v2"
GRAIN_ROOM = CANYON / "slot-canyon-pixel-v1"

WALL_SHEET = "wall_section_sheet.png"
FLOOR_SHEET = "floor_sheet.png"

GRID = pixel_detail.TexelGrid(
    width=2304,
    height=512,
    u_span_m=21.1795,
    v_span_m=4.8,
)

#: Bin width for the per-height ambient-occlusion ladder read from the #385 bake.
AO_BIN_M = 0.4

PALETTE_SIZE = 16
FRAMEBUFFER_LEVELS = 32

#: The sensitivity arm: the same marks at half of B's mean absolute change.
HALF_BUDGET_FRACTION = 0.5


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_array(array: np.ndarray) -> str:
    return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()


def load_image(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"))


def ao_ladder(bake_path: Path, v_span_m: float) -> list[tuple[float, float]]:
    """Mean AO per height bin for wall-ish vertices of the #385 bake."""
    bake = json.loads(bake_path.read_text())
    vertices = [
        entry
        for entry in bake["vertices"]
        if abs(float(entry["normal_y"])) < 0.5 and float(entry["height_m"]) >= 0.0
    ]
    if not vertices:
        return []
    bins = round(v_span_m / AO_BIN_M)
    profile: list[tuple[float, float]] = []
    for index in range(bins):
        low = index * AO_BIN_M
        high = low + AO_BIN_M
        sample = [
            float(entry["ao"])
            for entry in vertices
            if low <= float(entry["height_m"]) < high
        ]
        if sample:
            profile.append(
                (round(low + AO_BIN_M / 2.0, 3), round(sum(sample) / len(sample), 4))
            )
    return profile


def png_bytes(image: np.ndarray) -> bytes:
    from io import BytesIO

    buffer = BytesIO()
    Image.fromarray(image, mode="RGB").save(
        buffer, format="PNG", optimize=False, compress_level=6
    )
    return buffer.getvalue()


def build() -> dict:
    base_path = BASE_ROOM / "textures" / WALL_SHEET
    grain_path = GRAIN_ROOM / "textures" / WALL_SHEET
    floor_path = GRAIN_ROOM / "textures" / FLOOR_SHEET
    base = load_image(base_path)
    grain = load_image(grain_path)
    budget = float(np.abs(grain.astype(np.float64) - base.astype(np.float64)).mean())

    spec = json.loads(SPEC_PATH.read_text())
    sparse_marks.validate_spec(spec)
    profile = ao_ladder(BASE_ROOM / "ao_bake.json", GRID.v_span_m)
    config = sparse_marks.CANON_WALL_MARKS
    result, history = sparse_marks.match_detail_budget(
        base, GRID, config, budget, ao_profile=profile
    )
    composite = sparse_marks.composite_sheet(base, result)
    sparse_image = sparse_marks.to_uint8(composite)

    # A second arm at half of B's mean absolute change: the contrast dial the
    # report recommends if the matched arm reads as too harsh in the frames.
    half_result, half_history = sparse_marks.match_detail_budget(
        base, GRID, config, budget * HALF_BUDGET_FRACTION, ao_profile=profile
    )
    half_composite = sparse_marks.composite_sheet(base, half_result)
    half_image = sparse_marks.to_uint8(half_composite)

    palette_image, palette_receipt = sparse_marks.apply_surface_palette(
        composite, PALETTE_SIZE, config.seed
    )
    palette_image = sparse_marks.to_uint8(palette_image)
    framebuffer_image, framebuffer_receipt = sparse_marks.apply_framebuffer_555(
        composite, True, config.pixel_block
    )
    framebuffer_image = sparse_marks.to_uint8(framebuffer_image)

    sheets = {
        "wall_section_sheet.png": sparse_image,
        "wall_section_sheet_half.png": half_image,
        "wall_section_sheet_palette16.png": palette_image,
        "wall_section_sheet_rgb555.png": framebuffer_image,
    }
    arms = {
        "wall_section_sheet.png": {
            "arm": "C",
            "label": "sparse marks at the #387 mean absolute detail budget",
            "detail_budget": {
                "target_mean_abs_rgb_diff_255": round(budget, 3),
                "matched_mean_abs_rgb_diff_255": round(
                    float(result.stats["mean_abs_rgb_diff_255"]), 3
                ),
                "match_fraction": round(
                    float(result.stats["mean_abs_rgb_diff_255"]) / budget, 5
                ),
                "history": history,
            },
            "config": result.config.as_dict(),
            "density": sparse_marks.cluster_density(result.config, GRID),
            "stats": result.stats,
        },
        "wall_section_sheet_half.png": {
            "arm": "C-half",
            "label": "sparse marks at half of the #387 mean absolute detail budget",
            "detail_budget": {
                "target_mean_abs_rgb_diff_255": round(budget * HALF_BUDGET_FRACTION, 3),
                "matched_mean_abs_rgb_diff_255": round(
                    float(half_result.stats["mean_abs_rgb_diff_255"]), 3
                ),
                "match_fraction": round(
                    float(half_result.stats["mean_abs_rgb_diff_255"])
                    / (budget * HALF_BUDGET_FRACTION),
                    5,
                ),
                "history": half_history,
            },
            "config": half_result.config.as_dict(),
            "density": sparse_marks.cluster_density(half_result.config, GRID),
            "stats": half_result.stats,
        },
    }
    sheet_records = {}
    for name, image in sheets.items():
        record = {
            "path": str((SHEETS / name).relative_to(ROOT)),
            "sha256": hashlib.sha256(png_bytes(image)).hexdigest(),
            "pixel_sha256": sha256_array(image),
            "darkest_channel_255": int(image.min()),
            "mean_abs_rgb_diff_255": round(
                float(
                    np.abs(image.astype(np.float64) - base.astype(np.float64)).mean()
                ),
                3,
            ),
            "near_black_pixels": int((image.max(axis=2) < 24).sum()),
        }
        if name in arms:
            record.update(arms[name])
        sheet_records[name] = record

    receipt = {
        "schema_version": 1,
        "issue": 393,
        "candidate": "sparse connected band-aligned strata clusters",
        "base_room": str(BASE_ROOM.relative_to(ROOT)),
        "grain_arm_room": str(GRAIN_ROOM.relative_to(ROOT)),
        "base_sheet": {
            "path": str(base_path.relative_to(ROOT)),
            "sha256": sha256_file(base_path),
            "near_black_pixels": int((base.max(axis=2) < 24).sum()),
            "darkest_channel_255": int(base.min()),
        },
        "grain_sheet": {
            "path": str(grain_path.relative_to(ROOT)),
            "sha256": sha256_file(grain_path),
            "near_black_pixels": int((grain.max(axis=2) < 24).sum()),
            "darkest_channel_255": int(grain.min()),
        },
        "floor_sheet": {
            "path": str(floor_path.relative_to(ROOT)),
            "sha256": sha256_file(floor_path),
            "role": "arm B's floor, copied unchanged so B -> C isolates the wall",
        },
        "compositor": {
            "pixel_size": pixel_detail.COMPOSITOR_PIXEL_SIZE,
            "color_levels": pixel_detail.COMPOSITOR_COLOR_LEVELS,
        },
        "grid": GRID.as_dict(),
        "ao_profile": [list(entry) for entry in profile],
        "half_budget_fraction": HALF_BUDGET_FRACTION,
        "detail_budget": {
            "target_mean_abs_rgb_diff_255": round(budget, 3),
            "matched_mean_abs_rgb_diff_255": round(
                float(result.stats["mean_abs_rgb_diff_255"]), 3
            ),
            "match_fraction": round(
                float(result.stats["mean_abs_rgb_diff_255"]) / budget, 5
            ),
            "history": history,
        },
        "config": result.config.as_dict(),
        "density": sparse_marks.cluster_density(result.config, GRID),
        "stats": result.stats,
        "clusters": [cluster.as_dict() for cluster in result.clusters],
        "sheets": sheet_records,
        "toggles": {
            "per_surface_palette_16": palette_receipt,
            "framebuffer_rgb555": framebuffer_receipt,
        },
        "no_new_source_frames": True,
        "no_model_run": True,
        "no_frozen_file_edited": True,
        "operator_approved": False,
    }
    return {"receipt": receipt, "sheets": sheets}


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="compare against committed bytes"
    )
    parser.add_argument(
        "--emit-spec", action="store_true", help="write the config spec document"
    )
    options = parser.parse_args(arguments)

    if options.emit_spec:
        SPEC_PATH.parent.mkdir(parents=True, exist_ok=True)
        SPEC_PATH.write_text(
            json.dumps(sparse_marks.spec_document(), indent=2, sort_keys=True) + "\n"
        )
        print(f"WROTE {SPEC_PATH.relative_to(ROOT)}")
        return 0

    built = build()
    if options.check:
        problems = []
        for name, image in built["sheets"].items():
            target = SHEETS / name
            if not target.exists():
                problems.append(f"missing {target.relative_to(ROOT)}")
            elif target.read_bytes() != png_bytes(image):
                problems.append(f"DRIFT {target.relative_to(ROOT)}")
            else:
                print(f"MATCH {name}: {built['receipt']['sheets'][name]['sha256']}")
        payload = json.dumps(built["receipt"], indent=2, sort_keys=True) + "\n"
        if not RECEIPT_PATH.exists():
            problems.append("missing receipt")
        elif RECEIPT_PATH.read_text() != payload:
            problems.append(f"DRIFT {RECEIPT_PATH.relative_to(ROOT)}")
        else:
            print(f"MATCH {RECEIPT_PATH.relative_to(ROOT)}")
        if problems:
            for problem in problems:
                print(problem)
            return 1
        return 0

    SHEETS.mkdir(parents=True, exist_ok=True)
    for name, image in built["sheets"].items():
        target = SHEETS / name
        target.write_bytes(png_bytes(image))
        print(f"WROTE {target.relative_to(ROOT)}")
    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_PATH.write_text(
        json.dumps(built["receipt"], indent=2, sort_keys=True) + "\n"
    )
    print(f"WROTE {RECEIPT_PATH.relative_to(ROOT)}")
    stats = built["receipt"]["stats"]
    print(
        "  amplitude {:.3f}; mean abs diff {:.2f}/255 (grain {:.2f}); "
        "clusters {}; coverage {:.2%}".format(
            stats["amplitude"],
            stats["mean_abs_rgb_diff_255"],
            built["receipt"]["detail_budget"]["target_mean_abs_rgb_diff_255"],
            stats["cluster_count"],
            stats["detail_nonzero_fraction"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
