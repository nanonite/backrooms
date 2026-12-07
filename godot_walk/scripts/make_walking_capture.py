#!/usr/bin/env python3
"""Produce walking-baseline render captures for #355.

The #351 dual-route stage could only judge VGGT on 4 s synthetic clips with
almost no camera translation. This driver renders an accepted corridor along a
real path with heavy overlap at 1080p, then writes a provenance manifest so the
resulting frame set is a first-class source for the route comparison.

Two presets ship:

``corridor_splat_x``
    The accepted corridor splat (``corridor.tscn``), walked along world X at the
    contract's eye height across the reconstructed camera path.
``chevron_corridor_z``
    The accepted two-socket chevron corridor mesh
    (``video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1``), walked
    along its unobstructed central lane from south to north.

Nothing here edits a scene, a frozen file or a library room: the capture renders
read-only and the frames land outside the repository. Small provenance JSON is
written into the evidence directory only when ``--evidence`` is passed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
GODOT_PROJECT = REPO_ROOT / "godot_walk"
CAPTURE_SCRIPT = "res://scripts/capture_walking_path.gd"
DEFAULT_FRAMES = 90
DEFAULT_RESOLUTION = (1920, 1080)
DEFAULT_FOV = 70.0


class CaptureError(RuntimeError):
    """A render capture could not be produced or validated."""


PRESETS: dict[str, dict[str, Any]] = {
    "corridor_splat_x": {
        "scene": "res://scenes/corridor.tscn",
        # The accepted corridor splat's contract: floor -1.271 m, ceiling
        # 1.129 m, so eye height is the midpoint -0.071 m. The reconstructed
        # camera path spans world X from -5.45 to 4.15.
        "y": -0.071,
        "path": [
            (-4.6, 2.89),
            (3.6, 2.89),
        ],
        "look_ahead": 1.0,
        "description": (
            "corridor.tscn (accepted corridor splat) walked along world X at the "
            "contract's mid-clear-height eye level; the reconstructed camera path "
            "spans x -5.45..4.15, so this is a real forward walk of 8.2 m."
        ),
    },
    "chevron_corridor_z": {
        "scene": (
            "res://source_library/sources/video-2671b32f256a4ee7/rooms/"
            "chevron-corridor-v2-north-south-socket/room.tscn"
        ),
        # The room is 4.2 m high with its floor at y=0; the central lane
        # x in [-4.35, 4.35] is unobstructed from z=-10 to z=+10.
        "y": 1.6,
        "path": [
            (0.0, 9.0),
            (0.0, -6.0),
        ],
        "look_ahead": 1.0,
        "description": (
            "video_2671b32f256a4ee7 chevron corridor v2 (accepted, layout-eligible "
            "library room) walked south to north along its central lane; a 15 m "
            "forward walk with the room's own lighting."
        ),
    },
    "chevron_cross_corridor_z": {
        "scene": (
            "res://source_library/sources/video-61b91dbeb9026dc7/rooms/"
            "chevron-cross-corridor-v2-north-south-socket/room.tscn"
        ),
        "y": 1.6,
        "path": [
            (0.0, 9.0),
            (0.0, -6.0),
        ],
        "look_ahead": 1.0,
        "description": (
            "video_61b91dbeb9026dc7 chevron cross corridor v2 (accepted, "
            "layout-eligible library room) walked south to north along its central "
            "lane; a 15 m forward walk."
        ),
    },
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def path_plan(preset: str, frames: int, resolution: tuple[int, int]) -> dict[str, Any]:
    config = PRESETS[preset]
    x0, z0 = config["path"][0]
    x1, z1 = config["path"][1]
    eye = float(config["y"])
    ahead = float(config["look_ahead"])
    # Look along the travel direction in the horizontal plane.
    span = ((x1 - x0) ** 2 + (z1 - z0) ** 2) ** 0.5
    dx = (x1 - x0) / span if span else 0.0
    dz = (z1 - z0) / span if span else 0.0
    waypoints = [
        {
            "position": [x0, eye, z0],
            "look_at": [x0 + dx * ahead, eye, z0 + dz * ahead],
        },
        {
            "position": [x1, eye, z1],
            "look_at": [x1 + dx * ahead, eye, z1 + dz * ahead],
        },
    ]
    return {
        "resolution": list(resolution),
        "fov": DEFAULT_FOV,
        "frames": frames,
        "travel_metres": round(span, 3),
        "waypoints": waypoints,
    }


def run_capture(
    *,
    preset: str,
    out_dir: Path,
    frames: int,
    resolution: tuple[int, int],
    godot: str = "godot4",
) -> dict[str, Any]:
    if preset not in PRESETS:
        raise CaptureError(f"unknown preset {preset!r}; choose from {sorted(PRESETS)}")
    config = PRESETS[preset]
    out_dir.mkdir(parents=True, exist_ok=True)
    plan_path = out_dir.parent / f"{out_dir.name}.path.json"
    plan = path_plan(preset, frames, resolution)
    plan["scene"] = config["scene"]
    plan_path.write_text(json.dumps(plan, indent=2) + "\n")

    command = [
        godot,
        "--path",
        str(GODOT_PROJECT),
        "--rendering-driver",
        "vulkan",
        "--resolution",
        f"{resolution[0]}x{resolution[1]}",
        "--script",
        CAPTURE_SCRIPT,
        "--",
        f"--scene={config['scene']}",
        f"--path-json={plan_path}",
        f"--out={out_dir.resolve()}",
    ]
    completed = subprocess.run(
        command,
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=1800,
        check=False,
    )
    if completed.returncode != 0:
        raise CaptureError(
            f"godot capture failed ({completed.returncode}):\n"
            f"{completed.stdout[-2000:]}\n{completed.stderr[-2000:]}"
        )
    return validate(out_dir, plan, preset=preset, config=config, frames=frames)


def validate(
    out_dir: Path,
    plan: dict[str, Any],
    *,
    preset: str,
    config: dict[str, Any],
    frames: int,
) -> dict[str, Any]:
    manifest_path = out_dir / "frames_manifest.json"
    if not manifest_path.is_file():
        raise CaptureError(f"capture wrote no frames manifest at {manifest_path}")
    receipt = json.loads(manifest_path.read_text())
    captures = receipt.get("captures", [])
    if len(captures) != frames:
        raise CaptureError(f"expected {frames} frames, got {len(captures)}")
    width, height = plan["resolution"]
    for capture in captures:
        path = Path(capture["path"])
        if not path.is_file() or path.stat().st_size == 0:
            raise CaptureError(f"frame missing or empty: {path}")
    # Confirm image dimensions from the first PNG header without a dependency.
    first = Path(captures[0]["path"])
    with first.open("rb") as handle:
        header = handle.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise CaptureError(f"not a PNG: {first}")
    got_w = int.from_bytes(header[16:20], "big")
    got_h = int.from_bytes(header[20:24], "big")
    if (got_w, got_h) != (width, height):
        raise CaptureError(f"frame is {got_w}x{got_h}, expected {width}x{height}")

    frames_with_hash = [
        {
            "index": capture["index"],
            "file": capture["file"],
            "sha256": capture["sha256"],
            "position": capture["position"],
            "look_at": capture["look_at"],
        }
        for capture in captures
    ]
    frame_set_hash = hashlib.sha256(
        "".join(entry["sha256"] for entry in frames_with_hash).encode()
    ).hexdigest()
    scene_path = config["scene"]
    provenance = {
        "schema": "walking_baseline_capture_v1",
        "preset": preset,
        "scene": scene_path,
        "engine_version": receipt.get("engine_version"),
        "rendering_driver": receipt.get("rendering_driver"),
        "resolution": [width, height],
        "frames": len(frames_with_hash),
        "travel_metres": plan["travel_metres"],
        "frame_set_sha256": frame_set_hash,
        "description": config["description"],
        "frames_detail": frames_with_hash,
    }
    (out_dir / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")
    return provenance


def write_evidence(provenance: dict[str, Any], evidence_dir: Path) -> Path:
    evidence_dir.mkdir(parents=True, exist_ok=True)
    target = evidence_dir / f"capture-{provenance['preset']}.json"
    target.write_text(json.dumps(provenance, indent=2) + "\n")
    return target


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("preset", choices=sorted(PRESETS))
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--frames", type=int, default=DEFAULT_FRAMES)
    parser.add_argument("--width", type=int, default=DEFAULT_RESOLUTION[0])
    parser.add_argument("--height", type=int, default=DEFAULT_RESOLUTION[1])
    parser.add_argument("--godot", default="godot4")
    parser.add_argument("--evidence", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not 2 <= args.frames <= 400:
        print("frames must be between 2 and 400", file=sys.stderr)
        return 2
    try:
        provenance = run_capture(
            preset=args.preset,
            out_dir=args.out_dir,
            frames=args.frames,
            resolution=(args.width, args.height),
            godot=args.godot,
        )
    except (CaptureError, subprocess.TimeoutExpired) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    if args.evidence:
        target = write_evidence(provenance, args.evidence)
        print(f"wrote {target}")
    print(
        f"{args.preset}: {provenance['frames']} frames, "
        f"{provenance['travel_metres']} m travel, "
        f"{provenance['frame_set_sha256'][:16]}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
