#!/usr/bin/env python3
"""Render the #387 matched before/after captures for both candidate rooms.

Four scenes, one pose list each pair:

* canyon before: ``slot-canyon-loft-v2`` (the #385 candidate)
* canyon after:  ``slot-canyon-pixel-v1`` (this task)
* hall before:   ``industrial-hall-loft-v1`` (the #383 candidate)
* hall after:    ``industrial-hall-pixel-v1`` (this task)

The harness reads the pose list from each room's own spec; the candidate spec
copies the base room's matched poses verbatim, so the two manifests per room are
pose-for-pose identical by construction.

The shared capture guard is evaluated and recorded, never bypassed silently.
The task-387 operator direction permits render captures on the GPU at
``DISPLAY=:1``.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-09-pixel-art-detail"
CANYON = ROOT / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
HALL = ROOT / "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms"
RECEIPT = EVIDENCE / "provenance/render_runs.json"
HARNESS = "res://evidence/2026-12-09-pixel-art-detail/fixture/pixel_capture.gd"

sys.path.insert(0, str(ROOT / "godot_walk/scripts"))

RUNS = [
    {
        "label": "canyon_before_385",
        "room": CANYON / "slot-canyon-loft-v2",
        "output": EVIDENCE / "captures/canyon_before",
    },
    {
        "label": "canyon_after_387",
        "room": CANYON / "slot-canyon-pixel-v1",
        "output": CANYON / "slot-canyon-pixel-v1/captures",
    },
    {
        "label": "hall_before_383",
        "room": HALL / "industrial-hall-loft-v1",
        "output": EVIDENCE / "captures/hall_before",
    },
    {
        "label": "hall_after_387",
        "room": HALL / "industrial-hall-pixel-v1",
        "output": HALL / "industrial-hall-pixel-v1/captures",
    },
]


def gpu_snapshot() -> dict:
    try:
        output = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=memory.used,memory.total,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        used, total, utilization = [int(value.strip()) for value in output.split(",")]
        return {
            "memory_used_mib": used,
            "memory_total_mib": total,
            "utilization_percent": utilization,
        }
    except (OSError, subprocess.CalledProcessError, ValueError):
        return {}


def guard_block() -> dict:
    import psx_design_round_resources

    try:
        return {
            "status": "passed",
            "detail": psx_design_round_resources.check_capture_headroom(),
        }
    except RuntimeError as error:
        return {"status": "blocked", "reason": str(error)}


def run(entry: dict) -> dict:
    room: Path = entry["room"]
    output: Path = entry["output"]
    if output.exists():
        shutil.rmtree(output)
    destination = "res://" + str(output.relative_to(ROOT / "godot_walk"))
    command = [
        "godot4",
        "--path",
        "godot_walk",
        "--script",
        HARNESS,
        "--",
        f"--scene=res://{room.relative_to(ROOT / 'godot_walk')}/room.tscn",
        f"--spec=res://{room.relative_to(ROOT / 'godot_walk')}/geometry_spec.json",
        f"--out={destination}",
    ]
    environment = dict(os.environ)
    environment["DISPLAY"] = ":1"
    before = gpu_snapshot()
    started = time.monotonic()
    completed = subprocess.run(
        command,
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=900,
        check=False,
    )
    elapsed = round(time.monotonic() - started, 3)
    after = gpu_snapshot()
    return {
        "label": entry["label"],
        "command": command,
        "display": ":1",
        "return_code": completed.returncode,
        "stdout_tail": completed.stdout.strip().splitlines()[-3:],
        "stderr_tail": completed.stderr.strip().splitlines()[-3:],
        "elapsed_seconds": elapsed,
        "gpu_before": before,
        "gpu_after": after,
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(arguments)
    receipt = {
        "schema_version": 1,
        "issue": 387,
        "note": (
            "The shared capture guard is recorded. The task-387 operator "
            "direction permits render captures on the GPU at DISPLAY=:1; the "
            "captures are observations for the operator walk, not approval."
        ),
        "guard": guard_block(),
        "operator_permission": (
            "Task 387 operator direction: render captures allowed (GPU free now, "
            "DISPLAY :1)."
        ),
        "runs": [run(entry) for entry in RUNS],
    }
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(f"WROTE {RECEIPT.relative_to(ROOT)}")
    failures = []
    for record in receipt["runs"]:
        print(
            f"  {record['label']}: exit {record['return_code']} {record['elapsed_seconds']} s"
        )
        if record["return_code"] != 0:
            failures.append(record["label"])
    if failures:
        print("FAILED " + ", ".join(failures))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
