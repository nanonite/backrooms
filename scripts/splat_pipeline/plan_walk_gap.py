#!/usr/bin/env python3
"""Replay a traversal plan against its collision with the capsule's full section.

The plan is derived from the collision, but the *walk* is the independent test:
#371's five authored shells passed every Python check and the Godot load gate
and still stopped mid-route, because a plan measured on a 0.25 m lattice can be
pinched by the 0.10 m voxel surface the capsule actually collides with.  This
module is the cheap reproduction of that disagreement: it walks the plan's route
polyline at a fixed step and asks, at every point, whether the production
capsule's whole horizontal cross-section is clear.

Read-only: it loads a contract, a collision GLB and a traversal manifest and
prints the first clearance failure.  It is not the engine walk -- it does not
model gravity, step snapping or sliding -- so a pass is necessary, not
sufficient.  A failure, however, is exactly the plan/walk gap: a point the plan
calls walkable where the capsule cannot be.

Usage::

    python3 scripts/splat_pipeline/plan_walk_gap.py \
        --manifest <alignment_manifest.json> \
        --glb <collision.collision.glb> \
        --plan <traversal_manifest.json> [--json <report.json>]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from collision_mesh_world import WorldCollisionMesh, load_contract_and_mesh
from traversal_plan import (
    CLEARANCE_PROBE_M,
    PLAYER_CAPSULE_HEIGHT_M,
    PLAYER_CAPSULE_RADIUS_M,
    STEP_TOLERANCE_M,
    TEST_HEIGHT_M,
)

#: Spacing of the solid check inside the capsule's disc, in metres.  Half the
#: authored shell's 0.10 m voxel, so a one-voxel post cannot fall between two
#: samples.
DISC_SAMPLE_M = 0.05

#: Step at which the route polyline is walked, in metres.
ROUTE_STEP_M = 0.02


def disc_offsets(radius: float = PLAYER_CAPSULE_RADIUS_M, spacing: float = DISC_SAMPLE_M):
    """Return the ``(dx, dz)`` samples covering a capsule's horizontal disc."""
    if radius <= 0.0 or spacing <= 0.0:
        raise ValueError("radius and spacing must be positive")
    reach = int(math.ceil(radius / spacing))
    offsets = [(0.0, 0.0)]
    for row in range(-reach, reach + 1):
        for col in range(-reach, reach + 1):
            dx, dz = row * spacing, col * spacing
            if (dx, dz) != (0.0, 0.0) and dx * dx + dz * dz <= radius * radius:
                offsets.append((dx, dz))
    return offsets


def capsule_failure(
    mesh: WorldCollisionMesh,
    x: float,
    z: float,
    floor: float,
    offsets,
) -> tuple[str, tuple[float, float]] | None:
    """Why the capsule cannot stand at ``(x, z)`` on ``floor``, or ``None``."""
    for dx, dz in offsets:
        band = mesh.band(x + dx, z + dz, floor + 0.5 * PLAYER_CAPSULE_HEIGHT_M)
        if band is None:
            return "solid", (x + dx, z + dz)
        if abs(band[0] - floor) > STEP_TOLERANCE_M:
            return "floor step %.3f m" % (band[0] - floor), (x + dx, z + dz)
        if band[1] < floor + PLAYER_CAPSULE_HEIGHT_M - CLEARANCE_PROBE_M:
            return "ceiling %.3f m" % band[1], (x + dx, z + dz)
    return None


def replay(plan: dict, mesh: WorldCollisionMesh) -> dict:
    """Walk the plan's route cells and report the first capsule clearance failure."""
    columns = plan["columns"]
    size = float(columns["size_m"])
    origin = (float(columns["origin_world_m"][0]), float(columns["origin_world_m"][1]))
    reference = float(plan["spawn"]["floor_surface_m"]) + TEST_HEIGHT_M
    offsets = disc_offsets()

    cells = [tuple(int(value) for value in cell) for cell in plan.get("route_cells", [])]
    travelled = 0.0
    for first, second in zip(cells, cells[1:]):
        start = _centre(origin, size, first)
        end = _centre(origin, size, second)
        length = math.hypot(end[0] - start[0], end[1] - start[1])
        steps = max(1, int(math.ceil(length / ROUTE_STEP_M)))
        for index in range(steps + 1):
            fraction = index / steps
            x = start[0] + (end[0] - start[0]) * fraction
            z = start[1] + (end[1] - start[1]) * fraction
            band = mesh.band(x, z, reference)
            if band is None:
                return _failure(plan, travelled + length * fraction, x, z, "centre is solid", (x, z))
            reason = capsule_failure(mesh, x, z, band[0], offsets)
            if reason is not None:
                return _failure(plan, travelled + length * fraction, x, z, *reason)
        travelled += length
    return {
        "plan_cells": len(cells),
        "planned_route_m": round(travelled, 4),
        "capsule_sample_radius_m": PLAYER_CAPSULE_RADIUS_M,
        "disc_samples": len(offsets),
        "first_failure_m": None,
        "first_failure_point_m": None,
        "reason": "",
    }


def _failure(plan: dict, distance: float, x: float, z: float, reason: str, point) -> dict:
    return {
        "plan_cells": len(plan.get("route_cells", [])),
        "planned_route_m": None,
        "capsule_sample_radius_m": PLAYER_CAPSULE_RADIUS_M,
        "disc_samples": len(disc_offsets()),
        "first_failure_m": round(float(distance), 4),
        "first_failure_point_m": [round(float(x), 4), round(float(z), 4)],
        "obstructed_sample_m": [round(float(point[0]), 4), round(float(point[1]), 4)],
        "reason": reason,
    }


def _centre(origin: tuple[float, float], size: float, cell: tuple[int, int]):
    return origin[0] + (cell[0] + 0.5) * size, origin[1] + (cell[1] + 0.5) * size


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", required=True, help="alignment manifest (frame contract)")
    parser.add_argument("--glb", required=True, help="collision GLB the plan was derived from")
    parser.add_argument("--plan", required=True, help="traversal manifest")
    parser.add_argument("--json", default=None, help="optional report path")
    args = parser.parse_args(argv)

    _contract, mesh, _transform = load_contract_and_mesh(args.manifest, args.glb)
    plan = json.loads(Path(args.plan).read_text())
    report = replay(plan, mesh)
    if report["first_failure_m"] is None:
        print(
            "OK: capsule clear along the whole %.2f m planned route (%d cells, %d disc samples)"
            % (report["planned_route_m"], report["plan_cells"], report["disc_samples"])
        )
    else:
        print(
            "GAP: capsule first blocked %.2f m along the planned route at (%.2f, %.2f): %s"
            % (
                report["first_failure_m"],
                report["first_failure_point_m"][0],
                report["first_failure_point_m"][1],
                report["reason"],
            )
        )
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
