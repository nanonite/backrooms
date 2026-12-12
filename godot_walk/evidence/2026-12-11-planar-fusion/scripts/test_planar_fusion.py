#!/usr/bin/env python3
"""Checks for the #402 planar-fusion receipts.

These are receipt checks, not a re-run of the experiment: they pin the geometry
identity, the G5 mask, the instrument control and the G7 verdict so a later edit
cannot silently change the recorded numbers.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python -m pytest -q \
        godot_walk/evidence/2026-12-11-planar-fusion/scripts
"""

from __future__ import annotations

import json
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[1]
PROVENANCE = EVIDENCE / "provenance"


def read(name: str) -> dict:
    return json.loads((PROVENANCE / name).read_text())


def test_geometry_is_library_identical() -> None:
    receipt = read("geometry_receipt.json")
    identity = receipt["identity"]
    assert identity["geometry_byte_identical"] is True
    assert identity["library_geometry_sha256"] == identity["unique_geometry_sha256"]
    assert identity["triangle_count"] == 2400
    assert receipt["g4"]["triangle_budget_pass"] is True
    assert receipt["g4"]["capsule_clearance_pass"] is True


def test_unique_layout_is_two_sided() -> None:
    receipt = read("geometry_receipt.json")
    layout = receipt["unique_layout"]
    assert layout["u_range"] == [0.0, 1.0]
    assert layout["v_range"] == [0.0, 1.0]
    assert 0.45 <= layout["left_fraction_of_uv"] <= 0.55
    assert layout["wall_uv_area"] > 0.9


def test_planar_wall_premise_is_measured() -> None:
    receipt = read("geometry_receipt.json")
    left = receipt["wall_planarity"]["left"]
    right = receipt["wall_planarity"]["right"]
    assert left["local_rms_m"] < right["local_rms_m"]
    assert left["local_rms_m"] <= 0.05
    assert right["local_rms_m"] > 0.05


def test_source_is_720p_and_measured() -> None:
    receipt = read("atlas_resolution.json")
    source = receipt["source"]
    assert source["width"] == 1280 and source["height"] == 720
    assert source["resolution_label"] == "720p"
    assert 80.0 < receipt["surfaces"]["wall"]["source_median_px_per_m"] < 140.0
    assert receipt["cameras"]["focal_px_range_fraction"] > 0.10


def test_g5_gate_and_no_upsample() -> None:
    receipt = read("projection_density_matched.json")
    for surface in ("wall", "floor", "ceiling"):
        entry = receipt["receipts"][surface]
        assert entry["gate_g5_sampled_pass"] is True
        assert entry["sampled"]["source_over_output_worst_axis"]["min"] >= 1.0
    wall = receipt["receipts"]["wall"]
    assert wall["sampled"]["area_m2"] > 40.0
    assert wall["masked"]["area_fraction"] > 0.5
    assert wall["bake"]["coverage_fraction"] > 0.15


def test_control_detects_five_centimetres_at_measured_baselines() -> None:
    control = read("plane_controls_planar.json")
    assert control["null"]["pooled_p95"] < 1e-3
    assert control["baselines"]["1.33"]["0.000"]["mean_explained"] > 0.85
    assert control["baselines"]["1.33"]["0.050"]["mean_explained"] < 0.3
    assert control["detection"]["1.33"]["detects"] is True
    assert control["verdict"]["first_detected_baseline_m"] <= 1.0


def test_control_reports_the_short_baseline_miss() -> None:
    control = read("plane_controls_planar.json")
    assert control["detection"]["0.87"]["detects"] is False
    assert control["detection"]["0.87"]["drop"] > 0.3


def test_g6_is_unchanged_and_explained_only() -> None:
    receipt = read("g6_controlled.json")
    assert abs(receipt["fused"]["hf_explained_fraction"] - 0.7233) < 0.01
    assert receipt["gate_g6"]["explained_pass"] is True
    assert receipt["gate_g6"]["pass"] is False


def test_g7_miss_is_recorded_with_an_oracle_ceiling() -> None:
    receipt = read("leave_one_out_g7.json")
    summary = receipt["summary"]
    assert summary["gate_g7"]["pass"] is False
    assert len(receipt["selected_held_out"]) >= 3
    assert 0.3 < summary["oracle_ceiling"]["median_explained"] < 0.8
    assert summary["geometric"]["median_gain"] < 2.0
    assert summary["geometric"]["median_fused_energy_ratio"] < 0.8
    assert receipt["mesh_vs_points"]["point_to_mesh_metres"]["median"] > 0.05
