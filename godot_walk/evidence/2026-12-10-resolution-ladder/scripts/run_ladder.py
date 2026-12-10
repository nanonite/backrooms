#!/usr/bin/env python3
"""Build the #386 resolution ladder and measure every recovery arm.

For each CC0 8K still (a close-range texture ceiling) the script:

1. renders a ground-truth 512x512 patch covering a declared 4.8 m square;
2. degrades the same patch to 2160, 1080, 720, 480 and the pipeline-equivalent
   effective height (204 px for sandstone, 98 px for concrete), re-encoding each
   rung as JPEG quality 85 to include delivery compression;
3. recovers each rung to 512x512 with nearest, bicubic, Lanczos, sharpened
   Lanczos and the #387 seeded procedural detail layer;
4. runs a masked-occlusion inpainting experiment at the 720 and pipeline-
   equivalent rungs (Telea, Navier-Stokes, Telea plus procedural fill);
5. writes PSNR, SSIM and high-frequency recovered/invented metrics.

All derived sheets live in the runtime directory
``/mnt/sharedOs/backrooms-track-a-runtime/resolution-ladder/derived`` and only
the metrics plus small contact sheets are committed.  No model weights are
downloaded and no room, catalog or frozen file is touched.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder"
PIPELINE = ROOT / "scripts/splat_pipeline"
PIXEL_SPEC = (
    ROOT / "godot_walk/evidence/2026-12-09-pixel-art-detail/pixel_detail_spec.json"
)
SPEC_PATH = EVIDENCE / "ladder_spec.json"
METRICS_PATH = EVIDENCE / "provenance/ladder_metrics.json"

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(PIPELINE))

import ladder_common as common
import pixel_detail

Image.MAX_IMAGE_PIXELS = 200_000_000

RESAMPLE = {
    "nearest": Image.NEAREST,
    "bicubic": Image.BICUBIC,
    "lanczos": Image.LANCZOS,
}


def load_spec() -> dict:
    return json.loads(SPEC_PATH.read_text())


def material_source(material: dict) -> Path:
    return common.RUNTIME / material["path"]


def build_rung(
    source: np.ndarray, rung_px: int, quality: int, target: Path
) -> np.ndarray:
    """Downscale the 8K source to a rung, JPEG-encode it, and decode it again."""
    rung = common.resize_rgb(source, rung_px, Image.LANCZOS)
    common.save_jpeg(rung, target, quality)
    return common.load_rgb(target)


def recover(
    rung: np.ndarray,
    arm: str,
    output_px: int,
    recipes: dict,
    procedural: dict,
    material: dict,
) -> np.ndarray:
    if arm in RESAMPLE:
        return common.resize_rgb(rung, output_px, RESAMPLE[arm])
    lanczos = common.resize_rgb(rung, output_px, Image.LANCZOS)
    if arm == "lanczos_sharp":
        image = Image.fromarray(lanczos, mode="RGB")
        sharpened = ImageFilter.UnsharpMask(radius=1.2, percent=80, threshold=2)
        return np.asarray(image.filter(sharpened))
    if arm == "procedural":
        grid = pixel_detail.TexelGrid(
            width=output_px,
            height=output_px,
            u_span_m=procedural["patch_m"],
            v_span_m=procedural["patch_m"],
        )
        generated = pixel_detail.generate(
            lanczos,
            recipes[material["recipe"]],
            grid,
            seed=int(procedural["seeds"][material["key"]]),
        )
        return generated.image
    raise ValueError(f"unknown recovery arm {arm}")


def normalized_mask(shape: tuple[int, int], box: list[float]) -> np.ndarray:
    height, width = shape
    x0, y0, x1, y1 = box
    mask = np.zeros((height, width), dtype=np.uint8)
    mask[
        round(y0 * height) : round(y1 * height),
        round(x0 * width) : round(x1 * width),
    ] = 255
    return mask


def masked_source(rung: np.ndarray, box: list[float]) -> tuple[np.ndarray, np.ndarray]:
    damaged = rung.copy()
    mask = normalized_mask(damaged.shape[:2], box)
    damaged[mask > 0] = 128
    return damaged, mask


def recover_inpaint(
    damaged: np.ndarray,
    mask: np.ndarray,
    arm: str,
    output_px: int,
    recipes: dict,
    procedural: dict,
    material: dict,
) -> np.ndarray:
    upscaled = common.resize_rgb(damaged, output_px, Image.LANCZOS)
    output_mask = np.asarray(
        Image.fromarray(mask, mode="L").resize((output_px, output_px), Image.NEAREST)
    )
    if arm == "lanczos":
        return upscaled
    flag = cv2.INPAINT_TELEA if arm != "ns" else cv2.INPAINT_NS
    repaired = cv2.inpaint(
        cv2.cvtColor(upscaled, cv2.COLOR_RGB2BGR), output_mask, 3, flag
    )
    repaired = cv2.cvtColor(repaired, cv2.COLOR_BGR2RGB)
    if arm == "telea_procedural":
        grid = pixel_detail.TexelGrid(
            width=output_px,
            height=output_px,
            u_span_m=procedural["patch_m"],
            v_span_m=procedural["patch_m"],
        )
        generated = pixel_detail.generate(
            repaired,
            recipes[material["recipe"]],
            grid,
            seed=int(procedural["seeds"][material["key"]]) + 7,
        ).image
        repaired = np.where(output_mask[..., None] > 0, generated, repaired)
    return repaired


def mask_metrics(
    reference: np.ndarray, test: np.ndarray, output_mask: np.ndarray
) -> dict:
    inside = output_mask > 0
    reference_pixels = reference[inside].astype(np.float64)
    test_pixels = test[inside].astype(np.float64)
    difference = reference_pixels - test_pixels
    mse = float(np.mean(difference * difference))
    return {
        "psnr_db": round(10.0 * float(np.log10((255.0 * 255.0) / mse)), 4)
        if mse > 0.0
        else float("inf"),
        "mae": round(float(np.mean(np.abs(difference))), 4),
        "outside_mae": round(
            float(
                np.mean(
                    np.abs(
                        reference[~inside].astype(np.float64)
                        - test[~inside].astype(np.float64)
                    )
                )
            ),
            4,
        ),
        "mask_fraction": round(float(inside.mean()), 6),
    }


def make_contact_sheet(
    material: dict, rungs: list[int], images: dict, arms: list[str], path: Path
) -> None:
    """Rows: ground truth then each rung; columns: the listed recovery arms."""
    tile = 160
    label_width = 66
    rows = ["gt8k"] + [f"r{rung}" for rung in rungs]
    columns = [arm for arm in arms if arm in images["gt8k"]]
    canvas = Image.new(
        "RGB", (label_width + tile * len(columns), tile * len(rows)), (24, 24, 24)
    )
    draw = ImageDraw.Draw(canvas)
    for row_index, row in enumerate(rows):
        y = row_index * tile
        draw.text((4, y + tile // 2 - 6), row, fill=(235, 235, 235))
        for column_index, arm in enumerate(columns):
            x = label_width + column_index * tile
            if row_index == 0:
                draw.text((x + 4, 4), arm.replace("_", " "), fill=(235, 235, 235))
            sheet = images[row][arm]
            thumb = Image.fromarray(sheet, mode="RGB").resize(
                (tile - 4, tile - 4), Image.LANCZOS
            )
            canvas.paste(thumb, (x + 2, y + 2))
    path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(path, format="JPEG", quality=90, optimize=True)


def build() -> dict:
    spec = load_spec()
    output_px = int(spec["output_px"])
    patch_m = float(spec["declared_patch_m"])
    quality = int(spec["jpeg_quality"])
    recipes = pixel_detail.recipes_from_spec(json.loads(PIXEL_SPEC.read_text()))
    procedural = spec["procedural"]

    metrics: dict = {
        "schema_version": 1,
        "issue": 386,
        "purpose": "resolution ladder: recovered vs invented detail",
        "non_commercial_research_only": True,
        "no_model_weights_downloaded": True,
        "declared_patch_m": patch_m,
        "output_px": output_px,
        "output_density_px_per_m": round(output_px / patch_m, 3),
        "jpeg_quality": quality,
        "rung_semantics": spec["rung_semantics"],
        "arms": spec["arms"],
        "materials": [],
        "inpainting": [],
        "contact_sheets": [],
    }

    for material in spec["materials"]:
        source_path = material_source(material)
        source = common.load_rgb(source_path)
        ground_truth = common.resize_rgb(source, output_px, Image.LANCZOS)
        common.save_png(
            ground_truth, common.DERIVED / "sheets" / f"{material['key']}_gt8k.png"
        )

        images: dict[str, dict[str, np.ndarray]] = {"gt8k": {}}
        arms = spec["arms"]
        for arm in arms:
            images["gt8k"][arm] = ground_truth

        records = []
        for rung_px in material["rungs"]:
            rung_path = common.DERIVED / "rungs" / f"{material['key']}_{rung_px}.jpg"
            rung = build_rung(source, int(rung_px), quality, rung_path)
            images[f"r{rung_px}"] = {}
            arm_records = {}
            for arm in arms:
                recovered = recover(rung, arm, output_px, recipes, procedural, material)
                images[f"r{rung_px}"][arm] = recovered
                common.save_png(
                    recovered,
                    common.DERIVED
                    / "sheets"
                    / f"{material['key']}_{rung_px}_{arm}.png",
                )
                arm_records[arm] = common.image_metrics(ground_truth, recovered)
            records.append(
                {
                    "rung_px": int(rung_px),
                    "rung_kind": (
                        "pipeline_equivalent"
                        if int(rung_px) == int(material["pipeline_equivalent_px"])
                        else "standard"
                    ),
                    "source_px_per_m": round(float(rung_px) / patch_m, 3),
                    "scale_to_output": round(output_px / float(rung_px), 4),
                    "rung_jpeg_quality": quality,
                    "rung_jpeg_bytes": rung_path.stat().st_size,
                    "rung_jpeg_sha256": common.sha256_file(rung_path),
                    "arms": arm_records,
                }
            )

        contact_path = EVIDENCE / "crops" / f"ladder_{material['key']}.jpg"
        make_contact_sheet(
            material,
            material["rungs"],
            images,
            ["nearest", "bicubic", "lanczos", "procedural"],
            contact_path,
        )
        metrics["contact_sheets"].append(
            {
                "material": material["key"],
                "path": str(contact_path.relative_to(ROOT)),
                "sha256": common.sha256_file(contact_path),
                "rows": ["gt8k"] + [f"r{rung}" for rung in material["rungs"]],
                "columns": ["nearest", "bicubic", "lanczos", "procedural"],
                "tile_px": 160,
            }
        )
        metrics["materials"].append(
            {
                "key": material["key"],
                "polyhaven_name": material["polyhaven_name"],
                "source_path": str(source_path),
                "source_sha256": common.sha256_file(source_path),
                "source_pixels": [int(source.shape[1]), int(source.shape[0])],
                "licence": material["licence"],
                "recipe": material["recipe"],
                "patch_px": output_px,
                "patch_density_px_per_m": round(output_px / patch_m, 3),
                "ground_truth_sheet_sha256": hashlib.sha256(
                    ground_truth.tobytes()
                ).hexdigest(),
                "rungs": records,
            }
        )

    for material in spec["materials"]:
        source = common.load_rgb(material_source(material))
        ground_truth = common.resize_rgb(source, output_px, Image.LANCZOS)
        for rung_px in spec["inpainting"]["rungs"]:
            if int(rung_px) not in material["rungs"]:
                continue
            rung_path = common.DERIVED / "rungs" / f"{material['key']}_{rung_px}.jpg"
            rung = common.load_rgb(rung_path)
            for mask_name, box in spec["inpainting"]["masks"].items():
                damaged, mask = masked_source(rung, box)
                output_mask = np.asarray(
                    Image.fromarray(mask, mode="L").resize(
                        (output_px, output_px), Image.NEAREST
                    )
                )
                for arm in spec["inpainting"]["arms"]:
                    repaired = recover_inpaint(
                        damaged,
                        mask,
                        arm,
                        output_px,
                        recipes,
                        procedural,
                        material,
                    )
                    record = {
                        "material": material["key"],
                        "rung_px": int(rung_px),
                        "mask": mask_name,
                        "mask_box_normalized": box,
                        "arm": arm,
                        **mask_metrics(ground_truth, repaired, output_mask),
                    }
                    metrics["inpainting"].append(record)

    return metrics


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="compare with the committed metrics"
    )
    options = parser.parse_args(arguments)
    metrics = build()
    payload = json.dumps(metrics, indent=2, sort_keys=True) + "\n"
    if options.check:
        if not METRICS_PATH.exists():
            print(f"MISSING {METRICS_PATH.relative_to(ROOT)}")
            return 1
        if METRICS_PATH.read_text() != payload:
            print(f"DRIFT {METRICS_PATH.relative_to(ROOT)}")
            return 1
        print(f"MATCH {METRICS_PATH.relative_to(ROOT)}")
        return 0
    METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    METRICS_PATH.write_text(payload)
    print(f"WROTE {METRICS_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
