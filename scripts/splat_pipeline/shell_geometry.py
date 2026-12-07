#!/usr/bin/env python3
"""Build the solid behind an authored shell: one occupancy grid and its mesh.

The shell spec declares the walkable plan between two measured planes.  This
module turns that declaration into two artefacts that cannot disagree, because
both come from a single boolean solid:

* the **occupancy** array, voxelised in the PlayCanvas engine frame the
  collision output has always used;
* the **mesh**, the boundary faces between solid and empty voxels plus the
  outer box of the grid.

Why the mesh is the boundary of the *solid* and not of the room: the traversal
planner reads parity -- how many surfaces a vertical line crosses -- to decide
whether a height is inside solid material.  A room surface alone crosses twice
and every parity test inverts.  The tool's own output is the solid's boundary
too, so a shell that ships only the room is not interchangeable with it.

The solid is deliberately *not* smoothed.  Every face is a lattice cell, so
shared edges match exactly and the surface is closed and two-manifold by
construction; a decimated or smoothed mesh would need T-junction repair before
it could claim the same.  The triangle budget is met by the voxel size, and the
size is a named constant with the budget arithmetic recorded.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from collision_params import engine_frame_to_world, world_to_engine_frame
from glb_mesh import write_glb
from shell_spec import ShellSpec
from splat_frame import FrameContract
from voxel_octree import LEAF_SIZE
from voxel_writer import write_voxel_dataset

#: Edge length of the authored shell's voxels, in metres.  Twice the tool's
#: default: the mesh has two triangles per exposed face, and the FreeView plan's
#: observed open area at 5 cm would emit roughly four times the 200 000-triangle
#: budget.  At 10 cm the same plan is around 50 000, and 10 cm still resolves the
#: fixtures' 1 m doorway with ten cells.
SHELL_VOXEL_SIZE_M = 0.10

#: How far above the contract's floor plane the authored floor surface sits, in
#: metres.  The floor-support probe is at ``floor + 0.05`` and reads the voxel
#: containing that point; a surface exactly on the contract plane would put the
#: probe in the first *empty* cell.  Six centimetres keeps it in the slab, costs a
#: player a 6 cm step and stays well inside the verifier's 0.25 m floor-agreement
#: tolerance.
FLOOR_SURFACE_OFFSET_M = 0.06

#: Largest difference tolerated between the spec's planes and the contract's.
#: The spec is authored from the contract, so a drift means the spec was carried
#: over from a different reconstruction rather than a measurement disagreement.
PLANE_TOLERANCE_M = 0.10


class ShellGeometryError(ValueError):
    """Raised when a spec cannot be turned into one closed solid."""


@dataclass(frozen=True)
class ShellGrid:
    """The solid in the engine frame, plus the facts needed to report it."""

    solid: np.ndarray
    origin: np.ndarray
    resolution: float
    ground_area_m2: float
    cavity_volume_m3: float
    cavity_voxels: int
    quantised_area_delta_m2: float

    @property
    def shape(self) -> tuple[int, int, int]:
        return tuple(int(value) for value in self.solid.shape)  # type: ignore[return-value]

    @property
    def grid_max(self) -> np.ndarray:
        return self.origin + np.asarray(self.shape, dtype=np.float64) * self.resolution


@dataclass(frozen=True)
class ShellMesh:
    """Triangle mesh in the engine frame, ready for the collision GLB."""

    positions: np.ndarray
    indices: np.ndarray

    @property
    def triangle_count(self) -> int:
        return int(len(self.indices) // 3)


#: Rounding slack allowed on top of :data:`PLANE_TOLERANCE_M`.  The spec is
#: written to six decimal places, so a plane at the contract's own value can be
#: a few 1e-7 m above it after a save/load round trip.
ROUNDING_SLACK_M = 1e-4


def check_planes_against_contract(spec: ShellSpec, contract: FrameContract) -> None:
    """Refuse a spec whose floor or ceiling does not belong to this contract."""
    floor = float(contract.collider.floor_height)
    ceiling = float(contract.collider.ceiling_height)
    if not floor <= spec.floor_surface_m <= floor + PLANE_TOLERANCE_M + ROUNDING_SLACK_M:
        raise ShellGeometryError(
            "authored floor surface %.4f is not on the contract floor %.4f (+<= %.2f m); the spec "
            "does not belong to this scene" % (spec.floor_surface_m, floor, PLANE_TOLERANCE_M)
        )
    if not ceiling - PLANE_TOLERANCE_M - ROUNDING_SLACK_M <= spec.ceiling_surface_m <= ceiling + ROUNDING_SLACK_M:
        raise ShellGeometryError(
            "authored ceiling surface %.4f is not on the contract ceiling %.4f (-<= %.2f m)"
            % (spec.ceiling_surface_m, ceiling, PLANE_TOLERANCE_M)
        )


def build_shell_grid(
    spec: ShellSpec,
    contract: FrameContract,
    resolution: float = SHELL_VOXEL_SIZE_M,
) -> ShellGrid:
    """Voxelise the spec's solid in the engine frame.

    Outside the footprint, below the floor surface and above the ceiling surface
    are solid; the footprint's interior between the planes is the cavity, minus
    the obstacle boxes.  The grid is sized to the footprint plus the spec's wall
    thickness, so every cavity voxel has solid neighbours and the outer box the
    mesh adds is the true exterior of the solid.
    """
    if resolution <= 0.0:
        raise ShellGeometryError("resolution must be positive")
    spec.validate()
    check_planes_against_contract(spec, contract)
    plan_low, plan_high = spec.bounds()
    margin = float(spec.wall_thickness_m)
    floor = float(spec.floor_surface_m)
    ceiling = float(spec.ceiling_surface_m)

    # World grid box.  The floor plane defines the y origin so that it lands on a
    # lattice plane; the plan origin is rounded down to a whole voxel so the
    # bounds reported in the voxel header are exact multiples of the resolution.
    x0 = np.floor((plan_low[0] - margin) / resolution) * resolution
    z0 = np.floor((plan_low[1] - margin) / resolution) * resolution
    y0 = floor - float(spec.floor_thickness_m)
    x1 = plan_high[0] + margin
    z1 = plan_high[1] + margin
    y1 = ceiling + float(spec.ceiling_thickness_m)

    shape_world = (
        _whole_blocks((x1 - x0) / resolution),
        _whole_blocks((y1 - y0) / resolution),
        _whole_blocks((z1 - z0) / resolution),
    )
    world_min = np.array([x0, y0, z0], dtype=np.float64)
    world_max = world_min + np.asarray(shape_world, dtype=np.float64) * resolution

    engine_min, engine_max = _engine_box(world_min, world_max, contract)
    engine_shape = _engine_shape(engine_min, engine_max, resolution)

    indices = np.stack(
        np.meshgrid(
            np.arange(engine_shape[0]),
            np.arange(engine_shape[1]),
            np.arange(engine_shape[2]),
            indexing="ij",
        ),
        axis=-1,
    ).reshape(-1, 3)
    centres = engine_min + (indices.astype(np.float64) + 0.5) * resolution
    world = engine_frame_to_world(centres, contract)
    solid = _solid_at(world, spec).reshape(engine_shape)

    non_manifold = count_non_manifold_edges(solid)
    if non_manifold:
        raise ShellGeometryError(
            "the authored solid has %d non-manifold voxel edges (solid cells touching only at an "
            "edge); separate them in the spec so the mesh can be closed" % non_manifold
        )

    cavity = ~solid
    cavity_voxels = int(cavity.sum(dtype=np.int64))
    vertical = _vertical_engine_axis(contract)
    ground_area = float(cavity.any(axis=vertical).sum(dtype=np.int64)) * resolution ** 2
    return ShellGrid(
        solid=solid,
        origin=engine_min,
        resolution=resolution,
        ground_area_m2=ground_area,
        cavity_volume_m3=cavity_voxels * resolution ** 3,
        cavity_voxels=cavity_voxels,
        quantised_area_delta_m2=ground_area - spec.footprint_area_m2(),
    )


def build_shell_mesh(grid: ShellGrid) -> ShellMesh:
    """Return the closed boundary mesh of the solid.

    Two disjoint closed surfaces make up the boundary: the cavity's walls and the
    grid box's outside.  They are built separately because the box's corners are
    not lattice corners -- it is six large quads, not thousands of cells -- and
    they never meet, because the solid fills at least one voxel between them.
    """
    quads: list[np.ndarray] = []
    for axis in range(3):
        for direction in (1, -1):
            faces = _interface_faces(grid.solid, axis, direction)
            if faces.size:
                quads.append(_quad_corners(faces, axis, direction))
    if not quads:
        raise ShellGeometryError("the solid has no interior surface")
    lattice, inverse = np.unique(np.concatenate(quads), axis=0, return_inverse=True)
    positions = np.asarray(grid.origin, dtype=np.float64) + lattice * grid.resolution
    corner_index = inverse.reshape(-1, 4)

    outer = _outer_box(grid.origin, grid.grid_max)
    offset = len(positions)
    outer_index = offset + np.arange(24, dtype=np.int64).reshape(6, 4)
    positions = np.concatenate([positions, outer.reshape(-1, 3)], axis=0)
    every_quad = np.concatenate([corner_index, outer_index], axis=0)
    triangles = np.concatenate([every_quad[:, [0, 1, 2]], every_quad[:, [0, 2, 3]]], axis=0)
    return ShellMesh(positions=positions, indices=triangles.reshape(-1))


def write_shell_outputs(
    spec: ShellSpec,
    contract: FrameContract,
    out_stem: str | Path,
    resolution: float = SHELL_VOXEL_SIZE_M,
) -> tuple[ShellGrid, ShellMesh]:
    """Build the grid and mesh and write ``<stem>.voxel.json`` and ``.collision.glb``."""
    grid = build_shell_grid(spec, contract, resolution)
    mesh = build_shell_mesh(grid)
    stem = Path(out_stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    write_voxel_dataset(
        "%s.voxel.json" % stem,
        grid.solid,
        grid.resolution,
        grid.origin,
        generator="authored-collision-shell v1",
    )
    write_glb(
        "%s.collision.glb" % stem,
        mesh.positions,
        mesh.indices,
        generator="authored-collision-shell v1",
    )
    return grid, mesh


def count_non_manifold_edges(solid: np.ndarray) -> int:
    """Count voxel edges where exactly two diagonal solid cells meet.

    That configuration is the only one a face-extracted surface cannot close:
    the two solid cells share an edge but no face, so the boundary pinches there.
    The outside of the array counts as solid, matching the format's convention,
    which means only interior diagonal pairs are reported.
    """
    padded = np.pad(np.asarray(solid, dtype=bool), 1, constant_values=True)
    count = 0
    for axis in range(3):
        first = (axis + 1) % 3
        second = (axis + 2) % 3
        low_first = _shift(padded, first, -1)
        low_second = _shift(padded, second, -1)
        both = _shift(_shift(padded, first, -1), second, -1)
        diagonal = (padded & both & ~low_first & ~low_second) | (low_first & low_second & ~padded & ~both)
        count += int(diagonal.sum())
    return count


def footprint_coverage(points, spec: ShellSpec) -> np.ndarray:
    """Return which world ``(x, z)`` points fall inside the authored plan."""
    points = np.atleast_2d(np.asarray(points, dtype=np.float64))
    inside = np.zeros(len(points), dtype=bool)
    for rect in spec.footprint:
        inside |= (
            (points[:, 0] >= rect.x0)
            & (points[:, 0] < rect.x1)
            & (points[:, 1] >= rect.z0)
            & (points[:, 1] < rect.z1)
        )
    return inside


def _solid_at(world: np.ndarray, spec: ShellSpec) -> np.ndarray:
    """Evaluate the spec's solid predicate at world cell centres.

    Centre-based so the surface lands on a lattice plane between the last solid
    centre and the first empty one.  That puts the floor exactly where the spec
    says instead of half a voxel above or below it.
    """
    inside = footprint_coverage(world[:, [0, 2]], spec)
    solid = ~inside
    solid |= world[:, 1] < spec.floor_surface_m
    solid |= world[:, 1] >= spec.ceiling_surface_m
    for box in spec.obstacles:
        base = spec.floor_surface_m if box.base_m is None else box.base_m
        top = spec.ceiling_surface_m if box.top_m is None else box.top_m
        solid |= (
            (world[:, 0] >= box.x0)
            & (world[:, 0] < box.x1)
            & (world[:, 2] >= box.z0)
            & (world[:, 2] < box.z1)
            & (world[:, 1] >= base)
            & (world[:, 1] < top)
        )
    return solid


def _interface_faces(solid: np.ndarray, axis: int, direction: int) -> np.ndarray:
    """Return the voxels whose ``axis`` neighbour is empty.

    A neighbour outside the grid counts as solid, so the grid boundary is left to
    :func:`_outer_box` rather than emit a ragged shell at the array edge.
    """
    neighbour = np.ones_like(solid)
    source = [slice(None)] * 3
    destination = [slice(None)] * 3
    if direction > 0:
        source[axis] = slice(1, None)
        destination[axis] = slice(0, -1)
    else:
        source[axis] = slice(0, -1)
        destination[axis] = slice(1, None)
    neighbour[tuple(destination)] = solid[tuple(source)]
    return np.argwhere(solid & ~neighbour)


def _quad_corners(faces: np.ndarray, axis: int, direction: int) -> np.ndarray:
    """Return integer lattice corners for one quad per face, wound outward.

    ``faces`` are voxel indices; a ``+axis`` face lies on the high side of its
    voxel, a ``-axis`` face on the low side.  ``(axis, b, c)`` is cyclic, so
    ``b x c = +axis`` and the corner order below gives the requested normal.
    """
    b = (axis + 1) % 3
    c = (axis + 2) % 3
    base = np.array(faces, dtype=np.int64)
    corner = np.zeros((len(faces), 4, 3), dtype=np.int64)
    offsets = np.array([[0, 0, 0], [0, 1, 0], [0, 1, 1], [0, 0, 1]], dtype=np.int64)
    if direction > 0:
        offsets[:, 0] = 1
    else:
        offsets = offsets[[0, 3, 2, 1]]
    for slot in range(4):
        corner[:, slot, axis] = base[:, axis] + offsets[slot, 0]
        corner[:, slot, b] = base[:, b] + offsets[slot, 1]
        corner[:, slot, c] = base[:, c] + offsets[slot, 2]
    return corner.reshape(-1, 3)


def _outer_box(grid_min: np.ndarray, grid_max: np.ndarray) -> np.ndarray:
    """Return the six outward-wound quads of the grid box as corner quadruples.

    Same cyclic rule as :func:`_quad_corners`: for a ``+axis`` face the corners
    run ``+b`` then ``+b+c``, whose normal is ``b x c = +axis``; a ``-axis`` face
    runs ``+c`` then ``+b+c``, whose normal is ``c x b = -axis``.
    """
    low = np.asarray(grid_min, dtype=np.float64)
    high = np.asarray(grid_max, dtype=np.float64)
    quads = []
    for axis in range(3):
        b = (axis + 1) % 3
        c = (axis + 2) % 3
        for direction in (1, -1):
            order = [(0, 0), (1, 0), (1, 1), (0, 1)] if direction > 0 else [(0, 0), (0, 1), (1, 1), (1, 0)]
            corners = []
            for offset_b, offset_c in order:
                corner = low.copy()
                corner[axis] = high[axis] if direction > 0 else low[axis]
                corner[b] = high[b] if offset_b else low[b]
                corner[c] = high[c] if offset_c else low[c]
                corners.append(corner)
            quads.append(corners)
    return np.asarray(quads, dtype=np.float64)


def _vertical_engine_axis(contract: FrameContract) -> int:
    """Return the engine axis that world up (+y) maps onto."""
    base = world_to_engine_frame([0.0, 0.0, 0.0], contract)
    up = world_to_engine_frame([0.0, 1.0, 0.0], contract) - base
    axis = int(np.argmax(np.abs(up)))
    if abs(abs(float(up[axis])) - 1.0) > 1e-6:
        raise ShellGeometryError(
            "world up maps to %s in the engine frame, which is not an axis; the shell's floor plane "
            "would not be a voxel plane" % np.round(up, 6).tolist()
        )
    return axis


def _shift(array: np.ndarray, axis: int, amount: int) -> np.ndarray:
    """Return the array shifted one cell towards ``amount``, outside reading solid.

    ``amount`` is -1 only: ``out[i] = array[i + 1]``, with the last slice copying
    itself so a neighbour beyond the array edge behaves as solid, matching the
    format.
    """
    if amount != -1:
        raise ShellGeometryError("only a one-cell negative shift is defined")
    out = np.empty_like(array)
    source = [slice(None)] * 3
    destination = [slice(None)] * 3
    source[axis] = slice(1, None)
    destination[axis] = slice(0, -1)
    out[tuple(destination)] = array[tuple(source)]
    edge = [slice(None)] * 3
    edge[axis] = slice(-1, None)
    out[tuple(edge)] = array[tuple(edge)]
    return out


def _whole_blocks(count: float) -> int:
    """Round a voxel count up to a whole leaf block."""
    blocks = int(np.ceil(count / LEAF_SIZE - 1e-9))
    return max(blocks, 1) * LEAF_SIZE


def _engine_box(world_min: np.ndarray, world_max: np.ndarray, contract: FrameContract):
    """Return the engine-frame box containing a world box, refusing a tilt."""
    corners = np.array(
        [
            world_to_engine_frame([x, y, z], contract)
            for x in (world_min[0], world_max[0])
            for y in (world_min[1], world_max[1])
            for z in (world_min[2], world_max[2])
        ]
    )
    engine_min = corners.min(axis=0)
    engine_max = corners.max(axis=0)
    spans = engine_max - engine_min
    world_spans = np.sort(world_max - world_min)
    if not np.allclose(np.sort(spans), world_spans, atol=1e-6):
        raise ShellGeometryError(
            "the contract's frame is not axis-aligned: the world box %s maps to %s in the engine "
            "frame, so an axis-aligned shell cannot be expressed there"
            % (np.round(world_spans, 4).tolist(), np.round(spans, 4).tolist())
        )
    return engine_min, engine_max


def _engine_shape(engine_min: np.ndarray, engine_max: np.ndarray, resolution: float) -> tuple[int, int, int]:
    """Return the engine-frame voxel counts that cover the mapped box."""
    spans = (engine_max - engine_min) / resolution
    counts = [int(round(value)) for value in spans]
    if not np.allclose(spans, counts, atol=1e-6):
        raise ShellGeometryError(
            "the mapped box %s is not a whole number of %.3f m voxels"
            % (np.round(spans, 6).tolist(), resolution)
        )
    return tuple(counts)  # type: ignore[return-value]
