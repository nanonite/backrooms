#!/usr/bin/env python3
"""Focused tests for deciding whether splat planes are room boundaries."""

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import measure_splat_frame


def test_rejects_strong_internal_pair_and_uses_weaker_enclosing_pair(monkeypatch):
    strengths = {0: 12.0, 1: 9.0}
    pairs = {
        0: (SimpleNamespace(offset=0.2), SimpleNamespace(offset=0.4)),
        1: (SimpleNamespace(offset=-3.0), SimpleNamespace(offset=3.0)),
    }
    monkeypatch.setattr(
        measure_splat_frame.splat_geometry,
        "measure_plane_strength",
        lambda _points, _normals, axis: strengths[axis],
    )
    monkeypatch.setattr(
        measure_splat_frame.splat_geometry,
        "measure_plane_pair",
        lambda _points, _normals, axis, _bin_width, _separation: pairs[axis],
    )
    cameras = np.array([[-2.0, -1.0, 0.0], [2.0, 1.0, 0.0]])

    axis, note = measure_splat_frame._width_axis(None, None, 2, cameras, 0.1)

    assert axis == 1
    assert note == ""


def test_reports_internal_pair_when_it_does_not_enclose_camera_path(monkeypatch):
    strengths = {0: 9.0, 1: 0.0}
    monkeypatch.setattr(
        measure_splat_frame.splat_geometry,
        "measure_plane_strength",
        lambda _points, _normals, axis: strengths[axis],
    )
    monkeypatch.setattr(
        measure_splat_frame.splat_geometry,
        "measure_plane_pair",
        lambda *_args: (SimpleNamespace(offset=0.2), SimpleNamespace(offset=0.4)),
    )
    cameras = np.array([[-2.0, 0.0, 0.0], [2.0, 0.0, 0.0]])

    axis, note = measure_splat_frame._width_axis(None, None, 2, cameras, 0.1)

    assert axis == -1
    assert "axis x planes 0.200..0.400" in note
    assert "camera range -2.000..2.000" in note


# --------------------------------------------------------------------------
# corroborated floor/ceiling pair
# --------------------------------------------------------------------------


def _plane(offset: float, contrast: float, spread: float = 0.012):
    import splat_geometry

    return splat_geometry.Plane(
        axis=2, offset=offset, spread=spread, sample_count=800, contrast=contrast
    )


def _patch_pair(monkeypatch, lower, upper, stations=None):
    import splat_geometry

    monkeypatch.setattr(splat_geometry, "axis_aligned_mask", lambda normals, axis: np.ones(len(normals), bool))
    monkeypatch.setattr(splat_geometry, "_dominant_modes", lambda *a, **k: [(-1.0, 0.04, 100), (1.0, 0.04, 10)])
    monkeypatch.setattr(splat_geometry, "_background_level", lambda *a: 1.0)
    planes = iter([lower, upper])
    monkeypatch.setattr(
        splat_geometry,
        "_plane_from_mode",
        lambda values, mode, axis, background, minimum_contrast: next(planes),
    )
    monkeypatch.setattr(
        splat_geometry,
        "_station_heights",
        lambda *a, **k: np.asarray(stations if stations is not None else [0.0, 0.0, 0.0]),
    )


def test_corroborated_pair_accepts_one_strong_plane_and_one_narrow_supporting_plane(monkeypatch):
    import splat_geometry

    _patch_pair(monkeypatch, _plane(-1.0, 30.0), _plane(1.0, 7.9))
    points = np.zeros((300, 3))
    normals = np.zeros((300, 3))
    lower, upper, spread, stations = splat_geometry.measure_corroborated_room_bounds(
        points, normals, 2, -0.1, 0.1
    )
    assert (lower.contrast, upper.contrast) == (30.0, 7.9)
    assert stations == 3


def test_corroborated_pair_rejects_two_weak_planes(monkeypatch):
    import pytest
    import splat_geometry

    _patch_pair(monkeypatch, _plane(-1.0, 7.9), _plane(1.0, 7.0))
    with pytest.raises(splat_geometry.MeasurementError, match="neither surface reaches"):
        splat_geometry.measure_corroborated_room_bounds(
            np.zeros((300, 3)), np.zeros((300, 3)), 2, -0.1, 0.1
        )


def test_corroborated_pair_rejects_a_supporting_blob(monkeypatch):
    import pytest
    import splat_geometry

    _patch_pair(monkeypatch, _plane(-1.0, 30.0), _plane(1.0, 7.9, spread=0.05))
    with pytest.raises(splat_geometry.MeasurementError, match="blob, not a sheet"):
        splat_geometry.measure_corroborated_room_bounds(
            np.zeros((300, 3)), np.zeros((300, 3)), 2, -0.1, 0.1
        )


def test_corroborated_pair_rejects_planes_that_do_not_bracket_the_cameras(monkeypatch):
    import pytest
    import splat_geometry

    _patch_pair(monkeypatch, _plane(-1.0, 30.0), _plane(1.0, 7.9))
    with pytest.raises(splat_geometry.MeasurementError, match="do not bracket"):
        splat_geometry.measure_corroborated_room_bounds(
            np.zeros((300, 3)), np.zeros((300, 3)), 2, -2.0, 2.0
        )
