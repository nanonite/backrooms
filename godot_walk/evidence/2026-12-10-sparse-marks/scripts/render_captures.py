#!/usr/bin/env python3
"""Render the #393 matched captures: base swatch, #387 grain, sparse marks.

Five arms plus one repeat of the sparse arm, each at the three poses the #389
note recommends (close wall, walking, grazing) and each through the project PSX
compositor (``pixel_size 3``, ``color_levels 24``):

* A  ``slot-canyon-loft-v2``        - the #385 base swatch;
* B  ``slot-canyon-pixel-v1``       - the #387 grain;
* C  ``slot-canyon-sparse-marks-v1``- sparse connected strata clusters;
* H  ``slot-canyon-sparse-marks-half-v1`` - the same marks at half the budget;
* P  ``slot-canyon-sparse-palette-v1`` - C plus a 16-entry palette;
* F  ``slot-canyon-sparse-rgb555-v1``  - C plus an RGB555 framebuffer pass;
* C2 ``slot-canyon-sparse-marks-v1`` again, for the dither-variation estimate.

The harness reads the pose list from each room's own spec; every candidate spec
copies the base room's matched poses verbatim, so the manifests are pose-for-pose
identical by construction.

The shared capture guard is evaluated and recorded, never bypassed silently.
The task-393 operator direction permits render captures on the GPU at
``DISPLAY=:1`` without touching other processes.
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
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-sparse-marks"
CANYON = ROOT / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
RECEIPT = EVIDENCE / "provenance/render_runs.json"
HARNESS = "res://evidence/2026-12-10-sparse-marks/fixture/sparse_capture.gd"
POSES = "west_wall_strata,walk_01_mid,bend_exit"

sys.path.insert(0, str(ROOT / "godot_walk/scripts"))

RUNS = [
    {
        "label": "arm_a_base",
        "tag": "A base #385 swatch",
        "room": CANYON / "slot-canyon-loft-v2",
        "output": EVIDENCE / "captures/arm_a_base",
    },
    {
        "label": "arm_b_grain",
        "tag": "B #387 grain",
        "room": CANYON / "slot-canyon-pixel-v1",
        "output": EVIDENCE / "captures/arm_b_grain",
    },
    {
        "label": "arm_c_sparse",
        "tag": "C sparse connected strata clusters",
        "room": CANYON / "slot-canyon-sparse-marks-v1",
        "output": EVIDENCE / "captures/arm_c_sparse",
    },
    {
        "label": "arm_c_half",
        "tag": "C-half sparse marks at half the budget",
        "room": CANYON / "slot-canyon-sparse-marks-half-v1",
        "output": EVIDENCE / "captures/arm_c_half",
    },
    {
        "label": "arm_c_palette16",
        "tag": "C + 16-entry per-surface palette",
        "room": CANYON / "slot-canyon-sparse-palette-v1",
        "output": EVIDENCE / "captures/arm_c_palette16",
    },
    {
        "label": "arm_c_rgb555",
        "tag": "C + RGB555 framebuffer approximation",
        "room": CANYON / "slot-canyon-sparse-rgb555-v1",
        "output": EVIDENCE / "captures/arm_c_rgb555",
    },
    {
        "label": "arm_c_sparse_repeat",
        "tag": "C repeat, same room and seed",
        "room": CANYON / "slot-canyon-sparse-marks-v1",
        "output": EVIDENCE / "captures/arm_c_sparse_repeat",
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


def command_for(entry: dict) -> list[str]:
    room: Path = entry["room"]
    destination = "res://" + str(entry["output"].relative_to(ROOT / "godot_walk"))
    return [
        "godot4",
        "--path",
        "godot_walk",
        "--script",
        HARNESS,
        "--",
        f"--scene=res://{room.relative_to(ROOT / 'godot_walk')}/room.tscn",
        f"--spec=res://{room.relative_to(ROOT / 'godot_walk')}/geometry_spec.json",
        f"--out={destination}",
        f"--poses={POSES}",
        f"--tag={entry['tag']}",
    ]


def run(entry: dict) -> dict:
    output: Path = entry["output"]
    if output.exists():
        shutil.rmtree(output)
    command = command_for(entry)
    environment = dict(os.environ)
    environment["DISPLAY"] = ":1"
    before = gpu_snapshot()
    started = time.monotonic()
    try:
        completed = subprocess.run(
            command,
            cwd=ROOT,
            env=environment,
            capture_output=True,
            text=True,
            timeout=900,
            check=False,
        )
        return_code = completed.returncode
        stdout = completed.stdout
        stderr = completed.stderr
    except subprocess.TimeoutExpired as error:
        return_code = -1
        stdout = (
            (error.stdout or b"").decode()
            if isinstance(error.stdout, bytes)
            else (error.stdout or "")
        )
        stderr = "timeout"
    elapsed = round(time.monotonic() - started, 3)
    after = gpu_snapshot()
    return {
        "label": entry["label"],
        "tag": entry["tag"],
        "room": str(entry["room"].relative_to(ROOT)),
        "output": str(output.relative_to(ROOT)),
        "command": command,
        "display": ":1",
        "return_code": return_code,
        "stdout_tail": stdout.strip().splitlines()[-3:],
        "stderr_tail": stderr.strip().splitlines()[-3:],
        "elapsed_seconds": elapsed,
        "gpu_before": before,
        "gpu_after": after,
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(arguments)
    receipt = {
        "schema_version": 1,
        "issue": 393,
        "note": (
            "The shared capture guard is recorded. The task-393 operator "
            "direction permits render captures on the GPU at DISPLAY=:1 with "
            "the #346 VRAM guard read; the captures are observations for the "
            "operator walk, not approval."
        ),
        "poses": POSES.split(","),
        "guard": guard_block(),
        "operator_permission": (
            "Task 393 operator direction: render captures allowed (GPU, "
            "DISPLAY :1; another process may share the GPU and is never touched)."
        ),
        "runs": [run(entry) for entry in RUNS],
    }
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(f"WROTE {RECEIPT.relative_to(ROOT)}")
    failures = []
    for record in receipt["runs"]:
        print(
            f"  {record['label']}: exit {record['return_code']} "
            f"{record['elapsed_seconds']} s"
        )
        if record["return_code"] != 0:
            failures.append(record["label"])
    if failures:
        print("FAILED " + ", ".join(failures))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
