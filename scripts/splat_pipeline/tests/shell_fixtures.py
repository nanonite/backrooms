#!/usr/bin/env python3
"""Fixture contracts, column evidence and routes for the authored shell tests.

The shell fixtures are real specs on the real frame mapping: each one is built
against a contract derived from the FreeView manifest, so the engine-frame
voxelisation, the collision node transform and the floor plane all go through
the production code.  Only the room's horizontal bounds change.

The column evidence is synthesised because these fixtures have no splat, but it
is shaped the way the splat classifier shapes it: floor outside the plan where a
wall stands (the reconstruction saw floor under it) and obstruction band on the
wall and on each obstacle.  That is what makes ``walls_block`` and
``openings_preserved`` meaningful rather than vacuous.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import numpy as np

from shell_geometry import footprint_coverage
from shell_spec import ShellSpec
from splat_columns import ColumnGrid
from splat_frame import FrameContract

REPO = Path(__file__).resolve().parents[3]
BASE_MANIFEST = (
    REPO
    / "godot_walk"
    / "evidence"
    / "2026-12-07-vggt-full"
    / "routes"
    / "splat_route_chevron_cross_corridor_z_vggt_freeview"
    / "alignment_manifest.json"
)
FIXTURE_DIR = Path(__file__).resolve().parent.parent / "fixtures" / "collision_shell"

#: Floor-plan column size the fixtures are scored on, matching the production
#: constant so the fixtures and the route use one lattice.
COLUMN_M = 0.25

#: Horizontal margin between the fixture's plan and its contract room, in metres.
#: Wide enough that a wall, a post and a 0.7 m doorway all fit inside the room.
ROOM_MARGIN_M = 2.0

#: Camera station spacing along a fixture's walked line, in metres.
STATION_SPACING_M = 0.7

#: Camera eye height above the contract floor, in metres.
EYE_HEIGHT_M = 0.9


def load_spec(name: str) -> ShellSpec:
    """Load one fixture spec by file stem."""
    return ShellSpec.load(FIXTURE_DIR / ("%s.json" % name))


def fixture_contract(spec: ShellSpec) -> FrameContract:
    """Return a contract whose room is just large enough to hold the spec."""
    base = FrameContract.load(BASE_MANIFEST)
    low, high = spec.bounds()
    floor = float(base.collider.floor_height)
    ceiling = float(base.collider.ceiling_height)
    min_corner = (float(low[0] - ROOM_MARGIN_M), floor, float(low[1] - ROOM_MARGIN_M))
    max_corner = (float(high[0] + ROOM_MARGIN_M), ceiling, float(high[1] + ROOM_MARGIN_M))
    centre = (
        0.5 * (min_corner[0] + max_corner[0]),
        0.5 * (floor + ceiling),
        0.5 * (min_corner[2] + max_corner[2]),
    )
    # Spawn in the middle of the first footprint rectangle, so the capsule has
    # the widest part of the plan around it rather than the room's geometric
    # centre, which can sit against a fixture wall.
    rect = spec.footprint[0]
    spawn = (
        0.5 * (rect.x0 + rect.x1),
        floor + float(base.spawn_clearance_m),
        0.5 * (rect.z0 + rect.z1),
    )
    contract = dataclasses.replace(
        base,
        scene_id=spec.scene_id,
        collider=dataclasses.replace(
            base.collider, min_corner=min_corner, max_corner=max_corner
        ),
        spawn=spawn,
        landmarks={
            "floor": (spawn[0], floor, spawn[2]),
            "ceiling": (spawn[0], ceiling, spawn[2]),
            "room_centre": centre,
        },
        cameras=dataclasses.replace(
            base.cameras,
            count=1,
            world_min=spawn,
            world_max=spawn,
            height_min_m=floor + EYE_HEIGHT_M,
            height_mean_m=floor + EYE_HEIGHT_M,
            height_max_m=floor + EYE_HEIGHT_M,
            source="fixture",
        ),
    )
    contract.validate()
    return contract


def fixture_columns(spec: ShellSpec, contract: FrameContract) -> ColumnGrid:
    """Return column evidence shaped like the splat classifier's output."""
    low = np.asarray(contract.collider.min_corner, dtype=np.float64)
    high = np.asarray(contract.collider.max_corner, dtype=np.float64)
    origin = (float(low[0]), float(low[2]))
    shape = np.maximum(
        np.ceil((high[[0, 2]] - low[[0, 2]]) / COLUMN_M).astype(int), 1
    )
    rows, cols = np.meshgrid(np.arange(shape[0]), np.arange(shape[1]), indexing="ij")
    points = np.stack(
        [origin[0] + (rows + 0.5) * COLUMN_M, origin[1] + (cols + 0.5) * COLUMN_M], axis=-1
    ).reshape(-1, 2)
    plan = footprint_coverage(points, spec).reshape(shape)
    padded = np.pad(plan, 1, constant_values=False)
    ring = (
        padded[0:-2, 1:-1] | padded[2:, 1:-1] | padded[1:-1, 0:-2] | padded[1:-1, 2:]
    ) & ~plan
    post = np.zeros(shape, dtype=bool)
    for box in spec.obstacles:
        post |= (
            (points[:, 0] >= box.x0)
            & (points[:, 0] < box.x1)
            & (points[:, 1] >= box.z0)
            & (points[:, 1] < box.z1)
        ).reshape(shape)
    has_floor = plan | ring
    obstructed = (ring | (post & plan)) & has_floor
    floor_splats = np.where(has_floor, 64, 0).astype(np.int64)
    band_splats = np.where(obstructed, 64, 16).astype(np.int64)
    return ColumnGrid(
        size_m=COLUMN_M,
        origin=origin,
        floor_splats=floor_splats,
        band_splats=band_splats,
        floor_level_m=float(contract.collider.floor_height),
        obstructed=obstructed,
        has_floor=has_floor,
    )


def stations_along(path, spacing: float = STATION_SPACING_M) -> np.ndarray:
    """Sample a polyline at ``spacing`` metres, in world x/z."""
    corners = np.asarray(path, dtype=np.float64)
    stations = [corners[0]]
    for start, stop in zip(corners[:-1], corners[1:]):
        length = float(np.linalg.norm(stop - start))
        count = max(int(np.ceil(length / spacing)), 1)
        for step in range(1, count + 1):
            stations.append(start + (stop - start) * (step / count))
    return np.asarray(stations)


def fixture_route(name: str, spec: ShellSpec, contract: FrameContract) -> np.ndarray:
    """Return the fixture's walked route as world ``(N, 3)`` camera stations."""
    eye = float(contract.collider.floor_height) + EYE_HEIGHT_M
    if name == "straight":
        line = stations_along([(-3.1, 0.0), (2.7, 0.0), (3.1, -0.55), (3.7, -0.55)])
    elif name == "cross":
        line = stations_along([(-3.1, 0.0), (3.1, 0.0)])
        line = np.concatenate([line, stations_along([(0.0, -3.1), (0.0, 3.1)])])
    elif name == "l_shaped_post_doorway":
        line = stations_along([(-3.1, 0.3), (2.7, 0.3), (2.5, 2.7)])
        line = np.concatenate([line, stations_along([(-1.6, 0.4), (-2.25, 1.2), (-2.25, 2.5)])])
    else:
        raise KeyError("no fixture route for %r" % name)
    return np.column_stack([line[:, 0], np.full(len(line), eye), line[:, 1]])
