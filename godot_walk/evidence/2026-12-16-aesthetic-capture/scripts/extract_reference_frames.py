"""Extract #417 fixed-interval and section-change reference frames (runtime only).

The full-resolution PNGs stay in the runtime capture folder; the evidence
directory records the manifest and <=320 px thumbnails only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _extract(video: Path, time_seconds: float, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-ss", f"{time_seconds:.3f}",
            "-i", str(video), "-frames:v", "1", str(destination),
        ],
        check=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--metrics", type=Path, required=True)
    parser.add_argument("--runtime-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    metrics = json.loads(args.metrics.read_text(encoding="utf-8"))
    fps = float(metrics["analysis_fps"])
    fixed_times = [round(index / fps, 3) for index in metrics["fixed_interval_frames"]]
    section_times = metrics["boundaries_seconds"][1:-1]
    fixed_dir = args.runtime_dir / "fixed_interval"
    section_dir = args.runtime_dir / "section_changes"
    fixed_files, section_files = [], []
    for time_seconds in fixed_times:
        destination = fixed_dir / f"fixed_{time_seconds:07.2f}s.png"
        _extract(args.video, time_seconds, destination)
        fixed_files.append({"time_seconds": time_seconds, "path": str(destination), "sha256": _sha256(destination)})
    for time_seconds in section_times:
        destination = section_dir / f"section_change_{time_seconds:07.2f}s.png"
        _extract(args.video, time_seconds, destination)
        section_files.append({"time_seconds": time_seconds, "path": str(destination), "sha256": _sha256(destination)})
    manifest = {
        "schema_version": 1,
        "source_video": str(args.video),
        "source_video_sha256": _sha256(args.video),
        "analysis_fps": fps,
        "fixed_interval_seconds": 10.0,
        "fixed_interval_frames": fixed_files,
        "section_change_frames": section_files,
        "note": "Full frames stay runtime-only; only <=320 px thumbnails are committed.",
    }
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"extracted fixed={len(fixed_files)} section={len(section_files)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
