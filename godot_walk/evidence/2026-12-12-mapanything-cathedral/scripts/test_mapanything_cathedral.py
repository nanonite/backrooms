#!/usr/bin/env python3
"""#404 evidence checks: GPU-free.

The inference itself needs the isolated venv and a GPU; these tests cover the
parts that decide whether the receipts are self-consistent: the prediction-grid
triangulation, the similarity helper, the withheld-label hash, the FreeView
frame-set change and the gate/label receipts.
"""

from __future__ import annotations

import json

import ma_common
import numpy as np
import pytest
import score_surface

PROVENANCE = ma_common.PROVENANCE


def read(name: str) -> dict:
    path = PROVENANCE / name
    if not path.is_file():
        pytest.skip(f"{path} not produced yet")
    return json.loads(path.read_text())


def grid_points(height: int, width: int, step: float = 0.03) -> np.ndarray:
    rows, columns = np.meshgrid(
        np.arange(height) * step, np.arange(width) * step, indexing="ij"
    )
    depth = np.full_like(rows, 3.0)
    return np.stack([columns, rows, depth], axis=-1)


def test_triangulate_drops_invalid_corners() -> None:
    points = grid_points(3, 4)
    valid = np.ones((3, 4), dtype=bool)
    full = score_surface.triangulate(points, valid)
    assert full.shape == (12, 3, 3)  # 2 x 3 quads, two triangles each

    valid[1, 1] = False
    reduced = score_surface.triangulate(points, valid)
    assert reduced.shape == (4, 3, 3)  # 6 quads minus the 4 touching the corner


def test_triangulate_drops_depth_seams() -> None:
    points = grid_points(2, 3)
    valid = np.ones((2, 3), dtype=bool)
    baseline = score_surface.triangulate(points, valid)
    assert baseline.shape == (4, 3, 3)

    points[1, 2] = points[1, 2] + np.array([0.0, 0.0, 5.0])
    seamed = score_surface.triangulate(points, valid)
    assert seamed.shape[0] < baseline.shape[0]


def test_umeyama_recovers_a_known_similarity() -> None:
    rng = np.random.default_rng(404)
    source = rng.normal(size=(30, 3))
    theta = np.radians(37.0)
    rotation = np.array(
        [
            [np.cos(theta), -np.sin(theta), 0.0],
            [np.sin(theta), np.cos(theta), 0.0],
            [0.0, 0.0, 1.0],
        ]
    )
    scale, translation = 1.7, np.array([0.4, -1.2, 2.5])
    target = scale * (source @ rotation.T) + translation
    fitted_scale, fitted_rotation, fitted_translation, rms = ma_common.umeyama(
        source, target
    )
    assert fitted_scale == pytest.approx(scale, rel=1e-9)
    assert rms < 1e-9
    assert np.allclose(fitted_rotation, rotation, atol=1e-9)
    assert np.allclose(fitted_translation, translation, atol=1e-9)


def test_checkpoint_hash_matches_operator_value() -> None:
    if not ma_common.CHECKPOINT.is_file():
        pytest.skip("checkpoint not present")
    receipt = ma_common.verify_checkpoint()
    assert receipt["matches"]
    assert receipt["sha256"] == ma_common.CHECKPOINT_SHA256


def test_inference_receipt() -> None:
    receipt = read("inference.json")
    assert receipt["frames"] == 20
    assert receipt["model_resolution"] == [518, 294]
    assert receipt["undistortion"]["median_px"] < 1.0
    assert receipt["outputs"]["mask_fraction_min"] > 0.5
    assert receipt["runtime"]["peak_torch_vram_mib"] < 12 * 1024
    assert receipt["checkpoint"]["matches"]


def test_surface_receipt_matches_400_labels() -> None:
    receipt = read("surface.json")
    assert receipt["labels"]["hash_matches_400_prefix"]
    assert receipt["labels"]["population"]["wall_reserved"] == 2375
    assert receipt["candidate"]["triangles"] > 0
    assert receipt["candidate"]["wall_triangles"] > 0
    assert receipt["registration"]["rms_m"] < 0.5
    summary = receipt["signed_wall_bias"]["summary"]
    assert summary["points"] == 2375
    assert summary["median_abs_m"] >= 0.0
    for arm in ("all_frames", "leave_source_out"):
        record = receipt["first_hit_transfer"]["arms"][arm]["all"]
        assert 0.0 <= record["within_3px_over_all"] <= 1.0
    leak = receipt["first_hit_transfer"]["arms"]["all_frames"]["all"]
    held = receipt["first_hit_transfer"]["arms"]["leave_source_out"]["all"]
    # The decimated multi-frame surface does not reproduce source pixels: adding
    # the source frame back changes the rate by under 0.1 percentage points.
    assert abs(leak["within_3px_over_all"] - held["within_3px_over_all"]) < 0.01


def test_freeview_receipt_is_a_frame_set_change() -> None:
    receipt = read("freeview.json")
    collection = receipt["collection"]
    freeview = receipt["freeview"]
    assert collection["distractors"] == 0
    assert freeview["retained_count"] + freeview["rejected_count"] == 20
    assert freeview["set_changed"] is True
    assert freeview["rejected_are_reserved_evaluation_frames"] is True
    assert receipt["robust_fixed_0p4"]["retained_count"] == 20


def test_fit_receipt_has_both_arms() -> None:
    receipt = read("fit_loft.json")
    assert receipt["wall_selection"] > 0
    for arm in ("fitted_scale", "sliced_scale", "uniform_scale"):
        record = receipt["arms"][arm]["residual"]["held_out"]
        assert record["points"] > 0
        assert record["median_abs_m"] > 0.0


def test_gates_receipt() -> None:
    receipt = read("gates.json")
    assert receipt["g4"]["triangle_count"] <= 3000
    assert receipt["g4"]["minimum_triangle_area_m2"] > 1e-8
    assert receipt["g5_oracle"]["g5"]["gate_g5_sampled_pass"] is True
    assert receipt["g5_oracle"]["median_explained"] > 0.0


def test_candidate_room_spec_is_not_approved() -> None:
    spec = (
        json.loads(
            (
                ma_common.EVIDENCE / "rooms/cathedral-ma/geometry_spec_ma_fit.json"
            ).read_text()
        )
        if (
            ma_common.EVIDENCE / "rooms/cathedral-ma/geometry_spec_ma_fit.json"
        ).is_file()
        else None
    )
    if spec is None:
        pytest.skip("candidate room not built yet")
    assert spec["registration_accepted"] is False
    assert spec["operator_approved"] is False
    assert "-ma-uniform-" in spec["candidate_id"]
