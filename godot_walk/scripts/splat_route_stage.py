#!/usr/bin/env python3
"""Dual-route splat reconstruction stage (#351).

For one registered video source this stage:

1. extracts the same split-labelled frame set for every route;
2. runs the #347/#348 VGGT dense export (bf16, ``--depth-chunk 4``);
3. runs COLMAP sequential and then exhaustive on the same frames;
4. trains the same short Splatfacto budget from VGGT and from every COLMAP
   variant that clears the 80 % registration guard;
5. scores registration fraction, reprojection error, near/far held-out
   PSNR/SSIM, Gaussian count, time and VRAM;
6. writes ``route.json`` and appends ``splat_route_*`` events (never rewriting
   an existing event).

Runtime artifacts stay under ``--runtime-root``. Nothing here writes the room
catalog, a frozen file or a library room.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
for extra_path in (SCRIPT_DIR, REPO_ROOT / "scripts" / "splat_pipeline"):
    if str(extra_path) not in sys.path:
        sys.path.insert(0, str(extra_path))

import splat_route_events as events
from model_coverage import compare_registration
from source_ingestion_runner import load_source
from splat_route_execution import (
    RouteExecutionError,
    export_vggt,
    extract_frames,
    probe_video,
    require_new_directory,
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
from video_source_library import SourceLibraryError

ROUTE_ORDER = ("vggt", "colmap_sequential", "colmap_exhaustive")
DEFAULT_TRAIN_STEPS = 5000
DEFAULT_MAX_POINTS = 150_000
DEFAULT_DEPTH_CHUNK = 4


def _indices(text: str) -> list[int]:
    values = [part for part in text.replace(",", " ").split() if part]
    try:
        return [int(part) for part in values]
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"not a frame index list: {text}") from error


def _default_clip_plan() -> tuple[list[int], list[int], list[int]]:
    """The #347/#348 20-frame protocol, valid for every 96-frame corridor clip."""
    return list(range(0, 71, 5)), [75, 80], [85, 90, 95]


def _path_or_none(path: Path | None, base: Path) -> str | None:
    if path is None:
        return None
    try:
        return path.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def _memory_gate() -> dict[str, Any]:
    from run_freeview_vggt_pilot import memory_report

    report = memory_report()
    report["checked_at_utc"] = utc_now()
    return report


def _coverage(model_dir: Path, frames: Sequence[FrameSpec]) -> dict[str, Any]:
    names = [spec.filename for spec in frames]
    coverage = compare_registration(model_dir, names)
    fraction = registration_fraction(coverage.registered, coverage.extracted)
    return {
        "extracted_frames": coverage.extracted,
        "registered_frames": coverage.registered,
        "registration_fraction": round(fraction, 4),
        "registered_names": list(coverage.registered_names),
        "excluded_names": list(coverage.excluded_names),
    }


def _train_and_score(
    *,
    args: argparse.Namespace,
    repo_root: Path,
    scene_dir: Path,
    images_dir: Path,
    sparse_model: Path,
    run_dir: Path,
    label: str,
) -> dict[str, Any]:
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


def _vggt_route(
    *,
    args: argparse.Namespace,
    repo_root: Path,
    runtime_root: Path,
    run_dir: Path,
    clip: str,
    images_dir: Path,
    frames: Sequence[FrameSpec],
    frame_hash: str,
    guard_path: Path,
    guard_sha: str,
) -> dict[str, Any]:
    export_dir = run_dir / "datasets" / "vggt"
    events.record_started(
        args.source_id,
        run_id=args.run_id,
        route="vggt",
        frame_set_sha256=frame_hash,
        frames=len(frames),
        guard_receipt=str(guard_path),
        guard_receipt_sha256=guard_sha,
        root=repo_root,
    )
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
        coverage = _coverage(export_dir / "sparse" / "0", frames)
        trained = _train_and_score(
            args=args,
            repo_root=repo_root,
            scene_dir=run_dir / "scenes" / "vggt",
            images_dir=images_dir,
            sparse_model=export_dir / "sparse" / "0",
            run_dir=run_dir,
            label=f"{clip}_vggt",
        )
        entry = {
            "route": "vggt",
            "status": "trained",
            "pose_source": "vggt_dense_depth_head",
            **coverage,
            "points3d": metadata.get("points"),
            "reprojection_error_px": metadata.get("reprojection_error_px"),
            "export": {
                "dtype": metadata.get("dtype"),
                "depth_chunk": metadata.get("depth_chunk"),
                "points": metadata.get("points"),
                "elapsed_seconds": metadata.get("elapsed_seconds"),
                "peak_vram_mib": metadata.get("peak_vram_mib"),
            },
            "train": {
                "steps": args.max_steps,
                "eval_mode": "filename",
                "seconds": trained["train"]["measure"].get("elapsed_seconds"),
                "peak_vram_mib": trained["train"]["measure"].get("peak_vram_mib"),
            },
            "gaussian_count": trained["train"]["gaussian_count"],
            "scene_ply": _path_or_none(trained["train"]["scene_ply"], runtime_root),
            "sparse_model": _path_or_none(export_dir / "sparse" / "0", runtime_root),
            "dataparser_transforms": _path_or_none(
                trained["train"]["dataparser_transforms"], runtime_root
            ),
            "ns_eval": trained["evaluate"]["results"],
            "eval": summarize_views(trained["views"]),
            "elapsed_seconds": round(
                float(metadata.get("elapsed_seconds") or 0.0)
                + float(trained["train"]["measure"].get("elapsed_seconds") or 0.0),
                2,
            ),
        }
    except (RouteExecutionError, SourceLibraryError, OSError, ValueError) as error:
        entry = {"route": "vggt", "status": "failed", "skip_reason": str(error)}
    events.record_result(
        args.source_id, run_id=args.run_id, route=entry, root=repo_root
    )
    return entry


def _colmap_route(
    *,
    args: argparse.Namespace,
    repo_root: Path,
    runtime_root: Path,
    run_dir: Path,
    clip: str,
    mode: str,
    images_dir: Path,
    frames: Sequence[FrameSpec],
    frame_hash: str,
    guard_path: Path,
    guard_sha: str,
) -> dict[str, Any]:
    route = f"colmap_{mode}"
    work_dir = run_dir / "colmap" / mode
    events.record_started(
        args.source_id,
        run_id=args.run_id,
        route=route,
        frame_set_sha256=frame_hash,
        frames=len(frames),
        guard_receipt=str(guard_path),
        guard_receipt_sha256=guard_sha,
        root=repo_root,
    )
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
        coverage = _coverage(model_dir, frames)
        entry: dict[str, Any] = {
            "route": route,
            "status": "skipped",
            "pose_source": "colmap_sift_incremental",
            **coverage,
            "points3d": result.get("points3D"),
            "reprojection_error_px": result.get("reprojection_error_px"),
            "colmap": {
                "mode": mode,
                "reconstructions": result.get("reconstructions"),
                "feature_seconds": result.get("feature_seconds"),
                "match_seconds": result.get("match_seconds"),
                "total_seconds": result.get("total_seconds"),
            },
            "sparse_model": _path_or_none(model_dir, runtime_root),
            "elapsed_seconds": result.get("total_seconds"),
        }
        if coverage["registration_fraction"] < args.min_coverage:
            entry["skip_reason"] = (
                f"registration fraction {coverage['registration_fraction']:.3f} "
                f"is below {args.min_coverage:.2f}"
            )
            events.record_result(
                args.source_id, run_id=args.run_id, route=entry, root=repo_root
            )
            return entry
        trained = _train_and_score(
            args=args,
            repo_root=repo_root,
            scene_dir=run_dir / "scenes" / route,
            images_dir=images_dir,
            sparse_model=model_dir,
            run_dir=run_dir,
            label=f"{clip}_{route}",
        )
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
                "elapsed_seconds": round(
                    float(result.get("total_seconds") or 0.0)
                    + float(trained["train"]["measure"].get("elapsed_seconds") or 0.0),
                    2,
                ),
            }
        )
    except (RouteExecutionError, SourceLibraryError, OSError, ValueError) as error:
        entry = {"route": route, "status": "failed", "skip_reason": str(error)}
    events.record_result(
        args.source_id, run_id=args.run_id, route=entry, root=repo_root
    )
    return entry


def run_clip(args: argparse.Namespace) -> dict[str, Any]:
    repo_root = Path(args.repo_root).resolve()
    runtime_root = Path(args.runtime_root).resolve()
    clip_dir = runtime_root / args.run_id / args.clip
    _manifest, _events, entry = load_source(args.source_id, repo_root)
    source_path = repo_root / entry["source_path"]
    if sha256_file(source_path) != entry["source_sha256"]:
        raise SourceLibraryError("source changed since registration")
    metadata = probe_video(source_path)
    frames = plan_frames(args.train_indices, args.near_indices, args.far_indices)
    if max(spec.source_index for spec in frames) >= metadata["frame_count"]:
        raise RouteExecutionError("frame plan runs past the source frame count")

    require_new_directory(clip_dir)
    guard = _memory_gate()
    guard_path = clip_dir / "guard.json"
    guard_path.write_text(json.dumps(guard, indent=2, sort_keys=True), encoding="utf-8")
    if not guard.get("ok"):
        raise RouteExecutionError(
            "memory gate failed: need >=32 GiB RAM incl. reclaimable ARC and "
            ">=8 GiB free VRAM; stopping instead of retrying"
        )

    images_dir = clip_dir / "images"
    extraction = extract_frames(source_path, frames, images_dir)
    extraction_path = images_dir / "extraction_manifest.json"
    frame_hash = frame_set_sha256(frames)
    route_events = list(ROUTE_ORDER)
    events.record_authorized(
        args.source_id,
        run_id=args.run_id,
        frame_set_sha256=frame_hash,
        routes=route_events,
        guard_receipt=str(guard_path),
        guard_receipt_sha256=sha256_file(guard_path),
        root=repo_root,
    )

    routes = [
        _vggt_route(
            args=args,
            repo_root=repo_root,
            runtime_root=runtime_root,
            run_dir=clip_dir / "run",
            clip=args.clip,
            images_dir=images_dir,
            frames=frames,
            frame_hash=frame_hash,
            guard_path=guard_path,
            guard_sha=sha256_file(guard_path),
        )
    ]
    for mode in ("sequential", "exhaustive"):
        routes.append(
            _colmap_route(
                args=args,
                repo_root=repo_root,
                runtime_root=runtime_root,
                run_dir=clip_dir / "run",
                clip=args.clip,
                mode=mode,
                images_dir=images_dir,
                frames=frames,
                frame_hash=frame_hash,
                guard_path=guard_path,
                guard_sha=sha256_file(guard_path),
            )
        )

    record = build_route_record(
        source_id=args.source_id,
        source_path=entry["source_path"],
        source_sha256=entry["source_sha256"],
        source_manifest_sha256=entry["manifest_sha256"],
        extraction_manifest_sha256=sha256_file(extraction_path),
        run_id=args.run_id,
        frames=frames,
        guard=guard,
        routes=routes,
        min_coverage=args.min_coverage,
        created_at_utc=utc_now(),
    )
    record["clip"] = args.clip
    record["source_metadata"] = extraction["metadata"]
    (clip_dir / "route.json").write_text(
        json.dumps(record, indent=2, sort_keys=True), encoding="utf-8"
    )
    return record


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("precheck", help="run the #346 RAM/VRAM gate")

    for name in ("plan", "run"):
        command = subparsers.add_parser(name)
        command.add_argument("--source-id", required=True)
        command.add_argument("--clip", required=True)
        command.add_argument("--run-id", default="2026-12-06-dual-route")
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
        if name == "run":
            _add_run_arguments(command)
    return parser


def _add_run_arguments(command: argparse.ArgumentParser) -> None:
    command.add_argument("--vggt-python", type=Path, required=True)
    command.add_argument("--vggt-root", type=Path, default=REPO_ROOT / "build" / "vggt")
    command.add_argument("--model-path", type=Path, required=True)
    command.add_argument("--colmap-python", type=Path, required=True)
    command.add_argument("--nerfstudio-bin", type=Path, required=True)
    command.add_argument("--max-points", type=int, default=DEFAULT_MAX_POINTS)
    command.add_argument("--depth-chunk", type=int, default=DEFAULT_DEPTH_CHUNK)
    command.add_argument("--max-steps", type=int, default=DEFAULT_TRAIN_STEPS)
    command.add_argument("--min-coverage", type=float, default=DEFAULT_MIN_COVERAGE)


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "precheck":
        report = _memory_gate()
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0 if report.get("ok") else 7
    frames = plan_frames(args.train_indices, args.near_indices, args.far_indices)
    if args.command == "plan":
        payload = {
            "source_id": args.source_id,
            "clip": args.clip,
            "frame_set_sha256": frame_set_sha256(frames),
            "frames": [spec.to_dict() for spec in frames],
        }
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0
    record = run_clip(args)
    print(json.dumps(record["comparison"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
