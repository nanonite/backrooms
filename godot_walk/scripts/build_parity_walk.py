#!/usr/bin/env python3
"""Build #373's matched A/B captures and versioned operator walk package.

Step 1 only. This reads the two saved passes (#372's ``fv101`` and ``fv202``),
maps the five room poses into each pass's own world, renders the library room
and both passes at 960x540 (and at the intended 1920x1080 play resolution),
renders the same poses with an x-ray collision-shell overlay, re-runs the load
and traversal receipts, and writes the package manifest. It does not repair,
retrain, build a hybrid, clean a splat, touch #369, or edit a frozen file.

Usage::

    python3 godot_walk/scripts/build_parity_walk.py run \
        --evidence-dir godot_walk/evidence/2026-12-08-splat-parity-walk \
        --runtime-root /mnt/sharedOs/backrooms-track-a-runtime/splat-parity-walk

Captures run through `godot_walk/scripts/virtual_display.sh` (private Xvfb);
an explicit `--display` is accepted only for a private display >= :90.
"""

from __future__ import annotations

import argparse
import datetime
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import parity_capture as capture
import parity_package as package
import parity_poses as poses

REPO_ROOT = Path(__file__).resolve().parents[2]
ROUTE_EVIDENCE = REPO_ROOT / "godot_walk/evidence/2026-12-08-shell-plan-surface/routes"
ASSETS = REPO_ROOT / "godot_walk/assets"
LIBRARY_SCENE = (
    "res://source_library/sources/video-61b91dbeb9026dc7/rooms/"
    "chevron-cross-corridor-v2-north-south-socket/room.tscn"
)
LIBRARY_FLOOR_M = 0.0
FOV_DEG = 75.0
PRIMARY = (960, 540)
INTENDED_PLAY = (1920, 1080)
SAVED_RECEIPTS = (
    "alignment_manifest.json",
    "agreement_notes.json",
    "collision_benchmark.json",
    "collision.shell.json",
    "collision.shell_geometry.json",
    "scene_manifest.json",
    "traversal_manifest.json",
    "verification.json",
)
ROUTES = {
    "fv101": "splat_route_chevron_cross_corridor_z_vggt_freeview_seed101",
    "fv202": "splat_route_chevron_cross_corridor_z_vggt_freeview_seed202",
}
AB_DIFFERENCES = (
    {
        "view": "spawn",
        "library": "continuous floor, ceiling grid, wallpaper and crisp light fittings; north opening visible",
        "fv101": "room shape and lighting recognisable; ceiling lines, wall/floor edges and one floor edge smear",
        "fv202": "same as fv101 with slightly more ceiling smear",
        "difference": "shared edges are view-dependent rather than surfaces",
    },
    {
        "view": "reverse",
        "library": "south doorway and wall, lit and continuous",
        "fv101": "100 % dark background",
        "fv202": "100 % dark background",
        "difference": "no reconstruction behind the first camera; the shell still has a surface there",
    },
    {
        "view": "lateral_wall_approach",
        "library": "wall filling the frame, wallpaper weave and trim visible",
        "fv101": "streaks and floaters, no coherent wall; 3.9 % dark",
        "fv202": "streaks and floaters; 1.8 % dark",
        "difference": "the partition is not reconstructed as a surface",
    },
    {
        "view": "corner",
        "library": "two clean wall planes meeting at the floor",
        "fv101": "dense floaters, purple floater, dark gaps; no corner",
        "fv202": "same, slightly tighter",
        "difference": "corner geometry and view coverage are missing",
    },
    {
        "view": "doorway",
        "library": "clear 2.0 x 2.1 m opening with the next corridor visible through it",
        "fv101": "smeared wall and bright blob; no doorframe or opening",
        "fv202": "same",
        "difference": "the source doorway is not reproduced; the shell's only opening is off-axis",
    },
    {
        "view": "spawn_player",
        "library": "clean spawn view toward the north opening",
        "fv101": "heavy black holes and streaks across the first frame; 6.0 % dark",
        "fv202": "heavy black holes and streaks; 2.8 % dark",
        "difference": "the staged identity yaw faces across the lane, where coverage is weakest",
    },
)


class BuildError(RuntimeError):
    """The evidence set could not be assembled."""


def scene_res(scene_name: str) -> str:
    return f"res://assets/{scene_name}/{scene_name}.tscn"


def shell_res(scene_name: str) -> str:
    return f"res://assets/{scene_name}/collision/{scene_name}.collision.glb"


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n")


def prepare_poses(evidence_dir: Path) -> dict:
    frame_positions = poses.load_source_frame_positions()
    library = poses.library_pose_document()
    library["scene"] = LIBRARY_SCENE
    library["camera_mode"] = "player"
    library["spawn_player"] = {
        "description": "the library room's authored spawn; identical to the matched spawn pose",
    }
    library["poses"].append(
        {
            **library["poses"][0],
            "name": "spawn_player",
            "description": (
                "the library room's own Player at its authored spawn; the room's "
                "identity yaw faces room north, so this view is the matched spawn"
            ),
        }
    )

    routes: dict[str, dict] = {}
    for label, scene_name in ROUTES.items():
        evidence = ROUTE_EVIDENCE / scene_name
        alignment_path = evidence / "alignment_manifest.json"
        if not alignment_path.is_file():
            raise BuildError(f"missing saved alignment manifest: {alignment_path}")
        mapping = poses.fit_route(alignment_path, frame_positions)
        traversal = package.load(evidence / "traversal_manifest.json")
        floor_m = float(traversal["spawn"]["floor_surface_m"])
        document = poses.matched_pose_document(mapping, floor_m)
        spawn = traversal["spawn"]
        origin = [float(value) for value in spawn["player_origin_m"]]
        eye = (origin[0], origin[1] + package.HEAD_OFFSET_M, origin[2])
        document["poses"].append(
            {
                "name": "spawn_player",
                "eye": [round(eye[0], 6), round(eye[1], 6), round(eye[2], 6)],
                "look_at": [round(eye[0], 6), round(eye[1], 6), round(eye[2] - poses.LOOK_AHEAD_M, 6)],
                "description": (
                    "the staged Player at its traversal spawn; identity yaw faces "
                    "world -Z across the lane"
                ),
            }
        )
        routes[label] = {
            "scene": scene_res(scene_name),
            "asset_dir": str(ASSETS / scene_name),
            "floor_m": floor_m,
            "camera_mode": "free",
            "mapping": poses.mapping_summary(mapping),
            "source_floor_mapped_m": round(mapping.source_floor_world_m, 6),
            "vertical_scale_note": (
                "the eye is placed 1.10 m above the route's own floor, not by "
                "applying the fitted horizontal scale to room y"
            ),
            "spawn": {
                "marker_m": spawn["marker_m"],
                "player_origin_m": origin,
                "floor_surface_m": floor_m,
                "eye_height_m": round(eye[1], 6),
                "eye_above_floor_m": round(eye[1] - floor_m, 6),
            },
            "poses": document["poses"],
        }

    record = {
        "schema": "parity_walk_poses_v1",
        "fov_deg": FOV_DEG,
        "eye_height_m": poses.EYE_HEIGHT_M,
        "resolutions": {
            "primary": list(PRIMARY),
            "intended_play": list(INTENDED_PLAY),
        },
        "source_capture": package.record(poses.SOURCE_CAPTURE),
        "library": library,
        "routes": routes,
        "notes": (
            "poses 1-5 are the matched set: spawn, reverse look, lateral wall "
            "approach, corner and doorway. spawn_player is each scene's own "
            "staged spawn and is context, not a matched location."
        ),
    }
    _write_json(evidence_dir / "poses.json", record)
    return record


def _job_pose_file(
    evidence_dir: Path,
    label: str,
    pose_document: dict,
    width: int,
    height: int,
) -> Path:
    path = evidence_dir / "package" / "poses" / f"{label}.json"
    _write_json(
        path,
        {
            "width": width,
            "height": height,
            "fov": FOV_DEG,
            "eye_height_m": poses.EYE_HEIGHT_M,
            "poses": pose_document["poses"],
        },
    )
    return path


def build_jobs(evidence_dir: Path, pose_record: dict) -> list[capture.CaptureJob]:
    jobs: list[capture.CaptureJob] = []
    captures_root = evidence_dir / "renders"
    library = pose_record["library"]
    for width, height, bucket in (
        (PRIMARY[0], PRIMARY[1], "960"),
        (INTENDED_PLAY[0], INTENDED_PLAY[1], "1080"),
    ):
        label = f"library_{bucket}"
        jobs.append(
            capture.CaptureJob(
                label=label,
                scene=LIBRARY_SCENE,
                poses_path=_job_pose_file(evidence_dir, label, library, width, height),
                out_dir=captures_root / bucket / "library",
                camera="player",
                width=width,
                height=height,
            )
        )
    for route_label, route in pose_record["routes"].items():
        scene = route["scene"]
        shell = shell_res(Path(scene).stem)
        for width, height, bucket in (
            (PRIMARY[0], PRIMARY[1], "960"),
            (INTENDED_PLAY[0], INTENDED_PLAY[1], "1080"),
        ):
            label = f"{route_label}_{bucket}"
            jobs.append(
                capture.CaptureJob(
                    label=label,
                    scene=scene,
                    poses_path=_job_pose_file(evidence_dir, label, route, width, height),
                    out_dir=captures_root / bucket / route_label,
                    camera="free",
                    width=width,
                    height=height,
                )
            )
            if bucket == "960":
                for suffix, hide in (("shell", False), ("shellonly", True)):
                    label = f"{route_label}_{bucket}_{suffix}"
                    jobs.append(
                        capture.CaptureJob(
                            label=label,
                            scene=scene,
                            poses_path=_job_pose_file(
                                evidence_dir, label, route, width, height
                            ),
                            out_dir=captures_root / bucket / f"{route_label}_{suffix}",
                            camera="free",
                            width=width,
                            height=height,
                            shell_glb=shell,
                            hide_splat=hide,
                        )
                    )
    return jobs


def run_jobs(
    jobs: list[capture.CaptureJob],
    evidence_dir: Path,
    runtime_root: Path,
    display: str | None,
) -> dict[str, dict]:
    manifests: dict[str, dict] = {}
    for job in jobs:
        print(f"capture {job.label} -> {job.out_dir}", flush=True)
        manifest = capture.run_capture(
            job,
            display=display,
            log_dir=runtime_root / "logs",
        )
        manifests[job.label] = {
            "label": job.label,
            "scene": job.scene,
            "camera": job.camera,
            "shell_glb": job.shell_glb,
            "hide_splat": job.hide_splat,
            "out_dir": str(job.out_dir),
            "manifest": package.record(job.out_dir / "capture_manifest.json"),
            "captures": manifest["captures"],
            "resolution": manifest["resolution"],
        }
    _write_json(evidence_dir / "renders" / "index.json", {"jobs": manifests})
    return manifests


def analyse(evidence_dir: Path, manifests: dict[str, dict]) -> dict:
    labels = [
        (label, Path(entry["manifest"]["path"]))
        for label, entry in manifests.items()
    ]
    analysis = capture.analyse_labels(labels)
    _write_json(evidence_dir / "renders" / "analysis.json", analysis)
    return analysis


def _run_godot(arguments: list[str], log_path: Path) -> int:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    completed = subprocess.run(
        ["godot4", *arguments],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=1800,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr)
    return completed.returncode


def rerun_receipts(
    evidence_dir: Path,
    route_label: str,
    scene_name: str,
    runtime_root: Path,
) -> dict:
    receipts = evidence_dir / "package" / "receipts" / route_label
    saved = receipts / "saved"
    saved.mkdir(parents=True, exist_ok=True)
    source = ROUTE_EVIDENCE / scene_name
    for name in SAVED_RECEIPTS:
        if (source / name).is_file():
            shutil.copy2(source / name, saved / name)
    log_dir = runtime_root / "logs"

    scene = scene_res(scene_name)
    load_path = receipts / "rerun_godot_load.json"
    load_code = _run_godot(
        [
            "--headless",
            "--path",
            str(REPO_ROOT / "godot_walk"),
            "--script",
            "res://scripts/verify_staged_scene.gd",
            "--",
            f"--scene={scene}",
            f"--manifest=res://assets/{scene_name}/alignment_manifest.json",
            f"--out={load_path.resolve()}",
        ],
        log_dir / f"{route_label}_rerun_load.log",
    )
    traversal_log = receipts / "rerun_traversal_run.log"
    traversal_code = _run_godot(
        [
            "--headless",
            "--path",
            str(REPO_ROOT / "godot_walk"),
            "--script",
            "res://scripts/verify_traversal.gd",
            "--",
            f"--scene={scene}",
            f"--plan=res://assets/{scene_name}/traversal_manifest.json",
            f"--log={traversal_log.resolve()}",
        ],
        log_dir / f"{route_label}_rerun_traversal.log",
    )
    if load_code != 0 or traversal_code != 0:
        raise BuildError(
            f"{route_label}: re-run receipt failed (load {load_code}, traversal {traversal_code})"
        )
    facts = package.traversal_facts(traversal_log.read_text())
    if not facts["passed"]:
        raise BuildError(f"{route_label}: re-run traversal log does not report a pass")
    saved_log = source / "traversal_run.log"
    saved_text = saved_log.read_text() if saved_log.is_file() else ""
    rerun_text = traversal_log.read_text()
    saved_section = package.as_built_section(saved_text)
    rerun_section = package.as_built_section(rerun_text)
    record = {
        "route": route_label,
        "saved_log_matches_rerun": bool(saved_text) and saved_text == rerun_text,
        "saved_as_built_matches_rerun": bool(saved_section) and saved_section == rerun_section,
        "saved_log_sha256": package.sha256_file(saved_log) if saved_log.is_file() else "",
        "rerun_log_sha256": package.sha256_file(traversal_log),
        "as_built_sha256_saved": (
            package.canonical_sha256({"as_built": saved_section}) if saved_section else ""
        ),
        "as_built_sha256_rerun": package.canonical_sha256({"as_built": rerun_section}),
        "note": (
            "the as-built block is the acceptance evidence; a differing full log is a "
            "floating-point line inside a negative control, not a failed walk"
        ),
        "receipts": facts,
    }
    _write_json(receipts / "probes.json", record)
    return record


def write_readme(package_dir: Path, document: dict) -> None:
    lines = [
        "# Operator walk package — #373 step 1",
        "",
        f"Package version **{document['package_version']}**.",
        "Review state: **operator decision pending**.",
        "",
        "This package compares the saved splat passes `fv101` and `fv202` with the",
        "library room that supplied the synthetic footage. It is a review hand-off,",
        "not an admission record: no catalog entry, no `layout_eligible` change and",
        "no repair was made.",
        "",
        "## Launch",
        "",
        "```bash",
    ]
    for route in document["routes"].values():
        lines.append(
            document["launch"]["command_template"].format(
                scene_res=route["scene"]["res_path"]
            )
        )
    lines += [
        "```",
        "",
        "The staged `godot_walk/assets/splat_route_*` directories are local and",
        "git-ignored. Check `hashes.json` before walking.",
        "",
        "## Controls",
        "",
        f"- Move: {document['controls']['move']} ({document['controls']['walk_speed_mps']} m/s)",
        f"- Look: {document['controls']['look']}",
        f"- Release mouse: {document['controls']['release_mouse']}",
        f"- Reset: {document['controls']['reset']}",
        "",
        "## Eye height and spawn",
        "",
        f"All captures use the production player eye, {document['eye_height_m']:.2f} m above the",
        "supporting floor. Each route's exact spawn and eye are in `walk_package.json`.",
        "",
        "## Review route",
        "",
        document["review_route"],
        "",
        "## Captures",
        "",
        "Matched A/B stills are under `../renders/960/` and `../renders/1080/`;",
        "`../renders/analysis.json` measures black tiles at both resolutions.",
        "",
        "## A-versus-B difference table",
        "",
        "| View | Library room | fv101 | fv202 | Difference |",
        "|---|---|---|---|---|",
    ]
    for row in document.get("differences", []):
        lines.append(
            f"| `{row['view']}` | {row['library']} | {row['fv101']} | "
            f"{row['fv202']} | {row['difference']} |"
        )
    lines += [
        "",
        "## Receipts",
        "",
        "`receipts/<route>/saved/` holds the #372 receipts the pass was accepted on;",
        "`receipts/<route>/rerun_*` holds this package's fresh load and traversal",
        "runs; `receipts/<route>/probes.json` extracts probe stops and skips.",
        "",
    ]
    (package_dir / "README.md").write_text("\n".join(lines))


def collect_hashes(evidence_dir: Path, package_dir: Path) -> dict:
    paths = [evidence_dir / "poses.json", evidence_dir / "renders" / "index.json",
             evidence_dir / "renders" / "analysis.json"]
    paths += [path for path in package_dir.rglob("*") if path.is_file() and path.name != "hashes.json"]
    paths += [path for path in (evidence_dir / "renders").rglob("*.json")]
    for manifest in (evidence_dir / "renders").rglob("capture_manifest.json"):
        data = json.loads(manifest.read_text())
        paths += [Path(entry["path"]) for entry in data.get("captures", [])]
    document = package.hashes_document(paths)
    _write_json(package_dir / "hashes.json", document)
    return document


def build(args: argparse.Namespace) -> dict:
    evidence_dir = Path(args.evidence_dir).resolve()
    runtime_root = Path(args.runtime_root).resolve()
    runtime_root.mkdir(parents=True, exist_ok=True)
    package_dir = evidence_dir / "package"
    if evidence_dir.exists() and any(evidence_dir.iterdir()) and not args.force:
        raise BuildError(f"{evidence_dir} is not empty; pass --force to rebuild")
    if not args.skip_captures and (evidence_dir / "renders").exists():
        shutil.rmtree(evidence_dir / "renders")
    if package_dir.exists():
        shutil.rmtree(package_dir)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    package_dir.mkdir(parents=True, exist_ok=True)

    pose_record = prepare_poses(evidence_dir)
    jobs = build_jobs(evidence_dir, pose_record)
    if args.skip_captures:
        index_path = evidence_dir / "renders" / "index.json"
        if not index_path.is_file():
            raise BuildError(f"--skip-captures needs {index_path}")
        manifests = json.loads(index_path.read_text())["jobs"]
    else:
        manifests = run_jobs(jobs, evidence_dir, runtime_root, args.display)
    analysis = analyse(evidence_dir, manifests)

    route_receipts = {}
    route_packages = {}
    for label, scene_name in ROUTES.items():
        route_receipts[label] = rerun_receipts(evidence_dir, label, scene_name, runtime_root)
        route_capture_manifests = [
            Path(entry["manifest"]["path"])
            for name, entry in manifests.items()
            if name.startswith(f"{label}_")
        ]
        route_packages[label] = package.route_package(
            label,
            ROUTE_EVIDENCE / scene_name,
            ASSETS / scene_name,
            scene_res(scene_name),
            route_capture_manifests,
            log_path=package_dir / "receipts" / label / "rerun_traversal_run.log",
        )
        route_packages[label]["receipts"] = {
            "saved_dir": str(package_dir / "receipts" / label / "saved"),
            "rerun_load": package.record(package_dir / "receipts" / label / "rerun_godot_load.json"),
            "rerun_traversal": package.record(package_dir / "receipts" / label / "rerun_traversal_run.log"),
            "probes": package.record(package_dir / "receipts" / label / "probes.json"),
        }

    generated = datetime.datetime.now(datetime.timezone.utc).isoformat()
    document = package.package_document(
        route_packages,
        generated_at_utc=generated,
        captures_root=str(evidence_dir / "renders"),
        pose_record=pose_record,
    )
    document["receipts"] = route_receipts
    document["black_tile_analysis"] = analysis["summary"]
    document["differences"] = list(AB_DIFFERENCES)
    document["resolutions"] = {
        "primary": list(PRIMARY),
        "intended_play": list(INTENDED_PLAY),
        "fov_deg": FOV_DEG,
    }
    document["reference_scene"] = {
        "res_path": LIBRARY_SCENE,
        "room": "chevron-cross-corridor-v2-north-south-socket",
        "floor_m": LIBRARY_FLOOR_M,
        "authored_size_m": [16.0, 4.2, 20.0],
        "eye_height_m": poses.EYE_HEIGHT_M,
        "source_capture": package.record(poses.SOURCE_CAPTURE),
        "captures": [
            package.record(Path(entry["manifest"]["path"]))
            for name, entry in manifests.items()
            if name.startswith("library_")
        ],
    }
    content = dict(document)
    content.pop("content_sha256", None)
    document["content_sha256"] = package.canonical_sha256(content)
    _write_json(package_dir / "walk_package.json", document)
    write_readme(package_dir, document)
    hashes = collect_hashes(evidence_dir, package_dir)
    print(
        f"package ready: {len(route_packages)} routes, "
        f"{len(manifests)} capture jobs, {len(hashes['files'])} hashed files"
    )
    return document


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    run = subparsers.add_parser("run", help="build captures and the walk package")
    run.add_argument("--evidence-dir", required=True)
    run.add_argument("--runtime-root", required=True)
    run.add_argument(
        "--display",
        default=None,
        help="optional private display >= :90; default uses virtual_display.sh",
    )
    run.add_argument("--force", action="store_true")
    run.add_argument(
        "--skip-captures",
        action="store_true",
        help="reuse renders/index.json and rebuild receipts and the package only",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command != "run":
        return 2
    try:
        build(args)
    except (BuildError, capture.CaptureError, subprocess.TimeoutExpired) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
