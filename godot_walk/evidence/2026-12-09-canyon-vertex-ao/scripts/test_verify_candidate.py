#!/usr/bin/env python3
"""Mutation tests for the #381 read-only candidate verifier."""

from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
SCRIPT = (
    ROOT / "godot_walk/evidence/2026-12-09-canyon-vertex-ao/scripts/verify_candidate.py"
)
EVIDENCE = "godot_walk/evidence/2026-12-09-canyon-vertex-ao"
CANDIDATE = (
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/"
    "slot-canyon-vertex-ao-v1"
)


def load_module():
    spec = importlib.util.spec_from_file_location("verify_vertex_ao", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


verify = load_module()


def read(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def spec() -> dict:
    return read(f"{CANDIDATE}/geometry_spec.json")


@pytest.fixture(scope="module")
def bake() -> dict:
    return read(f"{CANDIDATE}/ao_bake.json")


@pytest.fixture(scope="module")
def geometry() -> dict:
    return read(f"{EVIDENCE}/provenance/bake_geometry.json")


@pytest.fixture(scope="module")
def metrics() -> dict:
    return read(f"{EVIDENCE}/provenance/mesh_metrics.json")


@pytest.fixture(scope="module")
def manifests() -> tuple[dict, dict]:
    return (
        read(f"{EVIDENCE}/captures/before/capture_manifest.json"),
        read(f"{CANDIDATE}/captures/capture_manifest.json"),
    )


@pytest.fixture(scope="module")
def comparison() -> dict:
    return read(f"{EVIDENCE}/provenance/capture_comparison.json")


@pytest.fixture(scope="module")
def render_receipt() -> dict:
    return read(f"{EVIDENCE}/provenance/render_before_after.json")


@pytest.fixture(scope="module")
def ledger() -> dict:
    return read(f"{EVIDENCE}/provenance/pinned_hashes.json")


def test_whole_candidate_verifies() -> None:
    result = verify.verify(ROOT, require_captures=True)
    assert result["errors"] == []


def test_real_bake_and_geometry_pass(spec: dict, bake: dict, geometry: dict) -> None:
    assert verify.check_bake(spec, bake, geometry, ROOT) == []
    assert verify.check_vertex_ao_block(spec) == []


@pytest.mark.parametrize(
    "mutate",
    [
        lambda data: data["vertices"][0].update(colour=[0.2, 0.2, 0.2]),
        lambda data: data["vertices"][0].update(id=99),
        lambda data: data.update(seed=380),
        lambda data: data.update(geometry_sha256="0" * 64),
        lambda data: data["stats"].update(ao_stddev=0.01),
        lambda data: data["stats"].update(ao_mean=0.9),
        lambda data: data.update(vertex_count=1501),
        lambda data: data["vertices"][5].update(colour=[1.2, 1.2, 1.2]),
        lambda data: data["vertices"][5].update(ao=0.01),
        lambda data: data.update(vertices=[]),
        lambda data: data.update(method="rasterised light probe"),
    ],
)
def test_bake_mutations_are_rejected(
    spec: dict, bake: dict, geometry: dict, mutate
) -> None:
    changed = copy.deepcopy(bake)
    mutate(changed)
    assert verify.check_bake(spec, changed, geometry, ROOT)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda data: (data["loft"].pop("vertex_ao"), None)[1],
        lambda data: data["loft"]["vertex_ao"].update(seed=380),
        lambda data: data["loft"]["vertex_ao"].update(ao_samples_per_vertex=8),
        lambda data: data["loft"]["vertex_ao"].update(ambient_floor=0.1),
        lambda data: data["loft"]["vertex_ao"].update(warm_top=0.0),
        lambda data: data["loft"].update(triangle_count=2214),
        lambda data: data["loft"]["vertex_ao"].update(bake_file="scene.ply"),
        lambda data: data["loft"]["vertex_ao"].update(bake_method="ambient only"),
    ],
)
def test_spec_mutations_are_rejected(spec: dict, mutate) -> None:
    changed = copy.deepcopy(spec)
    mutate(changed)
    assert verify.check_vertex_ao_block(changed)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda data: data["surfaces"][0].update(shading_mode=1),
        lambda data: data["surfaces"][0].update(vertex_colour_use_as_albedo=False),
        lambda data: data["surfaces"][0]["colour"].update(min_channel=0.1),
        lambda data: data["surfaces"][0]["colour"].update(min_luminance=0.1),
        lambda data: data["surfaces"][0].update(texture_filter_nearest=False),
        lambda data: data["room_meta"].update(vertex_ao_seed=380),
        lambda data: data["room_meta"].update(vertex_ao_samples_per_vertex=8),
        lambda data: data["room_meta"].update(vertex_ao_ao_stddev=0.01),
        lambda data: data["room_meta"].update(vertex_ao_warm_top_delta=0.0),
        lambda data: data["room_meta"].update(mesh_vertex_colour_count=0),
    ],
)
def test_metric_mutations_are_rejected(metrics: dict, spec: dict, mutate) -> None:
    changed = copy.deepcopy(metrics)
    mutate(changed)
    assert verify.check_mesh_metrics(changed, spec)


def test_real_manifests_match(manifests: tuple[dict, dict]) -> None:
    before, after = manifests
    assert verify.check_manifest_pair(before, after) == []


@pytest.mark.parametrize(
    "mutate",
    [
        lambda before, after: after.update(
            scene="res://x/slot-canyon-displace-v1/room.tscn"
        ),
        lambda before, after: before.update(
            scene="res://x/slot-canyon-vertex-ao-v1/room.tscn"
        ),
        lambda before, after: after["camera"].update(eye_height_m=1.6),
        lambda before, after: after["views"][0].update(position=[9.0, 9.0, 9.0]),
        lambda before, after: after.update(geometry_spec_sha256="0" * 64),
    ],
)
def test_manifest_mutations_are_rejected(manifests: tuple[dict, dict], mutate) -> None:
    before, after = copy.deepcopy(manifests[0]), copy.deepcopy(manifests[1])
    mutate(before, after)
    assert verify.check_manifest_pair(before, after)


def test_real_comparison_and_render_pass(
    comparison: dict, render_receipt: dict
) -> None:
    assert verify.check_comparison(comparison, ROOT) == []
    assert verify.check_render_receipt(render_receipt) == []


@pytest.mark.parametrize(
    "mutate",
    [
        lambda data: data.update(issue=380),
        lambda data: data["summary"].update(near_black_pixels_reference_377=10),
        lambda data: data["summary"].update(pose_count=8),
        lambda data: data["summary"].update(mean_absolute_difference=0.1),
        lambda data: data["poses"][0]["difference"].update(available=False),
        lambda data: data["poses"][0].update(after_sha256="0" * 64),
    ],
)
def test_comparison_mutations_are_rejected(comparison: dict, mutate) -> None:
    changed = copy.deepcopy(comparison)
    mutate(changed)
    assert verify.check_comparison(changed, ROOT)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda data: data.update(issue=380),
        lambda data: data["runs"][0].update(label="before_loft_uv_379"),
        lambda data: data["runs"][0].update(return_code=1),
        lambda data: data["guard"].update(status="passed"),
    ],
)
def test_render_mutations_are_rejected(render_receipt: dict, mutate) -> None:
    changed = copy.deepcopy(render_receipt)
    mutate(changed)
    assert verify.check_render_receipt(changed)


def test_catalog_tokens_are_rejected() -> None:
    assert verify.check_frozen("{}", set()) == []
    assert verify.check_frozen("slot-canyon-vertex-ao-v1", set())
    assert verify.check_frozen("slot_canyon_vertex_ao_v1", set())


def test_forbidden_decision_files_are_rejected() -> None:
    assert verify.check_frozen("{}", {"room/operator_review.json"})


def test_real_ledger_passes(ledger: dict) -> None:
    assert verify.check_ledger(ledger, ROOT) == []


def test_ledger_detects_a_changed_hash(ledger: dict) -> None:
    changed = copy.deepcopy(ledger)
    key = next(iter(changed["candidate"]))
    changed["candidate"][key] = "0" * 64
    assert verify.check_ledger(changed, ROOT)
