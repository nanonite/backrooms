#!/usr/bin/env python3
"""Extract the two independent #376-style samplings of the 1080p clip.

The recipe is unchanged from #376/#383: 20 decoded source frames per sampling
(15 train, 2 near, 3 far) in chronological order, two disjoint samplings with
different phases.  The window is the #394 44.0-48.0 s textured section, so the
same footage is measured and fused.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SCRIPT_DIR = ROOT / "godot_walk/scripts"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import fusion_common as common
from splat_route_execution import extract_frames
from splat_route_scoring import FrameSpec, frame_set_sha256, plan_frames


def sample_indices(
    start: int, end: int, count: int = common.FRAMES_PER_SAMPLE
) -> list[int]:
    if count < 3:
        raise ValueError("a sample needs at least three frames")
    if end <= start:
        raise ValueError("end must be after start")
    return [
        round(start + index * (end - start) / (count - 1)) for index in range(count)
    ]


def sample_plan(label: str) -> tuple[FrameSpec, ...]:
    ranges = {"A": common.SAMPLE_A, "B": common.SAMPLE_B}
    if label not in ranges:
        raise ValueError(f"unknown sample label: {label}")
    indices = sample_indices(*ranges[label])
    return plan_frames(indices[:15], indices[15:17], indices[17:])


def write_contact_sheet(frames: list[Path], output: Path) -> None:
    import cv2
    import numpy as np

    thumbnails = []
    for path in sorted(frames)[:8]:
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        image = cv2.resize(image, (480, 270), interpolation=cv2.INTER_AREA)
        thumbnails.append(image)
    rows = [
        np.concatenate(thumbnails[index : index + 4], axis=1)
        for index in range(0, 8, 4)
    ]
    sheet = np.concatenate(rows, axis=0)
    cv2.imwrite(str(output), sheet)


def prepare(labels: tuple[str, ...] = ("A", "B")) -> dict:
    common.ensure_runtime()
    records = {}
    for label in labels:
        frames = sample_plan(label)
        output = common.DERIVED / "samples" / label / "frames"
        if output.exists():
            raise SystemExit(f"refusing to overwrite existing sampling: {output}")
        manifest = extract_frames(common.CLIP, frames, output)
        manifest["sample_label"] = label
        manifest["segment"] = {
            "start_frame": common.WINDOW_START_FRAME,
            "end_frame": common.WINDOW_END_FRAME,
            "start_seconds": common.WINDOW_START_FRAME / 30.0,
            "end_seconds": common.WINDOW_END_FRAME / 30.0,
        }
        manifest["frame_set_sha256"] = frame_set_sha256(frames)
        (output / "extraction_manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
        )
        chronology = common.DERIVED / "samples" / label / "chrono"
        chronology.mkdir()
        for position, record in enumerate(
            sorted(manifest["frames"], key=lambda item: item["source_index"])
        ):
            shutil.copy2(
                record["path"],
                chronology
                / f"frame_{position:02d}_idx{record['source_index']:04d}.png",
            )
        write_contact_sheet(
            sorted(chronology.glob("*.png")),
            common.DERIVED / "contact_sheets" / f"cathedral_{label}_contact.jpg",
        )
        records[label] = {
            "frame_set_sha256": manifest["frame_set_sha256"],
            "frame_count": len(frames),
            "indices": [spec.source_index for spec in frames],
            "chrono_dir": str(chronology),
        }
    return records


def main() -> int:
    records = prepare()
    common.write_json(
        common.PROVENANCE / "samples.json",
        {
            "issue": 396,
            "clip": str(common.CLIP),
            "clip_sha256": common.sha256_file(common.CLIP),
            "window": {
                "start_frame": common.WINDOW_START_FRAME,
                "end_frame": common.WINDOW_END_FRAME,
                "note": "the #394 44.0-48.0 s window, fixed before solving",
            },
            "samples": records,
        },
    )
    print(json.dumps(records, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
