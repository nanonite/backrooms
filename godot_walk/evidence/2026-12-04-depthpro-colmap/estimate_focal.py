#!/usr/bin/env python3
"""Estimate a focal length prior for a clip with Apple Depth Pro 2 (focal head).

Research-only experiment for Chainlink #340. The weights stay in the Hugging Face
cache; this script never writes them into the repository.

Example:
    uv run --project tools/depthpro-colmap python \
        godot_walk/evidence/2026-12-04-depthpro-colmap/estimate_focal.py \
        --images /tmp/depthpro340/clips/corridor_corner \
        --out /tmp/depthpro340/focal_corridor_corner.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from pathlib import Path

import numpy as np
import torch
from depth_pro_2 import load_rgb
from depth_pro_2.model import to_normalized_tensor
from depth_pro_2.network.fov import FOVEstimator
from huggingface_hub import hf_hub_download
from safetensors.torch import load_file

MODEL_ID = "apple/DepthPro2-focal"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}


def list_images(root: Path) -> list[Path]:
    """Return the clip's images in lexicographic order."""
    return sorted(p for p in root.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)


def sha256_file(path: Path) -> str:
    """Return the SHA-256 of a file without loading it all into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_estimator(device: torch.device) -> tuple[FOVEstimator, Path]:
    """Load the focal head weights from the HF cache onto ``device``."""
    weights = Path(hf_hub_download(MODEL_ID, "model.safetensors"))
    estimator = FOVEstimator()
    estimator.load_state_dict(load_file(weights))
    return estimator.to(device).eval(), weights


def focal_from_angles(hfov_deg: float, vfov_deg: float, width: int, height: int) -> dict:
    """Convert predicted FoVs to the focal length in pixels each axis implies."""
    f_x = 0.5 * width / np.tan(np.deg2rad(hfov_deg) / 2.0)
    f_y = 0.5 * height / np.tan(np.deg2rad(vfov_deg) / 2.0)
    # The estimator's own API derives f from the shorter side.
    f_shorter = f_x if width < height else f_y
    return {"f_from_hfov_px": float(f_x), "f_from_vfov_px": float(f_y), "f_px": float(f_shorter)}


def estimate_clip(
    estimator: FOVEstimator, paths: list[Path], device: torch.device, batch_size: int
) -> list[dict]:
    """Run the focal head over a clip in batches and return per-frame rows."""
    rows: list[dict] = []
    for start in range(0, len(paths), batch_size):
        batch_paths = paths[start : start + batch_size]
        images = [load_rgb(path)[0] for path in batch_paths]
        tensors = torch.stack([to_normalized_tensor(image, device) for image in images], dim=0)
        with torch.no_grad():
            fov_deg = estimator.forward(tensors).float().cpu().numpy()
        for path, image, (hfov, vfov) in zip(batch_paths, images, fov_deg):
            height, width = image.shape[:2]
            row = {
                "file": path.name,
                "width": int(width),
                "height": int(height),
                "hfov_deg": float(hfov),
                "vfov_deg": float(vfov),
            }
            row.update(focal_from_angles(float(hfov), float(vfov), width, height))
            rows.append(row)
    return rows


def summarize(rows: list[dict]) -> dict:
    """Summarize the per-frame focal and horizontal-FoV spread."""
    focals = [row["f_px"] for row in rows]
    hfovs = [row["hfov_deg"] for row in rows]
    return {
        "frames": len(rows),
        "f_px_median": statistics.median(focals),
        "f_px_mean": statistics.fmean(focals),
        "f_px_stdev": statistics.stdev(focals) if len(focals) > 1 else 0.0,
        "f_px_min": min(focals),
        "f_px_max": max(focals),
        "f_px_spread_pct_of_median": 100.0
        * (max(focals) - min(focals))
        / statistics.median(focals),
        "hfov_deg_median": statistics.median(hfovs),
        "hfov_deg_stdev": statistics.stdev(hfovs) if len(hfovs) > 1 else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, required=True, help="Directory of clip frames.")
    parser.add_argument("--out", type=Path, required=True, help="Per-frame JSON output path.")
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    args = parser.parse_args()

    device = torch.device(args.device)
    paths = list_images(args.images)
    if not paths:
        raise SystemExit(f"no images in {args.images}")

    estimator, weights = load_estimator(device)
    rows = estimate_clip(estimator, paths, device, args.batch_size)
    payload = {
        "clip": args.images.name,
        "model": MODEL_ID,
        "weights_path_in_hf_cache": str(weights),
        "weights_sha256": sha256_file(weights),
        "device": str(device),
        "torch_version": torch.__version__,
        "summary": summarize(rows),
        "frames": rows,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload["summary"], indent=2))


if __name__ == "__main__":
    main()
