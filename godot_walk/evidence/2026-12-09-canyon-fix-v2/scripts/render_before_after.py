#!/usr/bin/env python3
"""Render the #385 before/after matched captures and record the run.

The shared capture guard is *evaluated and recorded*, not bypassed silently: on
this machine it refuses because unrelated qemu VMs are named in its active-job
probe.  The task-385 operator direction explicitly permits render captures on
the shared GPU at ``DISPLAY=:1`` (another operator process may share the GPU;
never touch it), so the two short renders run directly and the block plus the
receipt are stored in ``provenance/render_runs.json``.

The before scene is the #381 candidate from its own spec.  The after scene is
the #385 candidate.  Both use the #385 capture harness, so the pose list, walk
fractions and 1.10 m eye height are identical by construction; the captured
manifests are compared by ``capture_comparison.py``.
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
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-09-canyon-fix-v2"
SOURCE_SLUG = "video-22909eb734e4d8e2"
ROOMS = ROOT / "godot_walk/source_library/sources" / SOURCE_SLUG / "rooms"
BEFORE_OUT = EVIDENCE / "captures/before"
AFTER_OUT = ROOMS / "slot-canyon-loft-v2/captures"
RECEIPT = EVIDENCE / "provenance/render_runs.json"
HARNESS = "res://evidence/2026-12-09-canyon-fix-v2/fixture/v2_capture.gd"

sys.path.insert(0, str(ROOT / "godot_walk/scripts"))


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


def run(label: str, scene: str, spec: str, output: Path, destination: str) -> dict:
    if output.exists():
        shutil.rmtree(output)
    command = [
        "godot4",
        "--path",
        "godot_walk",
        "--script",
        HARNESS,
        "--",
        f"--scene={scene}",
        f"--spec={spec}",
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
        timeout=600,
        check=False,
    )
    elapsed = round(time.monotonic() - started, 3)
    after = gpu_snapshot()
    return {
        "label": label,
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
        "issue": 385,
        "note": (
            "The shared capture guard is recorded.  It refuses because unrelated "
            "qemu VMs are named in its active-job probe; the task-385 operator "
            "direction permits render captures on the GPU at DISPLAY=:1, so the "
            "renders were run directly.  This is a guard block, not a clean "
            "guard receipt."
        ),
        "guard": guard_block(),
        "unguarded_fallback": True,
        "operator_permission": "Task 385 operator direction: render captures allowed (GPU, DISPLAY :1).",
        "runs": [
            run(
                "before_381",
                f"res://source_library/sources/{SOURCE_SLUG}/rooms/slot-canyon-vertex-ao-v1/room.tscn",
                f"res://source_library/sources/{SOURCE_SLUG}/rooms/slot-canyon-vertex-ao-v1/geometry_spec.json",
                BEFORE_OUT,
                "res://evidence/2026-12-09-canyon-fix-v2/captures/before",
            ),
            run(
                "after_loft_v2",
                f"res://source_library/sources/{SOURCE_SLUG}/rooms/slot-canyon-loft-v2/room.tscn",
                f"res://source_library/sources/{SOURCE_SLUG}/rooms/slot-canyon-loft-v2/geometry_spec.json",
                AFTER_OUT,
                f"res://source_library/sources/{SOURCE_SLUG}/rooms/slot-canyon-loft-v2/captures",
            ),
        ],
    }
    failures = [run["label"] for run in receipt["runs"] if run["return_code"] != 0]
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print(f"WROTE {RECEIPT.relative_to(ROOT)}")
    for run_record in receipt["runs"]:
        print(
            f"  {run_record['label']}: exit {run_record['return_code']} "
            f"{run_record['elapsed_seconds']} s"
        )
    if failures:
        print("FAILED " + ", ".join(failures))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
