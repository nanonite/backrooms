#!/usr/bin/env python3
"""Replay the acceptance probes against the pinned route fixtures (#357).

The point of these tests is not that some numbers exist.  It is that the saved
voxel octrees and camera paths still reproduce the counts #356 published, and
that the replay keeps "outside the grid" separate from "in-grid solid" --
without that split a route with 0 navigable probes and 0 occupied probes reads
as 100 % floor support.

Run with: python3 -m pytest scripts/splat_pipeline/tests/test_probe_replay.py -v
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import collision_fixtures
import probe_replay
from collision_params import contract_from_path
from probe_replay import (
    FREE,
    OUTSIDE,
    SOLID,
    ProbeCounts,
    classify_engine_point,
    load_camera_positions,
    replay_route,
)
from voxel_octree import VoxelOctree

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "collision_replay"
ROOT = Path(__file__).resolve().parents[3]


def _solid_floor(block, base):
    """One solid voxel plane at absolute x = 0, empty everywhere else."""
    return block[:, 0] == 0


def _tiny_voxel(tmp_path: Path) -> VoxelOctree:
    header = collision_fixtures.write_voxel_dataset(
        tmp_path / "tiny.voxel.json", _solid_floor, (8, 8, 8), 0.5, (0.0, 0.0, 0.0)
    )
    return VoxelOctree.load(header)


class TestClassify:
    def test_free_solid_and_outside_are_distinct(self, tmp_path):
        voxel = _tiny_voxel(tmp_path)
        assert classify_engine_point(voxel, (0.25, 2.0, 2.0)) == SOLID
        assert classify_engine_point(voxel, (2.0, 2.0, 2.0)) == FREE
        assert classify_engine_point(voxel, (-1.0, 2.0, 2.0)) == OUTSIDE
        assert classify_engine_point(voxel, (0.0, 2.0, 9.0)) == OUTSIDE

    def test_reported_support_counts_outside_as_solid(self):
        counts = ProbeCounts(free=0, solid=0, outside=20)
        assert counts.reported_support == 20
        assert counts.to_json()["reported_fraction"] == 1.0

    def test_floor_probe_is_low_and_chest_probe_ignores_camera_height(self):
        contract = contract_from_path(
            ROOT / "godot_walk" / "assets" / "corridor_splat" / "alignment_manifest.json"
        )
        cameras = np.array([[1.0, 99.0, 2.0], [3.0, -99.0, 4.0]])
        floor = probe_replay.probe_points(contract, cameras, probe_replay.FLOOR_PROBE_HEIGHT_M)
        chest = probe_replay.probe_points(contract, cameras, probe_replay.CHEST_PROBE_HEIGHT_M)
        assert np.allclose(floor[:, 1], contract.collider.floor_height + 0.05)
        assert np.allclose(chest[:, 1], contract.collider.floor_height + 1.0)
        assert np.allclose(floor[:, [0, 2]], cameras[:, [0, 2]])


def _index() -> dict:
    return json.loads((FIXTURES / "index.json").read_text(encoding="utf-8"))


class TestPinnedRoutes:
    def test_every_route_reproduces_its_published_counts(self):
        """The fixtures must replay to the research record, not to themselves."""
        for entry in _index()["routes"]:
            contract = contract_from_path(ROOT / entry["manifest"])
            voxel = VoxelOctree.load(ROOT / entry["voxel"])
            cameras = load_camera_positions(ROOT / entry["cameras"])
            replay = replay_route(contract, voxel, cameras)
            for height in ("chest", "floor"):
                for field in ("free", "solid", "outside", "reported_support"):
                    assert replay[height][field] == entry["expected"][height][field], (
                        entry["id"], height, field
                    )

    def test_camera_counts_match_their_manifests(self):
        for entry in _index()["routes"]:
            contract = contract_from_path(ROOT / entry["manifest"])
            cameras = load_camera_positions(ROOT / entry["cameras"])
            assert len(cameras) == contract.cameras.count, entry["id"]

    def test_fixture_artifacts_are_byte_identical_to_the_evidence(self):
        for entry in _index()["routes"]:
            manifest = hashlib.sha256((ROOT / entry["manifest"]).read_bytes()).hexdigest()
            voxel = hashlib.sha256((ROOT / entry["voxel"]).read_bytes()).hexdigest()
            assert manifest == entry["manifest_sha256"], entry["id"]
            assert voxel == entry["voxel_sha256"], entry["id"]

    def test_the_352_routes_are_entirely_outside_the_grid(self):
        """#352's '100 % floor support' is outside-grid solid, not a floor.

        This is the conflation the replay exists to expose: every probe is
        outside the voxel grid, so the historic receipt's 20/20 support says
        nothing about collision under the walked route.
        """
        routes = {entry["id"]: entry for entry in _index()["routes"]}
        for route_id in ("352-colmap-sequential", "352-colmap-exhaustive"):
            expected = routes[route_id]["expected"]
            assert expected["floor"]["free"] == 0
            assert expected["floor"]["solid"] == 0
            assert expected["floor"]["outside"] == 20
            assert expected["floor"]["reported_support"] == 20

    def test_freeview_cross_has_three_outside_probes_at_both_heights(self):
        routes = {entry["id"]: entry for entry in _index()["routes"]}
        expected = routes["355-freeview-cross"]["expected"]
        assert expected["chest"]["outside"] == 3
        assert expected["floor"]["outside"] == 3
        assert expected["chest"]["free"] == 17
        assert expected["floor"]["reported_support"] == 11
