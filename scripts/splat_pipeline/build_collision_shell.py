#!/usr/bin/env python3
"""Build an authored collision shell: spec -> occupancy + closed mesh + record.

Usage::

    # Derive a candidate-local spec from the reconstruction's floor evidence
    python3 scripts/splat_pipeline/build_collision_shell.py author \\
        --manifest <alignment_manifest.json> --ply <splat.ply> \\
        --out <candidate>.shell.json

    # Build the collision files from a spec
    python3 scripts/splat_pipeline/build_collision_shell.py build \\
        --manifest <alignment_manifest.json> --spec <candidate>.shell.json \\
        --out <stem>

``build`` writes ``<stem>.voxel.json`` / ``.voxel.bin`` and
``<stem>.collision.glb`` plus, when ``--record`` is given,
``<stem>.shell_geometry.json``: the record that names the spec, its evidence,
what was built and what was checked.  The occupancy and the mesh come from one
boolean solid, so they cannot describe different rooms.

Exit status is 0 when the files were written, 2 when the spec belongs to a
different scene or cannot form a manifold solid, and 3 when an input is missing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import tracemalloc
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from collision_params import CollisionError, contract_from_path, world_to_engine_frame  # noqa: E402
from glb_mesh import read_glb, write_glb  # noqa: E402
from shell_author import AuthoredShell, ShellAuthorError, author_shell  # noqa: E402
from shell_geometry import (  # noqa: E402
    SHELL_VOXEL_SIZE_M,
    ShellGeometryError,
    ShellGrid,
    ShellMesh,
    build_shell_grid,
    build_shell_mesh,
    footprint_coverage,
)
from shell_spec import ShellSpec, ShellSpecError  # noqa: E402
from splat_cameras import camera_positions  # noqa: E402
from splat_columns import ColumnGrid, classify_columns  # noqa: E402
from splat_transform_cli import ToolRun  # noqa: E402
from voxel_writer import write_voxel_dataset  # noqa: E402

EXIT_OK = 0
EXIT_SCENE_MISMATCH = 2
EXIT_INPUT_MISSING = 3

#: Backend name recorded in the benchmark, so a reader can tell an authored
#: shell from a splat-transform run without opening the GLB.
BACKEND = "authored-shell/1"

#: Floor-plan column size used when the spec is derived, in metres.  The same
#: size the acceptance checks classify the splat at, so the footprint and the
#: comparison are on one lattice.
AUTHORING_COLUMN_M = 0.25

#: Height above the floor at which a declared opening is proved free, in metres.
#: Chest height: an opening a person walks through, not a floor detail.
OPENING_TEST_HEIGHT_M = 1.0


class ShellInputMissing(CollisionError):
    """Raised when a file the build needs is absent, named in the message."""


@dataclass(frozen=True)
class ShellBuild:
    """One shell build's outputs and the receipts behind them."""

    spec_path: str
    grid: ShellGrid
    mesh: ShellMesh
    elapsed_s: float
    peak_cpu_bytes: int
    argv: tuple[str, ...]
    files: dict[str, int]
    stem: str

    def run_record(self) -> ToolRun:
        """Return the build as a :class:`ToolRun` the scorer already understands.

        Both navigation stages the splat-transform path performs have an exact
        equivalent here, and :func:`stage_receipts` records why: the footprint is
        sealed (the plan is surrounded by solid by construction, so an exterior
        fill cannot leak) and the cavity is carved (it is the plan between the two
        authored planes, so there is no flood seed to bury).  No stage is
        reported as skipped, because none is.
        """
        return ToolRun(
            argv=self.argv,
            version=BACKEND,
            elapsed_s=self.elapsed_s,
            peak_cpu_bytes=self.peak_cpu_bytes,
            peak_gpu_bytes=0,
            gaussians_in=0,
            gaussians_out=0,
            gaussians_removed=0,
            cluster_blocks_kept=0,
            cluster_blocks_total=0,
            pre_merge_triangles=self.mesh.triangle_count,
            pre_merge_vertices=int(len(self.mesh.positions)),
            triangles=self.mesh.triangle_count,
            vertices=int(len(self.mesh.positions)),
            octree_depth=0,
            mixed_leaves=0,
            seed_was_unoccupied=False,
            exterior_fill_skipped=False,
            carve_skipped=False,
            warnings=(),
            files=dict(self.files),
        )

    def voxel_path(self) -> str:
        return "%s.voxel.json" % self.stem


def build(
    contract,
    spec: ShellSpec,
    out_stem: str | Path,
    *,
    spec_path: str = "",
    resolution: float = SHELL_VOXEL_SIZE_M,
    argv: tuple[str, ...] = (),
) -> ShellBuild:
    """Build the spec's occupancy and mesh, write both, and return the build."""
    started = time.monotonic()
    tracing = tracemalloc.is_tracing()
    if not tracing:
        tracemalloc.start()
    tracemalloc.reset_peak()
    try:
        grid = build_shell_grid(spec, contract, resolution)
        mesh = build_shell_mesh(grid)
        stem = str(out_stem)
        Path(stem).parent.mkdir(parents=True, exist_ok=True)
        write_voxel_dataset("%s.voxel.json" % stem, grid.solid, grid.resolution, grid.origin)
        write_glb("%s.collision.glb" % stem, mesh.positions, mesh.indices)
        peak_cpu = int(tracemalloc.get_traced_memory()[1])
    finally:
        if not tracing:
            tracemalloc.stop()
    elapsed = time.monotonic() - started
    files = {
        path.name: path.stat().st_size
        for path in (
            Path("%s.voxel.json" % stem),
            Path("%s.voxel.bin" % stem),
            Path("%s.collision.glb" % stem),
        )
        if path.exists()
    }
    return ShellBuild(
        spec_path=spec_path,
        grid=grid,
        mesh=mesh,
        elapsed_s=elapsed,
        peak_cpu_bytes=peak_cpu,
        argv=tuple(argv),
        files=files,
        stem=stem,
    )


def author(contract, ply_path: str | Path, *, corridor_half_width_m: float) -> AuthoredShell:
    """Derive a spec from the splat's columns and the contract's camera path."""
    ply = Path(ply_path)
    if not ply.exists():
        raise ShellInputMissing("no splat at %s" % ply)
    cameras = camera_positions(contract)
    if cameras is None:
        raise ShellInputMissing(
            "the contract's capture block does not resolve to a COLMAP model and dataparser "
            "transform, so the walked route cannot be read"
        )
    columns = classify_columns(ply, contract, AUTHORING_COLUMN_M)
    return author_shell(contract, columns, cameras, corridor_half_width_m)


def opening_records(spec: ShellSpec, grid: ShellGrid, contract) -> list[dict]:
    """Return each declared opening with its width and a checked free column."""
    records = []
    for opening in spec.openings:
        centre = np.array([0.5 * (opening.x0 + opening.x1), 0.5 * (opening.z0 + opening.z1)])
        point = np.array([centre[0], spec.floor_surface_m + OPENING_TEST_HEIGHT_M, centre[1]])
        records.append(
            {
                "name": opening.name,
                "width_m": round(min(opening.x1 - opening.x0, opening.z1 - opening.z0), 4),
                "free_at_chest": not _is_solid(grid, world_to_engine_frame(point, contract)),
                "note": opening.note,
            }
        )
    return records


def stage_receipts(spec: ShellSpec, grid: ShellGrid, contract, columns: ColumnGrid | None) -> dict:
    """Record the authored equivalents of the tool's two navigation stages."""
    seed = np.array([contract.spawn[0], spec.floor_surface_m + 0.5, contract.spawn[2]])
    return {
        "exterior_fill_equivalent": {
            "ran": True,
            "reason": "the plan is surrounded by solid at every edge, so the cavity cannot leak "
            "into unobserved space",
        },
        "carve_equivalent": {
            "ran": True,
            "reason": "the cavity is exactly the plan between the two authored planes; there is no "
            "flood fill whose seed could be buried",
            "seed_m": [round(float(value), 6) for value in seed],
            "seed_in_cavity": not _is_solid(grid, world_to_engine_frame(seed, contract)),
        },
        "cavity_volume_m3": round(grid.cavity_volume_m3, 3),
        "ground_area_m2": round(grid.ground_area_m2, 3),
        "quantised_area_delta_m2": round(grid.quantised_area_delta_m2, 4),
        "floor_probe_clearance_m": round(spec.floor_surface_m - contract.collider.floor_height, 4),
        "declared_openings": opening_records(spec, grid, contract),
        "splat_floor_columns_inside_plan": _covered_floor_columns(columns, spec),
        "note": "no GPU ran: the shell is CPU geometry, so the GPU budget below is zero and the CPU "
        "figure is the build's peak traced allocation, not the whole process's resident size",
    }


def geometry_record(
    *,
    contract,
    spec: ShellSpec,
    spec_path: str,
    build_result: ShellBuild,
    columns: ColumnGrid | None,
    evidence: dict | None,
) -> dict:
    """Return the candidate-local record that ties the files to the spec."""
    return {
        "schema_version": 1,
        "scene_id": contract.scene_id,
        "generated_by": "scripts/splat_pipeline/build_collision_shell.py",
        "backend": BACKEND,
        "spec_path": spec_path,
        "spec_sha256": _sha256(Path(spec_path)) if Path(spec_path).exists() else "",
        "spec": spec.to_json(),
        "evidence": evidence,
        "voxel": {
            "format_version": "1.1",
            "resolution_m": build_result.grid.resolution,
            "grid_min_engine_m": [round(float(value), 4) for value in build_result.grid.origin],
            "grid_max_engine_m": [round(float(value), 4) for value in build_result.grid.grid_max],
            "grid_shape": list(build_result.grid.shape),
        },
        "mesh": {
            "triangles": build_result.mesh.triangle_count,
            "vertices": int(len(build_result.mesh.positions)),
        },
        "stages": stage_receipts(spec, build_result.grid, contract, columns),
        "run": build_result.run_record().to_json(),
    }


def write_record(path: str | Path, record: dict) -> Path:
    """Write the geometry record as pretty JSON and return the path."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        json.dump(record, handle, indent=2)
        handle.write("\n")
    return target


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    author_parser = sub.add_parser("author", help="derive a spec from the reconstruction")
    author_parser.add_argument("--manifest", required=True)
    author_parser.add_argument("--ply", required=True)
    author_parser.add_argument("--out", required=True, help="where to write the spec JSON")
    author_parser.add_argument(
        "--corridor-half-width-m",
        type=float,
        default=1.0,
        help="half-width of the free band claimed around the walked path",
    )
    build_parser = sub.add_parser("build", help="write occupancy and mesh from a spec")
    build_parser.add_argument("--manifest", required=True)
    build_parser.add_argument("--spec", required=True)
    build_parser.add_argument("--out", required=True, help="output stem for the collision files")
    build_parser.add_argument("--record", help="write the geometry record here")
    build_parser.add_argument("--voxel-size-m", type=float, default=SHELL_VOXEL_SIZE_M)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    args = parse_args(argv)
    try:
        contract = contract_from_path(args.manifest)
        if args.command == "author":
            authored = author(contract, args.ply, corridor_half_width_m=args.corridor_half_width_m)
            target = authored.spec.save(args.out)
            print(
                "authored %d footprint rectangles, %d cells, for %s -> %s"
                % (
                    len(authored.spec.footprint),
                    authored.evidence.details["footprint_cells"],
                    contract.scene_id,
                    target,
                )
            )
            return EXIT_OK
        if not Path(args.spec).exists():
            raise ShellInputMissing("no shell spec at %s" % args.spec)
        spec = ShellSpec.load(args.spec)
        build_result = build(
            contract,
            spec,
            args.out,
            spec_path=args.spec,
            resolution=args.voxel_size_m,
            argv=tuple(sys.argv if argv is None else ["build_collision_shell.py", *argv]),
        )
        mesh = read_glb("%s.collision.glb" % args.out)
        if args.record:
            write_record(
                args.record,
                geometry_record(
                    contract=contract,
                    spec=spec,
                    spec_path=args.spec,
                    build_result=build_result,
                    columns=None,
                    evidence=None,
                ),
            )
        print(
            "built %s: %d cavity voxels, %d triangles, files %s"
            % (
                contract.scene_id,
                build_result.grid.cavity_voxels,
                mesh.triangle_count,
                ", ".join(sorted(build_result.files)),
            )
        )
        return EXIT_OK
    except ShellInputMissing as error:
        print("MISSING INPUT: %s" % error, file=sys.stderr)
        return EXIT_INPUT_MISSING
    except ShellGeometryError as error:
        print("SCENE MISMATCH: %s" % error, file=sys.stderr)
        return EXIT_SCENE_MISMATCH
    except (CollisionError, ShellSpecError, ShellAuthorError) as error:
        print("ERROR: %s" % error, file=sys.stderr)
        return EXIT_SCENE_MISMATCH


def _covered_floor_columns(columns: ColumnGrid | None, spec: ShellSpec) -> int | None:
    """How many of the splat's floor-supported columns the plan covers."""
    if columns is None:
        return None
    rows, cols = np.nonzero(columns.has_floor)
    points = np.stack(
        [columns.origin[0] + (rows + 0.5) * columns.size_m, columns.origin[1] + (cols + 0.5) * columns.size_m],
        axis=1,
    )
    return int(footprint_coverage(points, spec).sum())


def _is_solid(grid: ShellGrid, point) -> bool:
    """Whether a grid point is solid; points outside the grid count as solid."""
    offset = (np.asarray(point, dtype=np.float64) - grid.origin) / grid.resolution
    index = np.floor(offset).astype(int)
    if np.any(index < 0) or np.any(index >= np.asarray(grid.shape)):
        return True
    return bool(grid.solid[int(index[0]), int(index[1]), int(index[2])])


def _sha256(path: Path) -> str:
    """Return the hex SHA-256 of a file, read in chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


if __name__ == "__main__":
    raise SystemExit(main())
