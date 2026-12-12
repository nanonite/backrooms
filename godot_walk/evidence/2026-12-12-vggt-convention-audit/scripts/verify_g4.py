#!/usr/bin/env python3
"""Dump G4 metrics for every affected loft, committed versus convention-fixed.

Each loft is built twice with its own committed mesh builder (loaded read-only
from the library or the #396 evidence room): once from the committed spec and
once from the #405 convention-fixed candidate spec.  The mesh metrics come from
the builder's own ``build()`` measurement, so the comparison is like-for-like.

Outputs (small JSON only):
    provenance/g4_metrics/<loft>_committed.json
    provenance/g4_metrics/<loft>_candidate.json
    provenance/loft_delta.json

Run:
    ~/anaconda3/envs/nerfstudio/bin/python scripts/verify_g4.py
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import convention_common as common
import numpy as np

GODOT = "godot4"
DUMP_SCRIPT = (
    "res://evidence/2026-12-12-vggt-convention-audit/fixture/dump_loft_metrics.gd"
)

PAIRS = (
    {
        "loft": "canyon-loft-v1",
        "committed_spec": "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/geometry_spec.json",
        "candidate_spec": "godot_walk/evidence/2026-12-12-vggt-convention-audit/rooms/canyon-loft-v1/geometry_spec.json",
        "builder": "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1/loft_mesh.gd",
        "position_key": "position",
        "path_source": "authored",
    },
    {
        "loft": "canyon-loft-v2",
        "committed_spec": "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/geometry_spec.json",
        "candidate_spec": "godot_walk/evidence/2026-12-12-vggt-convention-audit/rooms/canyon-loft-v2/geometry_spec.json",
        "builder": "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/loft_mesh.gd",
        "position_key": "position",
        "path_source": "authored",
    },
    {
        "loft": "hall-loft-v1",
        "committed_spec": "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/geometry_spec.json",
        "candidate_spec": "godot_walk/evidence/2026-12-12-vggt-convention-audit/rooms/hall-loft-v1/geometry_spec.json",
        "builder": "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/general_loft_mesh.gd",
        "position_key": "path_position_m",
        "path_source": "measured",
    },
    {
        "loft": "cathedral-loft-v1-vggt",
        "committed_spec": "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_unique.json",
        "candidate_spec": "godot_walk/evidence/2026-12-12-vggt-convention-audit/rooms/cathedral-loft-v1/geometry_spec_unique.json",
        "builder": "res://evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/loft_mesh.gd",
        "position_key": "position",
        "path_source": "authored",
    },
    {
        "loft": "cathedral-loft-v1-colmap",
        "committed_spec": "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_unique_colmap.json",
        "candidate_spec": "godot_walk/evidence/2026-12-12-vggt-convention-audit/rooms/cathedral-loft-v1-colmap/geometry_spec_unique_colmap.json",
        "builder": "res://evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/loft_mesh.gd",
        "position_key": "position",
        "path_source": "colmap",
    },
)


def res_path(relative: str) -> str:
    return "res://" + str(Path(relative).relative_to("godot_walk"))


def dump(spec: str, builder: str, destination: Path) -> dict:
    destination.parent.mkdir(parents=True, exist_ok=True)
    command = [
        GODOT,
        "--headless",
        "--path",
        "godot_walk",
        "--script",
        DUMP_SCRIPT,
        "--",
        f"--spec={spec}",
        f"--builder={builder}",
        f"--out={destination.resolve()}",
    ]
    completed = subprocess.run(
        command, capture_output=True, text=True, cwd=common.ROOT, check=False
    )
    if completed.returncode != 0 or not destination.is_file():
        raise SystemExit(
            f"mesh dump failed for {spec}\n{completed.stdout}\n{completed.stderr}"
        )
    return common.read_json(destination)


def _positions(spec: dict, key: str) -> np.ndarray:
    return np.array(
        [
            [float(station[key][0]), float(station[key][1])]
            for station in spec["stations"]
        ],
        dtype=np.float64,
    )


def spec_delta(pair: dict) -> dict:
    committed = common.read_json(common.ROOT / pair["committed_spec"])
    candidate = common.read_json(common.ROOT / pair["candidate_spec"])
    positions = _positions(committed, pair["position_key"])
    candidate_positions = _positions(candidate, pair["position_key"])
    displacement = np.linalg.norm(candidate_positions - positions, axis=1)
    waist_committed, waist_candidate = _waist(committed), _waist(candidate)
    path_length = (
        _path_length(committed, pair["path_source"]),
        _path_length(candidate, pair["path_source"]),
    )
    return {
        "station_count": len(committed["stations"]),
        "station_displacement_m": {
            "per_station": [round(float(value), 4) for value in displacement],
            "median": round(float(np.median(displacement)), 4),
            "max": round(float(np.max(displacement)), 4),
            "rms": round(float(np.sqrt(np.mean(displacement**2))), 4),
        },
        "waist_m": {
            "committed_median": round(float(np.median(waist_committed)), 4),
            "candidate_median": round(float(np.median(waist_candidate)), 4),
            "committed_min": round(float(np.min(waist_committed)), 4),
            "candidate_min": round(float(np.min(waist_candidate)), 4),
            "max_station_change_m": round(
                float(np.max(np.abs(waist_candidate - waist_committed))), 4
            ),
        },
        "path_definition": pair["path_source"],
        "path_span_m": {
            "committed": round(float(path_length[0]), 4),
            "candidate": round(float(path_length[1]), 4),
        },
    }


def _waist(spec: dict) -> np.ndarray:
    return np.array(
        [
            float(
                station.get(
                    "waist_width_m", 2.0 * station.get("waist_half_width_m", 0.0)
                )
            )
            for station in spec["stations"]
        ],
        dtype=np.float64,
    )


def _path_length(spec: dict, source: str) -> float:
    if source == "measured":
        return float(spec["summary"].get("path_length_m", 0.0))
    return float(spec["authored_path"]["length_m"])


def g4_delta(committed: dict, candidate: dict) -> dict:
    return {
        "triangle_count": [committed["triangle_count"], candidate["triangle_count"]],
        "waist_min_m": [committed["waist_min_m"], candidate["waist_min_m"]],
        "capsule_clearance_m": [
            committed["capsule_clearance_m"],
            candidate["capsule_clearance_m"],
        ],
        "max_dihedral_degrees": [
            committed["max_dihedral_degrees"],
            candidate["max_dihedral_degrees"],
        ],
        "max_floor_wall_dihedral_degrees": [
            committed["max_dihedral_floor_wall_degrees"],
            candidate["max_dihedral_floor_wall_degrees"],
        ],
        "max_wall_ceiling_dihedral_degrees": [
            committed["max_dihedral_wall_ceiling_degrees"],
            candidate["max_dihedral_wall_ceiling_degrees"],
        ],
        "ring_count": [committed["ring_count"], candidate["ring_count"]],
        "geometry_changed": committed["triangle_count"] != candidate["triangle_count"]
        or committed["waist_min_m"] != candidate["waist_min_m"]
        or committed["max_dihedral_degrees"] != candidate["max_dihedral_degrees"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-godot", action="store_true")
    arguments = parser.parse_args()
    metrics_dir = common.RECEIPTS / "g4_metrics"
    rows = []
    for pair in PAIRS:
        committed_metrics_path = metrics_dir / f"{pair['loft']}_committed.json"
        candidate_metrics_path = metrics_dir / f"{pair['loft']}_candidate.json"
        if arguments.skip_godot and committed_metrics_path.is_file():
            committed_metrics = common.read_json(committed_metrics_path)
            candidate_metrics = common.read_json(candidate_metrics_path)
        else:
            committed_metrics = dump(
                res_path(pair["committed_spec"]),
                pair["builder"],
                committed_metrics_path,
            )
            candidate_metrics = dump(
                res_path(pair["candidate_spec"]),
                pair["builder"],
                candidate_metrics_path,
            )
        row = {
            "loft": pair["loft"],
            "committed_spec": pair["committed_spec"],
            "candidate_spec": pair["candidate_spec"],
            "builder": pair["builder"],
            **spec_delta(pair),
            "g4": g4_delta(committed_metrics, candidate_metrics),
        }
        rows.append(row)
        print(
            f"{pair['loft']}: stations median {row['station_displacement_m']['median']:.3f} m "
            f"max {row['station_displacement_m']['max']:.3f} m; "
            f"triangles {row['g4']['triangle_count']}; "
            f"waist_min {row['g4']['waist_min_m']}; "
            f"max_dihedral {row['g4']['max_dihedral_degrees']}"
        )
    common.write_json(
        common.RECEIPTS / "loft_delta.json",
        {"schema_version": 1, "issue": 405, "pairs": rows},
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
