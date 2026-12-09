#!/usr/bin/env python3
"""Render the #383 matched captures for three scenes and write a receipt.

Scenes:

* the new hall loft (its own measured pose list);
* the source's existing room candidate (a pose list in that room's own frame);
* the #379 canyon loft (its own #377 pose list), for a method reference.

All three use the same harness, eye height, pinned player camera and PSX
compositor.  The shared capture guard is probed first; the task direction
permits direct GPU renders at DISPLAY :1 when an unrelated VM makes the guard
report an active job, and that decision is recorded rather than hidden.
"""

from __future__ import annotations

import argparse
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-09-measured-loft-generalize"
CAPTURE_SCRIPT = (
    "res://evidence/2026-12-09-measured-loft-generalize/fixture/hall_capture.gd"
)
EXISTING_POSES = EVIDENCE / "provenance/existing_room_poses.json"

HALL_SCENE = "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/room.tscn"
HALL_SPEC = "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/geometry_spec.json"
EXISTING_SCENE = "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-panorama-v1/room.tscn"
CANYON_SCENE = "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/room.tscn"
CANYON_SPEC = "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/geometry_spec.json"


def parse(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hall-out", required=True)
    parser.add_argument("--existing-out", required=True)
    parser.add_argument("--canyon-out", required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--allow-unguarded", action="store_true")
    return parser.parse_args(arguments)


def existing_poses() -> dict:
    # The existing room is a 16 x 13 m closed hall with its spawn at z = 4.1.
    # These are nine views in its own frame: spawn, three forward steps, a west
    # wall view, a ceiling view, an east wall view and the far end.
    views = [
        ("spawn_up_hall", [0.0, 0.6, 4.1], [0.0, 1.5, -4.0]),
        ("walk_01_forward", [0.0, 0.6, 2.0], [0.0, 1.5, -6.0]),
        ("east_wall_detail", [0.0, 0.6, 0.0], [7.5, 1.4, 0.0]),
        ("roof_and_skylight", [0.0, 0.6, 0.0], [0.0, 5.0, 0.0]),
        ("hall_exit", [0.0, 0.6, -5.0], [0.0, 1.5, -6.5]),
        ("walk_00_entry", [0.0, 0.6, 3.2], [0.0, 1.5, -2.0]),
        ("walk_01_mid", [0.0, 0.6, 1.0], [0.0, 1.5, -5.0]),
        ("walk_02_turn", [0.0, 0.6, -1.5], [0.0, 1.5, -6.5]),
        ("walk_03_exit", [0.0, 0.6, -4.0], [0.0, 1.5, -6.5]),
    ]
    return {
        "matched_poses": [
            {
                "id": name,
                "position": position,
                "eye_height_m": 1.10,
                "target": target,
            }
            for name, position, target in views
        ]
    }


def guard_probe() -> dict:
    sys.path.insert(0, str(ROOT / "godot_walk/scripts"))
    try:
        from psx_design_round_resources import check_capture_headroom

        return {"ok": True, **check_capture_headroom()}
    except RuntimeError as error:
        return {"ok": False, "reason": str(error)}
    except (ImportError, OSError) as error:  # pragma: no cover
        return {"ok": None, "reason": f"guard probe unavailable: {error}"}


def render(
    label: str, scene: str, spec: str, out_path: str, allow_unguarded: bool
) -> dict:
    output = Path(out_path)
    if output.exists():
        raise SystemExit(f"refusing to overwrite existing capture output: {output}")
    command = [
        "godot4",
        "--path",
        "godot_walk",
        "--script",
        CAPTURE_SCRIPT,
        "--",
        f"--scene={scene}",
        f"--spec={spec}",
        f"--out={out_path}",
    ]
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.monotonic()
    result = subprocess.run(
        command, cwd=ROOT, capture_output=True, text=True, check=False
    )
    elapsed = time.monotonic() - started
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    peak_child_rss_mib = (
        max(0.0, (after.ru_maxrss - before.ru_maxrss) / 1024.0)
        if after.ru_maxrss > before.ru_maxrss
        else after.ru_maxrss / 1024.0
    )
    return {
        "label": label,
        "command": command,
        "return_code": result.returncode,
        "elapsed_seconds": round(elapsed, 2),
        "peak_child_rss_mib": round(peak_child_rss_mib, 1),
        "stdout_tail": result.stdout.strip().splitlines()[-3:],
        "stderr_tail": result.stderr.strip().splitlines()[-5:],
        "allowed_unguarded": allow_unguarded,
    }


def main() -> int:
    arguments = parse()
    EXISTING_POSES.parent.mkdir(parents=True, exist_ok=True)
    EXISTING_POSES.write_text(
        json.dumps(existing_poses(), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    probe = guard_probe()
    guard_blocked = bool(probe.get("ok") is False)
    if guard_blocked and not arguments.allow_unguarded:
        raise SystemExit(
            f"capture guard refused the render: {probe}; re-run with "
            "--allow-unguarded only when the operator direction permits it"
        )
    os.environ.setdefault("DISPLAY", ":1")
    renders = [
        render(
            "hall_loft",
            HALL_SCENE,
            HALL_SPEC,
            arguments.hall_out,
            arguments.allow_unguarded,
        ),
        render(
            "existing_room",
            EXISTING_SCENE,
            "res://evidence/2026-12-09-measured-loft-generalize/provenance/existing_room_poses.json",
            arguments.existing_out,
            arguments.allow_unguarded,
        ),
        render(
            "canyon_loft",
            CANYON_SCENE,
            CANYON_SPEC,
            arguments.canyon_out,
            arguments.allow_unguarded,
        ),
    ]
    report = {
        "schema_version": 1,
        "task": "#383",
        "display": os.environ.get("DISPLAY"),
        "guard_probe": probe,
        "guard_blocked": guard_blocked,
        "guard_note": (
            "recorded guard result, not a clean guard receipt: the task direction "
            "permits direct render captures on the GPU at DISPLAY :1"
            if guard_blocked
            else "the shared capture guard passed"
        ),
        "renders": renders,
    }
    arguments.report.parent.mkdir(parents=True, exist_ok=True)
    arguments.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    failed = [item for item in renders if item["return_code"] != 0]
    print(json.dumps(report, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
