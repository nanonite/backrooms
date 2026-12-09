"""Unit tests for the #383 generic spec generator (CPU only)."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import generate_general_loft_spec as generator


def test_ring_layout_matches_the_fixed_section() -> None:
    layout = generator.ring_layout()
    assert layout["ring_vertex_count"] == 20
    assert layout["wall_vertices_per_side"] == 8
    assert layout["left_floor_edge"] == 7
    assert layout["right_floor_edge"] == 11
    assert layout["ceiling_interior_start"] == 19


def test_ring_segments_label_floor_and_ceiling() -> None:
    surfaces = [segment["surface"] for segment in generator.ring_segments()]
    assert surfaces.count("floor") == 4
    assert surfaces.count("ceiling") == 2
    assert surfaces.count("lower") == 6
    assert surfaces.count("upper") == 8


def test_triangle_count_is_inside_the_budget() -> None:
    assert generator.expected_ring_count() == 60
    assert generator.expected_triangle_count() == 2400
    assert generator.expected_triangle_count() <= generator.TRIANGLE_BUDGET


def test_strata_field_is_measurably_horizontal() -> None:
    statistics = generator.field_statistics()
    assert (
        statistics["horizontal_gradient_ratio"]
        >= generator.MINIMUM_HORIZONTAL_GRADIENT_RATIO
    )
    assert abs(statistics["max_abs_raw_offset_m"]) <= 0.15


def test_strata_probe_table_is_deterministic() -> None:
    first = generator.probe_table()
    second = generator.probe_table()
    assert first == second
    assert len(first) == len(generator.PROBE_U) * len(generator.PROBE_Y)
    assert all(abs(probe["offset_m"]) <= 0.15 for probe in first)


def test_unknown_profile_measurements_are_rejected() -> None:
    a = {
        "frame_count": 20,
        "path": {"sinuosity": 1.3, "horizontal_length_metres": 25.0},
    }
    b = {"frame_count": 20}
    agreement = {
        "width": {"paired": {"median_ratio_b_over_a": 1.0}},
        "scale": {"relative_difference": 0.01},
    }
    try:
        generator.check_measurement(a, b, agreement)
    except SystemExit as error:
        assert "sinuosity" in str(error)
    else:  # pragma: no cover - the guard must fire
        raise AssertionError("a non-walkable path was accepted")
