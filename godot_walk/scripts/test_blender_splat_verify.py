#!/usr/bin/env python3
"""Tests for the Blender-splat PLY verifier (#375).

The verifier is the gate between "Blender wrote a PLY" and "GDGS can load it".
These tests pin the two things that gate has to catch: a non-canonical property
layout, and an export that changed the data it claims to copy.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import blender_splat_verify as verify


def _properties() -> list[str]:
    return verify.canonical_properties(15)


def _row(seed: int) -> dict[str, float]:
    rng = np.random.default_rng(seed)
    values = {
        "x": float(rng.normal()) * 0.5,
        "y": float(rng.normal()) * 0.5,
        "z": float(rng.normal()) * 0.5,
        "nx": 0.0,
        "ny": 0.0,
        "nz": 0.0,
        "opacity": float(rng.uniform(-3.0, 3.0)),
    }
    for channel in range(3):
        values["f_dc_%d" % channel] = float(rng.normal())
        values["scale_%d" % channel] = float(rng.uniform(-6.0, -1.0))
    for index in range(45):
        values["f_rest_%d" % index] = float(rng.normal()) * 0.01
    quaternion = rng.normal(size=4)
    quaternion /= np.linalg.norm(quaternion)
    for axis in range(4):
        values["rot_%d" % axis] = float(quaternion[axis])
    return values


def write_ply(path: Path, rows: list[dict[str, float]], properties: list[str]) -> None:
    header = ["ply", "format binary_little_endian 1.0", "element vertex %d" % len(rows)]
    header += ["property float %s" % name for name in properties]
    header.append("end_header")
    body = b"".join(
        struct.pack("<%df" % len(properties), *[float(row.get(name, 0.0)) for name in properties])
        for row in rows
    )
    path.write_bytes(("\n".join(header) + "\n").encode("ascii") + body)


def test_canonical_layout_passes(tmp_path: Path) -> None:
    path = tmp_path / "canonical.ply"
    write_ply(path, [_row(1), _row(2)], _properties())
    report = verify.layout_report(path)
    assert report["splat_count"] == 2
    assert report["properties"] == 62
    assert report["sh_coefficients"] == 15
    assert report["properties_canonical"]


def test_missing_property_is_rejected(tmp_path: Path) -> None:
    properties = _properties()
    properties.remove("opacity")
    path = tmp_path / "broken.ply"
    write_ply(path, [_row(1)], properties)
    with pytest.raises(verify.VerificationError, match="not canonical"):
        verify.layout_report(path)


def test_non_unit_quaternion_is_rejected(tmp_path: Path) -> None:
    row = _row(1)
    row["rot_0"] *= 2.0
    path = tmp_path / "rotation.ply"
    write_ply(path, [row], _properties())
    with pytest.raises(verify.VerificationError, match="non-unit"):
        verify.layout_report(path)


def test_roundtrip_accepts_normalised_quaternion_and_float32_noise(tmp_path: Path) -> None:
    source_rows = [_row(3), _row(4)]
    # The importer normalises quaternions; write the source with length 2 so the
    # export's unit quaternion is a different tuple for the same orientation.
    for row in source_rows:
        for axis in range(4):
            row["rot_%d" % axis] *= 2.0
    exported_rows = []
    for row in source_rows:
        exported = dict(row)
        norm = np.linalg.norm([row["rot_%d" % axis] for axis in range(4)])
        for axis in range(4):
            exported["rot_%d" % axis] = row["rot_%d" % axis] / norm
        exported["scale_0"] = row["scale_0"] + 3e-7
        exported["opacity"] = row["opacity"] + 2e-5
        exported_rows.append(exported)
    source = tmp_path / "source.ply"
    exported = tmp_path / "exported.ply"
    write_ply(source, source_rows, _properties())
    write_ply(exported, exported_rows, _properties())
    report = verify.roundtrip_report(source, exported)
    assert report["passed"]
    assert report["position_max_abs_delta"] == 0.0
    assert report["rotation_orientation_max_error"] < 1e-6


def test_roundtrip_rejects_a_moved_position(tmp_path: Path) -> None:
    source_rows = [_row(5)]
    exported_rows = [dict(source_rows[0])]
    exported_rows[0]["x"] += 0.25
    source = tmp_path / "source.ply"
    exported = tmp_path / "exported.ply"
    write_ply(source, source_rows, _properties())
    write_ply(exported, exported_rows, _properties())
    with pytest.raises(verify.VerificationError, match="not in the source"):
        verify.roundtrip_report(source, exported)


def test_roundtrip_rejects_changed_colour(tmp_path: Path) -> None:
    source_rows = [_row(6)]
    exported_rows = [dict(source_rows[0])]
    exported_rows[0]["f_dc_1"] += 0.5
    source = tmp_path / "source.ply"
    exported = tmp_path / "exported.ply"
    write_ply(source, source_rows, _properties())
    write_ply(exported, exported_rows, _properties())
    with pytest.raises(verify.VerificationError, match="colour"):
        verify.roundtrip_report(source, exported)
