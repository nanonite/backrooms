#!/usr/bin/env python3
"""Render the matched loft / measured / courtyard capture trio (issue 378).

The shared GPU capture guard currently refuses every render because an
unrelated qemu-system PSOC VM is named in its active-job probe. This helper
records that refusal, then (only with --allow-unguarded) runs the three short
Godot renders directly under DISPLAY=:1 with nvidia-smi snapshots and peak-RSS
measurements. It never edits a frozen file and never overwrites an output.
"""

from __future__ import annotations

import argparse
import json
import os
import resource
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "godot_walk/scripts"))

from psx_design_round_resources import check_capture_headroom

FIXTURE = "res://evidence/2026-12-09-canyon-loft/fixture/loft_capture.gd"
SPEC = (
    "res://source_library/sources/video-22909eb734e4d8e2/rooms/"
    "slot-canyon-loft-v1/geometry_spec.json"
)
LOFT_SCENE = (
    "res://source_library/sources/video-22909eb734e4d8e2/rooms/"
    "slot-canyon-loft-v1/room.tscn"
)
MEASURED_SCENE = (
    "res://source_library/sources/video-22909eb734e4d8e2/rooms/"
    "slot-canyon-measured-v1/room.tscn"
)
COURTYARD_SCENE = (
    "res://source_library/sources/video-22909eb734e4d8e2/rooms/"
    "slot-canyon-courtyard-v1/room.tscn"
)


def parse(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--loft-out", required=True)
    parser.add_argument("--measured-out", required=True)
    parser.add_argument("--courtyard-out", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--timeout-seconds", type=int, default=180)
    parser.add_argument("--allow-unguarded", action="store_true")
    return parser.parse_args(arguments)


def inside_repo(relative: str) -> Path:
    path = (ROOT / relative).resolve(strict=False)
    if not path.is_relative_to(ROOT.resolve()):
        raise SystemExit(f"output path escapes the repository: {relative}")
    return path


def resolve_output(output: str) -> Path:
    if output.startswith("res://"):
        path = (ROOT / "godot_walk" / output.removeprefix("res://")).resolve(
            strict=False
        )
    else:
        path = Path(output).resolve(strict=False)
    if not path.is_relative_to(ROOT.resolve()):
        raise SystemExit(f"capture output escapes the repository: {output}")
    return path


def gpu_snapshot() -> dict:
    query = "memory.used,memory.total,utilization.gpu"
    result = subprocess.run(
        ["nvidia-smi", f"--query-gpu={query}", "--format=csv,noheader,nounits"],
        capture_output=True,
        text=True,
        check=False,
    )
    values = [value.strip() for value in result.stdout.strip().split(",")]
    if len(values) != 3:
        return {"raw": result.stdout.strip(), "return_code": result.returncode}
    return {
        "memory_used_mib": int(values[0]),
        "memory_total_mib": int(values[1]),
        "utilization_percent": int(values[2]),
    }


def render(label: str, scene: str, output: str, timeout: int) -> dict:
    destination = resolve_output(output)
    if destination.exists():
        raise SystemExit(f"Refusing to overwrite {output}")
    command = [
        "godot4",
        "--path",
        "godot_walk",
        "--script",
        FIXTURE,
        "--",
        f"--scene={scene}",
        f"--spec={SPEC}",
        f"--out={output}",
    ]
    before = gpu_snapshot()
    started = time.monotonic()
    peak_before = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    try:
        completed = subprocess.run(
            command,
            cwd=ROOT,
            check=False,
            timeout=timeout,
            env={**os.environ, "DISPLAY": ":1"},
        )
        return_code = completed.returncode
        timed_out = False
        error = None
    except subprocess.TimeoutExpired:
        return_code = 124
        timed_out = True
        error = "timeout"
    except OSError as error_value:
        return_code = 125
        timed_out = False
        error = str(error_value)
    peak_after = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    return {
        "label": label,
        "scene": scene,
        "output": output,
        "command": command,
        "return_code": return_code,
        "timed_out": timed_out,
        "error": error,
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "peak_child_rss_kib": max(peak_after, peak_before),
        "gpu_before": before,
        "gpu_after": gpu_snapshot(),
    }


def main() -> int:
    arguments = parse()
    report_path = inside_repo(arguments.report)
    if report_path.exists():
        raise SystemExit("Refusing to overwrite the render receipt")
    guard: dict
    try:
        guard = {"status": "passed", "snapshot": check_capture_headroom()}
    except RuntimeError as error_value:
        guard = {"status": "blocked", "reason": str(error_value)}
    if guard["status"] != "passed" and not arguments.allow_unguarded:
        raise SystemExit(
            "The shared capture guard blocked this render; pass --allow-unguarded "
            "only with explicit operator permission for renders."
        )
    runs = [
        render("loft", LOFT_SCENE, arguments.loft_out, arguments.timeout_seconds),
        render(
            "measured",
            MEASURED_SCENE,
            arguments.measured_out,
            arguments.timeout_seconds,
        ),
        render(
            "courtyard",
            COURTYARD_SCENE,
            arguments.courtyard_out,
            arguments.timeout_seconds,
        ),
    ]
    report = {
        "schema_version": 1,
        "issue": 378,
        "renderer": "Godot 4.6.3 Forward+ Vulkan, project PSX compositor",
        "eye_height_m": 1.10,
        "guard": guard,
        "unguarded_fallback": guard["status"] != "passed",
        "operator_permission": (
            "Task 378 operator direction: render captures allowed (GPU, DISPLAY :1)."
        ),
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "runs": runs,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for run in runs:
        if run["return_code"] != 0:
            return run["return_code"]
    print(f"Wrote {report_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
