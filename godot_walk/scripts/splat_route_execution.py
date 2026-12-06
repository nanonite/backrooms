"""Runtime execution helpers for the dual-route splat stage (#351).

Everything here writes under the operator's runtime root, outside the repository:
decoded frames, VGGT exports, COLMAP databases, Splatfacto runs and render
montages. The helpers only shell out; they never import torch or pycolmap.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image
from splat_route_scoring import FrameSpec

VGGT_EXPORT_SCRIPT = "godot_walk/scripts/run_vggt_gsplat_pilot.py"
COLMAP_ROUTE_SCRIPT = "godot_walk/scripts/colmap_route.py"
TRAIN_SCRIPT = "scripts/splat_pipeline/train_splatfacto.sh"


class RouteExecutionError(RuntimeError):
    """A runtime step failed and the stage cannot continue honestly."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require_new_directory(path: Path) -> None:
    if path.exists() or path.is_symlink():
        raise RouteExecutionError(f"refusing to overwrite runtime directory: {path}")
    path.mkdir(parents=True)


def probe_video(video: Path) -> dict[str, Any]:
    """Read source metadata with ffprobe, matching the source-library probe."""
    completed = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(video),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    payload = json.loads(completed.stdout)
    stream = next(
        item for item in payload["streams"] if item.get("codec_type") == "video"
    )
    numerator, denominator = map(int, stream["r_frame_rate"].split("/"))
    return {
        "width": int(stream["width"]),
        "height": int(stream["height"]),
        "fps": numerator / denominator,
        "frame_count": int(stream["nb_frames"]),
        "duration_seconds": float(payload["format"]["duration"]),
    }


def _decode_frame(video: Path, index: int, destination: Path) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(video),
            "-vf",
            f"select=eq(n\\,{index})",
            "-frames:v",
            "1",
            "-vsync",
            "0",
            str(destination),
        ],
        check=True,
        timeout=120,
    )


def extract_frames(
    video: Path, frames: Sequence[FrameSpec], output_dir: Path
) -> dict[str, Any]:
    """Decode the plan's source indices into split-labelled PNG frames."""
    require_new_directory(output_dir)
    metadata = probe_video(video)
    records: list[dict[str, Any]] = []
    for spec in frames:
        destination = output_dir / spec.filename
        _decode_frame(video, spec.source_index, destination)
        with Image.open(destination) as image:
            if image.size != (metadata["width"], metadata["height"]):
                raise RouteExecutionError(
                    f"source index {spec.source_index} decoded at {image.size}, "
                    f"expected {(metadata['width'], metadata['height'])}"
                )
        records.append(
            {
                **spec.to_dict(),
                "path": str(destination),
                "sha256": sha256_file(destination),
                "timestamp_seconds": spec.source_index / metadata["fps"],
                "decode_operation": "direct_source_video_decode_no_resize_or_edit",
            }
        )
    manifest = {
        "schema_version": 1,
        "source_video": str(video),
        "source_video_sha256": sha256_file(video),
        "metadata": metadata,
        "decoder": "ffmpeg select by decoded zero-based frame index",
        "created_at_utc": utc_now(),
        "frames": records,
    }
    manifest_path = output_dir / "extraction_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def run_measured(
    *,
    label: str,
    command: Sequence[str],
    output: Path,
    log_path: Path,
    measure_script: Path,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Run a command under the #347 VRAM sampler, keeping a full log."""
    output.parent.mkdir(parents=True, exist_ok=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    wrapped = [
        sys.executable,
        "-I",
        str(measure_script),
        "measure",
        "--label",
        label,
        "--output",
        str(output),
        "--",
        *command,
    ]
    started = time.time()
    completed = subprocess.run(
        wrapped, capture_output=True, text=True, env=env, timeout=7200, check=False
    )
    log_path.write_text(
        f"$ {' '.join(command)}\n\n--- stdout ---\n{completed.stdout}\n"
        f"--- stderr ---\n{completed.stderr}\n",
        encoding="utf-8",
    )
    if not output.is_file():
        raise RouteExecutionError(
            f"measure wrapper wrote no record for {label}; see {log_path}"
        )
    record = json.loads(output.read_text(encoding="utf-8"))
    record["wall_seconds"] = round(time.time() - started, 2)
    return record


def export_vggt(
    *,
    repo_root: Path,
    vggt_python: Path,
    vggt_root: Path,
    model_path: Path,
    images_dir: Path,
    output_dir: Path,
    max_points: int,
    depth_chunk: int,
    run_dir: Path,
) -> dict[str, Any]:
    """Run the #347 dense export with bf16 and the requested depth chunk."""
    environment = os.environ.copy()
    environment.update(
        {
            "PYTHONNOUSERSITE": "1",
            "HF_HUB_OFFLINE": "1",
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True",
        }
    )
    command = [
        str(vggt_python),
        "-I",
        str(repo_root / VGGT_EXPORT_SCRIPT),
        "export",
        "--vggt-root",
        str(vggt_root),
        "--model-path",
        str(model_path),
        "--images-dir",
        str(images_dir),
        "--output-dir",
        str(output_dir),
        "--dtype",
        "bf16",
        "--depth-chunk",
        str(depth_chunk),
        "--max-points",
        str(max_points),
    ]
    measured = run_measured(
        label="vggt_export",
        command=command,
        output=run_dir / "measure" / "vggt_export.json",
        log_path=run_dir / "logs" / "vggt_export.log",
        measure_script=repo_root / VGGT_EXPORT_SCRIPT,
        env=environment,
    )
    if measured.get("exit_code") != 0:
        raise RouteExecutionError(
            f"VGGT export failed with exit code {measured.get('exit_code')}"
        )
    metadata = json.loads((output_dir / "export_meta.json").read_text(encoding="utf-8"))
    metadata["measure"] = measured
    return metadata


def run_colmap(
    *,
    repo_root: Path,
    colmap_python: Path,
    images_dir: Path,
    work_dir: Path,
    mode: str,
    run_dir: Path,
) -> dict[str, Any]:
    """Run one COLMAP matcher through :mod:`colmap_route`."""
    command = [
        str(colmap_python),
        str(repo_root / COLMAP_ROUTE_SCRIPT),
        mode,
        str(images_dir),
        str(work_dir),
    ]
    measured = run_measured(
        label=f"colmap_{mode}",
        command=command,
        output=run_dir / "measure" / f"colmap_{mode}.json",
        log_path=run_dir / "logs" / f"colmap_{mode}.log",
        measure_script=repo_root / VGGT_EXPORT_SCRIPT,
    )
    if measured.get("exit_code") != 0:
        raise RouteExecutionError(
            f"COLMAP {mode} failed with exit code {measured.get('exit_code')}"
        )
    result = json.loads((work_dir / "result.json").read_text(encoding="utf-8"))
    result["measure"] = measured
    return result
