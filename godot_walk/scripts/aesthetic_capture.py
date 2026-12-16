"""CLI: measure reference-game frames into tables and small plots (#417).

Usage:
  python3 godot_walk/scripts/aesthetic_capture.py --video <mp4> \
      --out <dir> [--analysis-fps 2] [--start 0] [--duration 0] \
      [--palette-k 10] [--boundaries 10,30.5] [--label fugue-intro]

  python3 godot_walk/scripts/aesthetic_capture.py --frames-dir <dir> \
      --out <dir> [--fps 10] [--palette-k 10]

Frames stay in the caller's runtime directory or temporary video pipe; only
metrics JSON, CSV and SVG plots are written under --out.  No frame image is
copied or saved by this tool.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from aesthetic_metrics import frame_metrics
from aesthetic_oklab import weighted_kmeans_oklab
from aesthetic_plots import (
    write_frame_csv,
    write_line_plot,
    write_palette_sheet,
    write_section_palette_sheet,
)
from aesthetic_sections import aggregate_sections, detect_boundaries
from aesthetic_temporal import temporal_summary
from PIL import Image

MEASUREMENT_TOOL_RELEASE = "0.1.0"


def _video_info(path: Path) -> dict:
    completed = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height,avg_frame_rate",
            "-show_entries", "format=duration", "-of", "json", str(path),
        ],
        capture_output=True, text=True, check=True,
    )
    payload = json.loads(completed.stdout)
    stream = payload["streams"][0]
    return {
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "duration_seconds": float(payload.get("format", {}).get("duration", 0.0)),
        "source_frame_rate": stream.get("avg_frame_rate"),
    }


def _iter_video_frames(path: Path, fps: float, start: float, duration: float, crop: str = ""):
    info = _video_info(path)
    width, height = info["width"], info["height"]
    filters = []
    if crop:
        parts = crop.replace(":", "x").split("x")
        if len(parts) == 4:
            width, height = int(parts[0]), int(parts[1])
        filters.append(f"crop={crop}")
    filters.append(f"fps={fps}")
    command = ["ffmpeg", "-v", "error"]
    if start > 0:
        command += ["-ss", f"{start:.3f}"]
    command += ["-i", str(path), "-vf", ",".join(filters)]
    if duration > 0:
        command += ["-t", f"{duration:.3f}"]
    command += ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    frame_size = width * height * 3
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        while True:
            raw = process.stdout.read(frame_size)
            if len(raw) < frame_size:
                break
            yield np.frombuffer(raw, dtype=np.uint8).reshape(height, width, 3)
    finally:
        process.stdout.close()
        stderr = process.stderr.read().decode("utf-8", errors="replace")
        process.wait()
    if process.returncode != 0:
        raise RuntimeError(f"ffmpeg decode failed: {stderr.strip()}")


def _iter_frame_dir(directory: Path):
    paths = sorted(
        path for path in directory.iterdir()
        if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
    )
    for path in paths:
        yield np.asarray(Image.open(path).convert("RGB"))


def _sha256_file(path: Path) -> str:
    if not path.is_file():
        return ""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _global_palette(frames: list[dict], palette_k: int) -> dict:
    points, weights = [], []
    for frame in frames:
        for swatch in frame.get("palette", {}).get("swatches", []):
            points.append(swatch["oklab"])
            weights.append(float(swatch["weight"]))
    if not points:
        return {"k": 0, "swatches": [], "iterations": 0}
    return weighted_kmeans_oklab(
        np.asarray(points), np.asarray(weights), k=palette_k, seed=417
    )


def _mean_of(frames: list[dict], key: str) -> float | None:
    values = [float(frame[key]) for frame in frames if frame.get(key) is not None]
    return round(float(np.mean(values)), 5) if values else None


def _median_of(frames: list[dict], key: str) -> float | None:
    values = [float(frame[key]) for frame in frames if frame.get(key) is not None]
    return round(float(np.median(values)), 5) if values else None


def summarize_frames(frames: list[dict], palette_k: int = 10) -> dict:
    ccts = [
        float(frame["cct"]["cct_kelvin"])
        for frame in frames
        if frame.get("cct", {}).get("cct_kelvin") is not None
    ]
    percentiles = {}
    for key in ("p05", "p25", "p50", "p75", "p95"):
        values = [float(frame["luminance_percentiles"][key]) for frame in frames]
        percentiles[key] = round(float(np.mean(values)), 5) if values else 0.0
    radial = {}
    for key in ("center", "mid", "outer", "corner"):
        values = [float(frame["radial_luminance"][key]) for frame in frames]
        radial[key] = round(float(np.mean(values)), 5) if values else 0.0
    haze = np.asarray([frame.get("haze_rgb", [0, 0, 0]) for frame in frames], dtype=float)
    haze_mean = haze.mean(axis=0) if len(haze) else np.zeros(3)
    return {
        "global_palette": _global_palette(frames, palette_k),
        "mean_luma": _mean_of(frames, "mean_luma"),
        "luminance_percentiles": percentiles,
        "luma_mean_std_time": round(float(np.std([f["mean_luma"] for f in frames])), 5)
        if frames else 0.0,
        "black_fraction": _mean_of(frames, "black_fraction"),
        "white_clip_fraction": _mean_of(frames, "white_clip_fraction"),
        "saturation_mean": _mean_of(frames, "saturation_mean"),
        "oklab_chroma_mean": _mean_of(frames, "oklab_chroma_mean"),
        "oklab_chroma_p90": _mean_of(frames, "oklab_chroma_p90"),
        "oklab_mean": [
            round(float(value), 5)
            for value in np.mean([f["oklab_mean"] for f in frames], axis=0)
        ] if frames else [0.0, 0.0, 0.0],
        "contrast_std": _mean_of(frames, "contrast_std"),
        "contrast_p95_p5": _mean_of(frames, "contrast_p95_p5"),
        "cct_kelvin_median": round(float(np.median(ccts)), 1) if ccts else None,
        "warm_cool_index": _mean_of(frames, "warm_cool_index"),
        "haze_rgb": [round(float(value), 5) for value in haze_mean],
        "radial_luminance": radial,
        "vignette_index": _mean_of(frames, "vignette_index"),
        "outer_to_center_ratio": _mean_of(frames, "outer_to_center_ratio"),
        "radial_slope": _mean_of(frames, "radial_slope"),
        "grain_sigma": _median_of(frames, "grain_sigma"),
        "bloom_halo": _mean_of(frames, "bloom_halo"),
        "bright_fraction": _mean_of(frames, "bright_fraction"),
    }


def _write_outputs(
    frames: list[dict], args: argparse.Namespace, fps: float, source: dict
) -> dict:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    plots = out / "plots"
    plots.mkdir(exist_ok=True)
    boundaries = detect_boundaries(
        frames,
        fps,
        min_section_seconds=args.min_section_seconds,
        explicit_seconds=args.boundaries,
    )
    sections = aggregate_sections(frames, boundaries, fps)
    temporal = temporal_summary(frames, fps)
    analyzed_seconds = len(frames) / fps if fps > 0 else 0.0
    payload = {
        "tool_version": MEASUREMENT_TOOL_RELEASE,
        "label": args.label or "measurement",
        "source": source,
        "analysis_fps": fps,
        "palette_k": args.palette_k,
        "summary": summarize_frames(frames, args.palette_k),
        "temporal": {key: value for key, value in temporal.items() if key != "series"},
        "boundaries_frames": boundaries,
        "boundaries_seconds": [round(index / fps, 3) for index in boundaries],
        "section_change_frames": boundaries[1:-1],
        "fixed_interval_frames": [
            round(step * fps)
            for step in np.arange(args.fixed_interval, analyzed_seconds, args.fixed_interval)
            if round(step * fps) < len(frames)
        ],
        "sections": sections,
        "frames": frames,
    }
    (out / "metrics.json").write_text(
        json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    write_frame_csv(frames, out / "frames.csv")
    write_line_plot(temporal["series"], "mean_luma", "mean display luma over time", boundaries, plots / "luminance_over_time.svg")
    write_line_plot(temporal["series"], "saturation_mean", "mean HSV saturation over time", boundaries, plots / "saturation_over_time.svg")
    write_line_plot(temporal["series"], "contrast_std", "luma std (contrast) over time", boundaries, plots / "contrast_over_time.svg")
    write_line_plot(temporal["series"], "black_fraction", "black pixel fraction over time", boundaries, plots / "black_fraction_over_time.svg")
    write_palette_sheet(payload["summary"]["global_palette"], "global palette (OKLab k-means)", plots / "global_palette.svg")
    write_section_palette_sheet(sections, plots / "section_palettes.svg")
    return payload


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--video", type=Path)
    group.add_argument("--frames-dir", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--analysis-fps", type=float, default=2.0)
    parser.add_argument("--fps", type=float, default=2.0, help="frame rate for --frames-dir")
    parser.add_argument("--start", type=float, default=0.0)
    parser.add_argument("--crop", default="", help="ffmpeg crop W:H:X:Y applied before analysis")
    parser.add_argument("--duration", type=float, default=0.0)
    parser.add_argument("--palette-k", type=int, default=10)
    parser.add_argument("--boundaries", default="", help="comma-separated section start seconds")
    parser.add_argument("--min-section-seconds", type=float, default=3.0)
    parser.add_argument("--fixed-interval", type=float, default=10.0)
    parser.add_argument("--label", default="")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    if not 8 <= args.palette_k <= 12:
        print("palette-k must be between 8 and 12", file=sys.stderr)
        return 2
    args.boundaries = [
        float(value) for value in args.boundaries.split(",") if value.strip()
    ]
    source: dict = {"kind": "video" if args.video else "frames_dir"}
    if args.video:
        path = args.video.resolve()
        source.update(
            {
                "path": str(path),
                "sha256": _sha256_file(path),
                **_video_info(path),
                "start_seconds": args.start,
                "duration_seconds_analyzed": args.duration or None,
                "crop": args.crop or None,
            }
        )
        iterator = _iter_video_frames(path, args.analysis_fps, args.start, args.duration, args.crop)
        fps = args.analysis_fps
    else:
        directory = args.frames_dir.resolve()
        paths = sorted(p for p in directory.iterdir() if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"})
        source.update({"path": str(directory), "frame_count": len(paths)})
        iterator = _iter_frame_dir(directory)
        fps = args.fps
    frames: list[dict] = []
    previous_luma = None
    for index, pixels in enumerate(iterator):
        metrics, previous_luma = frame_metrics(pixels, previous_luma, palette_k=args.palette_k)
        metrics["frame_index"] = index
        metrics["time_seconds"] = round(index / fps, 3)
        frames.append(metrics)
    if not frames:
        print("no frames decoded", file=sys.stderr)
        return 1
    payload = _write_outputs(frames, args, fps, source)
    print(
        f"measured {len(frames)} frames at {fps} fps; sections={len(payload['sections'])} "
        f"out={args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
