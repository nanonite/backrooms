#!/usr/bin/env python3
"""Build #375's Blender-cleanup evidence and operator walk package.

Reads the two saved chevron passes (#373's ``fv101``/``fv202``), cleans each one
twice in Blender 5.3.1 through the repository's GDGS Splat Cleanup extension
(crop only, and crop plus voxel-density floater removal), verifies that the
exports are canonical 3DGS PLY, stages them as walkable Godot scenes on the
unchanged collision shell, and renders the same six #373 poses for the library
reference, both original passes and all four cleaned variants.

Nothing here retrains, repairs, edits a frozen file, writes a catalogue entry or
closes an issue. The operator walks the package and decides.

Usage::

    python3 godot_walk/scripts/build_blender_splat_cleanup_walk.py run \
        --evidence-dir godot_walk/evidence/2026-12-09-blender-splat-cleanup \
        --runtime-root /mnt/sharedOs/backrooms-track-a-runtime/blender-splat-cleanup \
        --force

Captures run through `godot_walk/scripts/virtual_display.sh` (private Xvfb);
an explicit `--display` is accepted only for a private display >= :90.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import blender_splat_stage as stage
import blender_splat_verify as splat_verify
import parity_capture as capture
import parity_package as package

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_EVIDENCE = REPO_ROOT / "godot_walk/evidence/2026-12-08-splat-parity-walk"
BLENDER = "/snap/bin/blender"
CLEAN_RUNNER = "scripts/splat_pipeline/blender_splat_cleanup_run.py"
LIBRARY_SCENE = (
    "res://source_library/sources/video-61b91dbeb9026dc7/rooms/"
    "chevron-cross-corridor-v2-north-south-socket/room.tscn"
)
FOV_DEG = 75.0
PRIMARY = (960, 540)
INTENDED_PLAY = (1920, 1080)
ROUTES = {
    "fv101": "splat_route_chevron_cross_corridor_z_vggt_freeview_seed101",
    "fv202": "splat_route_chevron_cross_corridor_z_vggt_freeview_seed202",
}
VARIANTS = {
    "crop": {
        "drop_floaters": False,
        "description": "bounded crop + extent limit (the pipeline's existing cleanup)",
    },
    "floater": {
        "drop_floaters": True,
        "description": "crop + extent + 0.20 m voxel floater removal (>= 3 splats)",
    },
}
CLEAN_SETTINGS = {
    "margin_m": 0.5,
    "max_extent_m": 0.30,
    "min_opacity": 0.0,
    "floater_cell_m": 0.20,
    "floater_min_splats": 3,
}
HIGH_RESOLUTION_LABELS = ("library", "fv101", "fv101_crop", "fv101_floater")


class BuildError(RuntimeError):
    """The evidence set could not be assembled."""


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n")


def _load_json(path: Path) -> dict:
    return json.loads(Path(path).read_text())


def clean_variant(
    *,
    route: str,
    variant: str,
    source_ply: Path,
    manifest: Path,
    runtime_root: Path,
    log_dir: Path,
) -> tuple[Path, dict]:
    """Run the Blender extension on one route and return the report."""
    settings = VARIANTS[variant]
    output = runtime_root / "work" / f"{route}_{variant}.ply"
    report = runtime_root / "work" / f"{route}_{variant}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        BLENDER,
        "--background",
        "--python",
        str(REPO_ROOT / CLEAN_RUNNER),
        "--",
        "--input",
        str(source_ply),
        "--manifest",
        str(manifest),
        "--output",
        str(output),
        "--report",
        str(report),
        "--margin-m",
        str(CLEAN_SETTINGS["margin_m"]),
        "--max-extent-m",
        str(CLEAN_SETTINGS["max_extent_m"]),
        "--floater-cell-m",
        str(CLEAN_SETTINGS["floater_cell_m"]),
        "--floater-min-splats",
        str(CLEAN_SETTINGS["floater_min_splats"]),
    ]
    command.append("--drop-floaters" if settings["drop_floaters"] else "--no-drop-floaters")
    log_dir.mkdir(parents=True, exist_ok=True)
    completed = subprocess.run(
        command, cwd=REPO_ROOT, capture_output=True, text=True, timeout=1800, check=False
    )
    (log_dir / f"{route}_{variant}_blender.log").write_text(completed.stdout + completed.stderr)
    if completed.returncode != 0 or not report.is_file():
        raise BuildError(
            f"{route}/{variant}: Blender cleanup failed ({completed.returncode}); see the log"
        )
    return output, _load_json(report)


def prepare_poses(evidence_dir: Path, staged: dict[str, dict]) -> dict:
    """Write the pose documents, reusing #373's matched poses verbatim."""
    source = _load_json(SOURCE_EVIDENCE / "poses.json")
    library = source["library"]
    library["scene"] = LIBRARY_SCENE
    document = {
        "schema": "blender_splat_cleanup_poses_v1",
        "fov_deg": FOV_DEG,
        "eye_height_m": source["eye_height_m"],
        "source_poses": str(SOURCE_EVIDENCE / "poses.json"),
        "resolutions": {"primary": list(PRIMARY), "intended_play": list(INTENDED_PLAY)},
        "library": library,
        "routes": {},
        "notes": (
            "Poses are the #373 matched set unchanged: the cleaned PLY keeps the "
            "source raw frame, so the same world poses apply. Eye height is 1.10 m "
            "above each scene's own floor."
        ),
    }
    for key, scene in staged.items():
        route = key.split("_")[0]
        if route not in ROUTES:
            continue
        document["routes"][key] = {
            "scene": scene["scene"],
            "variant": key.split("_")[-1],
            "poses": source["routes"][route]["poses"],
        }
    for route, scene_name in ROUTES.items():
        document["routes"][route] = {
            "scene": f"res://assets/{scene_name}/{scene_name}.tscn",
            "variant": "original",
            "poses": source["routes"][route]["poses"],
        }
    _write_json(evidence_dir / "poses.json", document)
    return document


def _pose_file(evidence_dir: Path, label: str, poses: list[dict], width: int, height: int) -> Path:
    path = evidence_dir / "package" / "poses" / f"{label}.json"
    _write_json(
        path,
        {
            "width": width,
            "height": height,
            "fov": FOV_DEG,
            "eye_height_m": 1.10,
            "poses": poses,
        },
    )
    # Godot's FileAccess needs an absolute path here; a path relative to the
    # repository resolves against the project directory instead.
    return path.resolve()


def build_jobs(evidence_dir: Path, poses: dict) -> list[capture.CaptureJob]:
    jobs: list[capture.CaptureJob] = []
    scenes = {label: entry["scene"] for label, entry in poses["routes"].items()}
    scenes["library"] = LIBRARY_SCENE
    pose_sets = {label: entry["poses"] for label, entry in poses["routes"].items()}
    pose_sets["library"] = poses["library"]["poses"]
    for label, scene in scenes.items():
        camera = "player" if label == "library" else "free"
        for width, height, bucket in (
            (PRIMARY[0], PRIMARY[1], "960"),
            (INTENDED_PLAY[0], INTENDED_PLAY[1], "1080"),
        ):
            if bucket == "1080" and label not in HIGH_RESOLUTION_LABELS:
                continue
            job_label = f"{label}_{bucket}"
            jobs.append(
                capture.CaptureJob(
                    label=job_label,
                    scene=scene,
                    poses_path=_pose_file(
                        evidence_dir, job_label, pose_sets[label], width, height
                    ),
                    out_dir=evidence_dir / "renders" / bucket / label,
                    camera=camera,
                    width=width,
                    height=height,
                )
            )
    return jobs


def run_captures(
    jobs: list[capture.CaptureJob],
    evidence_dir: Path,
    runtime_root: Path,
    display: str | None,
) -> dict[str, dict]:
    manifests: dict[str, dict] = {}
    for job in jobs:
        print(f"capture {job.label} -> {job.out_dir}", flush=True)
        manifest = capture.run_capture(job, display=display, log_dir=runtime_root / "logs")
        manifests[job.label] = {
            "label": job.label,
            "scene": job.scene,
            "camera": job.camera,
            "out_dir": str(job.out_dir),
            "manifest": package.record(job.out_dir / "capture_manifest.json"),
            "captures": manifest["captures"],
            "resolution": manifest["resolution"],
        }
    return manifests


def analyse(evidence_dir: Path, manifests: dict[str, dict]) -> dict:
    labels = [
        (label, Path(entry["manifest"]["path"])) for label, entry in manifests.items()
    ]
    analysis = capture.analyse_labels(labels)
    _write_json(evidence_dir / "renders" / "analysis.json", analysis)
    return analysis


def build_package(
    *,
    evidence_dir: Path,
    poses: dict,
    staged: dict[str, dict],
    receipts: dict[str, dict],
    verification: dict[str, dict],
    analysis: dict,
    runtime_root: Path,
) -> dict:
    scenes = {}
    for label, entry in poses["routes"].items():
        variant = entry["variant"]
        if variant == "original":
            route = label
            scene_name = ROUTES[route]
            assets = _load_json(REPO_ROOT / "godot_walk/assets" / scene_name / "scene_manifest.json")
            scenes[label] = {
                "scene": entry["scene"],
                "variant": variant,
                "splat_sha256": assets["assets"]["splat"]["sha256"],
                "splat_count": assets["assets"]["splat"]["splat_count"],
                "collision_sha256": assets["assets"]["collision"]["sha256"],
                "splat_node_translation_m": [0.0, 0.0, 0.0],
            }
            continue
        record = staged[label]
        manifest = _load_json(Path(record["scene_manifest"]))
        scenes[label] = {
            "scene": entry["scene"],
            "variant": variant,
            "splat_sha256": manifest["assets"]["splat"]["sha256"],
            "splat_count": manifest["cleaned_splat_count"],
            "collision_sha256": manifest["assets"]["collision"]["sha256"],
            "splat_node_translation_m": manifest["splat_node_translation_m"],
            "verification": receipts[label]["verification"]["passed"],
            "world_aabb": receipts[label]["aabb"]["world_aabb"],
            "ply_verification": verification[
                f"{label.split('_')[0]}_{variant}"
            ]["roundtrip"]["passed"],
        }
    scenes["library"] = {
        "scene": LIBRARY_SCENE,
        "variant": "reference",
        "splat_sha256": None,
        "splat_count": None,
        "collision_sha256": None,
        "splat_node_translation_m": [0.0, 0.0, 0.0],
    }
    launch = {}
    for label, entry in scenes.items():
        launch[label] = {
            "command": (
                f"godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 \\\n  {entry['scene']}"
            ),
        }
    package_record = {
        "schema": "blender_splat_cleanup_walk_package_v1",
        "version": "1.0.0",
        "created": "2026-12-09",
        "issue": 375,
        "source_pass": "2026-12-08-splat-parity-walk (#373)",
        "blender": "5.3.1 (/snap/bin/blender)",
        "normalisation": (
            "All splat scenes use the #373 world poses unchanged and the source "
            "collision shell byte for byte. Each cleaned scene's splat node carries "
            "M*(kept centroid - source centroid) so GDGS re-centring does not move "
            "the room."
        ),
        "controls": (
            "W A S D move (4.0 m/s), mouse look, Esc releases the mouse, click recaptures. "
            "No in-scene reset: quit and relaunch to respawn."
        ),
        "scenes": scenes,
        "launch": launch,
        "renders": {
            "analysis": package.record(evidence_dir / "renders" / "analysis.json"),
            "index": package.record(evidence_dir / "renders" / "index.json"),
            "primary": list(PRIMARY),
            "intended_play": list(INTENDED_PLAY),
        },
        "operator_decision": {
            "status": "pending",
            "write_here": {
                "keep": None,
                "reason": "",
                "notes": "",
            },
        },
        "runtime_root": str(runtime_root),
        "checks": {
            label: receipts[label]["verification"]["checks"] for label in receipts
        },
    }
    _write_json(evidence_dir / "package" / "walk_package.json", package_record)
    (evidence_dir / "package" / "README.md").write_text(render_package_readme(package_record))
    hashes = {}
    for path in sorted(evidence_dir.rglob("*")):
        if path.is_file() and path.suffix not in (".png",):
            hashes[str(path.relative_to(evidence_dir))] = stage.sha256(path)
    _write_json(evidence_dir / "package" / "hashes.json", {"algorithm": "sha256", "files": hashes})
    return package_record


def render_package_readme(record: dict) -> str:
    lines = [
        "# Operator walk package — #375 Blender splat cleanup",
        "",
        "Walk each scene and compare the cleaned pass with the original and the",
        "library room. The poses and the eye height are the #373 matched set.",
        "",
        "Controls: **W A S D**, **mouse** look, **Esc** releases the mouse, click",
        "recaptures. There is no reset key; quit and relaunch to respawn.",
        "",
        "## Launch",
        "",
        "```bash",
    ]
    for label, entry in record["launch"].items():
        lines.append(f"# {label} ({record['scenes'][label]['variant']})")
        lines.append(entry["command"])
        lines.append("")
    lines += [
        "```",
        "",
        "## Scene identity",
        "",
        "| Label | Variant | Splats | Splat SHA-256 | Node translation (m) |",
        "|---|---|---:|---|---|",
    ]
    for label, scene in record["scenes"].items():
        count = scene["splat_count"] if scene["splat_count"] is not None else "—"
        digest = (scene["splat_sha256"] or "—")[:16]
        translation = ", ".join("%.3f" % value for value in scene["splat_node_translation_m"])
        lines.append(f"| `{label}` | {scene['variant']} | {count} | `{digest}` | {translation} |")
    lines += [
        "",
        "## Decision",
        "",
        "Write the decision into `walk_package.json` under",
        "`operator_decision.write_here` after walking. Nothing here decides for you.",
        "",
    ]
    return "\n".join(lines)


def run(args: argparse.Namespace) -> dict:
    evidence_dir = Path(args.evidence_dir)
    runtime_root = Path(args.runtime_root)
    if args.force and evidence_dir.exists():
        shutil.rmtree(evidence_dir)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    runtime_root.mkdir(parents=True, exist_ok=True)
    log_dir = runtime_root / "logs"

    staged: dict[str, dict] = {}
    verification: dict[str, dict] = {}
    receipts: dict[str, dict] = {}
    for route, scene_name in ROUTES.items():
        source_dir = REPO_ROOT / "godot_walk/assets" / scene_name
        for variant in VARIANTS:
            key = f"{route}_{variant}"
            output, report = clean_variant(
                route=route,
                variant=variant,
                source_ply=source_dir / "scene.ply",
                manifest=source_dir / "alignment_manifest.json",
                runtime_root=runtime_root,
                log_dir=log_dir,
            )
            verification[key] = splat_verify.verify(source_dir / "scene.ply", output)
            _write_json(evidence_dir / "verification" / f"{key}.json", verification[key])
            staged[key] = stage.write_scene(
                source_scene=scene_name,
                variant=variant,
                cleaned_ply=output,
                report=report,
            )
            _write_json(evidence_dir / "staged" / f"{key}.json", staged[key])
            if not args.no_godot:
                receipts[key] = stage.import_and_verify(
                    staged=staged[key],
                    receipts_dir=evidence_dir / "receipts",
                    logs_dir=log_dir,
                )
                _write_json(evidence_dir / "receipts" / f"{key}.json", receipts[key])
                print(
                    f"staged {key}: {staged[key]['splat_sha256'][:16]} "
                    f"{verification[key]['roundtrip']['exported_count']} splats "
                    f"verify={'PASS' if receipts[key]['verification']['passed'] else 'FAIL'}",
                    flush=True,
                )

    poses = prepare_poses(evidence_dir, staged)
    if args.no_godot or args.no_captures:
        return {"staged": staged, "poses": poses}

    jobs = build_jobs(evidence_dir, poses)
    manifests = run_captures(jobs, evidence_dir, runtime_root, args.display)
    _write_json(evidence_dir / "renders" / "index.json", {"jobs": manifests})
    analysis = analyse(evidence_dir, manifests)
    record = build_package(
        evidence_dir=evidence_dir,
        poses=poses,
        staged=staged,
        receipts=receipts,
        verification=verification,
        analysis=analysis,
        runtime_root=runtime_root,
    )
    print(f"package: {len(record['scenes'])} scenes, {len(jobs)} capture jobs")
    return record


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["run", "captures"])
    parser.add_argument("--evidence-dir", required=True)
    parser.add_argument("--runtime-root", required=True)
    parser.add_argument(
        "--display",
        default=None,
        help="optional private display >= :90; default uses virtual_display.sh",
    )
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--no-godot", action="store_true", help="stop after the Blender export")
    parser.add_argument("--no-captures", action="store_true", help="stage and verify, skip renders")
    parser.add_argument(
        "--labels",
        default="",
        help="captures command: comma-separated label prefixes to render (default: all)",
    )
    parser.add_argument(
        "--finish",
        action="store_true",
        help="captures command: write analysis and the package after rendering",
    )
    parser.add_argument(
        "--finish-only",
        action="store_true",
        help="captures command: skip rendering and only rebuild analysis and the package",
    )
    return parser.parse_args(argv)


def load_evidence_maps(evidence_dir: Path) -> tuple[dict, dict, dict]:
    def load_map(name: str) -> dict:
        return {
            path.stem: json.loads(path.read_text())
            for path in sorted((evidence_dir / name).glob("*.json"))
            if not path.stem.startswith("splat_route_")
        }

    return load_map("staged"), load_map("verification"), load_map("receipts")


def capture_tail(args: argparse.Namespace) -> dict:
    """Render the remaining jobs against an evidence directory built by ``run``."""
    evidence_dir = Path(args.evidence_dir)
    runtime_root = Path(args.runtime_root)
    poses = _load_json(evidence_dir / "poses.json")
    prefixes = tuple(part for part in args.labels.split(",") if part)
    if args.finish_only:
        index = _load_json(evidence_dir / "renders" / "index.json")
        analysis = analyse(evidence_dir, index["jobs"])
        staged, verification, receipts = load_evidence_maps(evidence_dir)
        return build_package(
            evidence_dir=evidence_dir,
            poses=poses,
            staged=staged,
            receipts=receipts,
            verification=verification,
            analysis=analysis,
            runtime_root=runtime_root,
        )
    jobs = [
        job
        for job in build_jobs(evidence_dir, poses)
        if not prefixes or job.label.rsplit("_", 1)[0] in prefixes
    ]
    if not jobs:
        raise BuildError("no capture jobs match %r" % (prefixes,))
    index_path = evidence_dir / "renders" / "index.json"
    existing = _load_json(index_path) if index_path.is_file() else {"jobs": {}}
    manifests = run_captures(jobs, evidence_dir, runtime_root, args.display)
    existing["jobs"].update(manifests)
    _write_json(index_path, existing)
    if not args.finish:
        return manifests
    analysis = analyse(evidence_dir, existing["jobs"])
    staged, verification, receipts = load_evidence_maps(evidence_dir)
    record = build_package(
        evidence_dir=evidence_dir,
        poses=poses,
        staged=staged,
        receipts=receipts,
        verification=verification,
        analysis=analysis,
        runtime_root=runtime_root,
    )
    print(f"package: {len(record['scenes'])} scenes")
    return record


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.command == "captures":
        capture_tail(args)
    else:
        run(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
