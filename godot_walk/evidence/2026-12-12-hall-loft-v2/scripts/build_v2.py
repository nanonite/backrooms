#!/usr/bin/env python3
"""Build the #406 ``industrial-hall-loft-v2`` room from convention-fixed data.

Usage:
    python3 scripts/build_v2.py
    python3 scripts/build_v2.py --check-legacy-control

``--convention`` exists only in the fixed form: the #405 helper now exposes
``opencv_world_to_camera``, and this driver refuses to build v2 with the old
transposed convention.  ``--check-legacy-control`` rebuilds the committed v1
spec through the same driver and asserts it is byte-identical; by default that
control also runs before any file is written.

The build writes only the new room directory and this evidence tree's
``provenance`` receipts.  It refuses to run if any pinned v1 file changed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import hall_loft_v2 as hall

CONVENTION = "opencv_world_to_camera"
PROVENANCE = hall.EVIDENCE / "provenance"


def guard_precheck() -> dict:
    sys.path.insert(0, str(hall.ROOT / "godot_walk/scripts"))
    from run_freeview_vggt_pilot import memory_report

    report = memory_report()
    report["applies_to"] = (
        "no VGGT export, model load or GPU render is performed by this build; "
        "the gate is recorded because #346 covers every pipeline run"
    )
    return report


def legacy_control() -> dict:
    committed = (hall.V1_ROOM / "geometry_spec.json").read_bytes()
    rebuilt = hall.legacy_control_spec()
    return {
        "committed_sha256": hall.sha256(hall.V1_ROOM / "geometry_spec.json"),
        "rebuilt_sha256": hashlib.sha256(rebuilt).hexdigest(),
        "byte_identical": rebuilt == committed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--convention",
        choices=[CONVENTION],
        default=CONVENTION,
        help="only the #405 corrected OpenCV world-to-camera convention builds v2",
    )
    parser.add_argument(
        "--check-legacy-control",
        action="store_true",
        help="only verify that the driver reproduces the committed v1 spec",
    )
    arguments = parser.parse_args()

    failures = hall.v1_pin_failures()
    if failures:
        for failure in failures:
            print(f"V1_PIN_FAILURE: {failure}", file=sys.stderr)
        return 1

    guard = guard_precheck()
    PROVENANCE.mkdir(parents=True, exist_ok=True)
    (PROVENANCE / "guard_precheck.json").write_text(
        json.dumps(guard, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    if not guard.get("ok"):
        print("GUARD_FAILED: the #346 RAM/VRAM gate is not ok", file=sys.stderr)
        return 7

    control = legacy_control()
    if not control["byte_identical"]:
        print(
            "LEGACY_CONTROL_FAILED: the driver does not reproduce the v1 spec",
            file=sys.stderr,
        )
        return 1
    if arguments.check_legacy_control:
        print(f"LEGACY_CONTROL_OK: rebuilt v1 spec sha256={control['rebuilt_sha256']}")
        return 0

    hashes = hall.write_room()
    spec = hall.build_spec()
    spec_name = str(hall.V2_ROOM.relative_to(hall.ROOT)) + "/geometry_spec.json"
    receipt = {
        "schema_version": 1,
        "issue": 406,
        "room_id": hall.V2_ID,
        "previous_version": hall.V1_ID,
        "extrinsic_convention": arguments.convention,
        "generator": hall.relative(hall.GENERATOR_PATH),
        "generator_sha256": hall.sha256(hall.GENERATOR_PATH),
        "legacy_control": control,
        "guard_precheck": guard,
        "v1_pinned_files_unchanged": True,
        "v1_spec_sha256": hall.sha256(hall.V1_ROOM / "geometry_spec.json"),
        "measurement_receipts": {
            key: {"path": hall.relative(path), "sha256": hall.sha256(path)}
            for key, path in hall.RECEIPTS.items()
        },
        "summary": spec["summary"],
        "path": {
            "length_m": spec["authored_path"]["length_m"],
            "sinuosity": spec["authored_path"]["sinuosity"],
            "net_turn_degrees": spec["authored_path"]["net_turn_degrees"],
        },
        "room_files": hashes,
        "registration_accepted": False,
        "scale_calibrated": False,
        "operator_approved": False,
        "supersession_status": "operator_decision_pending",
    }
    (PROVENANCE / "build_receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        "BUILT industrial-hall-loft-v2: "
        f"triangles={spec['summary']['triangle_count']} "
        f"waist_median_m={spec['summary']['waist_median_m']} "
        f"path_length_m={spec['summary']['path_length_m']} "
        f"sinuosity={spec['summary']['path_sinuosity']} "
        f"spec_sha256={hashes[spec_name]}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
