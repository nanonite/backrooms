"""Mutation tests for the issue-380 strata-displacement verifier."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from verify_candidate import (
    ROOT,
    check_comparison,
    check_frozen,
    check_ledger,
    check_manifest_pair,
    check_mesh_metrics,
    check_render_receipt,
    check_spec,
    load_json,
)

ROOM = "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"


@pytest.fixture()
def spec() -> dict:
    return load_json(ROOT / f"{ROOM}/slot-canyon-displace-v1/geometry_spec.json")


@pytest.fixture()
def previous() -> dict:
    return load_json(ROOT / f"{ROOM}/slot-canyon-loft-uv-v1/geometry_spec.json")


@pytest.fixture()
def measured_spec() -> dict:
    return load_json(ROOT / f"{ROOM}/slot-canyon-measured-v1/geometry_spec.json")


@pytest.fixture()
def manifest() -> dict:
    return load_json(
        ROOT / f"{ROOM}/slot-canyon-displace-v1/textures/swatch_atlas_manifest.json"
    )


@pytest.fixture()
def metrics() -> dict:
    return load_json(
        ROOT
        / "godot_walk/evidence/2026-12-09-canyon-displace/provenance/mesh_metrics.json"
    )


@pytest.fixture()
def manifests() -> tuple[dict, dict]:
    return (
        load_json(
            ROOT
            / "godot_walk/evidence/2026-12-09-canyon-displace/captures/before/capture_manifest.json"
        ),
        load_json(
            ROOT / f"{ROOM}/slot-canyon-displace-v1/captures/capture_manifest.json"
        ),
    )


@pytest.fixture()
def comparison() -> dict:
    return load_json(
        ROOT
        / "godot_walk/evidence/2026-12-09-canyon-displace/provenance/capture_comparison.json"
    )


@pytest.fixture()
def receipt() -> dict:
    return load_json(
        ROOT
        / "godot_walk/evidence/2026-12-09-canyon-displace/provenance/render_before_after.json"
    )


@pytest.fixture()
def ledger() -> dict:
    return load_json(
        ROOT
        / "godot_walk/evidence/2026-12-09-canyon-displace/provenance/pinned_hashes.json"
    )


def test_valid_spec_passes(
    spec: dict, previous: dict, measured_spec: dict, manifest: dict
) -> None:
    assert check_spec(spec, previous, measured_spec, manifest) == []


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda s: s.pop("candidate_id"), "candidate id"),
        (lambda s: s.__setitem__("stations", s["stations"][:-1]), "station count"),
        (
            lambda s: s["stations"][2].__setitem__("waist_width_m", 3.9),
            "byte-identical",
        ),
        (
            lambda s: s["matched_poses"][0].__setitem__("id", "drifted"),
            "matched poses",
        ),
        (lambda s: s["authored_path"].__setitem__("sinuosity", 1.20), "sinuosity"),
        (lambda s: s["summary"].__setitem__("waist_median_m", 3.8), "waist median"),
        (lambda s: s["summary"].__setitem__("upper_median_m", 1.7), "upper median"),
        (
            lambda s: s["summary"].__setitem__("authored_wall_height_min_m", 3.0),
            "wall height",
        ),
        (lambda s: s["loft"].__setitem__("ring_vertex_count", 15), "ring vertex"),
        (lambda s: s["loft"].__setitem__("ring_count", 79), "ring count"),
        (lambda s: s["loft"].__setitem__("triangle_count", 2214), "deterministic 2882"),
        (
            lambda s: s["loft"]["subdivision"].__setitem__("wall_vertices_per_side", 9),
            "11 vertices",
        ),
        (
            lambda s: s["loft"]["subdivision"].__setitem__("lower_segments", 4),
            "lower_segments",
        ),
        (
            lambda s: s["loft"]["subdivision"].__setitem__("triangle_budget", 5000),
            "PSX budget",
        ),
        (
            lambda s: s["loft"]["strata"].__setitem__("seed", 379),
            "strata seed",
        ),
        (
            lambda s: s["loft"]["strata"].__setitem__("layer_spacing_m", 0.62),
            "layer spacing",
        ),
        (
            lambda s: s["loft"]["strata"].__setitem__("applied_offset_bound_m", 0.5),
            "reviewed amplitude",
        ),
        (
            lambda s: s["loft"]["strata"].__setitem__("scale_band_fraction", 0.2),
            "13 % scale band",
        ),
        (
            lambda s: s["loft"]["strata"].__setitem__("width_scale_fraction", 0.2),
            "13 % band",
        ),
        (
            lambda s: s["loft"]["strata"].__setitem__("horizontal_gradient_ratio", 0.5),
            "measurably horizontal",
        ),
        (
            lambda s: s["loft"]["strata"].__setitem__(
                "probes", s["loft"]["strata"]["probes"][:-1]
            ),
            "probe",
        ),
        (lambda s: s["loft"].__setitem__("ceiling", "flat"), "ceiling"),
        (lambda s: s["loft"].__setitem__("cap_end", False), "closed"),
        (lambda s: s["loft"].__setitem__("collision", "boxes"), "same loft mesh"),
        (
            lambda s: s["loft"].__setitem__("floor_band_simplification", ""),
            "floor band",
        ),
        (
            lambda s: s["stations"][5].__setitem__("upper_width_m", 4.0),
            "narrower than the waist",
        ),
        (
            lambda s: s["matched_poses"][1].__setitem__(
                "inside_courtyard_footprint", False
            ),
            "outside the courtyard",
        ),
        (
            lambda s: s["matched_poses"][1].__setitem__("eye_height_m", 1.6),
            "eye height",
        ),
        (
            lambda s: s["loft"]["materials"].__setitem__(
                "lower_wall", "wall_strata_dark.png"
            ),
            "derived sheets",
        ),
        (lambda s: s["loft"]["uv"].__setitem__("mode", "per-tile"), "UV mode"),
        (
            lambda s: s["loft"]["uv"].__setitem__("wall_section_height_m", 2.4),
            "wall section height",
        ),
        (
            lambda s: s["loft"]["uv"].__setitem__("floor_cross_section_m", 3.0),
            "floor cross-section",
        ),
        (
            lambda s: s["loft"]["uv"].__setitem__("texture_filter", "linear"),
            "nearest filtering",
        ),
    ],
)
def test_spec_mutations_are_rejected(
    spec: dict,
    previous: dict,
    measured_spec: dict,
    manifest: dict,
    mutate,
    message: str,
) -> None:
    mutated = copy.deepcopy(spec)
    mutate(mutated)
    errors = check_spec(mutated, previous, measured_spec, manifest)
    assert any(message in error for error in errors), errors


def test_previous_spec_must_be_loft_uv(
    spec: dict, previous: dict, measured_spec: dict, manifest: dict
) -> None:
    mutated = copy.deepcopy(previous)
    mutated["candidate_id"] = "something-else"
    errors = check_spec(spec, mutated, measured_spec, manifest)
    assert any("previous spec" in error for error in errors)


def test_valid_metrics_pass(metrics: dict, spec: dict) -> None:
    assert check_mesh_metrics(metrics, spec) == []


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda m: m.__setitem__("triangle_count", 2214), "deterministic 2882"),
        (lambda m: m.__setitem__("mesh_class", "BoxMesh"), "ArrayMesh"),
        (lambda m: m.__setitem__("surface_count", 3), "floor/lower/upper/cap"),
        (
            lambda m: m.__setitem__("vertex_hash_sha256", "0" * 64),
            "vertex hash",
        ),
        (
            lambda m: m["room_meta"].__setitem__(
                "mesh_max_wall_dihedral_degrees", 88.0
            ),
            "wall dihedral",
        ),
        (
            lambda m: m["room_meta"].__setitem__(
                "mesh_max_longitudinal_dihedral_degrees", 40.0
            ),
            "longitudinal",
        ),
        (
            lambda m: m["room_meta"].__setitem__(
                "mesh_max_floor_wall_dihedral_degrees", 60.0
            ),
            "right angle",
        ),
        (
            lambda m: m["room_meta"].__setitem__("mesh_strata_max_outward_m", 0.5),
            "declared bound",
        ),
        (
            lambda m: m["room_meta"].__setitem__("mesh_strata_max_inward_m", 0.0),
            "two-sided",
        ),
        (
            lambda m: m["room_meta"].__setitem__("mesh_strata_rms_offset_m", 0.0),
            "nearly flat",
        ),
        (
            lambda m: m["room_meta"].__setitem__("mesh_strata_displaced_points", 0),
            "too few",
        ),
        (
            lambda m: m["collision"].__setitem__("triangle_count", 10),
            "collision triangles",
        ),
        (
            lambda m: m["collision"].__setitem__("backface_collision", False),
            "double-sided",
        ),
        (
            lambda m: m["surfaces"][1].__setitem__("triangle_count", 0),
            "triangle count drifted",
        ),
        (
            lambda m: m["surfaces"][0].__setitem__("texture_filter_nearest", False),
            "nearest-filtered",
        ),
        (
            lambda m: m["surfaces"][2]["uv"].__setitem__("distinct_u", 2),
            "distinct u",
        ),
        (
            lambda m: m["surfaces"][1]["uv"].__setitem__("max_v", 0.2),
            "lower wall v",
        ),
        (
            lambda m: m["width_probes"].__setitem__("probe_count", 10),
            "20 stations",
        ),
        (
            lambda m: m["width_probes"].__setitem__("max_deviation_fraction", 0.2),
            "13 % band",
        ),
        (
            lambda m: m["capsule_sweep"].__setitem__("blocked", 1),
            "capsule is blocked",
        ),
        (
            lambda m: m["capsule_sweep"].__setitem__("ring_count", 10),
            "corridor ring",
        ),
    ],
)
def test_metric_mutations_are_rejected(
    metrics: dict, spec: dict, mutate, message: str
) -> None:
    mutated = copy.deepcopy(metrics)
    mutate(mutated)
    errors = check_mesh_metrics(mutated, spec)
    assert any(message in error for error in errors), errors


def test_valid_manifests_pass(manifests: tuple[dict, dict]) -> None:
    before, after = manifests
    assert check_manifest_pair(before, after) == []


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (
            lambda before, after: after["camera"].__setitem__("fov_degrees", 60.0),
            "fov",
        ),
        (
            lambda before, after: after["views"][0]["position"].__setitem__(0, 9.0),
            "matched views",
        ),
        (
            lambda before, after: after.__setitem__("geometry_spec_sha256", "0" * 64),
            "spec hash",
        ),
        (
            lambda before, after: after.__setitem__("registration_accepted", True),
            "registration",
        ),
        (
            lambda before, after: after.__setitem__("scene", "res://wrong.tscn"),
            "displaced scene",
        ),
    ],
)
def test_manifest_mutations_are_rejected(
    manifests: tuple[dict, dict], mutate, message: str
) -> None:
    before, after = copy.deepcopy(manifests)
    mutate(before, after)
    errors = check_manifest_pair(before, after)
    assert any(message in error for error in errors), errors


def test_valid_comparison_passes(comparison: dict) -> None:
    assert check_comparison(comparison, ROOT) == []


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda c: c.__setitem__("issue", 379), "#380 receipt"),
        (
            lambda c: c["summary"].__setitem__("mean_absolute_difference", 0.0),
            "barely different",
        ),
        (
            lambda c: c["summary"].__setitem__("detail_energy_ratio", None),
            "detail-energy",
        ),
        (
            lambda c: c["poses"][0].__setitem__("before_sha256", "0" * 64),
            "hash is missing or drifted",
        ),
        (
            lambda c: c["pose_match"].__setitem__("matched", False),
            "did not match",
        ),
    ],
)
def test_comparison_mutations_are_rejected(
    comparison: dict, mutate, message: str
) -> None:
    mutated = copy.deepcopy(comparison)
    mutate(mutated)
    errors = check_comparison(mutated, ROOT)
    assert any(message in error for error in errors), errors


def test_valid_render_receipt_passes(receipt: dict) -> None:
    assert check_render_receipt(receipt) == []


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda r: r.__setitem__("issue", 379), "#380 receipt"),
        (lambda r: r["guard"].__setitem__("status", "passed"), "guard block"),
        (lambda r: r.__setitem__("unguarded_fallback", False), "unguarded"),
        (lambda r: r["runs"][0].__setitem__("return_code", 1), "did not exit 0"),
        (lambda r: r["runs"][0].__setitem__("label", "other"), "scene run"),
        (lambda r: r["runs"][1].__setitem__("gpu_after", {}), "GPU snapshot"),
    ],
)
def test_render_receipt_mutations_are_rejected(
    receipt: dict, mutate, message: str
) -> None:
    mutated = copy.deepcopy(receipt)
    mutate(mutated)
    errors = check_render_receipt(mutated)
    assert any(message in error for error in errors), errors


def test_valid_ledger_passes(ledger: dict) -> None:
    assert check_ledger(ledger, ROOT) == []


@pytest.mark.parametrize("relative", [None, "missing/file.txt"])
def test_ledger_mutations_are_rejected(ledger: dict, relative: str | None) -> None:
    mutated = copy.deepcopy(ledger)
    if relative is None:
        mutated["candidate"] = {}
    else:
        mutated["candidate"][relative] = "0" * 64
    errors = check_ledger(mutated, ROOT)
    assert errors


def test_frozen_catalog_must_not_mention_the_candidate() -> None:
    errors = check_frozen("slot-canyon-displace-v1", set())
    assert any("catalog mentions" in error for error in errors)


def test_frozen_decision_files_are_rejected() -> None:
    errors = check_frozen("", {"rooms/x/operator_review.json"})
    assert any("forbidden decision file" in error for error in errors)
