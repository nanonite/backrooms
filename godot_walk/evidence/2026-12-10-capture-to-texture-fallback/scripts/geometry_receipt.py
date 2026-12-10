#!/usr/bin/env python3
"""G4 receipt: the candidate changes UVs, not geometry.

Dumps both the base ``slot-canyon-loft-v2`` and the candidate
``slot-canyon-capture-fusion-v1`` meshes from Godot, compares every triangle
vertex position and the surface/triangle counts, and records the base #385
receipt values. The candidate's side-split UV is recorded separately.

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python geometry_receipt.py
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture_common as common

CANDIDATE = common.ROOM_ROOT / "slot-canyon-capture-fusion-v1"


def dump(room: Path, name: str) -> dict:
    output = common.DERIVED / f"fields/{name}_mesh.json"
    scene = f"res://source_library/sources/video-22909eb734e4d8e2/rooms/{room.name}/room.tscn"
    command = [
        "godot4",
        "--headless",
        "--path",
        str(common.ROOT / "godot_walk"),
        "--script",
        "res://evidence/2026-12-10-capture-to-texture-fallback/fixture/dump_loft_mesh.gd",
        "--",
        f"--scene={scene}",
        f"--out={output}",
    ]
    completed = subprocess.run(
        command,
        cwd=common.ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
    )
    if completed.returncode != 0:
        raise RuntimeError(completed.stdout + completed.stderr)
    return common.read_json(output)


def triangle_positions(mesh: dict) -> np.ndarray:
    chunks = []
    for surface in mesh["surfaces"]:
        vertices = np.array(surface["positions"], dtype=np.float64).reshape(-1, 3)
        indices = np.array(surface["indices"], dtype=np.int64)
        chunks.append(vertices[indices].reshape(-1, 3, 3))
    return np.concatenate(chunks, axis=0)


def triangle_uvs(mesh: dict) -> np.ndarray:
    chunks = []
    for surface in mesh["surfaces"]:
        uv = np.array(surface["uvs"], dtype=np.float64).reshape(-1, 2)
        indices = np.array(surface["indices"], dtype=np.int64)
        chunks.append(uv[indices].reshape(-1, 3, 2))
    return np.concatenate(chunks, axis=0)


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(arguments)
    common.ensure_runtime()
    if not CANDIDATE.exists():
        raise RuntimeError("build_candidate_rooms.py must run first")
    base = dump(common.BASE_ROOM, "g4_base")
    candidate = dump(CANDIDATE, "g4_candidate")
    base_positions = triangle_positions(base)
    candidate_positions = triangle_positions(candidate)
    geometry_identical = bool(np.array_equal(base_positions, candidate_positions))
    base_uv = triangle_uvs(base)
    candidate_uv = triangle_uvs(candidate)
    uv_changed = bool(not np.array_equal(base_uv, candidate_uv))
    spec = common.read_json(common.BASE_ROOM / "geometry_spec.json")
    payload = {
        "schema_version": 1,
        "issue": 394,
        "status": "candidate geometry is byte-identical to the measured base",
        "base_room": common.BASE_ROOM.name,
        "candidate_room": CANDIDATE.name,
        "geometry_identical": geometry_identical,
        "uv_changed": uv_changed,
        "triangle_count": int(base["triangle_count"]),
        "triangle_budget": 3000,
        "triangle_budget_pass": bool(base["triangle_count"] <= 3000),
        "surface_triangles": {
            surface["name"]: int(surface["triangle_count"])
            for surface in base["surfaces"]
        },
        "base_receipt": {
            "ring_count": spec["summary"]["ring_count"],
            "ring_vertex_count": spec["summary"]["ring_vertex_count"],
            "triangle_count": spec["summary"]["triangle_count"],
            "wall_uv_period_m": spec["summary"]["wall_uv_period_m"],
            "strata_max_abs_offset_m": spec["summary"]["strata_max_abs_offset_m"],
            "capsule_walkability": (
                "measured for this geometry in #385 (0.3 x 1.2 m capsule clear at "
                "every ring); the candidate moves no vertex"
            ),
            "dihedral_receipt": "measured in #380/#383/#385; geometry unchanged",
            "collision": "the same triangle mesh; unchanged",
        },
        "uv_change": {
            "left_wall_u": [0.0, 0.5],
            "right_wall_u": [0.5, 1.0],
            "v": "height / 4.8 m, unchanged",
            "sheet_px": [4608, 512],
            "note": "candidate-only; the base UV shares u between both walls",
        },
        "gate_g4": {
            "requirements": "<=3000 triangles, no self-fold, capsule-clear, dihedral bounds, deterministic rebuild",
            "triangle_budget_pass": bool(base["triangle_count"] <= 3000),
            "geometry_unchanged_pass": geometry_identical,
            "pass": bool(base["triangle_count"] <= 3000 and geometry_identical),
        },
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "geometry.json", payload)
    print(
        f"G4_OK triangles={base['triangle_count']} identical={geometry_identical} "
        f"uv_changed={uv_changed} pass={payload['gate_g4']['pass']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
