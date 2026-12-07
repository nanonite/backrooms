#!/usr/bin/env python3
"""Full-extent route stage for #355.

The #351 stage judged VGGT on 4 s synthetic clips whose cameras barely
translate, so every VGGT route stopped at the alignment gate before it could be
judged. This stage runs the same protocol on walking-baseline render captures:
the same 20 split-labelled frames feed four pose sources and the same 5 000-step
Splatfacto budget scores each one on the same near/far held-out views.

Routes, all on the same frames:

``vggt``
    The #347 dense export, bf16, ``--depth-chunk 4``.
``vggt_freeview``
    FreeView dual-cue filtering (#346) in front of the same dense export.
``robustvggt``
    The recreated RobustVGGT fixed-threshold patch-cosine baseline (#346), same
    export. On a coherent capture with no distractor views it keeps every view,
    so it is expected to match plain VGGT; the run records that rather than
    assuming it.
``colmap_sequential`` / ``colmap_exhaustive``
    The COLMAP control, trained only when it clears the 80 % registration guard.

Runtime artifacts stay under ``--runtime-root``. The record written is a #351
``route.json`` so #352's carry chain and #353's selection rule consume it
unchanged. Nothing here writes the room catalog, a frozen file or a library
room.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
SPLAT_PIPELINE = REPO_ROOT / "scripts" / "splat_pipeline"
for extra_path in (SCRIPT_DIR, SPLAT_PIPELINE):
    if str(extra_path) not in sys.path:
        sys.path.insert(0, str(extra_path))

from model_coverage import compare_registration
from splat_route_execution import (
    RouteExecutionError,
    export_vggt,
    run_colmap,
    sha256_file,
    utc_now,
)
from splat_route_scoring import (
    DEFAULT_MIN_COVERAGE,
    FrameSpec,
    build_route_record,
    frame_set_sha256,
    plan_frames,
    registration_fraction,
    score_montages,
    summarize_views,
)
from splat_route_training import evaluate_scene, stage_scene, train_scene

ROUTE_ORDER = (
    "vggt",
    "vggt_freeview",
    "robustvggt",
    "colmap_sequential",
    "colmap_exhaustive",
)
DEFAULT_TRAIN_STEPS = 5000
DEFAULT_MAX_POINTS = 150_000
DEFAULT_DEPTH_CHUNK = 4
FREEVIEW_RUNNER = REPO_ROOT / "godot_walk" / "scripts" / "run_freeview_vggt_pilot.py"
VGGT_EXPORT_SCRIPT = REPO_ROOT / "godot_walk" / "scripts" / "run_vggt_gsplat_pilot.py"


class FullExtentError(RuntimeError):
    """The stage cannot continue for this clip or route."""


def _memory_gate() -> dict[str, Any]:
    from run_freeview_vggt_pilot import memory_report

    report = memory_report()
    report["checked_at_utc"] = utc_now()
    return report


def _indices(text: str) -> list[int]:
    values = [part for part in text.replace(",", " ").split() if part]
    try:
        return [int(part) for part in values]
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"not a frame index list: {text}") from error


def _default_clip_plan() -> tuple[list[int], list[int], list[int]]:
    """The #347/#348/#351 20-frame protocol, valid for a 96-frame capture."""
    return list(range(0, 71, 5)), [75, 80], [85, 90, 95]


def _path_or_none(path: Path, base: Path) -> str | None:
    if path is None:
        return None
    try:
        return path.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def parse_captures(values: list[str]) -> dict[str, Path]:
    captures: dict[str, Path] = {}
    for value in values:
        name, _, directory = value.partition("=")
        if not name or not directory:
            raise FullExtentError(f"--capture must be name=directory, got {value!r}")
        path = Path(directory).resolve()
        if not (path / "frames_manifest.json").is_file():
            raise FullExtentError(f"{path} has no frames_manifest.json")
        captures[name] = path
    return captures


def materialise_frames(
    capture_dir: Path, frames: list[FrameSpec], images_dir: Path
) -> dict[str, Any]:
    """Hard-link the plan's capture frames into split-labelled names.

    The capture already wrote every frame once; this only names the selected
    subset the way nerfstudio's ``--eval-mode filename`` split expects, so no
    frame is re-encoded or resized.
    """
    manifest = json.loads((capture_dir / "frames_manifest.json").read_text())
    by_index = {
        int(capture["index"]): Path(capture["path"]) for capture in manifest["captures"]
    }
    images_dir.mkdir(parents=True, exist_ok=False)
    records = []
    for spec in frames:
        source = by_index[spec.source_index]
        destination = images_dir / spec.filename
        try:
            os.link(source, destination)
        except OSError:
            shutil.copy2(source, destination)
        records.append(
            {
                **spec.to_dict(),
                "capture_path": str(source),
                "sha256": sha256_file(destination),
            }
        )
    payload = {
        "schema_version": 1,
        "capture": str(capture_dir),
        "capture_manifest_sha256": sha256_file(capture_dir / "frames_manifest.json"),
        "created_at_utc": utc_now(),
        "frames": records,
    }
    (images_dir / "extraction_manifest.json").write_text(
        json.dumps(payload, indent=2) + "\n"
    )
    return payload


def _coverage(model_dir: Path, names: list[str]) -> dict[str, Any]:
    coverage = compare_registration(model_dir, names)
    return {
        "exported_frames": coverage.extracted,
        "registered_frames": coverage.registered,
        "registration_fraction": round(
            registration_fraction(coverage.registered, coverage.extracted), 4
        ),
        "registered_names": list(coverage.registered_names),
        "excluded_names": list(coverage.excluded_names),
    }


def _train_and_score(
    *,
    args: argparse.Namespace,
    repo_root: Path,
    images_dir: Path,
    sparse_model: Path,
    run_dir: Path,
    label: str,
) -> dict[str, Any]:
    scene_dir = run_dir / "scenes" / label
    stage_scene(scene_dir, images_dir, sparse_model)
    trained = train_scene(
        repo_root=repo_root,
        scene_dir=scene_dir,
        output_dir=run_dir / "train" / label,
        steps=args.max_steps,
        eval_mode="filename",
        nerfstudio_bin=args.nerfstudio_bin,
        run_dir=run_dir,
        label=label,
    )
    evaluated = evaluate_scene(
        repo_root=repo_root,
        config=trained["config"],
        eval_json=run_dir / "eval" / f"{label}.json",
        renders_dir=run_dir / "renders" / label,
        nerfstudio_bin=args.nerfstudio_bin,
        run_dir=run_dir,
        label=label,
    )
    views = score_montages(run_dir / "renders" / label, images_dir)
    return {"train": trained, "evaluate": evaluated, "views": views}


def _route_entry(
    route: str, pose_source: str, coverage: dict[str, Any]
) -> dict[str, Any]:
    return {"route": route, "pose_source": pose_source, **coverage}


def _finish_entry(
    entry: dict[str, Any],
    trained: dict[str, Any],
    args: argparse.Namespace,
    runtime_root: Path,
) -> dict[str, Any]:
    entry.update(
        {
            "status": "trained",
            "train": {
                "steps": args.max_steps,
                "eval_mode": "filename",
                "seconds": trained["train"]["measure"].get("elapsed_seconds"),
                "peak_vram_mib": trained["train"]["measure"].get("peak_vram_mib"),
            },
            "gaussian_count": trained["train"]["gaussian_count"],
            "scene_ply": _path_or_none(trained["train"]["scene_ply"], runtime_root),
            "dataparser_transforms": _path_or_none(
                trained["train"]["dataparser_transforms"], runtime_root
            ),
            "ns_eval": trained["evaluate"]["results"],
            "eval": summarize_views(trained["views"]),
        }
    )
    return entry


def _vggt_export_route(
    *,
    args: argparse.Namespace,
    repo_root: Path,
    runtime_root: Path,
    clip_dir: Path,
    clip: str,
    route: str,
    images_dir: Path,
    names: list[str],
    pose_source: str,
) -> dict[str, Any]:
    run_dir = clip_dir / "run"
    export_dir = run_dir / "datasets" / route
    try:
        metadata = export_vggt(
            repo_root=repo_root,
            vggt_python=args.vggt_python,
            vggt_root=args.vggt_root,
            model_path=args.model_path,
            images_dir=images_dir,
            output_dir=export_dir,
            max_points=args.max_points,
            depth_chunk=args.depth_chunk,
            run_dir=run_dir,
        )
        coverage = _coverage(export_dir / "sparse" / "0", names)
        entry = _route_entry(route, pose_source, coverage)
        entry["points3d"] = metadata.get("points")
        entry["reprojection_error_px"] = metadata.get("reprojection_error_px")
        entry["sparse_model"] = _path_or_none(export_dir / "sparse" / "0", runtime_root)
        entry["export"] = {
            "dtype": metadata.get("dtype"),
            "depth_chunk": metadata.get("depth_chunk"),
            "points": metadata.get("points"),
            "elapsed_seconds": metadata.get("elapsed_seconds"),
            "peak_vram_mib": metadata.get("peak_vram_mib"),
        }
        trained = _train_and_score(
            args=args,
            repo_root=repo_root,
            images_dir=images_dir,
            sparse_model=export_dir / "sparse" / "0",
            run_dir=run_dir,
            label=f"{clip}_{route}",
        )
        return _finish_entry(entry, trained, args, runtime_root)
    except (RouteExecutionError, OSError, ValueError) as error:
        return {"route": route, "status": "failed", "skip_reason": str(error)}


def _run_freeview_command(
    *,
    args: argparse.Namespace,
    action: list[str],
    run_dir: Path,
    label: str,
) -> dict[str, Any]:
    environment = os.environ.copy()
    environment.update({"PYTHONNOUSERSITE": "1", "HF_HUB_OFFLINE": "1"})
    command = [str(args.vggt_python), "-I", str(FREEVIEW_RUNNER), *action]
    log_path = run_dir / "logs" / f"{label}.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.time()
    with log_path.open("w") as log:
        completed = subprocess.run(
            command,
            cwd=REPO_ROOT,
            stdout=log,
            stderr=subprocess.STDOUT,
            env=environment,
            check=False,
        )
    elapsed = round(time.time() - started, 2)
    if completed.returncode != 0:
        raise FullExtentError(f"freeview {label} failed; see {log_path}")
    return {"seconds": elapsed, "log": str(log_path)}


def _filtered_names(
    *,
    args: argparse.Namespace,
    run_dir: Path,
    clip: str,
    images_dir: Path,
    frames: list[FrameSpec],
    algorithm: str,
) -> dict[str, Any]:
    """Run one filtering rule and return the retained filenames plus its report."""
    manifest_payload = {
        "entries": [{"name": spec.filename, "role": spec.group} for spec in frames]
    }
    manifest_path = run_dir / "filter" / f"{algorithm}_manifest.json"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest_payload, indent=2) + "\n")
    features_path = run_dir / "filter" / f"{algorithm}_features.npz"
    report_path = run_dir / "filter" / f"{algorithm}_report.json"
    features = _run_freeview_command(
        args=args,
        action=[
            "features",
            "--vggt-root",
            str(args.vggt_root),
            "--model-path",
            str(args.model_path),
            "--dino-model-dir",
            str(args.dino_model_dir),
            "--images-dir",
            str(images_dir),
            "--manifest",
            str(manifest_path),
            "--output",
            str(features_path),
            "--dtype",
            "bf16",
        ],
        run_dir=run_dir,
        label=f"{clip}_{algorithm}_features",
    )
    evaluate_label = "freeview" if algorithm == "vggt_freeview" else "robust"
    threshold = ["--threshold", "0.4"] if evaluate_label == "robust" else []
    evaluation = _run_freeview_command(
        args=args,
        action=[
            "evaluate",
            "--features",
            str(features_path),
            "--algorithm",
            evaluate_label,
            *threshold,
            "--output",
            str(report_path),
        ],
        run_dir=run_dir,
        label=f"{clip}_{algorithm}_evaluate",
    )
    report = json.loads(report_path.read_text())
    rejected = set(report.get("rejected_frame_ids", []))
    kept = [spec.filename for spec in frames if spec.filename not in rejected]
    heldout = [spec.filename for spec in frames if spec.group != "train"]
    return {
        "algorithm": report.get("algorithm"),
        "rejected": sorted(rejected),
        "kept": kept,
        "heldout_rejected": sorted(rejected.intersection(heldout)),
        "report": report,
        "features": features,
        "evaluation": evaluation,
    }


def _materialise_filtered(images_dir: Path, destination: Path, kept: set[str]) -> None:
    destination.mkdir(parents=True, exist_ok=False)
    for source in sorted(images_dir.iterdir()):
        if not source.is_file() or source.name not in kept:
            continue
        try:
            os.link(source, destination / source.name)
        except OSError:
            shutil.copy2(source, destination / source.name)


def _filter_route(
    *,
    args: argparse.Namespace,
    repo_root: Path,
    runtime_root: Path,
    clip_dir: Path,
    clip: str,
    images_dir: Path,
    frames: list[FrameSpec],
    algorithm: str,
    route: str,
) -> dict[str, Any]:
    run_dir = clip_dir / "run"
    try:
        report = _filtered_names(
            args=args,
            run_dir=run_dir,
            clip=clip,
            images_dir=images_dir,
            frames=frames,
            algorithm=algorithm,
        )
    except (FullExtentError, OSError, ValueError) as error:
        return {"route": route, "status": "failed", "skip_reason": str(error)}
    heldout = [spec.filename for spec in frames if spec.group != "train"]
    kept = set(report["kept"]).union(heldout)
    filtered_dir = clip_dir / f"images_{algorithm}"
    _materialise_filtered(images_dir, filtered_dir, kept)
    names = sorted(kept)
    entry = _vggt_export_route(
        args=args,
        repo_root=repo_root,
        runtime_root=runtime_root,
        clip_dir=clip_dir,
        clip=clip,
        route=route,
        images_dir=filtered_dir,
        names=names,
        pose_source=f"{algorithm}_filtered_dense_depth_head",
    )
    entry["filter"] = {
        "algorithm": report["algorithm"],
        "rejected": report["rejected"],
        "heldout_rejected": report["heldout_rejected"],
        "kept_frames": len(kept),
        "noop": len(report["rejected"]) == 0,
        "features_seconds": report["features"]["seconds"],
        "evaluate_seconds": report["evaluation"]["seconds"],
        "metrics": report["report"].get("metrics"),
    }
    return entry


def _colmap_route(
    *,
    args: argparse.Namespace,
    repo_root: Path,
    runtime_root: Path,
    clip_dir: Path,
    clip: str,
    mode: str,
    images_dir: Path,
    names: list[str],
) -> dict[str, Any]:
    route = f"colmap_{mode}"
    run_dir = clip_dir / "run"
    work_dir = run_dir / "colmap" / mode
    try:
        result = run_colmap(
            repo_root=repo_root,
            colmap_python=args.colmap_python,
            images_dir=images_dir,
            work_dir=work_dir,
            mode=mode,
            run_dir=run_dir,
        )
        model_dir = work_dir / "best"
        coverage = _coverage(model_dir, names)
        entry = _route_entry(route, "colmap_sift_incremental", coverage)
        entry["points3d"] = result.get("points3D")
        entry["reprojection_error_px"] = result.get("reprojection_error_px")
        entry["colmap"] = {
            "mode": mode,
            "reconstructions": result.get("reconstructions"),
            "feature_seconds": result.get("feature_seconds"),
            "match_seconds": result.get("match_seconds"),
            "total_seconds": result.get("total_seconds"),
        }
        entry["sparse_model"] = _path_or_none(model_dir, runtime_root)
        if coverage["registration_fraction"] < args.min_coverage:
            entry["status"] = "skipped"
            entry["skip_reason"] = (
                f"registration fraction {coverage['registration_fraction']:.3f} "
                f"is below {args.min_coverage:.2f}"
            )
            return entry
        trained = _train_and_score(
            args=args,
            repo_root=repo_root,
            images_dir=images_dir,
            sparse_model=model_dir,
            run_dir=run_dir,
            label=f"{clip}_{route}",
        )
        return _finish_entry(entry, trained, args, runtime_root)
    except (RouteExecutionError, OSError, ValueError) as error:
        return {"route": route, "status": "failed", "skip_reason": str(error)}


def run_clip(args: argparse.Namespace, clip: str, capture_dir: Path) -> dict[str, Any]:
    repo_root = Path(args.repo_root).resolve()
    runtime_root = Path(args.runtime_root).resolve()
    clip_dir = runtime_root / args.run_id / clip
    if clip_dir.exists():
        raise FullExtentError(f"refusing to reuse {clip_dir}")
    clip_dir.mkdir(parents=True)

    provenance_path = capture_dir / "provenance.json"
    provenance = (
        json.loads(provenance_path.read_text()) if provenance_path.is_file() else {}
    )
    frames = list(plan_frames(args.train_indices, args.near_indices, args.far_indices))
    images_dir = clip_dir / "images"
    materialise_frames(capture_dir, frames, images_dir)

    guard = _memory_gate()
    guard_path = clip_dir / "guard.json"
    guard_path.write_text(json.dumps(guard, indent=2, sort_keys=True) + "\n")
    if not guard.get("ok"):
        raise FullExtentError(
            "memory gate failed: need >=32 GiB RAM incl. reclaimable ARC and "
            ">=8 GiB free VRAM; stopping instead of retrying"
        )

    names = [spec.filename for spec in frames]
    routes: list[dict[str, Any]] = []
    routes.append(
        _vggt_export_route(
            args=args,
            repo_root=repo_root,
            runtime_root=runtime_root,
            clip_dir=clip_dir,
            clip=clip,
            route="vggt",
            images_dir=images_dir,
            names=names,
            pose_source="vggt_dense_depth_head",
        )
    )
    for algorithm, route in (
        ("vggt_freeview", "vggt_freeview"),
        ("robustvggt", "robustvggt"),
    ):
        routes.append(
            _filter_route(
                args=args,
                repo_root=repo_root,
                runtime_root=runtime_root,
                clip_dir=clip_dir,
                clip=clip,
                images_dir=images_dir,
                frames=frames,
                algorithm=algorithm,
                route=route,
            )
        )
    for mode in ("sequential", "exhaustive"):
        routes.append(
            _colmap_route(
                args=args,
                repo_root=repo_root,
                runtime_root=runtime_root,
                clip_dir=clip_dir,
                clip=clip,
                mode=mode,
                images_dir=images_dir,
                names=names,
            )
        )

    record = build_route_record(
        source_id=f"render-capture-{clip}",
        source_path=str(capture_dir),
        source_sha256=provenance.get("frame_set_sha256", ""),
        source_manifest_sha256=sha256_file(capture_dir / "frames_manifest.json"),
        extraction_manifest_sha256=sha256_file(images_dir / "extraction_manifest.json"),
        run_id=args.run_id,
        frames=frames,
        guard=guard,
        routes=routes,
        min_coverage=args.min_coverage,
        created_at_utc=utc_now(),
    )
    record["clip"] = clip
    record["provenance"] = provenance
    record["frame_set_sha256"] = frame_set_sha256(frames)
    (clip_dir / "route.json").write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n"
    )
    return record


def _add_run_arguments(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--capture", action="append", required=True, help="clip=capture_dir"
    )
    command.add_argument("--run-id", default="2026-12-07-vggt-full")
    command.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    command.add_argument("--runtime-root", type=Path, required=True)
    command.add_argument(
        "--train-indices", type=_indices, default=_default_clip_plan()[0]
    )
    command.add_argument(
        "--near-indices", type=_indices, default=_default_clip_plan()[1]
    )
    command.add_argument(
        "--far-indices", type=_indices, default=_default_clip_plan()[2]
    )
    command.add_argument("--vggt-python", type=Path, required=True)
    command.add_argument("--vggt-root", type=Path, default=REPO_ROOT / "build" / "vggt")
    command.add_argument("--model-path", type=Path, required=True)
    command.add_argument("--dino-model-dir", type=Path, required=True)
    command.add_argument("--colmap-python", type=Path, required=True)
    command.add_argument("--nerfstudio-bin", type=Path, required=True)
    command.add_argument("--max-points", type=int, default=DEFAULT_MAX_POINTS)
    command.add_argument("--depth-chunk", type=int, default=DEFAULT_DEPTH_CHUNK)
    command.add_argument("--max-steps", type=int, default=DEFAULT_TRAIN_STEPS)
    command.add_argument("--min-coverage", type=float, default=DEFAULT_MIN_COVERAGE)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("precheck", help="run the #346 RAM/VRAM gate")
    run = subparsers.add_parser("run", help="run every route on every capture")
    _add_run_arguments(run)
    plan = subparsers.add_parser("plan", help="print the planned frame sets")
    plan.add_argument("--capture", action="append", required=True)
    plan.add_argument("--train-indices", type=_indices, default=_default_clip_plan()[0])
    plan.add_argument("--near-indices", type=_indices, default=_default_clip_plan()[1])
    plan.add_argument("--far-indices", type=_indices, default=_default_clip_plan()[2])
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "precheck":
        report = _memory_gate()
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0 if report.get("ok") else 7
    captures = parse_captures(args.capture)
    frames = plan_frames(args.train_indices, args.near_indices, args.far_indices)
    if args.command == "plan":
        for clip, capture_dir in captures.items():
            print(f"{clip}\t{capture_dir}\t{len(frames)} frames")
        return 0
    failures = 0
    for clip, capture_dir in captures.items():
        try:
            record = run_clip(args, clip, capture_dir)
        except FullExtentError as error:
            print(f"ERROR {clip}: {error}", file=sys.stderr)
            failures += 1
            continue
        trained = [r["route"] for r in record["routes"] if r.get("status") == "trained"]
        print(f"{clip}: trained {', '.join(trained) or 'none'}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
