"""Measure a MoGe equirectangular panorama depth map as a cross-section.

The geometry lives in ``panorama_geometry.py`` and is unit-tested without torch.
This module owns the file loaders and the command line.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from panorama_geometry import (
    BANDS_M,
    axis_widths,
    band_azimuth_radii,
    erp_directions,
    measure,
    points_from_depth,
)


def load_depth_exr(path: Path) -> np.ndarray:
    import cv2

    os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
    depth = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if depth is None:
        raise FileNotFoundError(f"could not read {path}")
    return np.asarray(depth, dtype=np.float32)


def load_mask_png(path: Path) -> np.ndarray:
    import cv2

    mask = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if mask is None:
        raise FileNotFoundError(f"could not read {path}")
    return mask > 127


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth-exr", type=Path, required=True)
    parser.add_argument("--mask-png", type=Path, required=True)
    parser.add_argument("--vggt-measure", type=Path, action="append", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--csv-out", type=Path, default=None)
    parser.add_argument("--visuals-dir", type=Path, default=None)
    parser.add_argument("--copy-to", type=Path, default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    depth = load_depth_exr(args.depth_exr)
    mask = load_mask_png(args.mask_png)
    vggt_records = [
        json.loads(path.read_text(encoding="utf-8")) for path in args.vggt_measure
    ]
    record = measure(depth, mask, vggt_records)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    if args.csv_out is not None:
        lines = ["band,axis_deg,left_m,right_m,width_m"]
        directions = erp_directions(record["width"], record["height"])
        points = points_from_depth(depth, directions)
        valid = mask & np.isfinite(depth)
        floor_units = record["scale"]["floor_height_units"]
        metres_per_unit = record["scale"]["metres_per_unit"]
        for name, band in BANDS_M.items():
            radii = band_azimuth_radii(
                points, valid, floor_units, band, metres_per_unit
            )
            for item in axis_widths(radii["centres_deg"], radii["radii_m"]):
                lines.append(
                    f"{name},{item['axis_deg']:.1f},{item['left_m']:.4f},"
                    f"{item['right_m']:.4f},{item['width_m']:.4f}"
                )
        args.csv_out.parent.mkdir(parents=True, exist_ok=True)
        args.csv_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if args.copy_to is not None and args.visuals_dir is not None:
        import cv2

        args.copy_to.mkdir(parents=True, exist_ok=True)
        for name, jpeg_name, flags in (
            ("depth_vis.png", "depth_vis.jpg", cv2.IMREAD_COLOR),
            ("mask.png", "mask.jpg", cv2.IMREAD_GRAYSCALE),
        ):
            source = args.visuals_dir / name
            if source.exists():
                image = cv2.imread(str(source), flags)
                cv2.imwrite(
                    str(args.copy_to / jpeg_name),
                    image,
                    [cv2.IMWRITE_JPEG_QUALITY, 92],
                )
    print(json.dumps(record["comparison_376"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
