#!/usr/bin/env python3
"""Render the seven resolution-ladder candidates from identical poses.

The #346 resource guard is read immediately before the renders.  It is the
memory-offloaded-inference policy, so its 32 GiB host-RAM floor is reported even
though a Godot render is not an inference job; the gate this task actually asks
for is the 8 GiB free-VRAM floor, which is enforced.  The full guard result and
the render commands are written to provenance/render_runs.json.

Outputs go to ``evidence/2026-12-10-resolution-ladder/captures/<arm>`` and are
kept out of git (the per-arm contact sheets are the committed images).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder"
CANDIDATES = EVIDENCE / "provenance/candidate_rooms.json"
RUNS_PATH = EVIDENCE / "provenance/render_runs.json"
CAPTURES = EVIDENCE / "captures"
FIXTURE = "res://evidence/2026-12-10-resolution-ladder/fixture/ladder_capture.gd"

sys.path.insert(0, str(ROOT / "godot_walk/scripts"))
import source_ingestion_resource_guard as guard


def run_guard() -> dict:
    sample = guard.capture_resources()
    full_guard_error = None
    try:
        guard.check_start_limits(sample)
    except guard.ResourceGuardError as error:
        full_guard_error = str(error)
    vram_floor = guard.DEFAULT_LIMITS.min_start_vram_bytes
    return {
        "sample": sample,
        "full_guard_passed": full_guard_error is None,
        "full_guard_error": full_guard_error,
        "vram_floor_bytes": vram_floor,
        "vram_floor_passed": sample["gpu_free_bytes"] >= vram_floor,
        "note": (
            "The full #346 policy is written for memory-offloaded model inference "
            "and blocked on the 32 GiB host-RAM floor; the render gate enforced here "
            "is its 8 GiB free-VRAM floor.  A Godot capture allocates no model."
        ),
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true")
    options = parser.parse_args(arguments)

    guard_record = run_guard()
    if not guard_record["vram_floor_passed"]:
        RUNS_PATH.parent.mkdir(parents=True, exist_ok=True)
        RUNS_PATH.write_text(
            json.dumps({"guard": guard_record, "runs": []}, indent=2, sort_keys=True)
            + "\n"
        )
        print("VRAM floor not met; refusing renders")
        return 1

    rooms = json.loads(CANDIDATES.read_text())["rooms"]
    runs = []
    for room in rooms:
        arm = room["arm"]
        output = CAPTURES / arm
        if output.exists():
            if not options.force:
                print(f"refusing to overwrite {output.relative_to(ROOT)}; use --force")
                return 1
            shutil.rmtree(output)
        scene = "res://" + str((ROOT / room["scene"]).relative_to(ROOT / "godot_walk"))
        spec = "res://" + str(
            (
                ROOT / room["scene"].replace("room.tscn", "geometry_spec.json")
            ).relative_to(ROOT / "godot_walk")
        )
        out_res = "res://" + str(output.relative_to(ROOT / "godot_walk"))
        command = [
            "godot4",
            "--path",
            "godot_walk",
            "--script",
            FIXTURE,
            "--",
            f"--scene={scene}",
            f"--spec={spec}",
            f"--out={out_res}",
        ]
        environment = dict(os.environ)
        environment.setdefault("DISPLAY", ":1")
        completed = subprocess.run(
            command,
            cwd=ROOT,
            env=environment,
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
        print(f"{arm}: exit {completed.returncode}")
        if completed.returncode != 0:
            print(completed.stdout)
            print(completed.stderr)
            return completed.returncode
        runs.append(
            {
                "arm": arm,
                "scene": room["scene"],
                "spec": str(
                    (
                        ROOT / room["scene"].replace("room.tscn", "geometry_spec.json")
                    ).relative_to(ROOT)
                ),
                "output": str(output.relative_to(ROOT)),
                "command": "DISPLAY=:1 " + " ".join(command),
                "stdout": completed.stdout.strip(),
                "images": sorted(
                    {
                        path.name: {
                            "bytes": path.stat().st_size,
                            "sha256": hashlib_sha256(path),
                        }
                        for path in output.glob("*.png")
                    }.items()
                ),
            }
        )

    RUNS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RUNS_PATH.write_text(
        json.dumps({"guard": guard_record, "runs": runs}, indent=2, sort_keys=True)
        + "\n"
    )
    print(f"WROTE {RUNS_PATH.relative_to(ROOT)}")
    return 0


def hashlib_sha256(path: Path) -> str:
    import hashlib

    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
