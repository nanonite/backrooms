#!/usr/bin/env python3
"""Checks for the #400 scorer controls and replacement geometry statistic."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[1]
ROOT = EVIDENCE.parents[2]
PROVENANCE = EVIDENCE / "provenance"
CATALOG = ROOT / "godot_walk/room_catalog/catalog.json"
CANDIDATE = (
    ROOT / "godot_walk/evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft"
)


def read(path: Path) -> dict:
    return json.loads(path.read_text())


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_frozen_files_match_pins() -> None:
    pins = read(PROVENANCE / "pinned_hashes.json")
    for entry in pins["frozen"]:
        assert sha256(ROOT / entry["path"]) == entry["sha256"]


def test_candidate_room_unchanged() -> None:
    pins = read(PROVENANCE / "pinned_hashes.json")
    for entry in pins["candidate"]:
        assert sha256(ROOT / entry["path"]) == entry["sha256"]


def test_no_catalog_entry_or_layout_flag() -> None:
    assert "scorer-controls" not in CATALOG.read_text()
    assert "cathedral-loft" not in CATALOG.read_text()
    spec = read(CANDIDATE / "geometry_spec_unique_colmap.json")
    assert spec.get("layout_eligible") in (None, False)


def test_no_derivative_png_in_evidence_tree() -> None:
    for path in EVIDENCE.rglob("*.png"):
        raise AssertionError(f"derivative image in evidence tree: {path}")
    crops = sorted((EVIDENCE / "crops").glob("*.jpg"))
    assert len(crops) >= 3
    for path in crops:
        assert path.stat().st_size < 120_000


def test_identity_control_is_lossless() -> None:
    plane = read(PROVENANCE / "plane_controls.json")
    identity = plane["identity"]
    assert identity["exact_copy"]["hf_explained_fraction"] == 1.0
    assert identity["integer_bilinear_resample"]["hf_explained_fraction"] == 1.0
    assert identity["repeated_render"]["hf_explained_fraction"] == 1.0
    assert identity["pixels"] > 10_000


def test_block_shuffle_null_is_near_zero() -> None:
    plane = read(PROVENANCE / "plane_controls.json")
    nulls = plane["null"]
    assert set(nulls) == {"0.25", "0.5", "1.0"}
    for baseline in nulls.values():
        assert set(baseline) == {"16", "32", "64"}
        for entry in baseline.values():
            assert entry["explained"]["p95"] < 0.001
            assert entry["shuffles"] == 48


def test_plane_control_detects_five_centimetres() -> None:
    plane = read(PROVENANCE / "plane_controls.json")
    decision = plane["decision"]
    assert decision["null_p95"] < 0.001
    for baseline in ("0.5", "1.0"):
        block = decision["by_baseline"][baseline]
        assert block["detects_0p05"] is True
        assert block["drop_0_to_0p05"] > 0.3
        assert block["detection_margin"] > 100.0
        assert 0.80 <= block["same_view_range"][0] <= block["same_view_range"][1] <= 1.0
    assert decision["all_realistic_baselines_detect"] is True


def test_depth_and_density_sweeps_are_monotonic() -> None:
    plane = read(PROVENANCE / "plane_controls.json")
    depths = plane["depth_sweep"]
    assert set(depths) == {"5.0", "7.0", "9.0"}
    drops = [depths[key]["drop_0_to_0p05"] for key in ("5.0", "7.0", "9.0")]
    assert drops == sorted(drops, reverse=True)
    assert drops[-1] > 0.1
    density = plane["density_sweep"]
    for key in ("132.342", "264.684"):
        assert density[key]["0.0"]["hf_explained_fraction"] > 0.8
        assert (
            density[key]["0.05"]["hf_explained_fraction"]
            < density[key]["0.0"]["hf_explained_fraction"]
        )


def test_legacy_statistic_reproduces_0417() -> None:
    geometry = read(PROVENANCE / "geometry_replacement.json")
    legacy = geometry["legacy_plan_statistic"]
    assert abs(legacy["median_m"] - 0.4165) < 0.002
    assert legacy["population"] == 4213


def test_fixed_withheld_wall_labels() -> None:
    geometry = read(PROVENANCE / "geometry_replacement.json")
    labels = geometry["labels"]
    assert labels["fixed_before_scoring"] is True
    assert labels["population"]["wall_reserved"] > 1_000
    assert labels["population"]["wall_labels"] > labels["population"]["wall_reserved"]
    assert labels["population"]["floor_reserved"] < 10
    assert labels["wall_reserved_side_counts"]["left"] > 0
    assert labels["wall_reserved_side_counts"]["right"] > 0
    assert len(labels["hash"]) == 64


def test_signed_normal_bias_is_reported_per_bin() -> None:
    geometry = read(PROVENANCE / "geometry_replacement.json")
    bias = geometry["signed_wall_bias"]
    assert (
        bias["summary"]["points"] == geometry["labels"]["population"]["wall_reserved"]
    )
    assert bias["summary"]["median_abs_m"] > 0.0
    for family in ("side", "station", "elevation", "triangulation"):
        assert len(bias["bins"][family]) >= 2
    assert bias["bins"]["side"]["left"]["points"] > 0
    assert bias["bins"]["side"]["right"]["points"] > 0


def test_floor_is_scored_separately_and_unsupported() -> None:
    geometry = read(PROVENANCE / "geometry_replacement.json")
    floor = geometry["floor"]
    assert floor["supported"] is False
    assert floor["points"] < 10


def test_first_hit_transfer_counts_all_trials_and_bins() -> None:
    geometry = read(PROVENANCE / "geometry_replacement.json")
    transfer = geometry["first_hit_transfer"]
    assert transfer["trials"] > 1_000
    for arm in ("undistorted", "raw"):
        block = transfer["arms"][arm]
        all_rows = block["all"]
        assert all_rows["trials"] == transfer["trials"]
        assert all_rows["within_3px_over_all"] < 0.1
        assert all_rows["within_1px_over_all"] <= all_rows["within_3px_over_all"]
        for family in ("station", "elevation", "triangulation"):
            assert len(block[family]) >= 4
        assert block["triangulation"]["45_90"]["trials"] == 0
    assert transfer["baseline_m"]["median"] > 0.0


def test_frame_roll_is_reported() -> None:
    geometry = read(PROVENANCE / "geometry_replacement.json")
    angle = geometry["frame"]["colmap_up_angle_from_room_y_degrees"]
    assert 60.0 < angle < 75.0
