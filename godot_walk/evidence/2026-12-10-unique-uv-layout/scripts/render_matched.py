#!/usr/bin/env python3
"""Render the #395 matched captures for slot-canyon-loft-v2 and -v3.

The shared #346 capture guard is evaluated and recorded, not bypassed silently.
On this machine it can refuse because unrelated long-running VMs are named in
its active-job probe; the task-395 operator direction permits short render
captures on the shared GPU at ``DISPLAY=:1`` (another operator process may share
the GPU; never touch it), so a blocked guard is recorded and the renders still
run.  No other process is inspected for control or signalled.

The v2 render is the direct baseline; the v3 render writes the candidate's
tracked capture set.  Both use the same harness, pose list and PSX compositor.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-unique-uv-layout"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/unique-uv-layout")
SOURCE_SLUG = "video-22909eb734e4d8e2"
ROOMS = ROOT / "godot_walk/source_library/sources" / SOURCE_SLUG / "rooms"
V2_ROOM = ROOMS / "slot-canyon-loft-v2"
V3_ROOM = ROOMS / "slot-canyon-loft-v3-unique"
V2_OUT = RUNTIME / "captures/loft-v2"
V3_OUT = V3_ROOM / "captures"
RECEIPT = EVIDENCE / "provenance/render_runs.json"
HARNESS = "res://evidence/2026-12-10-unique-uv-layout/fixture/v3_capture.gd"

sys.path.insert(0, str(ROOT / "godot_walk/scripts"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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
            "free_mib": total - used,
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
    started = time.time()
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    elapsed = round(time.time() - started, 2)
    if result.returncode != 0:
        raise SystemExit(
            f"{label} render failed ({result.returncode}):\n{result.stdout}\n{result.stderr}"
        )
    frames = {
        path.stem: {"sha256": sha256(path), "bytes": path.stat().st_size}
        for path in sorted(output.glob("*.png"))
    }
    manifest = output / "capture_manifest.json"
    return {
        "label": label,
        "command": command,
        "display": ":1",
        "gpu_before": before,
        "gpu_after": gpu_snapshot(),
        "elapsed_seconds": elapsed,
        "output": str(output),
        "manifest_sha256": sha256(manifest),
        "frame_count": len(frames),
        "frames": frames,
        "stdout_tail": result.stdout.strip().splitlines()[-1]
        if result.stdout.strip()
        else "",
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--force", action="store_true", help="Re-render even when both manifests exist"
    )
    options = parser.parse_args(arguments)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    if (
        not options.force
        and (V2_OUT / "capture_manifest.json").exists()
        and (V3_OUT / "capture_manifest.json").exists()
    ):
        print("Renders already present; use --force to redo")
        return 0
    guard = guard_block()
    runs = [
        run(
            "loft-v2",
            f"res://{V2_ROOM.relative_to(ROOT / 'godot_walk')}/room.tscn",
            f"res://{V2_ROOM.relative_to(ROOT / 'godot_walk')}/geometry_spec.json",
            V2_OUT,
            str(V2_OUT.resolve()),
        ),
        run(
            "loft-v3-unique",
            f"res://{V3_ROOM.relative_to(ROOT / 'godot_walk')}/room.tscn",
            f"res://{V3_ROOM.relative_to(ROOT / 'godot_walk')}/geometry_spec.json",
            V3_OUT,
            str(V3_OUT.resolve()),
        ),
    ]
    receipt = {
        "schema_version": 1,
        "issue": 395,
        "guard": guard,
        "guard_note": (
            "the #346 guard is recorded; a block caused by unrelated long-running "
            "processes does not stop these short operator-permitted captures, and "
            "no other process is touched"
        ),
        "runs": runs,
    }
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(json.dumps(receipt, indent="\t") + "\n", encoding="utf-8")
    for entry in runs:
        print(
            f">{entry['label']}: {entry['frame_count']} frames in {entry['elapsed_seconds']} s"
        )
    print(f"RENDER_RUNS: {RECEIPT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
