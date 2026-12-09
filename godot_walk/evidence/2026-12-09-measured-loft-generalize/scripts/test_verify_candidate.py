"""Mutation tests for the #383 candidate verifier."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import verify_candidate as verifier


def real_spec() -> dict:
    return json.loads(verifier.SPEC.read_text(encoding="utf-8"))


def real_manifest() -> dict:
    return json.loads(verifier.CAPTURE_MANIFEST.read_text(encoding="utf-8"))


def failures_for(**checks) -> list[str]:
    failures = verifier.Failures()
    checks["failures"] = failures
    return failures.items


def test_real_candidate_passes_the_pure_checks() -> None:
    failures = verifier.Failures()
    verifier.check_spec(real_spec(), failures)
    verifier.check_measurement(
        real_spec(),
        json.loads(verifier.MEASUREMENT.read_text(encoding="utf-8")),
        json.loads(verifier.AGREEMENT.read_text(encoding="utf-8")),
        failures,
    )
    assert failures.items == []


def test_catalog_entry_is_rejected() -> None:
    catalog = {"rooms": [{"room_id": "industrial-hall-loft-v1"}]}
    failures = verifier.Failures()
    verifier.check_catalog(catalog, "industrial-hall-loft-v1", failures)
    assert any("catalog" in message for message in failures.items)


def test_forbidden_acceptance_file_is_rejected(tmp_path: Path) -> None:
    (tmp_path / "operator_review.json").write_text("{}", encoding="utf-8")
    failures = verifier.Failures()
    verifier.check_forbidden(tmp_path, failures)
    assert failures.items == [
        "forbidden acceptance/decision file present: operator_review.json"
    ]


def test_triangle_count_mutation_is_rejected() -> None:
    spec = real_spec()
    spec["loft"]["triangle_count"] = 3001
    failures = verifier.Failures()
    verifier.check_spec(spec, failures)
    assert any("triangle count" in message for message in failures.items)


def test_profile_mode_mutation_is_rejected() -> None:
    spec = real_spec()
    spec["profile"]["mode"] = "open_top"
    failures = verifier.Failures()
    verifier.check_spec(spec, failures)
    assert "profile mode is not closed_hall" in failures.items


def test_removed_hand_adjustments_are_rejected() -> None:
    spec = real_spec()
    spec["generation"]["hand_adjustments"] = []
    failures = verifier.Failures()
    verifier.check_spec(spec, failures)
    assert any("hand-adjustment" in message for message in failures.items)


def test_measurement_sinuosity_drift_is_rejected() -> None:
    spec = real_spec()
    measurement = json.loads(verifier.MEASUREMENT.read_text(encoding="utf-8"))
    measurement["path"]["sinuosity"] = 1.5
    failures = verifier.Failures()
    verifier.check_measurement(
        spec,
        measurement,
        json.loads(verifier.AGREEMENT.read_text(encoding="utf-8")),
        failures,
    )
    assert any("sinuosity" in message for message in failures.items)


def test_capture_pose_mismatch_is_rejected() -> None:
    spec = real_spec()
    manifest = copy.deepcopy(real_manifest())
    manifest["views"][0]["id"] = "wrong_pose"
    failures = verifier.Failures()
    verifier.check_captures(spec, manifest, failures)
    assert "capture ids do not match the spec pose list" in failures.items


def test_capture_spec_hash_mismatch_is_rejected() -> None:
    spec = real_spec()
    manifest = copy.deepcopy(real_manifest())
    manifest["geometry_spec_sha256"] = "0" * 64
    failures = verifier.Failures()
    verifier.check_captures(spec, manifest, failures)
    assert any("spec hash" in message for message in failures.items)


def test_ledger_tamper_is_rejected(tmp_path: Path) -> None:
    target = tmp_path / "file.txt"
    target.write_text("changed", encoding="utf-8")
    ledger = {"candidate": {"file.txt": "0" * 64}, "evidence": {}, "frozen": {}}
    failures = verifier.Failures()
    verifier.check_ledger(tmp_path, ledger, failures)
    assert any("ledger hash mismatch" in message for message in failures.items)
