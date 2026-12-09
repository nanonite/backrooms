"""Mutation tests for the issue-377 measured-canyon verifier."""

from __future__ import annotations

import copy
import hashlib
from pathlib import Path

import pytest
from verify_candidate import (
    ROOT,
    check_frozen,
    check_ledger,
    check_manifest_pair,
    check_render_receipt,
    check_spec,
    load_json,
    poses,
)


@pytest.fixture()
def spec() -> dict:
    return load_json(
        ROOT
        / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/geometry_spec.json"
    )


@pytest.fixture()
def manifests() -> tuple[dict, dict]:
    candidate = load_json(
        ROOT
        / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/captures/capture_manifest.json"
    )
    courtyard = load_json(
        ROOT
        / "godot_walk/evidence/2026-12-09-measured-canyon-room/provenance/courtyard_capture_manifest.json"
    )
    return candidate, courtyard


@pytest.fixture()
def receipt() -> dict:
    return load_json(
        ROOT
        / "godot_walk/evidence/2026-12-09-measured-canyon-room/provenance/render_pair.json"
    )


def test_valid_spec_passes(spec: dict) -> None:
    assert check_spec(spec) == []


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda s: s.__setitem__("stations", s["stations"][:-1]), "station count"),
        (lambda s: s["authored_path"].__setitem__("sinuosity", 1.20), "sinuosity"),
        (lambda s: s["summary"].__setitem__("waist_median_m", 3.8), "waist median"),
        (lambda s: s["summary"].__setitem__("upper_median_m", 1.7), "upper median"),
        (
            lambda s: s["summary"].__setitem__("authored_wall_height_min_m", 3.0),
            "wall height",
        ),
        (lambda s: s["authored_sections"].__setitem__("ceiling", "flat"), "ceiling"),
        (
            lambda s: s["authored_path"].__setitem__(
                "minimum_nonadjacent_centre_distance_m", 3.0
            ),
            "centreline",
        ),
        (lambda s: s["stations"][3].__setitem__("upper_width_m", 9.0), "upper band"),
        (
            lambda s: s["matched_poses"][0].__setitem__(
                "inside_courtyard_footprint", False
            ),
            "outside",
        ),
        (
            lambda s: s["matched_poses"][0].__setitem__("eye_height_m", 1.6),
            "eye height",
        ),
    ],
)
def test_spec_mutations_are_detected(spec: dict, mutate, message: str) -> None:
    mutated = copy.deepcopy(spec)
    mutate(mutated)
    assert any(message in error for error in check_spec(mutated))


def test_valid_manifests_pass(manifests: tuple[dict, dict]) -> None:
    assert check_manifest_pair(*manifests) == []


def test_pose_projection_ignores_output_paths(manifests: tuple[dict, dict]) -> None:
    candidate, courtyard = manifests
    assert poses(candidate["views"]) == poses(courtyard["views"])
    assert all("path" not in entry for entry in poses(candidate["views"]))


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda c, y: c["camera"].__setitem__("eye_height_m", 1.6), "eye height"),
        (lambda c, y: c["camera"].__setitem__("fov_degrees", 60.0), "fov"),
        (lambda c, y: c["views"][1]["position"].__setitem__(0, 9.0), "matched views"),
        (lambda c, y: c["walk_path"][2]["target"].__setitem__(2, 9.0), "walk poses"),
        (lambda c, y: c.__setitem__("registration_accepted", True), "registration"),
        (lambda c, y: c.__setitem__("geometry_spec_sha256", "0" * 64), "geometry spec"),
        (lambda c, y: c.__setitem__("views", c["views"][:2]), "matched views"),
    ],
)
def test_manifest_mutations_are_detected(
    manifests: tuple[dict, dict], mutate, message: str
) -> None:
    candidate, courtyard = copy.deepcopy(manifests)
    mutate(candidate, courtyard)
    assert any(message in error for error in check_manifest_pair(candidate, courtyard))


def test_valid_receipt_passes(receipt: dict) -> None:
    assert check_render_receipt(receipt) == []


def test_receipt_requires_guard_block(receipt: dict) -> None:
    mutated = copy.deepcopy(receipt)
    mutated["guard"]["status"] = "passed"
    assert any("guard block" in error for error in check_render_receipt(mutated))


def test_receipt_detects_failed_run(receipt: dict) -> None:
    mutated = copy.deepcopy(receipt)
    mutated["runs"][0]["return_code"] = 1
    assert any("did not exit 0" in error for error in check_render_receipt(mutated))


def test_catalog_mutation_is_detected() -> None:
    catalog = (ROOT / "godot_walk/room_catalog/catalog.json").read_text(
        encoding="utf-8"
    )
    candidate_files = {
        "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/room.gd",
        "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/capture_resource_run.json",
    }
    assert check_frozen(catalog, candidate_files) == []
    assert any(
        "mentions" in error
        for error in check_frozen(
            catalog + "\nslot-canyon-measured-v1", candidate_files
        )
    )
    assert any(
        "forbidden" in error
        for error in check_frozen(
            catalog, {*candidate_files, "x/adaptation_candidate.json"}
        )
    )


def test_ledger_detects_changed_file(tmp_path: Path) -> None:
    target = tmp_path / "candidate" / "room.gd"
    spec_file = tmp_path / "candidate" / "geometry_spec.json"
    target.parent.mkdir(parents=True)
    target.write_text("extends Node3D\n", encoding="utf-8")
    spec_file.write_text("{}\n", encoding="utf-8")
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    spec_digest = hashlib.sha256(spec_file.read_bytes()).hexdigest()
    ledger = {
        "candidate": {
            "candidate/room.gd": digest,
            "candidate/geometry_spec.json": spec_digest,
        },
        "evidence": {"candidate/room.gd": digest},
        "measurement_inputs": {"candidate/room.gd": digest},
        "frozen_read_only": {"candidate/room.gd": digest},
    }
    assert check_ledger(ledger, tmp_path) == []
    target.write_text("extends Node3D\n# changed\n", encoding="utf-8")
    assert any("changed" in error for error in check_ledger(ledger, tmp_path))
