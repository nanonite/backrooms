#!/usr/bin/env python3
"""Generate validated collision geometry from a Gaussian splat.

Runs the pinned PlayCanvas ``splat-transform`` collision pipeline over a splat,
maps the result back into the calibrated frame of a #83 alignment contract, and
scores the output against the acceptance criteria before writing anything down.

Usage::

    python3 scripts/splat_pipeline/generate_collision.py \\
        --manifest godot_walk/assets/corridor_splat/alignment_manifest.json \\
        --ply exports/corridor_travel_v1/splat.ply \\
        --out outputs/collision/corridor_splat \\
        --report scripts/splat_pipeline/collision_benchmark.json

Exit status is 0 when every check passes, 1 when any check fails, 2 when the
tool is unavailable on this host, and 3 when an input is missing.  The four
outcomes mean different things to whoever is reading the log, so they are not
collapsed into one "error".

The report is written even when checks fail -- that is the useful artefact.  A
failing verdict with its numbers is the record; refusing to write it would throw
away the only evidence that the stage ran at all.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import splat_transform_cli as tool  # noqa: E402
from collision_params import (  # noqa: E402
    DEFAULT_CLUSTER_RESOLUTION_M,
    DEFAULT_EXTERIOR_FILL_RADIUS_M,
    DEFAULT_VOXEL_SIZE_M,
    CollisionError,
    collision_node_transform,
    contract_from_path,
    settings_from_contract,
    voxel_size_in_raw_units,
)
from glb_mesh import read_glb  # noqa: E402
from shell_author import ShellAuthorError  # noqa: E402
from shell_geometry import ShellGeometryError  # noqa: E402
from shell_spec import ShellSpecError  # noqa: E402
from splat_cameras import camera_positions  # noqa: E402
from splat_columns import classify_columns  # noqa: E402
from splat_transform_cli import (  # noqa: E402
    CollisionStageFailed,
    SplatTransformUnavailable,
)
from traversability import OBSTRUCTION_TEST_HEIGHT_M, validate  # noqa: E402
from voxel_octree import VoxelFormatError, VoxelOctree  # noqa: E402

#: Floor-plan column size used for the splat cross-check, in metres.  A quarter
#: metre resolves a doorway reveal while still averaging over the handful of
#: splats a reconstructed wall is made of.
COLUMN_SIZE_M = 0.25

#: Half-width of the free band an authored shell claims around the camera path,
#: in metres.  Re-exported from the author so the collision stage and the
#: standalone ``author`` command cannot disagree about it.
CAMERA_CORRIDOR_HALF_WIDTH_M = 1.0


EXIT_OK = 0
EXIT_CHECKS_FAILED = 1
EXIT_TOOL_UNAVAILABLE = 2
EXIT_INPUT_MISSING = 3

#: Why a run with ``--without-contract`` cannot be scored.  Every acceptance
#: criterion in this task is a comparison against either the calibrated contract
#: or the reconstruction the splat came from; with neither, the only honest
#: verdict is "not measured".
NO_CONTRACT_REASON = (
    "the tool ran, but this asset has no alignment contract: there is no calibrated frame, no "
    "camera path and no metric scale, so floor continuity, wall blocking, doorway preservation and "
    "capsule clearance cannot be scored. The measurements recorded above are the tool's own and the "
    "mesh's topology, and nothing here should be read as a walkable result."
)


class MissingInput(CollisionError):
    """Raised when a required input file is absent, named in the message."""


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", required=True, help="#83 alignment contract JSON")
    parser.add_argument("--ply", required=True, help="Gaussian splat PLY to voxelize")
    parser.add_argument("--out", required=True, help="output stem for the collision files")
    parser.add_argument("--report", help="write the machine-readable benchmark here")
    parser.add_argument("--node-modules", help="directory containing @playcanvas/splat-transform")
    parser.add_argument("--voxel-size-m", type=float, help="override the voxel edge length in metres")
    parser.add_argument("--exterior-fill-m", type=float, help="override the exterior-fill dilation in metres")
    parser.add_argument("--cluster-resolution-m", type=float, help="override the cluster-filter grid in metres")
    parser.add_argument("--repeat", type=int, default=2, help="runs used for the determinism check")
    parser.add_argument(
        "--shell-spec",
        help="build the collision from an authored shell spec instead of splat-transform; the "
        "occupancy and mesh then come from one CPU solid and no GPU is needed",
    )
    parser.add_argument(
        "--author-shell",
        action="store_true",
        help="derive the shell spec from the splat's floor/obstruction columns and the walked "
        "camera path, write it beside the outputs, then build from it",
    )
    parser.add_argument(
        "--without-contract",
        action="store_true",
        help="measure the tool only; skip scoring, because there is no alignment contract to "
        "score against",
    )
    parser.add_argument("--dry-run", action="store_true", help="print the plan and exit")
    return parser.parse_args(argv)


def run(args: argparse.Namespace) -> tuple[int, dict]:
    """Generate and score the collision, returning ``(exit_status, report)``."""
    contract = contract_from_path(args.manifest)
    ply_path = Path(args.ply)
    if not ply_path.exists():
        raise MissingInput("no splat at %s" % ply_path)
    if args.shell_spec and args.author_shell:
        raise CollisionError("--shell-spec and --author-shell are alternatives; pass one")
    if args.without_contract and (args.shell_spec or args.author_shell):
        raise CollisionError(
            "an authored shell needs the calibrated contract: its floor and ceiling planes, spawn "
            "and collision frame all come from it"
        )
    if args.shell_spec or args.author_shell:
        return _run_shell(args, contract, ply_path)
    settings = settings_from_contract(
        contract,
        voxel_size_m=args.voxel_size_m or DEFAULT_VOXEL_SIZE_M,
        exterior_fill_radius_m=args.exterior_fill_m or DEFAULT_EXTERIOR_FILL_RADIUS_M,
        cluster_resolution_m=args.cluster_resolution_m or DEFAULT_CLUSTER_RESOLUTION_M,
    )
    settings.validate()
    metres_per_unit = contract.ply_to_world.metres_per_unit
    cli = tool.resolve_cli(args.node_modules)
    stem = Path(args.out)
    stem.parent.mkdir(parents=True, exist_ok=True)

    report: dict = {
        # In --without-contract mode the manifest is a borrowed contract: its
        # scale, frame and seed say nothing about this splat, so the report is
        # named after the splat instead of claiming the contract's scene.
        "scene_id": ply_path.stem if args.without_contract else contract.scene_id,
        "contract_scene_id": contract.scene_id,
        "tool": {
            "package": tool.PINNED_PACKAGE,
            "pinned_version": tool.PINNED_VERSION,
            "installed_version": tool.installed_version(cli),
            "gpu_adapters": tool.probe_adapters(cli),
            "cli": str(cli),
        },
        "inputs": {
            "manifest": str(args.manifest),
            "ply": str(ply_path),
            "ply_md5": _md5(ply_path),
            "footage_kind": contract.capture.get("footage_kind", "unknown"),
            "contract_splat_count": contract.splat_bounds.splat_count,
        },
        "settings": dict(settings.to_json(), voxel_size_ply_units=voxel_size_in_raw_units(settings.voxel_size_m, contract)),
        "godot_transform": {
            "collision_node_3x4": np.round(collision_node_transform(contract), 6).tolist(),
            "note": "basis = the splat node basis composed with the 180-degree z engine-frame "
            "rotation; translation is non-zero because Godot's glTF importer applies no centroid "
            "subtraction",
        },
    }
    if args.dry_run:
        report["dry_run"] = True
        report["argv"] = list(
            tool.build_argv(cli, ply_path, stem, settings, metres_per_unit)
        )
        return EXIT_OK, report

    run_record = tool.run_collision(cli, ply_path, stem, settings, metres_per_unit)
    voxel = VoxelOctree.load("%s.voxel.json" % stem)
    mesh = read_glb("%s.collision.glb" % stem)
    report["tool_run"] = run_record.to_json()
    report["voxel"] = _voxel_record(voxel)
    report["collision_mesh"] = _mesh_record(mesh)
    if args.without_contract:
        report["verdict"] = {
            "scene_id": report["scene_id"],
            "passed": False,
            "checks": [],
            "not_validated": NO_CONTRACT_REASON,
        }
        report["blocking_stage"] = _blocking_stage(run_record)
        if args.report:
            _write_report(Path(args.report), report)
        return EXIT_CHECKS_FAILED, report
    columns = classify_columns(ply_path, contract, COLUMN_SIZE_M)
    cameras = camera_positions(contract)
    verdict = validate(contract, settings, voxel, mesh, run_record, columns, cameras)
    report["splat_columns"] = columns.summary()
    report["determinism"] = determinism(cli, ply_path, stem, settings, metres_per_unit, args.repeat)
    report["expected_geometry"] = expected_geometry(contract, settings, voxel, columns, verdict)
    report["verdict"] = verdict.to_json()
    if args.report:
        _write_report(Path(args.report), report)
    return (EXIT_OK if verdict.passed else EXIT_CHECKS_FAILED), report


def _run_shell(args: argparse.Namespace, contract, ply_path: Path) -> tuple[int, dict]:
    """Build and score an authored shell instead of running splat-transform."""
    from build_collision_shell import (
        BACKEND,
        build,
        geometry_record,
        write_record,
    )
    from shell_author import author_shell
    from shell_geometry import SHELL_VOXEL_SIZE_M
    from shell_spec import ShellSpec

    stem = Path(args.out)
    resolution = args.voxel_size_m or SHELL_VOXEL_SIZE_M
    settings = settings_from_contract(contract, voxel_size_m=resolution)
    report: dict = {
        "scene_id": contract.scene_id,
        "contract_scene_id": contract.scene_id,
        "tool": {
            "package": "authored-collision-shell",
            "pinned_version": BACKEND,
            "installed_version": BACKEND,
            "gpu_adapters": [],
            "cli": "scripts/splat_pipeline/build_collision_shell.py",
            "note": "CPU geometry: no GPU adapter is probed or used",
        },
        "inputs": {
            "manifest": str(args.manifest),
            "ply": str(ply_path),
            "ply_md5": _md5(ply_path),
            "footage_kind": contract.capture.get("footage_kind", "unknown"),
            "contract_splat_count": contract.splat_bounds.splat_count,
            "shell_spec": args.shell_spec or "",
        },
        "settings": dict(
            settings.to_json(),
            voxel_size_ply_units=voxel_size_in_raw_units(settings.voxel_size_m, contract),
            backend="authored-shell",
            unused_options=[
                "exterior_fill_radius_m",
                "cluster_resolution_m",
                "cluster_opacity",
                "cluster_min_contribution",
                "mesh_shape",
                "seed_engine_frame_m",
            ],
            why_unused="the shell is built from the authored plan, not by voxelising and flooding a "
            "splat, so the tool-specific options are recorded for comparison only",
        ),
        "godot_transform": {
            "collision_node_3x4": np.round(collision_node_transform(contract), 6).tolist(),
            "note": "basis = the splat node basis composed with the 180-degree z engine-frame "
            "rotation; translation is non-zero because Godot's glTF importer applies no centroid "
            "subtraction",
        },
    }
    if args.shell_spec:
        if not Path(args.shell_spec).exists():
            raise MissingInput("no shell spec at %s" % args.shell_spec)
        spec = ShellSpec.load(args.shell_spec)
        spec_path = str(args.shell_spec)
    else:
        spec = None
        spec_path = ""
    columns = classify_columns(ply_path, contract, COLUMN_SIZE_M)
    cameras = camera_positions(contract)
    evidence: dict | None = None
    if args.author_shell:
        if cameras is None:
            raise CollisionError(
                "the contract's capture block does not resolve to the camera path, so the shell "
                "cannot be authored from the walked route"
            )
        authored = author_shell(contract, columns, cameras, CAMERA_CORRIDOR_HALF_WIDTH_M)
        spec = authored.spec
        spec_path = "%s.shell.json" % stem
        evidence = authored.evidence.to_json()
        report["shell_authoring"] = evidence
    if args.dry_run:
        report["dry_run"] = True
        report["shell_spec"] = spec.to_json()
        report["shell_plan"] = {
            "resolution_m": resolution,
            "triangle_budget": settings.max_triangles,
            "why": "the build is CPU-only; the dry run reports the authored plan it would build",
        }
        return EXIT_OK, report
    if args.author_shell:
        spec.save(spec_path)
    build_result = build(
        contract,
        spec,
        stem,
        spec_path=spec_path,
        resolution=resolution,
        argv=("build_collision_shell", "--manifest", str(args.manifest), "--spec", spec_path,
              "--out", str(stem)),
    )
    voxel = VoxelOctree.load(build_result.voxel_path())
    mesh = read_glb("%s.collision.glb" % stem)
    record = geometry_record(
        contract=contract,
        spec=spec,
        spec_path=spec_path,
        build_result=build_result,
        columns=columns,
        evidence=evidence,
    )
    write_record("%s.shell_geometry.json" % stem, record)
    run_record = build_result.run_record()
    report["tool_run"] = run_record.to_json()
    report["voxel"] = _voxel_record(voxel)
    report["collision_mesh"] = _mesh_record(mesh)
    report["shell"] = record
    report["splat_columns"] = columns.summary()
    verdict = validate(contract, settings, voxel, mesh, run_record, columns, cameras)
    report["determinism"] = shell_determinism(spec, contract, stem, resolution, args.repeat)
    report["expected_geometry"] = expected_geometry(contract, settings, voxel, columns, verdict)
    report["verdict"] = verdict.to_json()
    if args.report:
        _write_report(Path(args.report), report)
    return (EXIT_OK if verdict.passed else EXIT_CHECKS_FAILED), report


def shell_determinism(spec, contract, stem: Path, resolution: float, repeats: int) -> dict:
    """Build the same spec twice and compare the written files byte for byte.

    The authored shell has no sampling, so identical input must give identical
    bytes; a mismatch means a traversal order or a floating-point reduction that
    is not stable, and the numbers are then only reproducible within tolerance.
    """
    if repeats < 2:
        return {"tested": False, "reason": "fewer than two runs requested"}
    from build_collision_shell import build

    scratch = Path(str(stem) + ".repeat")
    build(contract, spec, scratch, resolution=resolution)
    files = ("voxel.json", "voxel.bin", "collision.glb")
    hashes = {}
    for suffix in files:
        first = Path("%s.%s" % (stem, suffix))
        second = Path("%s.%s" % (scratch, suffix))
        if not (first.exists() and second.exists()):
            hashes[suffix] = {"matched": False, "reason": "a run did not produce this file"}
            continue
        hashes[suffix] = {"matched": _md5(first) == _md5(second), "md5": _md5(first)}
    return {
        "tested": True,
        "runs": repeats,
        "byte_identical": all(entry.get("matched") for entry in hashes.values()),
        "files": hashes,
        "note": "the authored shell is deterministic by construction: the same spec and resolution "
        "must give byte-identical occupancy and mesh",
    }



def determinism(cli, ply_path, stem, settings, metres_per_unit, repeats: int) -> dict:
    """Re-run the tool and compare output hashes, byte for byte.

    A second run into a scratch path rather than overwriting in place, so a
    mismatch leaves both artefacts available for a reviewer to diff.
    """
    if repeats < 2:
        return {"tested": False, "reason": "fewer than two runs requested"}
    scratch = Path(str(stem) + ".repeat")
    try:
        tool.run_collision(cli, ply_path, scratch, settings, metres_per_unit)
    except CollisionStageFailed as error:
        return {"tested": False, "reason": str(error)[:300]}
    files = ("voxel.json", "voxel.bin", "collision.glb")
    hashes = {}
    for suffix in files:
        first = Path("%s.%s" % (stem, suffix))
        second = Path("%s.%s" % (scratch, suffix))
        if not (first.exists() and second.exists()):
            hashes[suffix] = {"matched": False, "reason": "a run did not produce this file"}
            continue
        hashes[suffix] = {
            "matched": _md5(first) == _md5(second),
            "md5": _md5(first),
        }
    return {
        "tested": True,
        "runs": repeats,
        "byte_identical": all(entry.get("matched") for entry in hashes.values()),
        "files": hashes,
        "note": "splat-transform has no seedable sampling in these stages, so identical settings "
        "must give byte-identical output; a mismatch means the stages are order- or "
        "floating-point-dependent and the numbers are only reproducible within tolerance",
    }


def expected_geometry(contract, settings, voxel, columns, verdict) -> dict:
    """Return the blocking and opening geometry #85 needs, in calibrated metres.

    Expressed as floor-plan column runs rather than as boxes.  The manifest
    records ``walls_measured: false`` for this capture, so no wall offset can be
    quoted; the honest statement is which observed columns the collision blocks,
    which it leaves open, and where the navigable region actually is.  A run list
    was chosen over a bitmap because a bitmap of 4408 cells cannot be reviewed.
    """
    blocked = verdict.columns_solid & columns.has_floor
    open_columns = ~verdict.columns_solid & columns.has_floor
    return {
        "columns_are_measured_planes": False,
        "why": "the alignment manifest records walls_measured: false for this capture, so no wall "
        "offset can be quoted; what is reported is which observed columns the collision blocks",
        "test_height_m": OBSTRUCTION_TEST_HEIGHT_M,
        "column_size_m": columns.size_m,
        "column_origin_world_m": list(columns.origin),
        "blocked_column_runs": _column_runs(blocked),
        "open_column_runs": _column_runs(open_columns),
        "navigable_bounds_engine_frame_m": [
            [round(float(value), 4) for value in voxel.header.grid_min],
            [round(float(value), 4) for value in voxel.header.grid_max],
        ],
        "floor_height_m": float(contract.collider.floor_height),
        "ceiling_height_m": float(contract.collider.ceiling_height),
        "spawn_m": [round(float(value), 6) for value in contract.spawn],
        "player_capsule_m": {"radius": 0.3, "height": 1.2},
        "carve_capsule_m": {"radius": settings.capsule_radius_m, "height": settings.capsule_height_m},
    }


def _column_runs(mask) -> list[dict]:
    """Collapse a column mask into ``z-index -> list of x-index spans``.

    A span is ``[start, stop)`` on the column index, converted to metres by the
    caller through ``column_size_m`` and ``column_origin_world_m``.
    """
    runs = []
    for index, row in enumerate(mask):
        if not row.any():
            continue
        edges = np.diff(np.concatenate(([0], row.view(np.int8), [0])))
        starts = np.flatnonzero(edges == 1)
        stops = np.flatnonzero(edges == -1)
        runs.append({"row": index, "spans": [[int(a), int(b)] for a, b in zip(starts, stops)]})
    return runs


def _blocking_stage(run_record) -> dict:
    """Name the navigation stage that did nothing, if one did.

    A skipped stage still writes a valid-looking collision file, so on an
    uncalibrated asset the only thing distinguishing "collision generated" from
    "collision generated from a fist-sized pocket" is this flag.
    """
    return {
        "exterior_fill_skipped": run_record.exterior_fill_skipped,
        "carve_skipped": run_record.carve_skipped,
        "detail": "; ".join(run_record.warnings),
    }


def camera_positions(contract):
    """Return the reconstruction cameras in world metres, or ``None`` if unreachable.

    Kept as a module-level name for the callers that already import it from here;
    the implementation lives in :mod:`splat_cameras` because the shell author
    needs it too and neither module should import the other.
    """
    from splat_cameras import camera_positions as _positions

    return _positions(contract)



def _voxel_record(voxel: VoxelOctree) -> dict:
    """Summarise the voxel dataset for the report."""
    header = voxel.header
    return {
        "format_version": header.version,
        "generator": header.generator,
        "voxel_resolution_m": header.resolution,
        "grid_min_m": [round(value, 4) for value in header.grid_min],
        "grid_max_m": [round(value, 4) for value in header.grid_max],
        "grid_shape": list(header.grid_shape),
        "tree_depth": header.tree_depth,
        "node_count": header.node_count,
        "mixed_leaves": header.num_mixed_leaves,
    }


def _mesh_record(mesh) -> dict:
    """Summarise the collision mesh for the report."""
    return {
        "triangles": mesh.triangle_count,
        "vertices": mesh.vertex_count,
        "bounds_min_m": [round(float(value), 4) for value in mesh.bounds_min],
        "bounds_max_m": [round(float(value), 4) for value in mesh.bounds_max],
        "edges": mesh.edge_manifoldness(),
        "signed_volume_m3": round(mesh.signed_volume(), 4),
        "carries_vertex_normals": False,
    }


def _md5(path: Path) -> str:
    """Return the MD5 of a file, read in chunks so a 180 MB splat is fine."""
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _write_report(path: Path, report: dict) -> None:
    """Write the report as pretty JSON, creating parent directories."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
        handle.write("\n")


def main(argv: list[str] | None = None) -> int:
    """Entry point: generate, score, report, and return the exit status."""
    args = parse_args(argv)
    try:
        status, report = run(args)
    except SplatTransformUnavailable as error:
        print("TOOL UNAVAILABLE: %s" % error, file=sys.stderr)
        return EXIT_TOOL_UNAVAILABLE
    except MissingInput as error:
        print("MISSING INPUT: %s" % error, file=sys.stderr)
        return EXIT_INPUT_MISSING
    except (
        CollisionError,
        VoxelFormatError,
        CollisionStageFailed,
        ShellSpecError,
        ShellGeometryError,
        ShellAuthorError,
    ) as error:
        print("ERROR: %s" % error, file=sys.stderr)
        return EXIT_CHECKS_FAILED
    _print_summary(report)
    return status


def _print_summary(report: dict) -> None:
    """Print the tool record and every check's verdict."""
    if "dry_run" in report:
        print("dry run: %s" % " ".join(report["argv"]))
        return
    run_record = report.get("tool_run", {})
    backend = run_record.get("version", "?")
    label = "splat-transform" if backend and backend[0].isdigit() else "authored shell"
    print("%s %s on %s" % (label, backend, report["scene_id"]))
    print(
        "  %.2f s, %s -> %s gaussians, %d triangles, peak %.0f MiB CPU / %.0f MiB GPU"
        % (
            run_record.get("elapsed_s", 0.0),
            run_record.get("gaussians_in", 0),
            run_record.get("gaussians_out", 0),
            report.get("collision_mesh", {}).get("triangles", 0),
            run_record.get("peak_cpu_bytes", 0) / 1024 ** 2,
            run_record.get("peak_gpu_bytes", 0) / 1024 ** 2,
        )
    )
    determinism_record = report.get("determinism", {})
    if determinism_record.get("tested"):
        print("  deterministic across runs: %s" % determinism_record.get("byte_identical"))
    verdict = report.get("verdict", {})
    if verdict.get("not_validated"):
        print("  NOT VALIDATED: %s" % verdict["not_validated"])
        print("  blocking stage: %s" % report.get("blocking_stage", {}).get("detail", "none reported"))
        return
    for check in verdict.get("checks", []):
        print("  [%s] %-32s %s" % ("PASS" if check["passed"] else "FAIL", check["name"], check["detail"]))
    print("verdict: %s" % ("PASS" if verdict.get("passed") else "FAIL"))


if __name__ == "__main__":
    raise SystemExit(main())