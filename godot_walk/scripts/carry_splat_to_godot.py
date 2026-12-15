"""Carry each #351 route's trained splat into Godot (#352).

Reads the dual-route record (`route.json` per clip), then for every trained
route runs the documented downstream chain and records an outcome per step:

1. alignment measurement -> `alignment_manifest.json`;
2. collision generation -> `collision.collision.glb` + `collision_benchmark.json`;
3. traversal planning -> `traversal_manifest.json`;
4. staging -> `res://assets/<scene>/<scene>.tscn` + `scene_manifest.json`;
5. headless load -> `verify_staged_scene.gd` receipt;
6. traversal battery -> `verify_traversal.gd` log;
7. render capture -> PNGs + `capture_manifest.json`.

A step that refuses (for example, a capture whose camera path is too short to
measure, or a collision whose walkway is solid) is recorded with its exit code
and log, and the route stops where 349a says it should stop. Nothing here edits
`catalog.json`, a library room, `project.godot`, `scripts/player.gd` or
`MATERIAL_LANGUAGE.md`, and nothing touches `layout_eligible`.

Usage::

    python3 godot_walk/scripts/carry_splat_to_godot.py run \
        --route-runs /mnt/sharedOs/.../splat-route-stage/2026-12-06-dual-route \
        --run-id 2026-12-06-splat-godot \
        --runtime-root /mnt/sharedOs/.../splat-godot \
        --evidence-dir godot_walk/evidence/2026-12-06-splat-godot \
        --node-modules /mnt/sharedOs/.../npm/node_modules
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import splat_carry_steps as steps

REPO_ROOT = Path(__file__).resolve().parents[2]
GODOT_ASSETS = REPO_ROOT / "godot_walk" / "assets"

ASSETS_ROOT_PREFIX = "splat_route_"
TARGET_CLEAR_HEIGHT_M = 2.40
DEFAULT_DISPLAY: str | None = None


class CarryError(RuntimeError):
    """Raised when the run cannot be assembled at all, before any stage."""


def load_route_records(route_runs: Path) -> list[dict[str, Any]]:
    """Return every trained route across the clips, in a stable order."""
    records: list[dict[str, Any]] = []
    for clip_dir in sorted(path for path in route_runs.iterdir() if path.is_dir()):
        route_path = clip_dir / "route.json"
        if not route_path.is_file():
            continue
        record = json.loads(route_path.read_text())
        record["_record_path"] = str(route_path)
        records.append(record)
    return records


def trained_routes(record: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the routes that produced a trainable splat, with their paths resolved."""
    routes = []
    for route in record.get("routes", []):
        if route.get("status") != "trained" or not route.get("scene_ply"):
            continue
        routes.append(route)
    return routes


def scene_name(clip: str, route: str) -> str:
    return f"{ASSETS_ROOT_PREFIX}{clip}_{route}"


def resolve(route_runs: Path, relative: str) -> Path:
    """Route records store paths relative to the stage's runtime root."""
    return (route_runs.parent / relative).resolve()


def run_route(
    *,
    clip: str,
    record: dict[str, Any],
    route: dict[str, Any],
    route_runs: Path,
    runtime_root: Path,
    evidence_dir: Path,
    node_modules: Path | None,
    display: str | None,
    force: bool,
    shell_spec: Path | None = None,
    author_shell: bool = False,
    allow_no_opening: bool = False,
) -> dict[str, Any]:
    name = scene_name(clip, route["route"])
    work = runtime_root / "work" / name
    if work.exists() and force:
        shutil.rmtree(work)
    work.mkdir(parents=True, exist_ok=True)
    staged_ply = work / "scene.ply"
    if not staged_ply.exists():
        try:
            os.link(Path(resolve(route_runs, route["scene_ply"])), staged_ply)
        except OSError:
            shutil.copy2(resolve(route_runs, route["scene_ply"]), staged_ply)
    entry: dict[str, Any] = {
        "scene": name,
        "clip": clip,
        "route": route["route"],
        "source_id": record.get("source", {}).get("source_id"),
        "run_id": record.get("run_id"),
        "route_record": record.get("_record_path")
        or str(route_runs / clip / "route.json"),
        "work_dir": str(work),
        "source_sha256": record.get("source", {}).get("source_sha256", ""),
        "scene_ply_sha256": _sha256(Path(resolve(route_runs, route["scene_ply"]))),
        "gaussian_count": route.get("gaussian_count"),
        "eval": route.get("eval"),
        "scene_ply": str(resolve(route_runs, route["scene_ply"])),
        "sparse_model": str(resolve(route_runs, route["sparse_model"])),
        "dataparser_transforms": str(
            resolve(route_runs, route["dataparser_transforms"])
        ),
        "steps": [],
    }

    alignment = steps.measure(
        ply=Path(entry["scene_ply"]),
        sparse_model=Path(entry["sparse_model"]),
        dataparser=Path(entry["dataparser_transforms"]),
        scene_id=name,
        out=work / "alignment_manifest.json",
        work=work,
        target_clear_height_m=TARGET_CLEAR_HEIGHT_M,
    )
    entry["steps"].append(alignment.to_json())
    if alignment.status != "ok":
        entry["outcome"] = "stopped_at_alignment"
        return entry

    manifest = work / "alignment_manifest.json"
    collision = steps.collision(
        manifest=manifest,
        ply=Path(entry["scene_ply"]),
        out_stem=work / "collision",
        report=work / "collision_benchmark.json",
        work=work,
        node_modules=node_modules,
        shell_spec=shell_spec,
        author_shell=author_shell,
    )
    entry["steps"].append(collision.to_json())
    if "collision_glb" not in collision.artifacts:
        entry["outcome"] = "stopped_at_collision"
        return entry
    entry["collision_passed"] = _benchmark_passed(work / "collision_benchmark.json")

    traversal = steps.traversal(
        manifest=manifest,
        report=work / "collision_benchmark.json",
        glb=work / "collision.collision.glb",
        out=work / "traversal_manifest.json",
        work=work,
        allow_no_opening=allow_no_opening,
    )
    entry["steps"].append(traversal.to_json())
    has_plan = traversal.status == "ok"

    staging = steps.stage(
        scene_dir=work,
        assets_root=GODOT_ASSETS,
        work=work,
        allow_missing_traversal=not has_plan,
    )
    entry["steps"].append(staging.to_json())
    if staging.status != "ok":
        entry["outcome"] = "stopped_at_staging"
        return entry
    entry["scene_path"] = f"res://assets/{name}/{name}.tscn"

    imported = steps.import_assets(
        scene_dir=f"res://assets/{name}",
        work=work,
    )
    entry["steps"].append(imported.to_json())

    receipt = evidence_dir / "routes" / name / "godot_load.json"
    receipt.parent.mkdir(parents=True, exist_ok=True)
    load = steps.verify_scene(
        scene=entry["scene_path"],
        manifest=f"res://assets/{name}/alignment_manifest.json",
        receipt=receipt,
        work=work,
    )
    entry["steps"].append(load.to_json())
    entry["loads"] = load.exit_code == 0
    entry["load_detail"] = load.detail if load.exit_code != 0 else ""

    if has_plan:
        battery = steps.verify_traversal(
            scene=entry["scene_path"],
            plan=f"res://assets/{name}/traversal_manifest.json",
            log_path=evidence_dir / "routes" / name / "traversal_run.log",
            work=work,
        )
        entry["steps"].append(battery.to_json())
        entry["traversal_passed"] = battery.exit_code == 0
    else:
        entry["traversal_passed"] = False
        entry["traversal_note"] = "no plan: traversal_plan.py refused the collision"

    # `godot_walk/evidence/**/captures/` is ignored by repo policy, so the
    # small render set is written to `renders/` where it can be committed and
    # referenced by hash.
    capture_dir = evidence_dir / "routes" / name / "renders"
    rendering = steps.capture(
        scene=entry["scene_path"],
        manifest=f"res://assets/{name}/alignment_manifest.json",
        out_dir=capture_dir,
        work=work,
        display=display,
    )
    entry["steps"].append(rendering.to_json())
    if rendering.status == "ok":
        capture_manifest = capture_dir / "capture_manifest.json"
        entry["capture"] = json.loads(capture_manifest.read_text())
        entry["splat_count"] = entry["capture"].get("splat_count")
        entry["frames_per_second"] = entry["capture"].get("frames_per_second")
        entry["video_memory_bytes"] = entry["capture"].get("video_memory_bytes")
        entry["render_capture_sha256"] = _sha256(capture_manifest)
        entry["engine_version"] = entry["capture"].get("engine_version")
    if receipt.is_file():
        load_receipt = json.loads(receipt.read_text())
        entry["failed_checks"] = load_receipt.get("failed_checks", [])
        entry["engine_version"] = entry.get("engine_version") or load_receipt.get(
            "engine_version"
        )
    entry["outcome"] = _outcome(entry)
    return entry


def _benchmark_passed(report: Path) -> bool:
    if not report.is_file():
        return False
    payload = json.loads(report.read_text())
    verdict = payload.get("verdict")
    if isinstance(verdict, dict) and "passed" in verdict:
        return bool(verdict["passed"])
    return bool(payload.get("passed", False))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _outcome(entry: dict[str, Any]) -> str:
    if not entry.get("loads"):
        return "loads_with_errors"
    if not entry.get("collision_passed"):
        return "loaded_but_collision_failed"
    if not entry.get("traversal_passed"):
        return "loaded_but_traversal_failed"
    return "walkable"


def record_candidate_events(entry: dict[str, Any], evidence_dir: Path) -> None:
    """Append the two #352 ledger events for one route, when it has a source.

    A route that stopped before staging has no candidate, so it gets no event:
    an event named `splat_room_candidate_built` for a route with no scene would
    be a false record even with empty hashes.
    """
    source_id = entry.get("source_id")
    if not source_id or not entry.get("scene_path"):
        return
    import splat_route_events as events

    route_dir = evidence_dir / "routes" / entry["scene"]
    artifact_hashes = {
        name: (_sha256(route_dir / name) if (route_dir / name).is_file() else "")
        for name in (
            "alignment_manifest.json",
            "collision_benchmark.json",
            "traversal_manifest.json",
            "scene_manifest.json",
        )
    }
    collision_glb = route_dir / "collision.collision.glb"
    events.record_candidate_built(
        source_id,
        run_id=entry["run_id"],
        candidate={
            "candidate_id": entry["scene"],
            "route": entry["route"],
            "clip": entry["clip"],
            "scene_path": entry.get("scene_path", ""),
            "alignment_manifest_sha256": artifact_hashes["alignment_manifest.json"],
            "collision_glb_sha256": _sha256(collision_glb)
            if collision_glb.is_file()
            else "",
            "traversal_manifest_sha256": artifact_hashes["traversal_manifest.json"],
            "scene_manifest_sha256": artifact_hashes["scene_manifest.json"],
            "collision_benchmark_sha256": artifact_hashes["collision_benchmark.json"],
        },
    )
    events.record_godot_verified(
        source_id,
        run_id=entry["run_id"],
        candidate={"candidate_id": entry["scene"], "route": entry["route"]},
        verification=entry,
    )


def write_route_evidence(entry: dict[str, Any], evidence_dir: Path) -> Path:
    """Write the route's verification receipt into the tracked evidence dir."""
    route_dir = evidence_dir / "routes" / entry["scene"]
    route_dir.mkdir(parents=True, exist_ok=True)
    work = Path(entry["work_dir"])
    for name in (
        "alignment_manifest.json",
        "collision_benchmark.json",
        "traversal_manifest.json",
        "collision.collision.glb",
        "collision.shell.json",
        "collision.shell_geometry.json",
    ):
        source = work / name
        if source.is_file():
            shutil.copy2(source, route_dir / name)
    asset_dir = GODOT_ASSETS / entry["scene"]
    if (asset_dir / "scene_manifest.json").is_file():
        shutil.copy2(
            asset_dir / "scene_manifest.json", route_dir / "scene_manifest.json"
        )
    alignment_log = work / "logs" / "alignment.log"
    if alignment_log.is_file():
        shutil.copy2(alignment_log, route_dir / "alignment.log")
    out = route_dir / "verification.json"
    out.write_text(json.dumps(entry, indent=2) + "\n")
    return out


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run the carry for every trained route")
    run.add_argument("--route-runs", type=Path, required=True)
    run.add_argument("--run-id", default="2026-12-06-splat-godot")
    run.add_argument(
        "--runtime-root",
        type=Path,
        default=Path("/mnt/sharedOs/backrooms-track-a-runtime/splat-godot"),
    )
    run.add_argument(
        "--evidence-dir",
        type=Path,
        default=REPO_ROOT / "godot_walk" / "evidence" / "2026-12-06-splat-godot",
    )
    run.add_argument("--node-modules", type=Path, default=None)
    run.add_argument(
        "--shell-spec",
        type=Path,
        default=None,
        help="build collision from this authored shell spec instead of splat-transform",
    )
    run.add_argument(
        "--author-shell",
        action="store_true",
        help="derive an authored shell spec from the splat's floor evidence, then build it",
    )
    run.add_argument(
        "--allow-no-opening",
        action="store_true",
        help="plan a traversal route through a room with no doorway; the battery's blocked-opening "
        "case is then recorded as not exercised",
    )
    run.add_argument(
        "--display",
        default=DEFAULT_DISPLAY,
        help="optional private display >= :90; default uses virtual_display.sh",
    )
    run.add_argument(
        "--only-scene",
        action="append",
        default=None,
        help="limit the run to these scene names (repeatable)",
    )
    run.add_argument(
        "--force", action="store_true", help="discard a previous work directory"
    )
    run.add_argument(
        "--no-events",
        action="store_true",
        help="do not append ledger events (use when only regenerating receipts)",
    )
    plan = sub.add_parser("plan", help="print the routes that would be carried")
    plan.add_argument("--route-runs", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.route_runs.is_dir():
        raise CarryError(f"route runs directory not found: {args.route_runs}")
    records = load_route_records(args.route_runs)
    if not records:
        raise CarryError(f"no route.json under {args.route_runs}")

    if args.command == "plan":
        for record in records:
            for route in trained_routes(record):
                print(
                    f"{scene_name(record['clip'], route['route'])}\t{record['clip']}\t"
                    f"{route.get('gaussian_count') or 0} gaussians"
                )
        return 0

    args.evidence_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []
    for record in records:
        for route in trained_routes(record):
            name = scene_name(record["clip"], route["route"])
            if args.only_scene and name not in args.only_scene:
                continue
            print(f"== {name}", flush=True)
            entry = run_route(
                clip=record["clip"],
                record=record,
                route=route,
                route_runs=args.route_runs,
                runtime_root=args.runtime_root,
                evidence_dir=args.evidence_dir,
                node_modules=args.node_modules,
                display=args.display,
                force=args.force,
                shell_spec=args.shell_spec,
                author_shell=args.author_shell,
                allow_no_opening=args.allow_no_opening,
            )
            entry["run_id"] = args.run_id
            write_route_evidence(entry, args.evidence_dir)
            if not args.no_events:
                record_candidate_events(entry, args.evidence_dir)
            results.append(entry)
            print("   outcome: {}".format(entry["outcome"]), flush=True)

    summary = {"run_id": args.run_id, "routes": results}
    combined = args.evidence_dir / "godot_verification.json"
    combined.write_text(json.dumps(summary, indent=2) + "\n")
    import build_splat_candidate

    for candidate in build_splat_candidate.write_candidates(
        combined, args.evidence_dir
    ):
        print(f"wrote {candidate}")
    print(f"wrote {combined}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
