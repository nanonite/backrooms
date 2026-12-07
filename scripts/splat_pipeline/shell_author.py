#!/usr/bin/env python3
"""Derive a reviewable shell spec from what the reconstruction actually shows.

The splat does not contain a floor plan, so this module does not invent one.  It
combines the two things a walkable footprint needs and the reconstruction
supplies separately:

* **surface evidence** -- the floor-plan columns the splat shows standing on a
  floor, and the ones it shows blocked at chest height.  Those come from
  :mod:`splat_columns`, the same measurement the acceptance checks use.
* **route evidence** -- the camera stations.  A camera station cannot be inside a
  wall, so it is proof of at least a body-width of free floor even where the
  splat's floor band has a hole.  On the FreeView route nine stations have no
  floor column at all; the camera path is the only evidence there is.

The footprint is therefore ``observed open columns ∪ a fixed-width band along the
camera path``, with single-cell floor dropout filled, splat-obstructed columns
kept solid, and the largest 4-connected region kept.  Every step's count is
recorded, and the width of the camera band is a named constant rather than a
silent choice.

Two repairs make the plan safe to extrude into a manifold solid: one-cell holes
are filled (splat dropout), and diagonal-only contacts are removed (a plan that
touches itself at a corner extrudes to a pinched, non-manifold surface).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

import numpy as np

from shell_geometry import FLOOR_SURFACE_OFFSET_M
from shell_spec import PlanRect, ShellEvidence, ShellSpec
from splat_columns import ColumnGrid
from splat_frame import FrameContract

#: Half-width of the free band claimed around the walked camera path, in metres.
#: One metre each side is two player diameters: the smallest band that puts the
#: capsule's full 0.35 m carve radius on floor without claiming a corridor wider
#: than the walk itself.  Wherever the splat has floor evidence the observed plan
#: is wider than this, so the band only matters inside the evidence's holes.
CAMERA_CORRIDOR_HALF_WIDTH_M = 1.0

#: How far beyond the splat column grid the derived plan may extend, in metres.
#: The contract's horizontal bounds are observation bounds, and the FreeView
#: route's walked line runs 1.3 m past them; the plan has to reach the stations.
DOMAIN_MARGIN_M = 2.0

#: Iterations of the one-cell hole fill.  Two passes close a diagonal doorway
#: threshold without dissolving the separations between parallel corridors.
HOLE_FILL_PASSES = 2

#: Side of the block the plan is aggregated to, in authoring cells.  Two cells is
#: 0.5 m at the 0.25 m column size.  The observed open set has single-cell bays
#: and spurs wherever the splat's floor band dropped out, and interpolating those
#: literally gives the collider 0.25 m teeth -- a player walking the published
#: route then catches a tooth the plan called walkable.  Aggregating to 0.5 m
#: removes them at the scale a doorway is resolved, and the evidence still
#: decides every block.
PLAN_SNAP_CELLS = 2

#: How many of a block's cells must already be open for the whole block to be
#: planned.  Half: a block is added only where the majority of it is observed
#: floor, so the snap cannot manufacture a corridor out of a single cell.
PLAN_SNAP_MIN_OPEN = 2


class ShellAuthorError(RuntimeError):
    """Raised when the reconstruction's evidence cannot support a plan at all."""


@dataclass(frozen=True)
class AuthoredShell:
    """The derived spec and the counts that justify it."""

    spec: ShellSpec
    evidence: ShellEvidence


@dataclass(frozen=True)
class _Lattice:
    """The floor-plan lattice the plan is derived on."""

    origin: np.ndarray
    size: float
    shape: tuple[int, int]

    def cell(self, point) -> tuple[int, int]:
        """Return the lattice cell containing a world x/z point (unclipped)."""
        pair = np.floor((np.asarray(point, dtype=np.float64) - self.origin) / self.size)
        return int(pair[0]), int(pair[1])

    def inside(self, cell: tuple[int, int]) -> bool:
        return 0 <= cell[0] < self.shape[0] and 0 <= cell[1] < self.shape[1]


def author_shell(
    contract: FrameContract,
    columns: ColumnGrid,
    cameras,
    corridor_half_width_m: float = CAMERA_CORRIDOR_HALF_WIDTH_M,
) -> AuthoredShell:
    """Derive an authored shell spec from the splat's columns and camera path."""
    stations = np.atleast_2d(np.asarray(cameras, dtype=np.float64))
    if len(stations) == 0:
        raise ShellAuthorError("no camera stations: there is no walked route to author against")
    if corridor_half_width_m <= 0.0:
        raise ShellAuthorError("corridor_half_width_m must be positive")

    plan, obstructed, lattice = _domain(columns, stations)
    observed = plan.copy()
    splat_open = int(plan.sum())

    corridor = _camera_corridor(lattice, stations, corridor_half_width_m)
    added_by_route = int((corridor & ~plan).sum())
    plan |= corridor
    filled = _fill_single_cell_holes(plan)
    snapped_in, snapped_out = _snap_to_blocks(plan)
    plan |= snapped_in
    plan &= ~snapped_out
    blocked_on_plan = int((plan & obstructed).sum())
    plan &= ~obstructed

    plan, dropped = _largest_component(plan)
    pinches = _remove_diagonal_pinches(plan)
    plan, dropped_after = _largest_component(plan)
    dropped += dropped_after

    coverage = _station_coverage(
        plan, stations, lattice, obstructed, observed, _observed_extent(columns)
    )
    missing = [entry for entry in coverage if entry["state"] == "missing"]
    if missing:
        raise ShellAuthorError(
            "%d camera stations are outside the derived plan (%s); the evidence does not connect "
            "the walked route" % (len(missing), ", ".join(entry["label"] for entry in missing[:6]))
        )

    spec = ShellSpec(
        scene_id=contract.scene_id,
        floor_surface_m=float(contract.collider.floor_height) + FLOOR_SURFACE_OFFSET_M,
        ceiling_surface_m=float(contract.collider.ceiling_height),
        footprint=tuple(_rectangles(plan, lattice)),
        obstacles=(),
        openings=(),
        origin="derived from splat floor/obstruction columns and the walked camera path",
        notes=(
            "Footprint = floor-supported, splat-open columns united with a %.2f m half-width band "
            "along the camera path; single-cell holes filled (%d cells); %d splat-obstructed columns "
            "kept solid; %d diagonal contacts removed. No interior wall segments exist in the "
            "observed plan, so no opening is declared: the plan's gaps are reconstruction dropout, "
            "not doorways. Half-width and margins are named constants in shell_author.py."
            % (corridor_half_width_m, filled, blocked_on_plan, pinches)
        ),
    )
    spec.validate()
    return AuthoredShell(
        spec=spec,
        evidence=ShellEvidence(
            method="splat columns + camera-path band",
            details={
                "column_size_m": lattice.size,
                "lattice_origin_world_m": [round(float(value), 4) for value in lattice.origin],
                "lattice_shape": list(lattice.shape),
                "splat_open_columns": splat_open,
                "route_band_columns_added": added_by_route,
                "hole_fill_cells": filled,
                "snap_block_cells": PLAN_SNAP_CELLS,
                "snap_cells_added": int(snapped_in.sum()),
                "snap_cells_removed": int(snapped_out.sum()),
                "obstructed_columns_kept_solid": blocked_on_plan,
                "diagonal_contacts_removed": pinches,
                "cells_dropped_as_islands": dropped,
                "footprint_cells": int(plan.sum()),
                "footprint_area_m2": round(float(plan.sum()) * lattice.size ** 2, 4),
                "corridor_half_width_m": corridor_half_width_m,
                "domain_margin_m": DOMAIN_MARGIN_M,
                "station_coverage": coverage,
                "stations_without_floor_evidence": sum(
                    1 for entry in coverage if not entry["splat_floor_evidence"]
                ),
                "stations_outside_observed_bounds": sum(
                    1 for entry in coverage if not entry["inside_observed_bounds"]
                ),
                "stations_covered_by_route_band_only": sum(
                    1
                    for entry in coverage
                    if entry["state"] == "covered" and not entry["splat_floor_evidence"]
                ),
                "floor_surface_offset_m": FLOOR_SURFACE_OFFSET_M,
                "why_no_openings": (
                    "no interior wall segment is present in the observed plan; declaring an opening "
                    "would label reconstruction dropout as architecture"
                ),
            },
        ),
    )


def _domain(columns: ColumnGrid, stations: np.ndarray) -> tuple[np.ndarray, np.ndarray, _Lattice]:
    """Copy the column masks onto a lattice that also covers the camera path."""
    size = float(columns.size_m)
    column_origin = np.array(columns.origin, dtype=np.float64)
    shape = np.asarray(columns.shape, dtype=np.int64)
    low = np.minimum(column_origin, stations[:, [0, 2]].min(axis=0) - DOMAIN_MARGIN_M)
    high = np.maximum(
        column_origin + shape * size, stations[:, [0, 2]].max(axis=0) + DOMAIN_MARGIN_M
    )
    extent = np.maximum(np.ceil((high - low) / size).astype(np.int64), 1)
    lattice = _Lattice(origin=low, size=size, shape=(int(extent[0]), int(extent[1])))
    plan = np.zeros(lattice.shape, dtype=bool)
    obstructed = np.zeros(lattice.shape, dtype=bool)
    shift = np.round((column_origin - low) / size).astype(np.int64)
    rows = slice(int(shift[0]), int(shift[0]) + int(columns.shape[0]))
    columns_slice = slice(int(shift[1]), int(shift[1]) + int(columns.shape[1]))
    plan[rows, columns_slice] = columns.has_floor & ~columns.obstructed
    obstructed[rows, columns_slice] = columns.has_floor & columns.obstructed
    return plan, obstructed, lattice


def _camera_corridor(lattice: _Lattice, stations, half_width_m: float) -> np.ndarray:
    """Return the square neighbourhood claimed around every camera station."""
    radius = int(np.ceil(half_width_m / lattice.size))
    corridor = np.zeros(lattice.shape, dtype=bool)
    for station in stations:
        row, col = lattice.cell(station[[0, 2]])
        corridor[
            max(0, row - radius) : row + radius + 1,
            max(0, col - radius) : col + radius + 1,
        ] = True
    return corridor


def _fill_single_cell_holes(plan: np.ndarray) -> int:
    """Fill empty cells with four open orthogonal neighbours; return the count."""
    filled = 0
    for _ in range(HOLE_FILL_PASSES):
        padded = np.pad(plan, 1, constant_values=False)
        holes = (
            ~plan
            & padded[0:-2, 1:-1]
            & padded[2:, 1:-1]
            & padded[1:-1, 0:-2]
            & padded[1:-1, 2:]
        )
        if not holes.any():
            break
        filled += int(holes.sum())
        plan |= holes
    return filled


def _snap_to_blocks(plan: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return the cells a block snap would add and the cells it would remove.

    Each ``PLAN_SNAP_CELLS``-square block is made wholly open when at least
    ``PLAN_SNAP_MIN_OPEN`` of its cells are, and wholly closed otherwise.  The
    two masks are returned separately so the caller can report how much floor the
    snap inferred and how much it discarded; a snap that mostly adds is a sign the
    evidence is sparser than the block size.
    """
    block = PLAN_SNAP_CELLS
    whole = plan.copy()
    rows = plan.shape[0] // block * block
    cols = plan.shape[1] // block * block
    for row in range(0, rows, block):
        for col in range(0, cols, block):
            if int(plan[row : row + block, col : col + block].sum()) >= PLAN_SNAP_MIN_OPEN:
                whole[row : row + block, col : col + block] = True
    return whole & ~plan, plan & ~whole


def _largest_component(plan: np.ndarray) -> tuple[np.ndarray, int]:
    """Return the largest 4-connected component and how many cells it dropped."""
    rows, cols = plan.shape
    labels = np.zeros(plan.shape, dtype=np.int32)
    best_label, best_size, current = 0, 0, 0
    for row in range(rows):
        for col in range(cols):
            if not plan[row, col] or labels[row, col]:
                continue
            current += 1
            queue = deque([(row, col)])
            labels[row, col] = current
            size = 0
            while queue:
                here = queue.popleft()
                size += 1
                for step in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nxt = (here[0] + step[0], here[1] + step[1])
                    if 0 <= nxt[0] < rows and 0 <= nxt[1] < cols and plan[nxt] and not labels[nxt]:
                        labels[nxt] = current
                        queue.append(nxt)
            if size > best_size:
                best_label, best_size = current, size
    if best_label == 0:
        raise ShellAuthorError("the derived plan has no walkable region")
    kept = labels == best_label
    return kept, int(plan.sum()) - int(kept.sum())


def _remove_diagonal_pinches(plan: np.ndarray) -> int:
    """Remove cells that meet a diagonal neighbour with both side cells empty.

    That configuration extrudes to two solid regions touching along one voxel
    edge, which no face-extracted surface can close.  Of each pair the
    higher-index cell is removed, so the choice is deterministic and an author
    reading the spec can reproduce it.
    """
    rows, cols = plan.shape
    removed = 0
    for _ in range(4 * max(rows, cols)):
        doomed: set[tuple[int, int]] = set()
        for row, col in zip(*np.nonzero(plan)):
            for first, second in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
                other = (row + first, col + second)
                if not (0 <= other[0] < rows and 0 <= other[1] < cols) or not plan[other]:
                    continue
                if plan[row + first, col] or plan[row, col + second]:
                    continue
                doomed.add((row, col) if (row, col) > other else other)
        if not doomed:
            break
        for cell in doomed:
            plan[cell] = False
        removed += len(doomed)
    return removed


def _observed_extent(columns: ColumnGrid) -> tuple[np.ndarray, np.ndarray]:
    """Return the horizontal ``(low, high)`` corner of the splat's column grid."""
    low = np.array(columns.origin, dtype=np.float64)
    high = low + np.asarray(columns.shape, dtype=np.float64) * float(columns.size_m)
    return low, high


def _station_coverage(
    plan: np.ndarray,
    stations,
    lattice: _Lattice,
    obstructed: np.ndarray,
    observed: np.ndarray,
    observed_extent: tuple[np.ndarray, np.ndarray],
) -> list[dict]:
    """Record whether each station is on the plan, blocked, or left out.

    ``observed`` is the splat-open floor mask before the camera band is added,
    and ``observed_extent`` is the column grid's horizontal bounds.  Together
    they separate the two cases that look identical in a walkway score: a
    station the splat shows floor under, and one the plan only reaches because
    the camera band put it there.  A station outside the observed bounds is the
    strongest form of the second case -- the reconstruction measured nothing at
    that point -- so the route cannot claim it as observed floor.
    """
    low, high = observed_extent
    coverage = []
    for index, station in enumerate(stations):
        position = station[[0, 2]]
        cell = lattice.cell(position)
        inside = lattice.inside(cell)
        blocked = bool(inside and obstructed[cell])
        covered = bool(inside and plan[cell])
        inside_observed = bool(np.all(position >= low) and np.all(position < high))
        coverage.append(
            {
                "station": index,
                "label": "station %d at (%.2f, %.2f)" % (index, station[0], station[2]),
                "x_m": round(float(station[0]), 4),
                "z_m": round(float(station[2]), 4),
                "inside_observed_bounds": inside_observed,
                "splat_floor_evidence": bool(inside and observed[cell]),
                "splat_obstructed": blocked,
                "state": "covered" if covered else ("blocked" if blocked else "missing"),
            }
        )
    return coverage


def _rectangles(plan: np.ndarray, lattice: _Lattice) -> list[PlanRect]:
    """Decompose the mask into rectangles, merging identical runs vertically.

    One rectangle per row run would be about a hundred entries for the FreeView
    plan; merging a run with the identical run in the row below turns every solid
    block of the plan into one entry and keeps the spec reviewable.
    """
    rows = plan.shape[0]
    runs = [_row_runs(plan[row]) for row in range(rows)]
    used = np.zeros_like(plan, dtype=bool)
    rectangles: list[PlanRect] = []
    for row in range(rows):
        for start, stop in runs[row]:
            if used[row, start]:
                continue
            last = row
            while (
                last + 1 < rows
                and (start, stop) in runs[last + 1]
                and not used[last + 1, start]
            ):
                last += 1
            used[row : last + 1, start:stop] = True
            rectangles.append(
                PlanRect(
                    x0=float(lattice.origin[0] + row * lattice.size),
                    x1=float(lattice.origin[0] + (last + 1) * lattice.size),
                    z0=float(lattice.origin[1] + start * lattice.size),
                    z1=float(lattice.origin[1] + stop * lattice.size),
                    source="observed open floor column run",
                )
            )
    return rectangles


def _row_runs(row: np.ndarray) -> list[tuple[int, int]]:
    """Return the ``[start, stop)`` index pairs of a boolean row's true runs."""
    edges = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
    starts = np.flatnonzero(edges == 1)
    stops = np.flatnonzero(edges == -1)
    return [(int(a), int(b)) for a, b in zip(starts, stops)]
