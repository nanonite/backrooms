#!/usr/bin/env python3
"""Embed four sampled frames per video clip and compare with the video embedding."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from spike_common import (
    EVIDENCE_DIR,
    REPO_ROOT,
    embed,
    load_model,
    save_json,
    vram_guard,
)


def extract_frames(clip: Path, clip_id: str) -> list[Path]:
    output_dir = EVIDENCE_DIR / "captures" / "video_frames"
    output_dir.mkdir(parents=True, exist_ok=True)
    pattern = output_dir / f"{clip_id}_%02d.png"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(clip),
            "-vf",
            "fps=1,scale=640:-2",
            str(pattern),
        ],
        check=True,
    )
    return sorted(output_dir.glob(f"{clip_id}_*.png"))


def main() -> None:
    vram_guard(required_gib=4.0)
    payload = json.loads(
        (EVIDENCE_DIR / "results" / "video_embeddings.v1.json").read_text(
            encoding="utf-8"
        )
    )
    model = load_model()
    items = []
    for item in payload["items"]:
        clip = REPO_ROOT / item["clip_path"]
        frames = extract_frames(clip, item["id"])
        vectors = [embed(model, {"image": str(frame)}) for frame in frames]
        mean = sum(vectors) / len(vectors)
        items.append(
            {
                **item,
                "frame_paths": [str(frame.relative_to(REPO_ROOT)) for frame in frames],
                "frame_vectors": [
                    [round(float(value), 7) for value in vector] for vector in vectors
                ],
                "mean_frame_vector": [round(float(value), 7) for value in mean],
            }
        )
    save_json(
        EVIDENCE_DIR / "results" / "video_embeddings.v1.json",
        {"schema_version": 1, "model_id": payload["model_id"], "items": items},
    )
    print(
        json.dumps(
            {
                "videos": len(items),
                "frames": sum(len(item["frame_paths"]) for item in items),
            }
        )
    )


if __name__ == "__main__":
    main()
