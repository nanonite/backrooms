#!/usr/bin/env python3
"""Render the matched-pose comparison arms through the project PSX compositor.

Arms:
* ``slot-canyon-loft-v2`` - the committed base room;
* ``slot-canyon-pixel-v1`` - the #387 procedural pixel-detail arm;
* ``slot-canyon-capture-fusion-v1`` - this run's fused sheets;
* ``slot-canyon-capture-fusion-palette-v1`` - the 16-entry RGB555 palette arm.

The #346 resource guard is read immediately before rendering; only its 8 GiB
free-VRAM floor is enforced because a Godot capture allocates no model. The
renders are written under the evidence tree first (needed for res://) and then
moved to the runtime directory; no CC BY-SA derivative is committed.

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python render_captures.py --force
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture_common as common

sys.path.insert(0, str(common.ROOT / "godot_walk/scripts"))
import source_ingestion_resource_guard as guard

FIXTURE = "res://evidence/2026-12-10-capture-to-texture-fallback/fixture/capture_run.gd"
ARMS = (
    (
        "loft-v2",
        "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2",
    ),
    (
        "pixel-v1",
        "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1",
    ),
    (
        "fusion-v1",
        "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-capture-fusion-v1",
    ),
    (
        "fusion-palette-v1",
        "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-capture-fusion-palette-v1",
    ),
)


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
            "the full #346 policy is the 32 GiB host-RAM inference floor and is "
            "not a render policy; the enforced render gate is its 8 GiB free-VRAM "
            "floor. A Godot capture allocates no model."
        ),
    }


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true")
    options = parser.parse_args(arguments)
    common.ensure_runtime()
    guard_record = run_guard()
    runs_path = common.PROVENANCE / "render_runs.json"
    if not guard_record["vram_floor_passed"]:
        common.write_json(runs_path, {"guard": guard_record, "runs": []})
        print("VRAM floor not met; refusing renders")
        return 1
    runs = []
    for arm, room in ARMS:
        output = common.EVIDENCE / "captures" / arm
        runtime_output = common.DERIVED / "captures" / arm
        if runtime_output.exists():
            if not options.force:
                print(f"refusing to overwrite {runtime_output}; use --force")
                return 1
            shutil.rmtree(runtime_output)
        if output.exists():
            shutil.rmtree(output)
        scene = room + "/room.tscn"
        spec = room + "/geometry_spec.json"
        out_res = (
            f"res://evidence/2026-12-10-capture-to-texture-fallback/captures/{arm}"
        )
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
            cwd=common.ROOT,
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
        runtime_output.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(output), str(runtime_output))
        images = sorted(runtime_output.glob("*.png"))
        runs.append(
            {
                "arm": arm,
                "room": room,
                "command": "DISPLAY=:1 " + " ".join(command),
                "stdout": completed.stdout.strip().splitlines()[-1]
                if completed.stdout.strip()
                else "",
                "runtime_output": str(runtime_output),
                "images": [
                    {
                        "name": path.name,
                        "bytes": path.stat().st_size,
                        "sha256": sha256(path),
                    }
                    for path in images
                ],
            }
        )
    common.write_json(
        runs_path,
        {
            "schema_version": 1,
            "issue": 394,
            "guard": guard_record,
            "runs": runs,
            "note": "captures live in the runtime directory; only these metrics/hashes are committed",
        },
    )
    print(f"WROTE {runs_path.relative_to(common.ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
