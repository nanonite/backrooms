#!/usr/bin/env python3
"""Replay the acceptance probes against a saved voxel octree, read-only.

The #84 benchmark answers "is there collision under the camera?" by asking
:meth:`VoxelOctree.is_solid`, which deliberately reports **outside the grid as
solid**.  That convention is right for navigation -- anything beyond the
navigable region already blocks -- but it makes two different failures look
identical in the receipt:

* a probe over real occupied geometry (a wall was drawn where the camera
  walked), and
* a probe over space the voxel grid never covered (the collision has no
  opinion about that column at all).

This module replays the same probe heights and splits those cases apart, so a
route that scores "100% floor support" while every probe is outside the grid is
reported as such instead of passing.  It reuses the production voxel reader and
the production frame mapping, so replaying a saved dataset answers the question
the benchmark answered rather than a re-derived approximation of it.

Everything here is read-only: the only inputs are a frame contract, a
``.voxel.json`` dataset, and camera positions in Godot world metres.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from collision_params import world_to_engine_frame
from splat_frame import FrameContract
from voxel_octree import VoxelOctree

#: The two probe heights the acceptance receipts use, in metres above the
#: contract's floor.  Chest height is where a body is obstructed; the floor
#: probe is one voxel above the measured floor sheet.
CHEST_PROBE_HEIGHT_M = 1.00
FLOOR_PROBE_HEIGHT_M = 0.05

FREE = "free"
SOLID = "solid"
OUTSIDE = "outside"


@dataclass(frozen=True)
class ProbeCounts:
    """One probe height's outcome: navigable, occupied, and unreachable."""

    free: int
    solid: int
    outside: int

    @property
    def total(self) -> int:
        """Number of probes replayed."""
        return self.free + self.solid + self.outside

    @property
    def reported_support(self) -> int:
        """Probes the historic benchmark counts as supported.

        ``VoxelOctree.is_solid`` returns true outside the grid, so the receipt's
        floor-support fraction is ``(solid + outside) / total``.  Keeping that
        number beside the split is what makes the conflation visible without
        changing the historic value.
        """
        return self.solid + self.outside

    def to_json(self) -> dict:
        """Return a JSON record with the historic support count included."""
        return {
            "free": self.free,
            "solid": self.solid,
            "outside": self.outside,
            "total": self.total,
            "reported_support": self.reported_support,
            "reported_fraction": round(self.reported_support / max(self.total, 1), 4),
        }


def classify_engine_point(voxel: VoxelOctree, engine_point) -> str:
    """Classify a point already in the collision output's engine frame."""
    return OUTSIDE if not voxel.contains(engine_point) else (
        SOLID if voxel.is_solid(engine_point) else FREE
    )


def classify_world_point(voxel: VoxelOctree, contract: FrameContract, world_point) -> str:
    """Classify a Godot world point through the contract's frame mapping."""
    return classify_engine_point(voxel, world_to_engine_frame(world_point, contract))


def probe_points(contract: FrameContract, camera_positions, height_m: float) -> np.ndarray:
    """Return the world probe points for camera XZ at ``floor + height_m``.

    The camera's own y is discarded on purpose: floor support and walkway
    clearance are asked under the *column* the camera occupied, at heights
    measured from the contract floor rather than from a reconstruction height
    that carries its own scale error.
    """
    positions = np.atleast_2d(np.asarray(camera_positions, dtype=np.float64))
    if positions.shape[1] != 3:
        raise ValueError("camera positions must be (N, 3), got %r" % (positions.shape,))
    points = positions.copy()
    points[:, 1] = float(contract.collider.floor_height) + float(height_m)
    return points


def count_probes(voxel: VoxelOctree, contract: FrameContract, camera_positions,
                 height_m: float) -> ProbeCounts:
    """Replay one probe height and count free, in-grid solid and outside."""
    outcomes = [
        classify_world_point(voxel, contract, point)
        for point in probe_points(contract, camera_positions, height_m)
    ]
    return ProbeCounts(
        free=outcomes.count(FREE),
        solid=outcomes.count(SOLID),
        outside=outcomes.count(OUTSIDE),
    )


def replay_route(contract: FrameContract, voxel: VoxelOctree, camera_positions) -> dict:
    """Return both probe heights' counts for one route."""
    return {
        "scene_id": contract.scene_id,
        "camera_count": int(np.atleast_2d(np.asarray(camera_positions)).shape[0]),
        "floor_height_m": float(contract.collider.floor_height),
        "chest": {
            "height_m": CHEST_PROBE_HEIGHT_M,
            **count_probes(voxel, contract, camera_positions, CHEST_PROBE_HEIGHT_M).to_json(),
        },
        "floor": {
            "height_m": FLOOR_PROBE_HEIGHT_M,
            **count_probes(voxel, contract, camera_positions, FLOOR_PROBE_HEIGHT_M).to_json(),
        },
    }


def load_camera_positions(path) -> np.ndarray:
    """Read world camera positions from a replay fixture.

    Accepts either the fixture's object form (``{"positions_world_m": [...]}``)
    or a bare list, so a hand-written camera set is as usable as a generated one.
    """
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        payload = payload.get("positions_world_m")
    if not isinstance(payload, list) or not payload:
        raise ValueError("%s carries no non-empty positions_world_m list" % path)
    positions = np.asarray(payload, dtype=np.float64)
    if positions.ndim != 2 or positions.shape[1] != 3:
        raise ValueError("%s positions must be (N, 3), got %r" % (path, positions.shape))
    return positions
