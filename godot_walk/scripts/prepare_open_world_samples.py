"""Prepare the two independent #355 samplings of the Antelope segment.

The extraction is a thin, reproducible wrapper around the existing
``splat_route_execution.extract_frames`` decoder.  The frame plans are kept as
plain integers so they can be unit-tested without ffmpeg or a video file.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from splat_route_execution import extract_frames
from splat_route_scoring import FrameSpec, frame_set_sha256, plan_frames

DEFAULT_VIDEO = Path(
    "data/videos/Antelope Canyon in 4K - World's Most Iconic Slot Canyon - UHD 4K.mp4"
)
SEGMENT_START = 941
SEGMENT_END = 1229
FRAMES_PER_SAMPLE = 20
SAMPLE_RANGES = {"A": (941, 1229), "B": (947, 1223)}
CUT_AFTER_SECONDS = 41.2078


def sample_indices(start: int, end: int, count: int = FRAMES_PER_SAMPLE) -> list[int]:
    """Uniform source-frame indices, inclusive of both ends."""
    if count < 3:
        raise ValueError("a sample needs at least three frames")
    if end <= start:
        raise ValueError("end must be after start")
    return [
        round(start + index * (end - start) / (count - 1)) for index in range(count)
    ]


def sample_plan(label: str) -> tuple[FrameSpec, ...]:
    """Build the 15/2/3 train/near/far plan for one sampling."""
    if label not in SAMPLE_RANGES:
        raise ValueError(f"unknown sample label: {label}")
    indices = sample_indices(*SAMPLE_RANGES[label])
    return plan_frames(indices[:15], indices[15:17], indices[17:])


def prepare(video: Path, out_root: Path, labels: tuple[str, ...] = ("A", "B")) -> dict:
    """Extract every sampling under ``out_root/<label>/frames``."""
    records = {}
    for label in labels:
        frames = sample_plan(label)
        output = out_root / label / "frames"
        if output.exists():
            raise SystemExit(f"refusing to overwrite existing sampling: {output}")
        manifest = extract_frames(video, frames, output)
        manifest["sample_label"] = label
        manifest["segment"] = {
            "start_frame": SEGMENT_START,
            "end_frame": SEGMENT_END,
            "cut_after_seconds": CUT_AFTER_SECONDS,
        }
        manifest["frame_set_sha256"] = frame_set_sha256(frames)
        (output / "extraction_manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        chronology = out_root / label / "chrono"
        chronology.mkdir()
        for position, record in enumerate(
            sorted(manifest["frames"], key=lambda item: item["source_index"])
        ):
            shutil.copy2(
                record["path"],
                chronology
                / f"frame_{position:02d}_idx{record['source_index']:04d}.png",
            )
        records[label] = {
            "frame_set_sha256": manifest["frame_set_sha256"],
            "frame_count": len(frames),
            "indices": [spec.source_index for spec in frames],
        }
    return records


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, default=DEFAULT_VIDEO)
    parser.add_argument("--out-root", type=Path, required=True)
    parser.add_argument(
        "--labels", nargs="+", default=["A", "B"], choices=list(SAMPLE_RANGES)
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    records = prepare(args.video, args.out_root, tuple(args.labels))
    print(json.dumps(records, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
