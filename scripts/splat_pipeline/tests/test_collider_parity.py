#!/usr/bin/env python3
"""Pin the staged-collider parity check against a known-good asymmetric GLB (#357).

The reference is the admitted #91 scene: its collision GLB is 9.2 x 9.6 x 3.0 m
in the engine frame and its node transform was proven by the #85 walk, so a
transposed basis cannot reproduce its spawn floor by accident.  The negative
control applies the transpose the staging script used to write and requires the
check to reject it -- a parity test that only ever passes is not a test.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from collider_parity import (
    EXPECTED_BODY,
    FLOOR_TOLERANCE_M,
    compare_staged_collider,
    parse_transform3d,
    read_scene_collider,
    transform3d_literal,
)
from collision_params import collision_node_transform, contract_from_path
from glb_mesh import read_glb

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "collision_replay"
ROOT = Path(__file__).resolve().parents[3]


def _known_good() -> dict:
    index = json.loads((FIXTURES / "index.json").read_text(encoding="utf-8"))
    return index["parity"][0]


def _paths() -> tuple[Path, Path, Path]:
    entry = _known_good()
    return ROOT / entry["manifest"], ROOT / entry["glb"], ROOT / entry["scene"]


class TestTransformLiteral:
    def test_round_trip(self):
        matrix = np.array(
            [[0.0, -1.0, 0.0, -0.977], [0.0, 0.0, 1.0, -0.118], [-1.0, 0.0, 0.0, 3.592]]
        )
        assert np.allclose(parse_transform3d(transform3d_literal(matrix)), matrix, atol=1e-6)

    def test_parser_reads_the_row_order_the_admitted_scene_uses(self):
        manifest, glb, scene = _paths()
        contract = contract_from_path(manifest)
        staged = read_scene_collider(scene, glb)
        assert staged is not None
        assert np.allclose(staged.transform, collision_node_transform(contract), atol=1e-4)


class TestKnownGoodReference:
    def test_glb_is_asymmetric_enough_to_expose_an_axis_swap(self):
        _, glb, _ = _paths()
        mesh = read_glb(glb)
        extents = mesh.bounds_max - mesh.bounds_min
        ordered = np.sort(extents)
        # 9.2 x 9.6 x 3.0 m: no pair of axes shares an extent, so a mapping
        # that sends world y to the wrong engine axis moves the floor by a
        # measurable distance instead of landing on an equivalent face.
        assert ordered[2] - ordered[0] > 0.5, "reference GLB is not asymmetric: %r" % (extents,)
        assert ordered[1] - ordered[0] > 0.05, "reference GLB is cubic on two axes: %r" % (extents,)

    def test_admitted_scene_passes_parity(self):
        manifest, glb, scene = _paths()
        record = compare_staged_collider(contract_from_path(manifest), glb, scene)
        assert record["body"] == EXPECTED_BODY
        assert record["passed"], record["detail"]
        assert record["basis_delta"] <= 1e-3
        assert record["origin_delta_m"] <= 1e-3
        assert abs(record["floor_delta_m"]) <= FLOOR_TOLERANCE_M

    def test_transposed_basis_is_rejected(self, tmp_path):
        """The historical staging bug: a valid rotation, a room on its side."""
        manifest, glb, scene = _paths()
        contract = contract_from_path(manifest)
        expected = collision_node_transform(contract)
        broken = expected.copy()
        broken[:, :3] = expected[:, :3].T
        bad_scene = tmp_path / "broken.tscn"
        bad_scene.write_text(
            "\n".join([
                "[gd_scene format=3]",
                "",
                '[node name="GeneratedCollision" type="StaticBody3D" parent="."]',
                "transform = %s" % transform3d_literal(broken),
                'mesh_path = "res://assets/corridor_splat/collision/%s"' % Path(glb).name,
                "",
            ]),
            encoding="utf-8",
        )
        record = compare_staged_collider(contract, glb, bad_scene)
        assert not record["passed"]
        assert record["basis_delta"] > 0.5
        assert record["body"] == EXPECTED_BODY
        assert record["floor_delta_m"] is None or abs(record["floor_delta_m"]) > FLOOR_TOLERANCE_M


class TestBodyIdentity:
    def test_a_mesh_carried_by_another_body_fails(self, tmp_path):
        manifest, glb, scene = _paths()
        contract = contract_from_path(manifest)
        staged = read_scene_collider(scene, glb)
        other_scene = tmp_path / "other.tscn"
        other_scene.write_text(
            "\n".join([
                "[gd_scene format=3]",
                "",
                '[node name="SomeOtherBody" type="StaticBody3D" parent="."]',
                "transform = %s" % transform3d_literal(staged.transform),
                'mesh_path = "res://assets/corridor_splat/collision/%s"' % Path(glb).name,
                "",
            ]),
            encoding="utf-8",
        )
        record = compare_staged_collider(contract, glb, other_scene)
        assert record["body"] == "SomeOtherBody"
        assert not record["hit_body"]
        assert not record["passed"]
