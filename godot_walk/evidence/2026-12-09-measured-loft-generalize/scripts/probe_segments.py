#!/usr/bin/env python3
"""Find continuous camera-travel windows inside the chosen #383 source.

The 1 fps whole-video probe in ``probe_sources.py`` mixes cuts and pans.  This
script profiles every 0.5 s pair, then ranks sliding windows by sustained
homography residual (depth-dependent parallax) and reports the cut-free
windows with the strongest travel evidence, so a segment can be chosen before
VGGT runs.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
FRAME_WIDTH = 400
SAMPLE_FPS = 2
WINDOW_SECONDS = 6.0
MIN_WINDOW_PAIRS = 8
ORB_FEATURES = 3000
RATIO_TEST = 0.75
RANSAC_REPROJECTION_PX = 3.0
MIN_MATCHES = 40


def parse(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--out-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--window-seconds", type=float, default=WINDOW_SECONDS)
    return parser.parse_args(arguments)


def extract(path: Path, out_dir: Path) -> list[Path]:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(path),
            "-vf",
            f"fps={SAMPLE_FPS},scale={FRAME_WIDTH}:-2",
            "-q:v",
            "3",
            str(out_dir / "frame_%06d.jpg"),
        ],
        check=True,
    )
    return sorted(out_dir.glob("frame_*.jpg"))


def pair_metric(first: np.ndarray, second: np.ndarray, detector) -> dict:
    first_keypoints, first_descriptors = detector.detectAndCompute(first, None)
    second_keypoints, second_descriptors = detector.detectAndCompute(second, None)
    if first_descriptors is None or second_descriptors is None:
        return {"matches": 0, "h_residual_median_px": None}
    matches = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(
        first_descriptors, second_descriptors, k=2
    )
    good = [
        item[0]
        for item in matches
        if len(item) == 2 and item[0].distance < RATIO_TEST * item[1].distance
    ]
    if len(good) < MIN_MATCHES:
        return {"matches": len(good), "h_residual_median_px": None}
    first_points = np.float32([first_keypoints[item.queryIdx].pt for item in good])
    second_points = np.float32([second_keypoints[item.trainIdx].pt for item in good])
    homography, mask = cv2.findHomography(
        first_points, second_points, cv2.RANSAC, RANSAC_REPROJECTION_PX
    )
    fundamental, fundamental_mask = cv2.findFundamentalMat(
        first_points, second_points, cv2.FM_RANSAC, RANSAC_REPROJECTION_PX, 0.99
    )
    if homography is None or fundamental is None:
        return {"matches": len(good), "h_residual_median_px": None}
    projected = cv2.perspectiveTransform(
        first_points.reshape(-1, 1, 2), homography
    ).reshape(-1, 2)
    errors = np.linalg.norm(projected - second_points, axis=1)
    return {
        "matches": len(good),
        "h_inlier_fraction": float(np.asarray(mask).ravel().astype(bool).mean()),
        "f_inlier_fraction": float(
            np.asarray(fundamental_mask).ravel().astype(bool).mean()
        ),
        "h_residual_median_px": float(np.median(errors)),
        "h_residual_p75_px": float(np.percentile(errors, 75)),
    }


def contact_sheet(
    frames: list[Path], out_path: Path, columns: int = 4, rows: int = 2
) -> None:
    step = max(1, len(frames) // (columns * rows))
    selected = frames[::step][: columns * rows]
    tiles = [cv2.imread(str(frame)) for frame in selected]
    height, width = tiles[0].shape[:2]
    sheet = np.zeros((rows * height, columns * width, 3), dtype=np.uint8)
    for index, tile in enumerate(tiles):
        row, column = divmod(index, columns)
        sheet[
            row * height : (row + 1) * height, column * width : (column + 1) * width
        ] = tile
    cv2.imwrite(str(out_path), sheet)


def main() -> int:
    arguments = parse()
    frames = extract(arguments.video, arguments.out_root / "frames")
    detector = cv2.ORB_create(nfeatures=ORB_FEATURES)
    metrics: list[dict] = []
    for index in range(1, len(frames)):
        first = cv2.imread(str(frames[index - 1]), cv2.IMREAD_GRAYSCALE)
        second = cv2.imread(str(frames[index]), cv2.IMREAD_GRAYSCALE)
        metric = pair_metric(first, second, detector)
        metric["t_start_seconds"] = round((index - 1) / SAMPLE_FPS, 3)
        metric["t_end_seconds"] = round(index / SAMPLE_FPS, 3)
        metric["frame_index"] = index
        metrics.append(metric)

    usable = [item for item in metrics if item["h_residual_median_px"] is not None]
    window_pairs = max(2, round(arguments.window_seconds * SAMPLE_FPS))
    windows: list[dict] = []
    for start in range(len(metrics) - window_pairs + 1):
        window = metrics[start : start + window_pairs]
        good = [item for item in window if item["h_residual_median_px"] is not None]
        if len(good) < MIN_WINDOW_PAIRS:
            continue
        residual = float(np.median([item["h_residual_median_px"] for item in good]))
        p75 = float(np.median([item["h_residual_p75_px"] for item in good]))
        h_fraction = float(np.median([item["h_inlier_fraction"] for item in good]))
        windows.append(
            {
                "start_seconds": round(start / SAMPLE_FPS, 2),
                "end_seconds": round((start + window_pairs) / SAMPLE_FPS, 2),
                "median_h_residual_px": round(residual, 3),
                "median_h_residual_p75_px": round(p75, 3),
                "median_h_inlier_fraction": round(h_fraction, 3),
                "median_matches": round(
                    float(np.median([item["matches"] for item in good])), 1
                ),
                "usable_pairs": len(good),
            }
        )
    ranked = sorted(
        windows, key=lambda item: item["median_h_residual_px"], reverse=True
    )
    top = ranked[:6]
    sheets_root = arguments.out_root / "window_sheets"
    sheets_root.mkdir(parents=True, exist_ok=True)
    for rank, window in enumerate(top):
        start_frame = int(window["start_seconds"] * SAMPLE_FPS)
        end_frame = int(window["end_seconds"] * SAMPLE_FPS)
        contact_sheet(
            frames[max(0, start_frame) : min(len(frames), end_frame)],
            sheets_root
            / f"rank{rank}_{window['start_seconds']:.1f}-{window['end_seconds']:.1f}.jpg",
        )
        window["contact_sheet"] = str(
            sheets_root
            / f"rank{rank}_{window['start_seconds']:.1f}-{window['end_seconds']:.1f}.jpg"
        )

    record = {
        "schema_version": 1,
        "task": "#383 step 0",
        "video": str(arguments.video.resolve().relative_to(ROOT)),
        "sample_fps": SAMPLE_FPS,
        "frame_width_px": FRAME_WIDTH,
        "window_seconds": arguments.window_seconds,
        "usable_pair_count": len(usable),
        "median_h_residual_px_all": round(
            float(np.median([item["h_residual_median_px"] for item in usable])), 3
        ),
        "ranked_windows": top,
        "pairs": metrics,
    }
    arguments.out.parent.mkdir(parents=True, exist_ok=True)
    arguments.out.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {key: value for key, value in record.items() if key != "pairs"}, indent=2
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
