#!/usr/bin/env python3
"""Tests for the #398 loft replica, receipts and candidate room."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

import alignment_common as common
import loft_model

EVIDENCE = Path(__file__).resolve().parents[1]
PROVENANCE = EVIDENCE / "provenance"
ROOM = EVIDENCE / "rooms/cathedral-aligned"


def load(name: str) -> dict:
    return json.loads((PROVENANCE / name).read_text())


def test_loft_replica_matches_committed_mesh():
    """The Python sweep must reproduce the Godot geometry to <0.1 mm."""
    spec = common.read_json(common.BASE_SPEC)
    model = loft_model.build_triangles(spec)
    triangles = np.concatenate(list(model["triangles"].values()))
    vertices = model["positions"]
    dump = common.read_json(common.BASE_MESH)
    dump_vertices = np.concatenate(
        [np.array(surface["positions"]).reshape(-1, 3) for surface in dump["surfaces"]]
    )
    # Every dump vertex is a quad corner; compare the bounding boxes and the
    # per-triangle count first, then the vertex cloud via nearest neighbours.
    assert len(triangles) == 2832
    assert np.allclose(vertices.min(axis=0), dump_vertices.min(axis=0), atol=1e-4)
    assert np.allclose(vertices.max(axis=0), dump_vertices.max(axis=0), atol=1e-4)
    from scipy.spatial import cKDTree

    distance, _ = cKDTree(vertices).query(dump_vertices)
    assert float(np.median(distance)) < 1e-5
    assert float(distance.max()) < 1e-4


def test_strata_probe_is_deterministic():
    strata = common.read_json(common.BASE_SPEC)["loft"]["strata"]
    first = loft_model.strata_offset(0.37, 2.1, strata)
    second = loft_model.strata_offset(0.37, 2.1, strata)
    assert first == second
    assert abs(first) <= 0.2


def test_profile_matches_generator_anchors():
    loft = common.read_json(common.BASE_SPEC)["loft"]
    # At the waist the half width is the measured half waist.
    waist = common.profile_half_width(0.5, 2.0, 1.2, 4.0, loft)
    assert float(waist) == pytest.approx(1.0, abs=1e-9)
    # Above the shoulder the profile narrows but never below the upper cap.
    upper = common.profile_half_width(3.9, 2.0, 1.2, 4.0, loft)
    assert 0.55 <= float(upper) <= 0.70


def test_similarity_reproduces_bridge_centres():
    scale, rotation, translation, rms = common.similarity()
    sfm = common.read_json(common.SFM)
    bridge = common.read_json(common.BRIDGE)
    source = np.array([image["centre_sfm"] for image in sfm["images"]])
    mapped = scale * (source @ rotation.T) + translation
    target = np.array(
        [
            [
                camera["centre_godot"][0],
                camera["centre_godot"][1] - common.DECLARED_EYE_HEIGHT_M,
                camera["centre_godot"][2],
            ]
            for camera in bridge["cameras"]
        ]
    )
    assert float(np.max(np.linalg.norm(mapped - target, axis=1))) < 1e-4
    assert rms < 1e-4


def test_reprojection_loop_closes():
    receipt = load("reprojection_loop.json")
    assert receipt["implementation_px"]["pass"] is True
    assert receipt["implementation_px"]["p95"] < 0.1
    # The raw 1.36 px was lens distortion, not registration.
    assert receipt["observation_residual_px"]["against_raw"]["median"] > 1.0
    assert receipt["observation_residual_px"]["against_undistorted"]["median"] < 0.6


def test_fit_arms_reduce_broad_band_but_break_dihedral():
    fit = load("fit_loft.json")
    arms = fit["arms"]
    baseline = arms["baseline"]["residual"]["held_out"]["median_abs_m"]
    for name in ("fitted_vggt", "sliced_colmap", "fitted_scale", "sliced_scale"):
        assert arms[name]["residual"]["held_out"]["median_abs_m"] < baseline
    alignment = load("alignment.json")["arms"]
    assert alignment["baseline"]["g4"]["pass"] is True
    for name in ("fitted_vggt", "sliced_colmap", "fitted_scale", "sliced_scale"):
        assert alignment[name]["g4"]["pass"] is False
        assert alignment[name]["g4"]["wall_dihedral_max_degrees"] > 80.0


def test_scale_1_15_is_the_widest_g4_pass():
    alignment = load("alignment.json")["arms"]
    assert alignment["scale_1.15"]["g4"]["pass"] is True
    assert alignment["scale_1.20"]["g4"]["pass"] is False
    assert (
        alignment["scale_1.15"]["fixed_wall_set"]["median_m"]
        < alignment["baseline"]["fixed_wall_set"]["median_m"]
    )


def test_oracle_improves_with_alignment_but_misses_target():
    oracle = load("oracle_g7.json")["arms"]
    baseline = oracle["baseline"]["median_explained"]
    assert baseline == pytest.approx(0.070802, abs=1e-5)
    assert oracle["scale_1.15"]["median_explained"] > baseline
    assert (
        oracle["fitted_scale"]["median_explained"]
        > oracle["scale_1.15"]["median_explained"]
    )
    # The plan's provisional sensitivity target is 0.20; it is missed.
    assert max(arm["median_explained"] for arm in oracle.values()) < 0.20


def test_g5_still_passes_on_every_arm():
    oracle = load("oracle_g7.json")["arms"]
    for arm in oracle.values():
        assert arm["g5"]["gate_g5_sampled_pass"] is True
        assert arm["g5"]["sampled_area_fraction"] > 0.30


def test_candidate_spec_and_room_are_present():
    spec = json.loads((ROOM / "geometry_spec_aligned.json").read_text())
    assert len(spec["stations"]) == 20
    assert spec["registration_accepted"] is False
    assert spec["scale_calibrated"] is False
    assert spec["operator_approved"] is False
    for station in spec["stations"]:
        assert station["waist_width_m"] > 0.0
        assert station["upper_width_m"] <= station["waist_width_m"] * 0.78 + 1e-6
    for name in ("room.tscn", "room.gd", "loft_mesh.gd", "test_room.gd"):
        assert (ROOM / name).is_file()


def test_frozen_comparison_reproduced_baseline():
    frozen = load("frozen_comparison.json")
    assert frozen["baseline_reproduction"]["matches"] is True
    assert len(frozen["per_frame"]) == 6
