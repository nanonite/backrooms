"""Mutation tests for the issue-379 arc-length-UV canyon verifier."""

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


@pytest.fixture()
def spec() -> dict:
    return load_json(
        ROOT
        / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/geometry_spec.json"
    )


@pytest.fixture()
def measured_spec() -> dict:
    return load_json(
        ROOT
        / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/geometry_spec.json"
    )


@pytest.fixture()
def manifest() -> dict:
    return load_json(
        ROOT
        / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/textures/swatch_atlas_manifest.json"
    )


@pytest.fixture()
def metrics() -> dict:
    return load_json(
        ROOT / "godot_walk/evidence/2026-12-09-canyon-uv/provenance/mesh_metrics.json"
    )


@pytest.fixture()
def manifests() -> tuple[dict, dict]:
    return (
        load_json(
            ROOT
            / "godot_walk/evidence/2026-12-09-canyon-uv/captures/before/capture_manifest.json"
        ),
        load_json(
            ROOT
            / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/captures/capture_manifest.json"
        ),
    )


@pytest.fixture()
def comparison() -> dict:
    return load_json(
        ROOT
        / "godot_walk/evidence/2026-12-09-canyon-uv/provenance/capture_comparison.json"
    )


@pytest.fixture()
def receipt() -> dict:
    return load_json(
        ROOT
        / "godot_walk/evidence/2026-12-09-canyon-uv/provenance/render_before_after.json"
    )


@pytest.fixture()
def ledger() -> dict:
    return load_json(
        ROOT / "godot_walk/evidence/2026-12-09-canyon-uv/provenance/pinned_hashes.json"
    )


def test_valid_spec_passes(spec: dict, measured_spec: dict, manifest: dict) -> None:
    assert check_spec(spec, measured_spec, manifest) == []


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
        (lambda s: s["loft"].__setitem__("ring_vertex_count", 20), "ring vertex"),
        (lambda s: s["loft"].__setitem__("ring_count", 20), "interpolated"),
        (lambda s: s["loft"].__setitem__("triangle_count", 99999), "triangle count"),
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
        (
            lambda s: s["loft"]["uv"].__setitem__("mode", "per-tile"),
            "UV mode",
        ),
        (
            lambda s: s["loft"]["uv"].__setitem__("wall_section_height_m", 2.4),
            "wall section height",
        ),
        (
            lambda s: s["loft"]["uv"].__setitem__("floor_cross_section_m", 3.0),
            "floor cross-section",
        ),
        (
            lambda s: s["loft"]["uv"].__setitem__("wall_variants", 3),
            "variant count",
        ),
        (
            lambda s: s["loft"]["uv"].__setitem__("texture_filter", "linear"),
            "nearest",
        ),
    ],
)
def test_spec_mutations_are_rejected(
    spec: dict, measured_spec: dict, manifest: dict, mutate, message: str
) -> None:
    mutated = copy.deepcopy(spec)
    mutate(mutated)
    assert any(
        message in error for error in check_spec(mutated, measured_spec, manifest)
    )


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (
            lambda s, m: m["sheets"]["wall_section_sheet.png"].__setitem__(
                "pure_black_pixels", 12
            ),
            "pure-black",
        ),
        (
            lambda s, m: m["sheets"]["floor_sheet.png"].__setitem__("min_channel", 0),
            "black point",
        ),
        (
            lambda s, m: m["sheets"]["wall_section_sheet.png"].__setitem__(
                "sha256", "0" * 64
            ),
            "hash drifted",
        ),
        (
            lambda s, m: m["variant_treatment"].__setitem__(
                "wall_dark_roll", [0.2] * 9
            ),
            "horizontal roll",
        ),
        (
            lambda s, m: m.__setitem__("wrap_blend_fraction", 0.0),
            "wrap-blended",
        ),
        (
            lambda s, m: m.__setitem__("no_new_source_frames", False),
            "unchanged source frames",
        ),
        (
            lambda s, m: m.__setitem__("no_synthetic_rock_detail", False),
            "synthetic rock detail",
        ),
        (
            lambda s, m: m["sheets"]["wall_section_sheet.png"].__setitem__(
                "width", 256
            ),
            "wall sheet width",
        ),
        (
            lambda s, m: s["loft"]["uv"].__setitem__("wall_variants", 8),
            "wall variant count",
        ),
    ],
)
def test_manifest_mutations_are_rejected(
    spec: dict, manifest: dict, mutate, message: str
) -> None:
    mutated_spec = copy.deepcopy(spec)
    mutated_manifest = copy.deepcopy(manifest)
    mutate(mutated_spec, mutated_manifest)
    assert any(
        message in error
        for error in check_spec(
            mutated_spec,
            load_json(
                ROOT
                / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/geometry_spec.json"
            ),
            mutated_manifest,
        )
    )


def test_valid_mesh_metrics_pass(metrics: dict, spec: dict) -> None:
    assert check_mesh_metrics(metrics, spec) == []


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda m: m.__setitem__("triangle_count", 12), "triangle count"),
        (lambda m: m.__setitem__("mesh_class", "BoxMesh"), "ArrayMesh"),
        (lambda m: m.__setitem__("surface_count", 1), "surfaces"),
        (
            lambda m: m["room_meta"].__setitem__(
                "mesh_max_wall_dihedral_degrees", 85.0
            ),
            "wall dihedral",
        ),
        (
            lambda m: m["room_meta"].__setitem__(
                "mesh_max_longitudinal_dihedral_degrees", 44.0
            ),
            "longitudinal dihedral",
        ),
        (
            lambda m: m["room_meta"].__setitem__(
                "mesh_max_cross_section_dihedral_degrees", 88.0
            ),
            "cross-section dihedral",
        ),
        (
            lambda m: m["room_meta"].__setitem__(
                "mesh_max_floor_wall_dihedral_degrees", 60.0
            ),
            "floor-wall",
        ),
        (
            lambda m: m["collision"].__setitem__("shape_class", "BoxShape3D"),
            "ConcavePolygonShape3D",
        ),
        (
            lambda m: m["collision"].__setitem__("triangle_count", 5),
            "visual triangles",
        ),
        (
            lambda m: m["collision"].__setitem__("face_count", 5),
            "three vertices",
        ),
        (
            lambda m: m["collision"].__setitem__("backface_collision", False),
            "double-sided",
        ),
        (
            lambda m: m["surfaces"][0].__setitem__("albedo_texture_present", False),
            "swatch texture",
        ),
        (
            lambda m: m["surfaces"][1].__setitem__("texture_filter_nearest", False),
            "nearest-filtered",
        ),
        (lambda m: m["surfaces"][2].__setitem__("uv_vertex_count", 0), "UVs"),
        (
            lambda m: m["room_meta"].__setitem__("mesh_triangle_count", 7),
            "metadata triangle count",
        ),
        (
            lambda m: m["room_meta"].__setitem__("loft_ring_vertices", 4),
            "ring vertex count",
        ),
        (
            lambda m: m["room_meta"].__setitem__("uv_mode", "per-tile"),
            "UV mode",
        ),
        (
            lambda m: m["room_meta"].__setitem__("uv_wall_variants", 3),
            "wall variant count",
        ),
        (
            lambda m: m["surfaces"][1]["uv"].__setitem__("distinct_u", 4),
            "distinct u",
        ),
        (
            lambda m: m["surfaces"][1]["uv"].__setitem__("max_u", 1.5),
            "leaves the 0-1",
        ),
        (
            lambda m: m["surfaces"][1].__setitem__("albedo_texture_min_channel", 0),
            "pure-black",
        ),
        (
            lambda m: m["surfaces"][1].__setitem__("albedo_texture_width", 1024),
            "nine-variant",
        ),
        (
            lambda m: m["surfaces"][0].__setitem__("albedo_texture_width", 1024),
            "eight-variant",
        ),
        (
            lambda m: m["surfaces"][1]["uv"].__setitem__("max_v", 0.6),
            "above the measured waist",
        ),
    ],
)
def test_mesh_metric_mutations_are_rejected(
    metrics: dict, spec: dict, mutate, message: str
) -> None:
    mutated = copy.deepcopy(metrics)
    mutate(mutated)
    assert any(message in error for error in check_mesh_metrics(mutated, spec))


def test_valid_manifest_pair_passes(manifests: tuple[dict, dict]) -> None:
    before, after = manifests
    assert check_manifest_pair(before, after) == []


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (
            lambda m: m["views"][0].__setitem__("position", [9.0, 0.6, 9.0]),
            "matched views",
        ),
        (
            lambda m: m["walk_path"][0].__setitem__("target", [9.0, 1.5, 9.0]),
            "walk poses",
        ),
        (lambda m: m["camera"].__setitem__("fov_degrees", 60.0), "fov"),
        (lambda m: m["camera"].__setitem__("eye_height_m", 1.6), "eye height"),
        (lambda m: m.__setitem__("registration_accepted", True), "registration"),
        (lambda m: m.__setitem__("walk_path", m["walk_path"][:1]), "walk steps"),
        (lambda m: m.__setitem__("scene", "res://elsewhere.tscn"), "UV loft scene"),
        (lambda m: m.__setitem__("geometry_spec_sha256", "0" * 64), "spec hash"),
    ],
)
def test_capture_manifest_mutations_are_rejected(
    manifests: tuple[dict, dict], mutate, message: str
) -> None:
    before, after = copy.deepcopy(manifests)
    mutate(after)
    assert any(message in error for error in check_manifest_pair(before, after))


def test_valid_comparison_passes(comparison: dict) -> None:
    assert check_comparison(comparison, ROOT) == []


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda c: c.__setitem__("issue", 378), "#379"),
        (lambda c: c["pose_match"].__setitem__("matched", False), "match"),
        (lambda c: c["summary"].__setitem__("pose_count", 3), "nine poses"),
        (
            lambda c: c["summary"].__setitem__("mean_absolute_difference", 0.0),
            "measurably different",
        ),
        (
            lambda c: c["summary"].__setitem__("near_black_reduction_fraction", 0.2),
            "near-black reduction",
        ),
        (
            lambda c: c["summary"].pop("near_black_reduction_fraction"),
            "near-black reduction",
        ),
        (lambda c: c["poses"][0].__setitem__("before_sha256", None), "hash"),
        (
            lambda c: c["poses"][0]["difference"].__setitem__("available", False),
            "difference",
        ),
    ],
)
def test_comparison_mutations_are_rejected(
    comparison: dict, mutate, message: str
) -> None:
    mutated = copy.deepcopy(comparison)
    mutate(mutated)
    assert any(message in error for error in check_comparison(mutated, ROOT))


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda r: r["guard"].__setitem__("status", "passed"), "guard block"),
        (lambda r: r.__setitem__("unguarded_fallback", False), "unguarded"),
        (lambda r: r["runs"][0].__setitem__("label", "unknown"), "missing a scene run"),
        (lambda r: r["runs"][0].__setitem__("return_code", 1), "did not exit 0"),
        (lambda r: r["runs"][1].__setitem__("timed_out", True), "timed out"),
        (lambda r: r["runs"][0].__setitem__("gpu_after", {}), "GPU snapshot"),
        (lambda r: r["runs"].pop(), "before/after"),
        (lambda r: r.__setitem__("issue", 378), "#379"),
    ],
)
def test_render_receipt_mutations_are_rejected(
    receipt: dict, mutate, message: str
) -> None:
    mutated = copy.deepcopy(receipt)
    mutate(mutated)
    assert any(message in error for error in check_render_receipt(mutated))


def test_ledger_hash_mismatch_is_detected(ledger: dict) -> None:
    mutated = copy.deepcopy(ledger)
    first = next(iter(mutated["candidate"]))
    mutated["candidate"][first] = "0" * 64
    assert any("changed" in error for error in check_ledger(mutated, ROOT))


def test_ledger_missing_file_is_detected(ledger: dict) -> None:
    mutated = copy.deepcopy(ledger)
    mutated["candidate"]["godot_walk/does-not-exist.gd"] = "0" * 64
    assert any("missing" in error for error in check_ledger(mutated, ROOT))


def test_ledger_missing_group_is_detected(ledger: dict) -> None:
    mutated = copy.deepcopy(ledger)
    mutated.pop("frozen_read_only")
    assert any("group" in error for error in check_ledger(mutated, ROOT))


def test_ledger_requires_loft_mesh_pin(ledger: dict) -> None:
    mutated = copy.deepcopy(ledger)
    mutated["candidate"] = {
        name: value
        for name, value in mutated["candidate"].items()
        if not name.endswith("/loft_mesh.gd")
    }
    assert any("loft_mesh.gd" in error for error in check_ledger(mutated, ROOT))


def test_ledger_requires_wall_sheet_pin(ledger: dict) -> None:
    mutated = copy.deepcopy(ledger)
    mutated["candidate"] = {
        name: value
        for name, value in mutated["candidate"].items()
        if not name.endswith("/textures/wall_section_sheet.png")
    }
    assert any(
        "wall_section_sheet.png" in error for error in check_ledger(mutated, ROOT)
    )


def test_frozen_catalog_mention_is_detected(ledger: dict) -> None:
    assert any(
        "catalog" in error
        for error in check_frozen(
            '{"modules": ["slot-canyon-loft-uv-v1"]}', set(ledger["candidate"])
        )
    )


def test_forbidden_decision_file_is_detected() -> None:
    files = {
        "godot_walk/source_library/sources/video/rooms/uv-loft/operator_review.json"
    }
    assert any("forbidden" in error for error in check_frozen("{}", files))


def test_accepted_adaptation_file_is_detected() -> None:
    files = {
        "godot_walk/source_library/sources/video/rooms/uv-loft/adaptation_accepted.json"
    }
    assert any("accepted adaptation" in error for error in check_frozen("{}", files))
