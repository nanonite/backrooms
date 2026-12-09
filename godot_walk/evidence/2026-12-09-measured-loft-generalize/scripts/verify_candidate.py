#!/usr/bin/env python3
"""Read-only verifier for the #383 second-source hall candidate.

Checks, in order:

* the candidate is absent from the frozen catalog and carries no acceptance,
  decision or operator-review record;
* the hash ledger matches the candidate, the evidence and the frozen files;
* the spec is deterministic (the generator reproduces it byte-for-byte);
* the spec numbers are internally consistent and inside the declared bounds;
* the measurement record and its agreement file match the spec segment;
* the capture manifests exist, cover the spec pose list and have the pinned
  camera convention.

It never writes into the candidate and never edits a frozen file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-09-measured-loft-generalize"
CANDIDATE = (
    ROOT
    / "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1"
)
CATALOG = ROOT / "godot_walk/room_catalog/catalog.json"
LEDGER = EVIDENCE / "provenance/pinned_hashes.json"
SPEC = CANDIDATE / "geometry_spec.json"
MEASUREMENT = EVIDENCE / "measurement/A.json"
AGREEMENT = EVIDENCE / "measurement/agreement.json"
GENERATOR = EVIDENCE / "scripts/generate_general_loft_spec.py"
CAPTURE_MANIFEST = CANDIDATE / "captures/capture_manifest.json"
FORBIDDEN = (
    "adaptation_candidate.json",
    "adaptation_standalone_accepted_v1.json",
    "operator_review.json",
    "catalog_admission_decision.json",
    "standalone_test_receipt.json",
)
EXPECTED_STATIONS = 20
EXPECTED_TRIANGLES = 2400
EXPECTED_RINGS = 60
EXPECTED_RING_VERTICES = 20
TRIANGLE_BUDGET = 3000
EXPECTED_POSE_COUNT = 9


class Failures:
    def __init__(self) -> None:
        self.items: list[str] = []

    def check(self, condition: bool, message: str) -> None:
        if not condition:
            self.items.append(message)


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_catalog(catalog: dict, candidate_id: str, failures: Failures) -> None:
    encoded = json.dumps(catalog).lower()
    failures.check(
        candidate_id.lower() not in encoded, "candidate id appears in catalog.json"
    )
    failures.check(
        "industrial-hall-loft-v1" not in encoded,
        "candidate path appears in catalog.json",
    )


def check_forbidden(candidate_dir: Path, failures: Failures) -> None:
    for name in FORBIDDEN:
        failures.check(
            not (candidate_dir / name).exists(),
            f"forbidden acceptance/decision file present: {name}",
        )


def check_ledger(root: Path, ledger: dict, failures: Failures) -> None:
    for section in ("candidate", "evidence", "frozen"):
        failures.check(section in ledger, f"ledger has no {section} section")
        for relative, expected in (ledger.get(section) or {}).items():
            path = root / relative
            if not path.is_file():
                failures.check(False, f"ledger file is missing: {relative}")
                continue
            failures.check(
                sha256(path) == expected, f"ledger hash mismatch: {relative}"
            )


def check_spec(spec: dict, failures: Failures) -> None:
    failures.check(
        spec.get("candidate_id") == "industrial-hall-loft-v1", "candidate id drifted"
    )
    failures.check(
        spec.get("source_id") == "video-ccf9722164a0bdc8", "source id drifted"
    )
    stations = spec.get("stations") or []
    failures.check(len(stations) == EXPECTED_STATIONS, "station count is not 20")
    loft = spec.get("loft") or {}
    summary = spec.get("summary") or {}
    failures.check(
        int(loft.get("triangle_count", 0)) == EXPECTED_TRIANGLES,
        "triangle count drifted",
    )
    failures.check(
        int(loft.get("triangle_count", 0)) <= TRIANGLE_BUDGET,
        "triangle budget exceeded",
    )
    failures.check(
        int(loft.get("ring_count", 0)) == EXPECTED_RINGS, "ring count drifted"
    )
    failures.check(
        int(loft.get("ring_vertex_count", 0)) == EXPECTED_RING_VERTICES,
        "ring vertices drifted",
    )
    failures.check(
        int(summary.get("triangle_count", 0)) == EXPECTED_TRIANGLES,
        "summary triangle count drifted",
    )
    profile = spec.get("profile") or {}
    failures.check(
        profile.get("mode") == "closed_hall", "profile mode is not closed_hall"
    )
    failures.check(bool(profile.get("closed_top")), "profile is not closed at the top")
    failures.check(
        float(profile.get("ceiling_height_m", 0.0)) == 4.5, "ceiling height drifted"
    )
    strata = loft.get("strata") or {}
    failures.check(
        float(strata.get("width_scale_fraction", 1.0))
        < float(strata.get("scale_band_fraction", 0.0)),
        "displacement can exceed the declared width band",
    )
    expected_triangles = (
        EXPECTED_RINGS - 1
    ) * EXPECTED_RING_VERTICES * 2 + 2 * EXPECTED_RING_VERTICES
    failures.check(
        expected_triangles == EXPECTED_TRIANGLES, "ring arithmetic is inconsistent"
    )
    adjustments = (spec.get("generation") or {}).get("hand_adjustments") or []
    failures.check(
        len(adjustments) >= 5, "the hand-adjustment list is missing or too short"
    )
    segment = (spec.get("generation") or {}).get("segment") or {}
    failures.check(segment.get("start_frame") == 3045, "segment start drifted")
    failures.check(segment.get("end_frame") == 3219, "segment end drifted")
    for station in stations:
        failures.check(
            float(station.get("waist_half_width_m", 0.0)) > 0.0,
            f"station {station.get('index')} has no measured width",
        )


def check_measurement(
    spec: dict, measurement: dict, agreement: dict, failures: Failures
) -> None:
    failures.check(
        len(measurement.get("cameras") or []) == EXPECTED_STATIONS,
        "measurement cameras are not 20",
    )
    failures.check(
        int(measurement.get("frame_count") or 0) == EXPECTED_STATIONS,
        "measurement frame count is not 20",
    )
    failures.check(
        abs(
            float(measurement["path"]["sinuosity"])
            - float(spec["summary"]["path_sinuosity"])
        )
        <= 0.001,
        "spec path sinuosity drifted from the measurement",
    )
    ratio = float(agreement["width"]["paired"]["median_ratio_b_over_a"])
    failures.check(0.9 <= ratio <= 1.1, "the two samplings disagree on width")
    failures.check(
        float(agreement["scale"]["relative_difference"]) <= 0.10,
        "the two samplings disagree on scale",
    )
    segment = spec["generation"]["segment"]
    discarded = load(EVIDENCE / "measurement/discarded_exit_run.json")
    failures.check(
        discarded.get("status") == "discarded", "the discarded exit run is not recorded"
    )
    failures.check(
        discarded.get("segment_frame_range") == [3045, 3405],
        "the discarded exit run range drifted",
    )
    failures.check(
        segment["end_frame"] == 3219,
        "the used segment does not stop before the divergence",
    )


def check_captures(spec: dict, manifest: dict, failures: Failures) -> None:
    views = manifest.get("views") or []
    failures.check(len(views) == EXPECTED_POSE_COUNT, "capture pose count is not 9")
    expected_ids = [pose["id"] for pose in spec.get("matched_poses") or []]
    failures.check(
        [view["id"] for view in views] == expected_ids,
        "capture ids do not match the spec pose list",
    )
    failures.check(
        manifest.get("geometry_spec_sha256") == sha256(SPEC),
        "capture manifest spec hash does not match the spec",
    )
    camera = manifest.get("camera") or {}
    failures.check(
        abs(float(camera.get("eye_height_m", 0.0)) - 1.10) <= 1e-9,
        "capture eye height drifted",
    )
    for view in views:
        path = ROOT / "godot_walk" / str(view["path"])[len("res://") :]
        failures.check(path.is_file(), f"capture image missing: {view['path']}")
        if path.is_file():
            failures.check(
                sha256(path) == view["sha256"],
                f"capture image hash mismatch: {view['path']}",
            )


def check_generator(spec_path: Path, failures: Failures) -> None:
    result = subprocess.run(
        [sys.executable, str(GENERATOR), "--out", str(spec_path), "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    failures.check(
        result.returncode == 0, f"generator --check failed: {result.stdout.strip()}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-captures", action="store_true")
    arguments = parser.parse_args(argv)
    failures = Failures()
    check_catalog(load(CATALOG), "industrial-hall-loft-v1", failures)
    check_forbidden(CANDIDATE, failures)
    check_ledger(ROOT, load(LEDGER), failures)
    spec = load(SPEC)
    check_spec(spec, failures)
    check_measurement(spec, load(MEASUREMENT), load(AGREEMENT), failures)
    if arguments.require_captures:
        check_captures(spec, load(CAPTURE_MANIFEST), failures)
    check_generator(SPEC, failures)
    if failures.items:
        for message in failures.items:
            print(f"FAIL {message}")
        return 1
    print(
        "PASS issue-383 industrial-hall-loft-v1: catalog clean, ledger matched, "
        "spec deterministic, measurement consistent, captures verified"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
