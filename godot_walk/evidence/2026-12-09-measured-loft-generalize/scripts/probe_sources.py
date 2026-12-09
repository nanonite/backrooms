#!/usr/bin/env python3
"""Step 0 of #383: rank the remaining library sources by real camera travel.

The #376 probe found only Antelope Canyon qualified among its four candidates.
This script repeats the same ORB + RANSAC test -- a pure pan or zoom fits a
homography with a small residual, while a translating camera leaves
depth-dependent residual -- on the eight remaining library videos and records
why every picture set is rejected.

Outputs a JSON record plus contact sheets under the caller's runtime directory.
It reads source videos only; it never writes into the source library.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[4]
SOURCES = ROOT / "godot_walk/source_library/sources"

# The eight video sources named in the #383 description, in the library order.
CANDIDATE_VIDEOS = (
    "video-51abd379f94b8f84",
    "video-61b91dbeb9026dc7",
    "video-b9161c467ed2d30a",
    "video-c9115d943f6c3fe4",
    "video-ccf9722164a0bdc8",
    "video-d857abe7a94da9d1",
    "video-ef0ec21cd4ae7b26",
    "video-f657e9bc27813df8",
)
PICTURE_SETS = (
    "picture-set-3f7997fe558284d3",
    "picture-set-56ec8976ecfc3a22",
    "picture-set-a4effead88352b11",
    "picture-set-d160eaa3cc847d5c",
)
FRAME_WIDTH = 640
PAIR_STRIDE_SECONDS = 1.0
MAX_PAIRS = 14
ORB_FEATURES = 2500
RATIO_TEST = 0.75
RANSAC_REPROJECTION_PX = 3.0
MIN_MATCHES = 40

# FFmpeg scene-cut score gates copied from the #376 Step 0 description.
SCENE_THRESHOLDS = (0.02, 0.25)


def parse(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--videos", nargs="+", default=list(CANDIDATE_VIDEOS), choices=CANDIDATE_VIDEOS
    )
    return parser.parse_args(arguments)


def source_video(source_id: str) -> dict:
    manifests = sorted(SOURCES.glob(f"{source_id}/source_manifest*.json"))
    if not manifests:
        raise SystemExit(f"missing source manifest for {source_id}")
    manifest = json.loads(manifests[-1].read_text(encoding="utf-8"))
    content = manifest.get("content") or {}
    video = content.get("video") or manifest.get("canonical_video")
    if not video:
        raise SystemExit(f"{source_id} has no video record")
    return {"source_id": source_id, **video}


def ffprobe(path: Path) -> dict:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,r_frame_rate,nb_frames:format=duration",
            "-of",
            "json",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    payload = json.loads(result.stdout)
    stream = payload["streams"][0]
    numerator, denominator = stream["r_frame_rate"].split("/")
    return {
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "fps": float(numerator) / float(denominator),
        "duration_seconds": float(payload["format"]["duration"]),
        "frame_count": int(stream.get("nb_frames") or 0),
    }


def scene_cuts(path: Path) -> dict:
    """Return the cut timestamps at each scene-score gate, separately."""
    by_threshold: dict[str, list[float]] = {}
    for threshold in SCENE_THRESHOLDS:
        result = subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-nostats",
                "-i",
                str(path),
                "-vf",
                f"select='gt(scene,{threshold})',showinfo",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        cuts: list[float] = []
        for line in result.stderr.splitlines():
            if "pts_time:" not in line:
                continue
            stamp = line.split("pts_time:", 1)[1].split()[0]
            try:
                cuts.append(round(float(stamp), 3))
            except ValueError:
                continue
        by_threshold[str(threshold)] = sorted(set(cuts))
    ordered = sorted(set(by_threshold[str(SCENE_THRESHOLDS[1])]))
    return {
        "thresholds": list(SCENE_THRESHOLDS),
        "timestamps_seconds": ordered,
        "per_threshold": by_threshold,
        "count": len(ordered),
    }


def extract_frames(path: Path, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(path),
            "-vf",
            f"fps=1,scale={FRAME_WIDTH}:-2",
            "-q:v",
            "3",
            str(out_dir / "frame_%06d.jpg"),
        ],
        check=True,
    )
    return sorted(out_dir.glob("frame_*.jpg"))


def contact_sheet(
    frames: list[Path], out_path: Path, columns: int = 4, rows: int = 3
) -> None:
    if not frames:
        raise SystemExit("no frames for contact sheet")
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
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_path), sheet)


def orb_pair(first: np.ndarray, second: np.ndarray, detector) -> dict | None:
    first_keypoints, first_descriptors = detector.detectAndCompute(first, None)
    second_keypoints, second_descriptors = detector.detectAndCompute(second, None)
    if first_descriptors is None or second_descriptors is None:
        return None
    matcher = cv2.BFMatcher(cv2.NORM_HAMMING)
    matches = matcher.knnMatch(first_descriptors, second_descriptors, k=2)
    good = [
        pair[0]
        for pair in matches
        if len(pair) == 2 and pair[0].distance < RATIO_TEST * pair[1].distance
    ]
    if len(good) < MIN_MATCHES:
        return None
    first_points = np.float32([first_keypoints[item.queryIdx].pt for item in good])
    second_points = np.float32([second_keypoints[item.trainIdx].pt for item in good])
    homography, homography_mask = cv2.findHomography(
        first_points, second_points, cv2.RANSAC, RANSAC_REPROJECTION_PX
    )
    fundamental, fundamental_mask = cv2.findFundamentalMat(
        first_points, second_points, cv2.FM_RANSAC, RANSAC_REPROJECTION_PX, 0.99
    )
    if homography is None or fundamental is None:
        return None
    projected = cv2.perspectiveTransform(
        first_points.reshape(-1, 1, 2), homography
    ).reshape(-1, 2)
    errors = np.linalg.norm(projected - second_points, axis=1)
    inlier_mask = homography_mask.ravel().astype(bool)
    return {
        "matches": len(good),
        "h_inlier_fraction": float(inlier_mask.mean()),
        "f_inlier_fraction": float(
            np.asarray(fundamental_mask).ravel().astype(bool).mean()
        ),
        "h_residual_median_px": float(np.median(errors)),
        "h_residual_p75_px": float(np.percentile(errors, 75)),
        "h_inlier_residual_median_px": float(np.median(errors[inlier_mask]))
        if inlier_mask.any()
        else None,
    }


def probe_video(path: Path, out_dir: Path) -> dict:
    metadata = ffprobe(path)
    cuts = scene_cuts(path)
    frame_dir = out_dir / "frames"
    if frame_dir.exists():
        shutil.rmtree(frame_dir)
    frames = extract_frames(path, frame_dir)
    contact_sheet(frames, out_dir / "contact_sheet.jpg")

    detector = cv2.ORB_create(nfeatures=ORB_FEATURES)
    stride = max(1, round(PAIR_STRIDE_SECONDS))
    available = max(0, len(frames) - stride - 1)
    pair_count = min(MAX_PAIRS, available)
    # Spread the sampled pairs across the whole video instead of profiling only
    # its opening seconds; a long edited film must not be judged by its title.
    starts = (
        [0]
        if pair_count <= 1
        else [
            round(index * available / (pair_count - 1)) for index in range(pair_count)
        ]
    )
    records: list[dict] = []
    for index in starts:
        first = cv2.imread(str(frames[index]), cv2.IMREAD_GRAYSCALE)
        second = cv2.imread(str(frames[index + stride]), cv2.IMREAD_GRAYSCALE)
        record = orb_pair(first, second, detector)
        if record is not None:
            record["t_seconds"] = float(index)
            records.append(record)
    if not records:
        return {
            "metadata": metadata,
            "scene_cuts": cuts,
            "pairs": 0,
            "decision": "reject: no stable feature matches",
        }
    median = lambda key: float(np.median([item[key] for item in records]))
    return {
        "metadata": metadata,
        "scene_cuts": cuts,
        "pairs": len(records),
        "median_h_inlier_fraction": median("h_inlier_fraction"),
        "median_f_inlier_fraction": median("f_inlier_fraction"),
        "median_h_residual_px": median("h_residual_median_px"),
        "median_h_residual_p75_px": median("h_residual_p75_px"),
        "median_matches": median("matches"),
        "pair_details": records,
    }


def picture_set_record(source_id: str) -> dict:
    manifest = json.loads(
        max(SOURCES.glob(f"{source_id}/source_manifest*.json")).read_text(
            encoding="utf-8"
        )
    )
    images = (manifest.get("content") or {}).get("picture_set") or []
    posed = sum(1 for image in images if image.get("camera_pose"))
    return {
        "source_id": source_id,
        "source_kind": "picture_set",
        "image_count": len(images),
        "images_with_camera_pose": posed,
        "decision": (
            "reject: independent photographs with no recorded camera pose and no "
            "continuous camera travel"
        ),
    }


def main() -> int:
    arguments = parse()
    out_root: Path = arguments.out_root
    out_root.mkdir(parents=True, exist_ok=True)
    record = {
        "schema_version": 1,
        "task": "#383",
        "purpose": (
            "Step 0 for the second measured-loft source: rank the remaining library "
            "videos by real camera travel before any pose recovery."
        ),
        "method": {
            "frames": f"1 fps, {FRAME_WIDTH} px wide, ffmpeg",
            "cut_detection": f"ffmpeg scene score gt(scene, {SCENE_THRESHOLDS[0]}..{SCENE_THRESHOLDS[1]})",
            "parallax_probe": (
                "ORB + ratio test on 1 s-apart pairs; RANSAC homography residual "
                "on all matches and RANSAC fundamental inlier fraction"
            ),
            "decision_rule": (
                "select only a continuous segment with real forward travel and a "
                "homography residual clearly above the pan/zoom segments; reject "
                "picture sets, synthetic 4 s rooms, art films and edit collages"
            ),
        },
        "videos": {},
        "picture_sets": {},
    }
    for source_id in arguments.videos:
        video = source_video(source_id)
        path = ROOT / video["path"]
        if not path.is_file():
            record["videos"][source_id] = {
                "path": video["path"],
                "decision": "reject: missing file",
            }
            continue
        print(f"probing {source_id} ({video['path']})", file=sys.stderr)
        probe = probe_video(path, out_root / source_id)
        record["videos"][source_id] = {
            "source_id": source_id,
            "path": video["path"],
            "sha256": video["sha256"],
            **probe,
        }
    for source_id in PICTURE_SETS:
        record["picture_sets"][source_id] = picture_set_record(source_id)
    arguments.out.parent.mkdir(parents=True, exist_ok=True)
    arguments.out.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
