"""Run and measure #373's named-pose render captures.

The capture itself is one Godot invocation per scene, camera mode, resolution
and shell mode. This module owns the command line, the log, the manifest check
and the per-image measurement that answers "does the intended play resolution
show black tiles?".

The measurement is deliberately simple and repeatable: a pixel is *black* when
all three channels are at most 3 (the scene's void clear colour is about
8/9/10, so it is not counted); a *tile* is a black connected component of at
least 64 pixels that does not touch the frame border, fills at least 80 % of its
own bounding box and has a roughly square aspect. A border-touching black
region is reported as void, not as a tile, because a missing room edge and a
scattered resolve tile are different defects.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

REPO_ROOT = Path(__file__).resolve().parents[2]
GODOT_PROJECT = REPO_ROOT / "godot_walk"
CAPTURE_SCRIPT = "res://scripts/capture_named_poses.gd"
VIRTUAL_DISPLAY_WRAPPER = REPO_ROOT / "godot_walk/scripts/virtual_display.sh"
OPERATOR_DISPLAYS = {":0", ":1"}

BLACK_MAX_CHANNEL = 3
DARK_MAX_CHANNEL = 16
MIN_TILE_AREA = 64
MIN_TILE_FILL = 0.80
MIN_TILE_ASPECT = 0.50
MAX_TILE_ASPECT = 2.0
MAX_TILE_FRACTION = 0.02


class CaptureError(RuntimeError):
    """A capture could not be produced or its manifest did not match."""


@dataclass(frozen=True)
class CaptureJob:
    label: str
    scene: str
    poses_path: Path
    out_dir: Path
    camera: str
    width: int
    height: int
    shell_glb: str = ""
    hide_splat: bool = False


def _virtual_display_command(
    command: list[str], display: str | None, log_dir: Path
) -> tuple[list[str], dict[str, str]]:
    """Wrap a GPU command in the #414 virtual-display helper."""
    env = os.environ.copy()
    for key in ("DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY"):
        env.pop(key, None)
    if display is not None:
        if display in OPERATOR_DISPLAYS:
            raise CaptureError(
                "refusing the operator display; omit --display or pass a private display >= :90"
            )
        if not re.fullmatch(r":\d+", display) or int(display[1:]) < 90:
            raise CaptureError(
                f"display {display!r} is not a private high display (>= :90); "
                "omit --display to use the virtual-display helper"
            )
        env["DISPLAY"] = display
        return command, env
    wrapper = VIRTUAL_DISPLAY_WRAPPER
    if not wrapper.is_file():
        raise CaptureError(f"virtual-display wrapper not found: {wrapper}")
    helper_log_dir = log_dir / "virtual-display"
    helper_log_dir.mkdir(parents=True, exist_ok=True)
    wrapped = [
        str(wrapper),
        "--backend",
        "xvfb",
        "--log-dir",
        str(helper_log_dir),
        "--",
        *command,
    ]
    return wrapped, env


def run_capture(
    job: CaptureJob,
    *,
    godot: str = "godot4",
    display: str | None = None,
    log_dir: Path,
    timeout: int = 1800,
) -> dict:
    """Render one named-pose set and return its manifest."""
    job.out_dir.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{job.label}.log"
    command = [
        godot,
        "--path",
        str(GODOT_PROJECT),
        "--rendering-driver",
        "vulkan",
        "--resolution",
        f"{job.width}x{job.height}",
        "--script",
        CAPTURE_SCRIPT,
        "--",
        f"--scene={job.scene}",
        f"--poses={job.poses_path}",
        f"--out={job.out_dir.resolve()}",
        f"--camera={job.camera}",
    ]
    if job.shell_glb:
        command.append(f"--shell={job.shell_glb}")
    if job.hide_splat:
        command.append("--hide-splat")
    command, env = _virtual_display_command(command, display, log_dir)
    completed = subprocess.run(
        command,
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr)
    manifest_path = job.out_dir / "capture_manifest.json"
    if completed.returncode != 0 or not manifest_path.is_file():
        raise CaptureError(
            f"{job.label}: godot capture failed ({completed.returncode}); "
            f"log {log_path}\n{completed.stdout[-2000:]}\n{completed.stderr[-2000:]}"
        )
    manifest = json.loads(manifest_path.read_text())
    poses = json.loads(Path(job.poses_path).read_text())
    expected = len(poses["poses"])
    captures = manifest.get("captures", [])
    if len(captures) != expected:
        raise CaptureError(f"{job.label}: {len(captures)} captures, expected {expected}")
    if manifest.get("resolution") != [job.width, job.height]:
        raise CaptureError(
            f"{job.label}: manifest resolution {manifest.get('resolution')} "
            f"!= {job.width}x{job.height}"
        )
    for capture in captures:
        path = Path(capture["path"])
        if not path.is_file() or path.stat().st_size == 0:
            raise CaptureError(f"{job.label}: missing capture {path}")
        width, height = png_size(path)
        if (width, height) != (job.width, job.height):
            raise CaptureError(
                f"{job.label}: {path.name} is {width}x{height}, "
                f"expected {job.width}x{job.height}"
            )
    manifest["label"] = job.label
    manifest["log"] = str(log_path)
    return manifest


def png_size(path: Path) -> tuple[int, int]:
    with Path(path).open("rb") as handle:
        header = handle.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise CaptureError(f"not a PNG: {path}")
    return int.from_bytes(header[16:20], "big"), int.from_bytes(header[20:24], "big")


def black_tile_stats(path: Path) -> dict:
    """Measure pure-black regions, split into border void and interior tiles."""
    with Image.open(path) as image:
        pixels = np.asarray(image.convert("RGB"))
    peak = pixels.max(axis=2)
    black = peak <= BLACK_MAX_CHANNEL
    dark = peak <= DARK_MAX_CHANNEL
    labels, count = ndimage.label(black)
    total = int(black.size)
    tiles = 0
    tile_area = 0
    largest_tile = 0
    void_area = 0
    for index, area in enumerate(ndimage.sum(black, labels, range(1, count + 1)), start=1):
        area = int(area)
        if area < MIN_TILE_AREA:
            continue
        rows, columns = np.where(labels == index)
        top, bottom = int(rows.min()), int(rows.max())
        left, right = int(columns.min()), int(columns.max())
        touches_border = top == 0 or left == 0 or bottom == labels.shape[0] - 1 or right == labels.shape[1] - 1
        if touches_border:
            void_area += area
            continue
        height = bottom - top + 1
        width = right - left + 1
        fill = area / float(width * height)
        aspect = width / float(height)
        small_enough = area <= total * MAX_TILE_FRACTION
        if fill >= MIN_TILE_FILL and MIN_TILE_ASPECT <= aspect <= MAX_TILE_ASPECT and small_enough:
            tiles += 1
            tile_area += area
            largest_tile = max(largest_tile, area)
    return {
        "file": str(path),
        "width": int(pixels.shape[1]),
        "height": int(pixels.shape[0]),
        "black_fraction": round(float(black.mean()), 6),
        "dark_fraction": round(float(dark.mean()), 6),
        "black_components": int(count),
        "void_fraction": round(void_area / float(total), 6),
        "tile_count": tiles,
        "tile_area_fraction": round(tile_area / float(total), 6),
        "largest_tile_area": largest_tile,
    }


def analyse_labels(labels: list[tuple[str, Path]]) -> dict:
    """Measure every capture and summarise the 960/1080 comparison."""
    captures = []
    for label, manifest_path in labels:
        manifest = json.loads(Path(manifest_path).read_text())
        for capture in manifest["captures"]:
            stats = black_tile_stats(Path(capture["path"]))
            stats["label"] = label
            stats["pose"] = capture["name"]
            captures.append(stats)
    summary = {}
    for stats in captures:
        key = f"{stats['label']}:{stats['pose']}"
        summary[key] = {
            "resolution": [stats["width"], stats["height"]],
            "black_fraction": stats["black_fraction"],
            "dark_fraction": stats["dark_fraction"],
            "tile_count": stats["tile_count"],
            "tile_area_fraction": stats["tile_area_fraction"],
            "void_fraction": stats["void_fraction"],
        }
    return {
        "schema": "parity_black_tile_analysis_v1",
        "thresholds": {
            "black_max_channel": BLACK_MAX_CHANNEL,
            "dark_max_channel": DARK_MAX_CHANNEL,
            "min_tile_area_px": MIN_TILE_AREA,
            "min_tile_fill": MIN_TILE_FILL,
            "aspect": [MIN_TILE_ASPECT, MAX_TILE_ASPECT],
        },
        "captures": captures,
        "summary": summary,
    }
