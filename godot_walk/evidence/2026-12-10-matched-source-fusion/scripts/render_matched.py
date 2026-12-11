#!/usr/bin/env python3
"""Reproduce the four matched-capture renders and record the guard + commands."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import fusion_common as common

V3_ROOM = common.ANTELOPE_V3_ROOM
FUSION_RUNTIME = common.ROOT / "godot_walk/fusion_runtime/antelope_v3_fused"
CATHEDRAL_FUSED_TEXTURES = common.DERIVED / "rooms/cathedral_fused/textures"
CAPTURE_SCRIPT = "res://evidence/2026-12-10-unique-uv-layout/fixture/v3_capture.gd"
DISPLAY = ":1"
VRAM_FLOOR_MIB = 8 * 1024


def free_vram_mib() -> int:
    completed = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
        capture_output=True,
        text=True,
        check=True,
    )
    return int(completed.stdout.strip().splitlines()[0])


def materialize_antelope_fused() -> None:
    if FUSION_RUNTIME.exists():
        shutil.rmtree(FUSION_RUNTIME)
    shutil.copytree(V3_ROOM, FUSION_RUNTIME)
    shutil.copy2(
        common.DERIVED / "sheets/antelope_A_wall.png",
        FUSION_RUNTIME / "textures/wall_section_sheet.png",
    )
    shutil.copy2(
        common.DERIVED / "sheets/antelope_A_floor.png",
        FUSION_RUNTIME / "textures/floor_sheet.png",
    )
    for name in ("room.gd", "room.tscn"):
        path = FUSION_RUNTIME / name
        text = path.read_text()
        text = text.replace(
            "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/",
            "res://fusion_runtime/antelope_v3_fused/",
        )
        path.write_text(text)


def room_for(arm: str) -> tuple[list[str], dict[str, str]]:
    if arm == "cathedral_swatch":
        spec = common.EVIDENCE / "rooms/cathedral-loft/geometry_spec_swatch_colmap.json"
        return (
            [
                "--scene=res://evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/room.tscn",
                f"--spec={spec}",
            ],
            {"CATHEDRAL_SPEC": str(spec)},
        )
    if arm == "cathedral_fused":
        spec = common.EVIDENCE / "rooms/cathedral-loft/geometry_spec_unique_colmap.json"
        return (
            [
                "--scene=res://evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/room.tscn",
                f"--spec={spec}",
            ],
            {
                "CATHEDRAL_SPEC": str(spec),
                "CATHEDRAL_TEXTURE_ROOT": str(CATHEDRAL_FUSED_TEXTURES) + "/",
            },
        )
    if arm == "antelope_swatch":
        return (
            [
                "--scene=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/room.tscn",
                "--spec=res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/geometry_spec.json",
            ],
            {},
        )
    if arm == "antelope_fused":
        return (
            [
                "--scene=res://fusion_runtime/antelope_v3_fused/room.tscn",
                "--spec=res://fusion_runtime/antelope_v3_fused/geometry_spec.json",
            ],
            {},
        )
    raise ValueError(arm)


def run_arm(arm: str) -> dict:
    extra_args, environment = room_for(arm)
    output = common.DERIVED / f"captures/{arm}"
    if output.exists():
        shutil.rmtree(output)
    command = [
        "godot4",
        "--path",
        "godot_walk",
        "--script",
        CAPTURE_SCRIPT,
        "--",
        *extra_args,
        f"--out={output}",
    ]
    import os

    env = os.environ.copy()
    env.update(environment)
    env["DISPLAY"] = DISPLAY
    completed = subprocess.run(
        command,
        cwd=common.ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    return {
        "arm": arm,
        "command": " ".join(command),
        "environment": environment,
        "display": DISPLAY,
        "exit": completed.returncode,
        "tail": "\n".join(
            completed.stdout.splitlines()[-3:] + completed.stderr.splitlines()[-3:]
        ),
        "output": str(output),
    }


def main() -> int:
    common.ensure_runtime()
    free = free_vram_mib()
    guard = {
        "free_vram_mib": free,
        "floor_mib": VRAM_FLOOR_MIB,
        "pass": free >= VRAM_FLOOR_MIB,
        "note": "#346 free-VRAM floor; no other process was touched",
    }
    if not guard["pass"]:
        common.write_json(
            common.PROVENANCE / "render_runs.json", {"guard": guard, "blocked": True}
        )
        print("BLOCKED", guard)
        return 1
    materialize_antelope_fused()
    records = [
        run_arm(arm)
        for arm in (
            "cathedral_swatch",
            "cathedral_fused",
            "antelope_swatch",
            "antelope_fused",
        )
    ]
    hashes = {}
    for record in records:
        output = Path(record["output"])
        hashes[record["arm"]] = {
            path.name: common.sha256_file(path) for path in sorted(output.glob("*.png"))
        }
    payload = {
        "schema_version": 1,
        "issue": 396,
        "guard": guard,
        "godot_version": subprocess.run(
            ["godot4", "--version"], capture_output=True, text=True, check=True
        ).stdout.strip(),
        "records": records,
        "frame_hashes": hashes,
        "runtime_room": str(FUSION_RUNTIME),
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "render_runs.json", payload)
    for record in records:
        print(
            record["arm"], "exit", record["exit"], "frames", len(hashes[record["arm"]])
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
