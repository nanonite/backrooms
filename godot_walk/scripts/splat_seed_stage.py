#!/usr/bin/env python3
"""Training-seed variance stage for #371.

#355 recorded a route-dependent traversal outcome on one cross-corridor source:
plain VGGT stopped 5.80 m into the as-built walk while FreeView passed, even
though FreeView's filter rejected 0 of 20 frames.  This stage asks whether that
outcome is a property of the route or of Splatfacto's training run.

It does not reconstruct anything.  It reuses the #355 routes' retained frame
set and sparse model exactly, and retrains the same 5 000-step Splatfacto budget
with several explicit seeds for each route label.  Because the two #355 labels
consumed byte-identical training inputs (see ``retained_sets``), any difference
between them at the same seed is training noise, not a filtering effect.

Each seed writes one #351-style ``route.json`` so #352's carry chain, #358's
shell author and the traversal battery consume it unchanged.

Runtime artifacts stay under ``--runtime-root``; nothing here writes the room
catalog, a library room, a frozen file or a ``layout_eligible`` flag.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
SPLAT_PIPELINE = REPO_ROOT / "scripts" / "splat_pipeline"
for extra_path in (SCRIPT_DIR, SPLAT_PIPELINE):
    if str(extra_path) not in sys.path:
        sys.path.insert(0, str(extra_path))

from splat_route_execution import RouteExecutionError, sha256_file, utc_now
from splat_route_scoring import (
    DEFAULT_MIN_COVERAGE,
    FrameSpec,
    build_route_record,
    score_montages,
    summarize_views,
)
from splat_route_training import evaluate_scene, stage_scene, train_scene

DEFAULT_SEEDS = (42, 101, 202, 303, 404)
DEFAULT_TRAIN_STEPS = 5000
SPARSE_FILES = ("cameras.bin", "images.bin", "points3D.bin")
FILTER_REPORTS = {
    "vggt": None,
    "vggt_freeview": "vggt_freeview_report.json",
}


class SeedStageError(RuntimeError):
    """The seed stage cannot build an honest comparison."""


def parse_seeds(text: str) -> list[int]:
    """Parse a comma/space separated seed list, rejecting repeats and negatives."""
    values = [part for part in text.replace(",", " ").split() if part]
    try:
        seeds = [int(part) for part in values]
    except ValueError as error:
        raise argparse.ArgumentTypeError(f"not a seed list: {text}") from error
    if not seeds:
        raise argparse.ArgumentTypeError("the seed list is empty")
    if any(seed < 0 for seed in seeds):
        raise argparse.ArgumentTypeError("seeds must be non-negative integers")
    if len(set(seeds)) != len(seeds):
        raise argparse.ArgumentTypeError(f"duplicate seeds in {text}")
    return seeds


def parse_routes(text: str) -> list[str]:
    """Parse the route labels this run should retrain."""
    routes = [part for part in text.replace(",", " ").split() if part]
    unknown = sorted(set(routes) - set(FILTER_REPORTS))
    if not routes:
        raise argparse.ArgumentTypeError("the route list is empty")
    if unknown:
        raise argparse.ArgumentTypeError(
            f"unknown route label(s): {', '.join(unknown)}; known: "
            f"{', '.join(sorted(FILTER_REPORTS))}"
        )
    return routes


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}


def _hash_tree(directory: Path) -> dict[str, str]:
    """Hash only the image files; the extraction manifest is not training input."""
    return {
        path.name: sha256_file(path)
        for path in sorted(directory.iterdir())
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    }


def retained_sets(
    record: dict[str, Any], clip_dir: Path, source_base: Path
) -> dict[str, Any]:
    """Prove the two route labels trained the same frames and the same model.

    The #355 record names the sparse model each route used.  This reads the
    FreeView filter report and compares the actual file hashes of the staged
    frames and the model, so "the filters were a no-op" is measured rather than
    repeated from the earlier report.
    """
    run_dir = clip_dir / "run"
    frame_names = sorted(
        frame["filename"] for frame in record.get("frame_set", {}).get("frames", [])
    )
    labels: dict[str, Any] = {}
    for route in record.get("routes", []):
        label = route.get("route")
        if label not in FILTER_REPORTS:
            continue
        images_dir = clip_dir / "images"
        if label == "vggt_freeview":
            images_dir = clip_dir / "images_vggt_freeview"
        sparse_model = _resolve(source_base, route.get("sparse_model", ""))
        report_path = None
        if FILTER_REPORTS[label] is not None:
            report_path = run_dir / "filter" / FILTER_REPORTS[label]
        labels[label] = {
            "images_dir": str(images_dir),
            "images_sha256": _hash_tree(images_dir) if images_dir.is_dir() else {},
            "sparse_model": str(sparse_model),
            "sparse_sha256": {
                name: sha256_file(sparse_model / name)
                for name in SPARSE_FILES
                if (sparse_model / name).is_file()
            },
            "rejected_frames": _rejected(report_path),
            "filter_report": str(report_path) if report_path else None,
        }
    if not labels:
        raise SeedStageError("the source record has no vggt route to retrain")
    if "vggt" not in labels:
        raise SeedStageError("the source record has no plain VGGT route to compare")
    identical = _identical(labels)
    for label in labels:
        labels[label]["input_matches_plain_vggt"] = identical
    return {
        "frame_names": frame_names,
        "frame_count": len(frame_names),
        "labels": labels,
        "identical_retained_set": identical,
        "sparse_models_identical": identical,
    }


def _rejected(report_path: Path | None) -> list[str]:
    if report_path is None or not report_path.is_file():
        return []
    payload = json.loads(report_path.read_text())
    return sorted(payload.get("rejected_frame_ids", []))


def _identical(labels: dict[str, Any]) -> bool:
    reference = labels.get("vggt")
    if reference is None:
        return False
    if len(labels) < 2:
        return True
    return all(
        other["images_sha256"] == reference["images_sha256"]
        and other["sparse_sha256"] == reference["sparse_sha256"]
        for other in labels.values()
    )


def _resolve(source_base: Path, relative: str) -> Path:
    path = Path(relative)
    return path if path.is_absolute() else (source_base / path).resolve()


def seed_scene_directory(clip: str, route: str, seed: int) -> str:
    """Directory (and scene-suffix) name for one retrained seed."""
    return f"{clip}_{route}_seed{seed}"


def retained_summary(retained: dict[str, Any]) -> dict[str, Any]:
    """Compact evidence stored in every seed record; the full tree is beside it."""
    return {
        "frame_count": retained["frame_count"],
        "frame_names": retained["frame_names"],
        "identical_retained_set": retained["identical_retained_set"],
        "sparse_models_identical": retained["sparse_models_identical"],
        "labels": {
            label: {
                "rejected_frames": evidence.get("rejected_frames", []),
                "input_matches_plain_vggt": evidence.get(
                    "input_matches_plain_vggt", False
                ),
                "images_sha256": evidence.get("images_sha256", {}),
                "sparse_sha256": evidence.get("sparse_sha256", {}),
            }
            for label, evidence in retained.get("labels", {}).items()
        },
    }


def run_seed(
    *,
    repo_root: Path,
    runtime_root: Path,
    manifest_dir: Path,
    clip: str,
    label: str,
    seed: int,
    source: dict[str, Any],
    retained: dict[str, Any],
    steps: int,
    nerfstudio_bin: Path,
    guard_path: Path,
) -> dict[str, Any]:
    """Retrain one (label, seed) pair and write its route record."""
    name = seed_scene_directory(clip, label, seed)
    directory = manifest_dir / name
    if directory.exists():
        raise SeedStageError(f"refusing to reuse {directory}")
    directory.mkdir(parents=True)
    scene_dir = directory / "scene"
    output_dir = directory / "train"
    label_input = retained.get("labels", {}).get(label, {})
    images_dir = Path(label_input.get("images_dir") or source["images_dir"])
    sparse_model = Path(source["sparse_model"])

    try:
        stage_scene(scene_dir, images_dir, sparse_model)
        trained = train_scene(
            repo_root=repo_root,
            scene_dir=scene_dir,
            output_dir=output_dir,
            steps=steps,
            eval_mode="filename",
            nerfstudio_bin=nerfstudio_bin,
            run_dir=directory,
            label=f"{clip}_{label}_seed{seed}",
            seed=seed,
        )
        evaluated = evaluate_scene(
            repo_root=repo_root,
            config=trained["config"],
            eval_json=directory / "eval" / f"{clip}_{label}_seed{seed}.json",
            renders_dir=directory / "renders" / f"{clip}_{label}_seed{seed}",
            nerfstudio_bin=nerfstudio_bin,
            run_dir=directory,
            label=f"{clip}_{label}_seed{seed}",
        )
        views = score_montages(
            directory / "renders" / f"{clip}_{label}_seed{seed}", images_dir
        )
        route_entry = {
            "route": f"{label}_seed{seed}",
            "route_label": label,
            "seed": seed,
            "pose_source": "vggt_dense_depth_head",
            "status": "trained",
            "train": {
                "steps": steps,
                "eval_mode": "filename",
                "seed": seed,
                "seconds": trained["measure"].get("elapsed_seconds"),
                "peak_vram_mib": trained["measure"].get("peak_vram_mib"),
            },
            "gaussian_count": trained["gaussian_count"],
            "scene_ply": _relative(trained["scene_ply"], runtime_root),
            "sparse_model": _relative(sparse_model, runtime_root),
            "dataparser_transforms": _relative(
                trained["dataparser_transforms"], runtime_root
            ),
            "ns_eval": evaluated["results"],
            "eval": summarize_views(views),
        }
    except (RouteExecutionError, OSError, ValueError) as error:
        route_entry = {
            "route": f"{label}_seed{seed}",
            "route_label": label,
            "seed": seed,
            "status": "failed",
            "skip_reason": str(error),
        }

    record = build_route_record(
        source_id=f"render-capture-{clip}",
        source_path=source["source_path"],
        source_sha256=source["source_sha256"],
        source_manifest_sha256=source["source_manifest_sha256"],
        extraction_manifest_sha256=source["extraction_manifest_sha256"],
        run_id=source["run_id"],
        frames=_frames(source),
        guard=json.loads(guard_path.read_text()),
        routes=[route_entry],
        min_coverage=DEFAULT_MIN_COVERAGE,
        created_at_utc=utc_now(),
    )
    record["task"] = "#371"
    record["clip"] = clip
    record["seed"] = seed
    record["route_label"] = label
    record["input_evidence"] = retained_summary(retained)
    record["source_run"] = source["source_run"]
    (directory / "route.json").write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n"
    )
    return record


def _frames(source: dict[str, Any]) -> list[FrameSpec]:
    return [
        FrameSpec(
            source_index=frame["source_index"],
            group=frame["group"],
            order=frame["order"],
        )
        for frame in source["frames"]
    ]


def _relative(path: Path | None, runtime_root: Path) -> str | None:
    if path is None:
        return None
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(runtime_root.resolve()).as_posix()
    except ValueError:
        return str(resolved)


def source_inputs(
    record: dict[str, Any], clip_dir: Path, source_base: Path
) -> dict[str, Any]:
    """Describe the shared #355 input this stage retrains from."""
    plain = next(
        (route for route in record.get("routes", []) if route.get("route") == "vggt"),
        None,
    )
    if plain is None or not plain.get("sparse_model"):
        raise SeedStageError("the source record has no trained plain VGGT route")
    retained = retained_sets(record, clip_dir, source_base)
    if not retained["identical_retained_set"]:
        raise SeedStageError(
            "the route labels did not consume the same retained frames and sparse "
            "model; a seed comparison across them would not be one variable"
        )
    source = dict(record.get("source") or {})
    return {
        "images_dir": str(clip_dir / "images"),
        "sparse_model": str(_resolve(source_base, plain["sparse_model"])),
        "source_path": source.get("source_path", ""),
        "source_sha256": source.get("source_sha256", ""),
        "source_manifest_sha256": source.get("source_manifest_sha256", ""),
        "extraction_manifest_sha256": source.get("extraction_manifest_sha256", ""),
        "run_id": record.get("run_id", ""),
        "source_run": str(clip_dir),
        "frames": record.get("frame_set", {}).get("frames", []),
    }


def _memory_gate() -> dict[str, Any]:
    from run_freeview_vggt_pilot import memory_report

    report = memory_report()
    report["checked_at_utc"] = utc_now()
    return report


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("precheck", help="run the #346 RAM/VRAM gate")
    run = sub.add_parser("run", help="retrain every (label, seed) pair")
    run.add_argument(
        "--source-route",
        type=Path,
        required=True,
        help="the #355 clip route.json the retained set is read from",
    )
    run.add_argument("--run-id", default="2026-12-07-shell-seed-variance")
    run.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    run.add_argument("--runtime-root", type=Path, required=True)
    run.add_argument("--seeds", type=parse_seeds, default=list(DEFAULT_SEEDS))
    run.add_argument(
        "--routes", type=parse_routes, default=["vggt", "vggt_freeview"]
    )
    run.add_argument("--steps", type=int, default=DEFAULT_TRAIN_STEPS)
    run.add_argument("--nerfstudio-bin", type=Path, required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "precheck":
        report = _memory_gate()
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0 if report.get("ok") else 7
    repo_root = Path(args.repo_root).resolve()
    runtime_root = Path(args.runtime_root).resolve()
    source_route = args.source_route.resolve()
    clip_dir = source_route.parent
    source_base = clip_dir.parent.parent
    record = json.loads(source_route.read_text())
    source = source_inputs(record, clip_dir, source_base)
    clip = record["clip"]
    retained = retained_sets(record, clip_dir, source_base)
    guard = _memory_gate()
    if not guard.get("ok"):
        print(
            "memory gate failed: need >=32 GiB RAM incl. reclaimable ARC and "
            ">=8 GiB free VRAM",
            file=sys.stderr,
        )
        return 7
    manifest_dir = runtime_root / args.run_id
    manifest_dir.mkdir(parents=True, exist_ok=True)
    guard_path = manifest_dir / "guard.json"
    guard_path.write_text(json.dumps(guard, indent=2, sort_keys=True) + "\n")
    input_evidence_path = manifest_dir / "input_evidence.json"
    input_evidence_path.write_text(
        json.dumps(retained, indent=2, sort_keys=True) + "\n"
    )
    (manifest_dir / "run_config.json").write_text(
        json.dumps(
            {
                "task": "#371",
                "run_id": args.run_id,
                "source_route": str(source_route),
                "clip": record["clip"],
                "seeds": list(args.seeds),
                "routes": list(args.routes),
                "steps": args.steps,
                "nerfstudio_bin": str(args.nerfstudio_bin),
                "created_at_utc": utc_now(),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
    failures = 0
    for label in args.routes:
        for seed in args.seeds:
            print(f"== {clip} {label} seed {seed}", flush=True)
            try:
                result = run_seed(
                    repo_root=repo_root,
                    runtime_root=runtime_root,
                    manifest_dir=manifest_dir,
                    clip=clip,
                    label=label,
                    seed=seed,
                    source=source,
                    retained=retained,
                    steps=args.steps,
                    nerfstudio_bin=args.nerfstudio_bin,
                    guard_path=guard_path,
                )
            except (SeedStageError, RouteExecutionError, OSError, ValueError) as error:
                print(f"ERROR {label} seed {seed}: {error}", file=sys.stderr)
                failures += 1
                continue
            entry = result["routes"][0]
            if entry.get("status") == "trained":
                print(
                    "   {:.4f} dB / {:.4f} SSIM, {} gaussians".format(
                        entry["eval"]["aggregate"]["psnr"],
                        entry["eval"]["aggregate"]["ssim"],
                        entry["gaussian_count"],
                    ),
                    flush=True,
                )
            else:
                print(f"   failed: {entry.get('skip_reason')}", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
