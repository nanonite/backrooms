#!/usr/bin/env python3
"""Read-only verifier for the #377 measured slot-canyon candidate.

It proves the generated geometry still matches the #376 measurement profile,
every pinned file is unchanged, the candidate is absent from the frozen catalog,
and the candidate/courtyard capture manifests are pose-for-pose matched. It
does not run Godot and it does not judge appearance.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CANDIDATE = "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1"
EVIDENCE = "godot_walk/evidence/2026-12-09-measured-canyon-room"
SPEC_PATH = f"{CANDIDATE}/geometry_spec.json"
LEDGER_PATH = f"{EVIDENCE}/provenance/pinned_hashes.json"
CANDIDATE_MANIFEST = f"{CANDIDATE}/captures/capture_manifest.json"
COURTYARD_MANIFEST = f"{EVIDENCE}/provenance/courtyard_capture_manifest.json"
RENDER_RECEIPT = f"{EVIDENCE}/provenance/render_pair.json"
CATALOG = "godot_walk/room_catalog/catalog.json"
FORBIDDEN_NAMES = (
    "adaptation_candidate.json",
    "operator_review.json",
    "catalog_admission_decision.json",
)


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_spec(spec: dict) -> list[str]:
    errors: list[str] = []
    stations = spec.get("stations") or []
    summary = spec.get("summary") or {}
    path = spec.get("authored_path") or {}
    measurement = spec.get("measurement") or {}
    if len(stations) != 20:
        errors.append(f"station count is {len(stations)}, expected 20")
    sinuosity = float(path.get("sinuosity", 0.0))
    if abs(sinuosity - 1.282) > 0.02:
        errors.append(
            f"sinuosity {sinuosity:.3f} is outside the recorded 1.282 +/- 0.02"
        )
    if abs(float(measurement.get("recorded_sinuosity", 0.0)) - 1.282041) > 0.0001:
        errors.append("recorded sinuosity is not the #376 value")
    if abs(float(summary.get("waist_median_m", 0.0)) - 3.50) > 0.05:
        errors.append("waist median is outside 3.50 +/- 0.05 m")
    if abs(float(summary.get("upper_median_m", 0.0)) - 1.40) > 0.05:
        errors.append("upper median is outside 1.40 +/- 0.05 m")
    if float(summary.get("authored_wall_height_min_m", 0.0)) < 3.6:
        errors.append("authored wall height is below the 3.6 m visible lower bound")
    if (spec.get("authored_sections") or {}).get("ceiling") is not None:
        errors.append("spec declares a ceiling")
    if float(path.get("minimum_nonadjacent_centre_distance_m", 0.0)) <= 3.5:
        errors.append("authored centreline is closer than the corridor width")
    for station in stations:
        if float(station["upper_width_m"]) >= float(station["waist_width_m"]):
            errors.append(
                f"station {station['index']} upper band is not narrower than the waist"
            )
    for pose in spec.get("matched_poses") or []:
        if not pose.get("inside_courtyard_footprint"):
            errors.append(
                f"matched pose {pose.get('id')} is outside the courtyard footprint"
            )
        if abs(float(pose.get("eye_height_m", 0.0)) - 1.10) > 0.0001:
            errors.append(
                f"matched pose {pose.get('id')} does not use the 1.10 m eye height"
            )
    return errors


def check_ledger(ledger: dict, root: Path) -> list[str]:
    errors: list[str] = []
    for group_name in (
        "candidate",
        "evidence",
        "measurement_inputs",
        "frozen_read_only",
    ):
        group = ledger.get(group_name)
        if not isinstance(group, dict) or not group:
            errors.append(f"ledger group {group_name} is missing or empty")
            continue
        for relative, expected in group.items():
            path = root / relative
            if not path.is_file():
                errors.append(f"pinned file is missing: {relative}")
            elif sha256(path) != expected:
                errors.append(f"pinned file changed: {relative}")
    if not any(name.endswith("/room.gd") for name in (ledger.get("candidate") or {})):
        errors.append("ledger does not pin the candidate room.gd")
    if not any(
        name.endswith("/geometry_spec.json") for name in (ledger.get("candidate") or {})
    ):
        errors.append("ledger does not pin the geometry spec")
    return errors


def check_frozen(catalog_text: str, candidate_files: set[str]) -> list[str]:
    errors: list[str] = []
    if "slot-canyon-measured" in catalog_text or "slot_canyon_measured" in catalog_text:
        errors.append("frozen catalog mentions the measured candidate")
    for relative in candidate_files:
        for forbidden in FORBIDDEN_NAMES:
            if Path(relative).name == forbidden:
                errors.append(
                    f"candidate directory contains forbidden decision file: {relative}"
                )
        if Path(relative).name.startswith("adaptation_") and Path(
            relative
        ).name.endswith("_accepted.json"):
            errors.append(
                f"candidate directory contains an accepted adaptation record: {relative}"
            )
    return errors


def poses(entries: list[dict]) -> list[tuple]:
    return [
        (entry.get("id"), entry.get("position"), entry.get("target"))
        for entry in entries
    ]


def check_manifest_pair(candidate: dict, courtyard: dict) -> list[str]:
    errors: list[str] = []
    if candidate.get("camera") != courtyard.get("camera"):
        errors.append("capture manifests disagree on the camera")
    if poses(candidate.get("views") or []) != poses(courtyard.get("views") or []):
        errors.append("capture manifests disagree on the matched views")
    if poses(candidate.get("walk_path") or []) != poses(
        courtyard.get("walk_path") or []
    ):
        errors.append("capture manifests disagree on the walk poses")
    camera = candidate.get("camera") or {}
    if abs(float(camera.get("eye_height_m", 0.0)) - 1.10) > 0.0001:
        errors.append("capture camera does not record the 1.10 m eye height")
    if abs(float(camera.get("fov_degrees", 0.0)) - 75.0) > 0.0001:
        errors.append("capture camera fov is not the pinned 75 degrees")
    if candidate.get("registration_accepted") or candidate.get("scale_calibrated"):
        errors.append("candidate capture manifest claims registration or calibration")
    if candidate.get("geometry_spec_sha256") != courtyard.get("geometry_spec_sha256"):
        errors.append("capture manifests disagree on the geometry spec hash")
    if len(candidate.get("views") or []) < 4:
        errors.append("fewer than four matched views were captured")
    if len(candidate.get("walk_path") or []) < 3:
        errors.append("fewer than three matched walk steps were captured")
    return errors


def png_size(path: Path) -> tuple[int, int] | None:
    if not path.is_file():
        return None
    with path.open("rb") as stream:
        header = stream.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    width, height = struct.unpack(">II", header[16:24])
    return width, height


def check_render_receipt(receipt: dict) -> list[str]:
    errors: list[str] = []
    if receipt.get("guard", {}).get("status") != "blocked":
        errors.append("render receipt does not record the shared guard block")
    if receipt.get("unguarded_fallback") is not True:
        errors.append("render receipt does not declare the unguarded fallback")
    runs = receipt.get("runs") or []
    if len(runs) != 2:
        errors.append("render receipt does not hold two runs")
    for run in runs:
        if run.get("return_code") != 0:
            errors.append(f"render run {run.get('label')} did not exit 0")
        if run.get("timed_out"):
            errors.append(f"render run {run.get('label')} timed out")
        gpu = run.get("gpu_after") or {}
        if not gpu.get("memory_total_mib"):
            errors.append(f"render run {run.get('label')} has no GPU snapshot")
    return errors


def verify(root: Path, require_captures: bool = False) -> dict:
    errors: list[str] = []
    evidence: dict = {}
    spec = load_json(root / SPEC_PATH)
    ledger = load_json(root / LEDGER_PATH)
    errors.extend(check_spec(spec))
    errors.extend(check_ledger(ledger, root))
    catalog_text = (root / CATALOG).read_text(encoding="utf-8")
    errors.extend(check_frozen(catalog_text, set(ledger.get("candidate") or {})))
    candidate_manifest_path = root / CANDIDATE_MANIFEST
    courtyard_manifest_path = root / COURTYARD_MANIFEST
    if candidate_manifest_path.is_file() and courtyard_manifest_path.is_file():
        candidate_manifest = load_json(candidate_manifest_path)
        courtyard_manifest = load_json(courtyard_manifest_path)
        errors.extend(check_manifest_pair(candidate_manifest, courtyard_manifest))
        evidence["captures_present"] = True
        sizes = []
        for view in candidate_manifest.get("views") or []:
            size = png_size(
                root
                / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/captures"
                / f"{view['id']}.png"
            )
            if size is not None:
                sizes.append(size)
        if sizes and any(size != (1152, 648) for size in sizes):
            errors.append("candidate capture PNGs are not 1152x648")
        evidence["capture_sizes"] = sorted(set(sizes))
    else:
        evidence["captures_present"] = False
        if require_captures:
            errors.append("paired capture manifests are missing")
    receipt_path = root / RENDER_RECEIPT
    if receipt_path.is_file():
        errors.extend(check_render_receipt(load_json(receipt_path)))
    else:
        errors.append("render receipt is missing")
    resource_path = root / CANDIDATE / "capture_resource_run.json"
    if resource_path.is_file():
        resource = load_json(resource_path)
        if resource.get("guard", {}).get("status") != "blocked":
            errors.append("candidate resource record does not record the guard block")
    else:
        errors.append("candidate capture resource record is missing")
    evidence["sinuosity"] = spec["authored_path"]["sinuosity"]
    evidence["waist_median_m"] = spec["summary"]["waist_median_m"]
    evidence["upper_median_m"] = spec["summary"]["upper_median_m"]
    return {"errors": errors, "evidence": evidence}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--require-captures", action="store_true")
    arguments = parser.parse_args()
    result = verify(arguments.root, arguments.require_captures)
    for error in result["errors"]:
        print(f"FAIL {error}")
    if result["errors"]:
        return 1
    evidence = result["evidence"]
    print(
        "PASS issue-377 measured canyon: "
        f"sinuosity={evidence['sinuosity']} "
        f"waist_median={evidence['waist_median_m']} m "
        f"upper_median={evidence['upper_median_m']} m "
        f"captures_present={evidence['captures_present']} "
        "frozen files unchanged, no catalog entry, matched capture poses"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
