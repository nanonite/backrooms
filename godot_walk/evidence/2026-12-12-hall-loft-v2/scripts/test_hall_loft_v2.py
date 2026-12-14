#!/usr/bin/env python3
"""Tests for the #406 industrial-hall-loft-v2 candidate.

The heavy Godot checks live in ``verify_v2.py`` and their receipts are
committed under ``provenance/``.  These tests are fast, deterministic and
read-only: they prove the driver reproduces both specs byte-for-byte, the v2
room is exactly the enumerated derivation, v1 and the frozen files are
untouched, v2 is unregistered, and the committed G4 receipt passes.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import hall_loft_v2 as hall

EVIDENCE = hall.EVIDENCE
PROVENANCE = EVIDENCE / "provenance"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_legacy_control_reproduces_v1_spec():
    committed = (hall.V1_ROOM / "geometry_spec.json").read_bytes()
    assert hall.legacy_control_spec() == committed


def test_v2_spec_is_reproducible():
    committed = (hall.V2_ROOM / "geometry_spec.json").read_bytes()
    assert hall.serialise(hall.build_spec()) == committed


def test_v2_spec_invariants():
    spec = read_json(hall.V2_ROOM / "geometry_spec.json")
    assert spec["candidate_id"] == hall.V2_ID
    assert spec["source_id"] == "video-ccf9722164a0bdc8"
    assert len(spec["stations"]) == 20
    summary = spec["summary"]
    assert summary["triangle_count"] == 2400
    assert summary["ring_vertex_count"] == 20
    assert summary["ring_count"] == 60
    assert summary["path_sinuosity"] <= 1.15
    assert spec["generation"]["extrinsic_convention"] == hall.CONVENTION
    assert spec["version_provenance"]["extrinsic_convention"] == hall.CONVENTION
    assert spec["version_provenance"]["previous_version"] == hall.V1_ID
    assert (
        spec["version_provenance"]["supersession_status"] == "operator_decision_pending"
    )
    assert spec["derived_from"]["measurement_a_path"].endswith("hall/A_opencv.json")
    assert spec["derived_from"]["measurement_b_path"].endswith("hall/B_opencv.json")
    assert spec["derived_from"]["agreement_path"].endswith("hall/agreement_opencv.json")
    assert spec["version_provenance"]["v1_spec_sha256"] == hall.sha256(
        hall.V1_ROOM / "geometry_spec.json"
    )
    for adjustment in spec["generation"]["hand_adjustments"]:
        if adjustment["change"].startswith("path is the measured camera path"):
            assert "1.039" in adjustment["reason"]
            break
    else:  # pragma: no cover - the generator always records it
        raise AssertionError("measured-path adjustment missing")


def test_room_files_are_the_derivation():
    expected = hall.room_files()
    assert expected == {name: (hall.V2_ROOM / name).read_bytes() for name in expected}
    assert (
        expected["general_loft_mesh.gd"]
        == (hall.V1_ROOM / "general_loft_mesh.gd").read_bytes()
    )
    for texture in ("ceiling_sheet.png", "floor_sheet.png", "wall_section_sheet.png"):
        assert (
            expected[f"textures/{texture}"]
            == (hall.V1_ROOM / "textures" / texture).read_bytes()
        )
    manifest = expected["textures/swatch_atlas_manifest.json"].decode("utf-8")
    assert "rooms/industrial-hall-loft-v2/textures/" in manifest
    assert "rooms/industrial-hall-loft-v1/" not in manifest


def test_room_scripts_do_not_point_at_v1():
    for name in ("room.gd", "room.tscn", "test_room.gd"):
        text = (hall.V2_ROOM / name).read_text(encoding="utf-8")
        assert "rooms/industrial-hall-loft-v1/" not in text
    room_gd = (hall.V2_ROOM / "room.gd").read_text(encoding="utf-8")
    assert 'set_meta("room_id", "industrial_hall_loft_v2")' in room_gd
    assert 'set_meta("extrinsic_convention", "opencv_world_to_camera")' in room_gd
    assert 'set_meta("supersession_status", "operator_decision_pending")' in room_gd


def test_v1_and_frozen_files_are_byte_unchanged():
    assert hall.v1_pin_failures() == []
    assert hall.sha256(hall.V1_ROOM / "geometry_spec.json") == (
        "c668e60f2bac1f4b6fbc451bdac4c12e50abe8fcfcb991298e6af92094a05a3d"
    )
    frozen = read_json(hall.AUDIT / "provenance/pinned_hashes.json")["files"]["frozen"]
    for name, digest in frozen.items():
        assert hall.sha256(hall.ROOT / name) == digest, name


def test_v2_is_not_registered_and_catalog_is_unchanged():
    documents = [hall.CATALOG]
    documents += sorted(hall.SOURCE_ROOT.glob("source_manifest*.json"))
    documents += sorted((hall.ROOT / "godot_walk/source_library").glob("index*.json"))
    for path in documents:
        text = path.read_text(encoding="utf-8")
        assert hall.V2_ID not in text, path
        assert "industrial_hall_loft_v2" not in text, path
    frozen = read_json(hall.AUDIT / "provenance/pinned_hashes.json")["files"]["frozen"]
    assert hall.sha256(hall.CATALOG) == frozen["godot_walk/room_catalog/catalog.json"]


def test_no_catalog_or_approval_record_in_the_v2_room():
    forbidden = {
        "adaptation_candidate.json",
        "adaptation_standalone_accepted_v1.json",
        "operator_review.json",
        "catalog_admission_decision.json",
        "standalone_test_receipt.json",
    }
    names = {path.name for path in hall.V2_ROOM.rglob("*") if path.is_file()}
    assert not (names & forbidden)
    spec = read_json(hall.V2_ROOM / "geometry_spec.json")
    assert "registration_accepted" not in spec
    assert "scale_calibrated" not in spec


def test_g4_receipt_passes():
    receipt = read_json(PROVENANCE / "g4_receipt.json")
    assert receipt["room_id"] == hall.V2_ID
    assert receipt["failures"] == []
    assert all(receipt["g4_checks"].values())
    v2 = receipt["v2"]
    assert v2["triangle_count"] == 2400
    assert v2["ring_vertex_count"] == 20
    assert v2["samples_per_station_interval"] == 3
    assert v2["surface_count"] == 5
    assert v2["capsule_clearance_m"] >= 0.30
    assert v2["max_cross_section_dihedral_degrees"] <= 100.0
    assert v2["max_longitudinal_dihedral_degrees"] <= 26.0
    assert v2["vertex_hash_sha256"] == receipt["v2_rebuild_vertex_hash"]
    assert abs(receipt["station_displacement_v1_to_v2"]["median_m"] - 4.80) < 0.01
    assert abs(receipt["station_displacement_v1_to_v2"]["max_m"] - 15.71) < 0.01
    assert receipt["v1_control"]["triangle_count"] == v2["triangle_count"]


def test_runtime_checks_passed():
    runtime = read_json(PROVENANCE / "runtime_checks.json")
    assert runtime["v1_control"]["passed"] is True
    assert runtime["v2"]["passed"] is True
    assert runtime["launch_smoke"]["passed"] is True


def test_launch_targets_exist():
    scene = hall.V2_ROOM / "room.tscn"
    text = scene.read_text(encoding="utf-8")
    assert 'path="res://source_library/sources/video-ccf9722164a0bdc8/rooms/' in text
    assert "industrial-hall-loft-v2/room.gd" in text
    for name in (
        "room.gd",
        "general_loft_mesh.gd",
        "geometry_spec.json",
        "test_room.gd",
        "textures/ceiling_sheet.png",
        "textures/floor_sheet.png",
        "textures/wall_section_sheet.png",
    ):
        assert (hall.V2_ROOM / name).is_file(), name
