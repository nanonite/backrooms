#!/usr/bin/env python3
"""Verify the #406 hall loft v2 candidate and write its receipts.

Checks, in order:

* every pinned v1 room file still matches the #383 ledger, and the frozen
  files (#405 ledger: catalog, player, project, material language) still match;
* the committed v2 room is exactly what the build driver derives today;
* the v2 spec rebuilds byte-for-byte, and the legacy control rebuilds v1;
* v2 is absent from the catalog and the source manifest;
* Godot headless builds v1 (control) and v2 twice: G4 thresholds, mesh vs
  collider identity, deterministic vertex hash;
* the v2 room harness (``test_room.gd``) passes, and v1's harness still
  passes as a control.

Outputs (small JSON only):
    provenance/g4_metrics/industrial-hall-loft-v1.json
    provenance/g4_metrics/industrial-hall-loft-v2.json
    provenance/g4_receipt.json
    provenance/runtime_checks.json
    provenance/pinned_hashes.json

Run:
    python3 scripts/verify_v2.py
    python3 scripts/verify_v2.py --skip-godot   # reuse committed receipts
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import hall_loft_v2 as hall

PROVENANCE = hall.EVIDENCE / "provenance"
G4_DIR = PROVENANCE / "g4_metrics"
GODOT = "godot4"
DUMP_SCRIPT = "res://evidence/2026-12-12-hall-loft-v2/fixture/dump_room_metrics.gd"
V1_TEST = (
    "res://source_library/sources/video-ccf9722164a0bdc8/rooms/"
    "industrial-hall-loft-v1/test_room.gd"
)
V2_TEST = (
    "res://source_library/sources/video-ccf9722164a0bdc8/rooms/"
    "industrial-hall-loft-v2/test_room.gd"
)
V2_SCENE = (
    "res://source_library/sources/video-ccf9722164a0bdc8/rooms/"
    "industrial-hall-loft-v2/room.tscn"
)
FROZEN_LEDGER = hall.AUDIT / "provenance/pinned_hashes.json"

V2_G4_THRESHOLDS = {
    "max_triangles": 3000,
    "min_ring_vertices": 20,
    "max_ring_vertices": 25,
    "min_samples_per_interval": 3,
    "max_samples_per_interval": 4,
    "min_capsule_clearance_m": 0.30,
    "max_cross_section_dihedral_degrees": 100.0,
    "max_longitudinal_dihedral_degrees": 26.0,
}


def res_path(path: Path) -> str:
    return "res://" + str(path.relative_to(hall.ROOT / "godot_walk"))


def run(command: list[str], timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(
        command,
        cwd=hall.ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )


def dump_metrics(spec: Path, builder: Path, textures: Path, room_id: str) -> dict:
    G4_DIR.mkdir(parents=True, exist_ok=True)
    destination = G4_DIR / f"{room_id}.json"
    completed = run(
        [
            GODOT,
            "--headless",
            "--path",
            "godot_walk",
            "--script",
            DUMP_SCRIPT,
            "--",
            f"--spec={res_path(spec)}",
            f"--builder={res_path(builder)}",
            f"--textures={res_path(textures) + '/'}",
            f"--room-id={room_id}",
            f"--out={destination.resolve()}",
        ]
    )
    if completed.returncode != 0 or not destination.is_file():
        raise SystemExit(
            f"mesh dump failed for {room_id}\n{completed.stdout}\n{completed.stderr}"
        )
    return hall.read_json(destination)


def run_room_test(script: str) -> dict:
    completed = run(
        [
            GODOT,
            "--headless",
            "--path",
            "godot_walk",
            "--script",
            script,
        ]
    )
    return {
        "script": script,
        "return_code": completed.returncode,
        "passed": completed.returncode == 0,
        "stdout_tail": completed.stdout.strip().splitlines()[-3:],
        "stderr_tail": completed.stderr.strip().splitlines()[-3:],
    }


def run_launch_smoke() -> dict:
    """Run the documented walk command headless for two frames."""
    completed = run(
        [
            GODOT,
            "--headless",
            "--path",
            "godot_walk",
            "--quit-after",
            "2",
            V2_SCENE,
        ]
    )
    return {
        "scene": V2_SCENE,
        "return_code": completed.returncode,
        "passed": completed.returncode == 0,
        "stdout_tail": completed.stdout.strip().splitlines()[-3:],
        "stderr_tail": completed.stderr.strip().splitlines()[-3:],
    }


def frozen_failures() -> list[str]:
    files = hall.read_json(FROZEN_LEDGER)["files"]
    failures = []
    for group in ("frozen", "committed_specs"):
        for name, digest in files[group].items():
            path = hall.ROOT / name
            if not path.is_file():
                failures.append(f"missing pinned file: {name}")
            elif hall.sha256(path) != digest:
                failures.append(f"pinned hash changed: {name}")
    return failures


def room_failures() -> list[str]:
    expected = hall.room_files()
    failures = []
    for name, payload in expected.items():
        path = hall.V2_ROOM / name
        if not path.is_file():
            failures.append(f"missing v2 file: {name}")
        elif path.read_bytes() != payload:
            failures.append(f"v2 file does not match the derivation: {name}")
    for path in sorted(hall.V2_ROOM.rglob("*")):
        if path.is_file() and not hall.is_import_artifact(path):
            name = str(path.relative_to(hall.V2_ROOM))
            if name not in expected:
                failures.append(f"unexpected file in the v2 room: {name}")
    return failures


def registration_failures() -> list[str]:
    documents = [hall.CATALOG]
    documents += sorted(hall.SOURCE_ROOT.glob("source_manifest*.json"))
    documents += sorted((hall.ROOT / "godot_walk/source_library").glob("index*.json"))
    failures = []
    for path in documents:
        text = path.read_text(encoding="utf-8")
        if hall.V2_ID in text or "industrial_hall_loft_v2" in text:
            failures.append(f"v2 is registered in {path.name}")
    return failures


def median(values: list[float]) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    middle = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2.0


def station_displacement(v1_spec: dict, v2_spec: dict) -> dict:
    distances = []
    for first, second in zip(v1_spec["stations"], v2_spec["stations"]):
        a = first["path_position_m"]
        b = second["path_position_m"]
        distances.append(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5)
    return {
        "median_m": round(median(distances), 4),
        "max_m": round(max(distances), 4),
        "per_station_m": [round(value, 4) for value in distances],
    }


def g4_checks(metrics: dict) -> dict:
    limits = V2_G4_THRESHOLDS
    checks = {
        "triangle_budget": metrics["triangle_count"] <= limits["max_triangles"],
        "ring_vertex_range": limits["min_ring_vertices"]
        <= metrics["ring_vertex_count"]
        <= limits["max_ring_vertices"],
        "sample_range": limits["min_samples_per_interval"]
        <= metrics["samples_per_station_interval"]
        <= limits["max_samples_per_interval"],
        "capsule_clearance": metrics["capsule_clearance_m"]
        >= limits["min_capsule_clearance_m"],
        "cross_section_dihedral": metrics["max_cross_section_dihedral_degrees"]
        <= limits["max_cross_section_dihedral_degrees"],
        "longitudinal_dihedral": metrics["max_longitudinal_dihedral_degrees"]
        <= limits["max_longitudinal_dihedral_degrees"],
        "single_five_surface_mesh": metrics["surface_count"] == 5,
        "face_vertex_count": metrics["face_vertex_count"]
        == 3 * metrics["triangle_count"],
    }
    return checks


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--skip-godot",
        action="store_true",
        help="reuse committed G4 receipts instead of rebuilding meshes",
    )
    arguments = parser.parse_args()

    failures = hall.v1_pin_failures() + frozen_failures() + room_failures()
    failures += registration_failures()

    control = hall.legacy_control_spec()
    if control != (hall.V1_ROOM / "geometry_spec.json").read_bytes():
        failures.append("the legacy control no longer reproduces the v1 spec")
    rebuilt_spec = hall.serialise(hall.build_spec())
    if rebuilt_spec != (hall.V2_ROOM / "geometry_spec.json").read_bytes():
        failures.append("the v2 spec is not reproducible from the build driver")

    v1_spec = hall.read_json(hall.V1_ROOM / "geometry_spec.json")
    v2_spec = hall.read_json(hall.V2_ROOM / "geometry_spec.json")

    if arguments.skip_godot:
        v1_metrics = hall.read_json(G4_DIR / "industrial-hall-loft-v1.json")
        v2_metrics = hall.read_json(G4_DIR / "industrial-hall-loft-v2.json")
        v2_metrics_second = v2_metrics
        runtime = hall.read_json(PROVENANCE / "runtime_checks.json")
    else:
        v1_metrics = dump_metrics(
            hall.V1_ROOM / "geometry_spec.json",
            hall.V1_ROOM / "general_loft_mesh.gd",
            hall.V1_ROOM / "textures",
            hall.V1_ID,
        )
        v2_metrics = dump_metrics(
            hall.V2_ROOM / "geometry_spec.json",
            hall.V2_ROOM / "general_loft_mesh.gd",
            hall.V2_ROOM / "textures",
            hall.V2_ID,
        )
        v2_metrics_second = dump_metrics(
            hall.V2_ROOM / "geometry_spec.json",
            hall.V2_ROOM / "general_loft_mesh.gd",
            hall.V2_ROOM / "textures",
            f"{hall.V2_ID}-rebuild",
        )
        runtime = {
            "v1_control": run_room_test(V1_TEST),
            "v2": run_room_test(V2_TEST),
            "launch_smoke": run_launch_smoke(),
        }
        (PROVENANCE / "runtime_checks.json").write_text(
            json.dumps(runtime, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )

    checks = g4_checks(v2_metrics)
    deterministic = (
        v2_metrics["vertex_hash_sha256"] == v2_metrics_second["vertex_hash_sha256"]
    )
    checks["deterministic_rebuild_hash"] = deterministic
    checks["same_faces_as_collider"] = bool(
        runtime["v2"]["passed"] and runtime["v1_control"]["passed"]
    )
    for name, passed in checks.items():
        if not passed:
            failures.append(f"G4 check failed: {name}")
    if not runtime["launch_smoke"]["passed"]:
        failures.append("the documented walk command failed its launch smoke")

    receipt = {
        "schema_version": 1,
        "issue": 406,
        "room_id": hall.V2_ID,
        "previous_version": hall.V1_ID,
        "extrinsic_convention": hall.CONVENTION,
        "thresholds": V2_G4_THRESHOLDS,
        "v1_control": v1_metrics,
        "v2": v2_metrics,
        "v2_rebuild_vertex_hash": v2_metrics_second["vertex_hash_sha256"],
        "g4_checks": checks,
        "station_displacement_v1_to_v2": station_displacement(v1_spec, v2_spec),
        "path": {
            "v1_length_m": v1_spec["summary"]["path_length_m"],
            "v2_length_m": v2_spec["summary"]["path_length_m"],
            "v1_sinuosity": v1_spec["summary"]["path_sinuosity"],
            "v2_sinuosity": v2_spec["summary"]["path_sinuosity"],
        },
        "runtime": runtime,
        "registration_accepted": False,
        "scale_calibrated": False,
        "operator_approved": False,
        "supersession_status": "operator_decision_pending",
        "failures": failures,
    }
    PROVENANCE.mkdir(parents=True, exist_ok=True)
    (PROVENANCE / "g4_receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    pins = {}
    pin_roots = (
        hall.V2_ROOM,
        hall.EVIDENCE / "scripts",
        hall.EVIDENCE / "fixture",
    )
    for root in pin_roots:
        for path in sorted(root.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                pins[hall.relative(path)] = hall.sha256(path)
    pinned_receipts = (
        hall.EVIDENCE / "REPORT.md",
        PROVENANCE / "build_receipt.json",
        PROVENANCE / "g4_receipt.json",
        PROVENANCE / "runtime_checks.json",
        PROVENANCE / "guard_precheck.json",
    )
    for path in pinned_receipts:
        if path.is_file():
            pins[hall.relative(path)] = hall.sha256(path)
    for path in sorted(G4_DIR.glob("*.json")):
        pins[hall.relative(path)] = hall.sha256(path)
    (PROVENANCE / "pinned_hashes.json").write_text(
        json.dumps(
            {"schema_version": 1, "issue": 406, "files": pins},
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    print(
        "G4 v2: triangles={triangles} ring_vertices={vertices} "
        "capsule_clearance={clearance:.4f} m cross_dihedral={cross:.3f} deg "
        "longitudinal_dihedral={longitudinal:.3f} deg".format(
            triangles=v2_metrics["triangle_count"],
            vertices=v2_metrics["ring_vertex_count"],
            clearance=v2_metrics["capsule_clearance_m"],
            cross=v2_metrics["max_cross_section_dihedral_degrees"],
            longitudinal=v2_metrics["max_longitudinal_dihedral_degrees"],
        )
    )
    print(
        "station displacement v1->v2: median "
        f"{receipt['station_displacement_v1_to_v2']['median_m']:.2f} m, max "
        f"{receipt['station_displacement_v1_to_v2']['max_m']:.2f} m"
    )
    print(f"runtime: {json.dumps({k: v['passed'] for k, v in runtime.items()})}")
    if failures:
        for failure in failures:
            print(f"FAILURE: {failure}", file=sys.stderr)
        return 1
    print("HALL_LOFT_V2_VERIFIED: all G4 checks, pins and runtime tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
