#!/usr/bin/env python3
"""Second ladder on authorized 1080p footage (the video mid rung).

The 1080p frame is the ground truth; the same frame is degraded to 720 and 480,
re-encoded as JPEG, then recovered to 1024 px.  This is a real-camera check on
the synthetic 8K ladder, not a new source.  The clips are CC BY-SA / CC BY, so
every frame and derived crop stays in the runtime directory and only the
metrics are committed.

No downloads: the four videos were authorized by the operator in the #386
comment and are read from
``/mnt/sharedOs/backrooms-track-a-runtime/resolution-ladder/peertube``.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder"
PIPELINE = ROOT / "scripts/splat_pipeline"
PIXEL_SPEC = (
    ROOT / "godot_walk/evidence/2026-12-09-pixel-art-detail/pixel_detail_spec.json"
)
OUTPUT_PATH = EVIDENCE / "provenance/video_ladder.json"

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(PIPELINE))

import ladder_common as common
import pixel_detail

RUNTIME = common.RUNTIME
DERIVED = common.DERIVED / "video"
OUTPUT_PX = 1024
JPEG_QUALITY = 85

CLIPS = [
    {
        "key": "slot-canyon-cathedral-gorge",
        "file": "slot-canyon-cathedral-gorge.mp4",
        "licence": "CC BY-SA 4.0",
        "recipe": "sandstone_wall",
        "times_s": [12, 30, 48, 64],
        "source_page": "operator PROVENANCE.json; PeerTube 1080p cap",
    },
    {
        "key": "beelitz-hospital-drone",
        "file": "beelitz-hospital-drone.mp4",
        "licence": "CC BY 4.0",
        "recipe": "concrete_wall",
        "times_s": [30, 90, 150, 210],
        "source_page": "operator PROVENANCE.json; PeerTube 1080p cap",
    },
]

RESAMPLE = {
    "nearest": Image.NEAREST,
    "bicubic": Image.BICUBIC,
    "lanczos": Image.LANCZOS,
}


def extract_frame(path: Path, time_s: float, target: Path) -> np.ndarray:
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            str(time_s),
            "-i",
            str(path),
            "-frames:v",
            "1",
            "-y",
            str(target),
        ],
        check=True,
    )
    return common.load_rgb(target)


def sharpness(rgb: np.ndarray) -> float:
    import cv2

    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def choose_frame(clip: dict, video: Path) -> tuple[np.ndarray, float, float]:
    candidates = []
    for time_s in clip["times_s"]:
        frame = extract_frame(
            video, float(time_s), DERIVED / clip["key"] / f"candidate_{time_s}s.png"
        )
        candidates.append((sharpness(frame), time_s, frame))
    score, time_s, frame = max(candidates, key=lambda item: item[0])
    return frame, time_s, score


def centre_crop(rgb: np.ndarray, size: int) -> np.ndarray:
    height, width = rgb.shape[:2]
    top = (height - size) // 2
    left = (width - size) // 2
    return rgb[top : top + size, left : left + size]


def degrade(frame: np.ndarray, target_height: int, target: Path) -> np.ndarray:
    height, width = frame.shape[:2]
    target_width = round(width * target_height / height)
    resized = np.asarray(
        Image.fromarray(frame, mode="RGB").resize(
            (target_width, target_height), Image.LANCZOS
        )
    )
    common.save_jpeg(resized, target, JPEG_QUALITY)
    return common.load_rgb(target)


def recover(
    rung: np.ndarray,
    arm: str,
    recipes: dict,
    recipe_name: str,
    seed: int,
) -> np.ndarray:
    if arm in RESAMPLE:
        return common.resize_rgb(rung, OUTPUT_PX, RESAMPLE[arm])
    lanczos = common.resize_rgb(rung, OUTPUT_PX, Image.LANCZOS)
    if arm == "lanczos_sharp":
        from PIL import ImageFilter

        sharpened = ImageFilter.UnsharpMask(radius=1.2, percent=80, threshold=2)
        return np.asarray(Image.fromarray(lanczos, mode="RGB").filter(sharpened))
    if arm == "procedural":
        grid = pixel_detail.TexelGrid(
            width=OUTPUT_PX, height=OUTPUT_PX, u_span_m=4.8, v_span_m=4.8
        )
        return pixel_detail.generate(
            lanczos, recipes[recipe_name], grid, seed=seed
        ).image
    raise ValueError(f"unknown arm {arm}")


def build() -> dict:
    recipes = pixel_detail.recipes_from_spec(json.loads(PIXEL_SPEC.read_text()))
    payload = {
        "schema_version": 1,
        "issue": 386,
        "purpose": "real 1080p camera ladder: 720 and 480 rungs against a 1080p truth",
        "output_px": OUTPUT_PX,
        "jpeg_quality": JPEG_QUALITY,
        "arms": ["nearest", "bicubic", "lanczos", "lanczos_sharp", "procedural"],
        "no_new_downloads": True,
        "derivatives_stay_in_runtime": True,
        "clips": [],
    }
    if not (RUNTIME / "peertube").exists():
        payload["skipped"] = "runtime peertube directory is absent"
        return payload

    for clip in CLIPS:
        video = RUNTIME / "peertube" / clip["file"]
        if not video.exists():
            payload["clips"].append(
                {"key": clip["key"], "skipped": "video absent from runtime"}
            )
            continue
        frame, time_s, score = choose_frame(clip, video)
        common.save_png(frame, DERIVED / clip["key"] / "chosen_frame.png")
        truth = centre_crop(frame, OUTPUT_PX)
        common.save_png(truth, DERIVED / clip["key"] / "truth_1024.png")
        rungs = []
        for target_height in (720, 480):
            rung_path = DERIVED / clip["key"] / f"rung_{target_height}.jpg"
            rung = degrade(frame, target_height, rung_path)
            crop_size = round(OUTPUT_PX * target_height / frame.shape[0])
            rung_crop = centre_crop(rung, crop_size)
            arms = {}
            for arm in payload["arms"]:
                recovered = recover(
                    rung_crop,
                    arm,
                    recipes,
                    clip["recipe"],
                    seed=386100 + target_height,
                )
                arms[arm] = common.image_metrics(truth, recovered)
            rungs.append(
                {
                    "rung_height_px": target_height,
                    "rung_width_px": rung.shape[1],
                    "same_field_crop_px": crop_size,
                    "scale_to_output": round(OUTPUT_PX / crop_size, 4),
                    "jpeg_bytes": rung_path.stat().st_size,
                    "jpeg_sha256": common.sha256_file(rung_path),
                    "arms": arms,
                }
            )
        payload["clips"].append(
            {
                "key": clip["key"],
                "licence": clip["licence"],
                "source_page": clip["source_page"],
                "video_sha256": common.sha256_file(video),
                "video_pixels": [int(frame.shape[1]), int(frame.shape[0])],
                "chosen_time_s": time_s,
                "chosen_sharpness": round(score, 3),
                "truth_crop_px": OUTPUT_PX,
                "rungs": rungs,
            }
        )
    return payload


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)
    payload = json.dumps(build(), indent=2, sort_keys=True) + "\n"
    if options.check:
        if not OUTPUT_PATH.exists() or OUTPUT_PATH.read_text() != payload:
            print(f"DRIFT {OUTPUT_PATH.relative_to(ROOT)}")
            return 1
        print(f"MATCH {OUTPUT_PATH.relative_to(ROOT)}")
        return 0
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(payload)
    print(f"WROTE {OUTPUT_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
