#!/usr/bin/env python3
"""Build #374's mesh-versus-library matched captures and walk package.

The mesh is reconstructed from the same saved chevron cross-corridor inputs as
#373's splat passes: the twenty registered VGGT cameras and the VGGT point
export. No new video, no Hunyuan and no training run. This script maps the five
#373 room poses into the mesh frame, writes the runtime walk scene, renders the
mesh and the library room at 960x540 and 1920x1080, measures the frames and
records every asset hash.

Usage::

    python3 godot_walk/scripts/build_mesh_polish_walk.py run \
        --scene-dir /mnt/sharedOs/backrooms-track-a-runtime/splat-mesh-polish/work/chevron_cross_corridor_z_vggt_freeview_seed101 \
        --evidence-dir godot_walk/evidence/2026-12-08-splat-mesh-polish \
        --force

Captures run through `godot_walk/scripts/virtual_display.sh` (private Xvfb);
an explicit `--display` is accepted only for a private display >= :90.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import parity_capture as capture
import parity_poses as poses

REPO_ROOT = Path(__file__).resolve().parents[2]
PROJECT = REPO_ROOT / "godot_walk"
SCENE_NAME = "mesh_chevron_cross_corridor_z_vggt_seed101"
GENERATED_SCENES = PROJECT / "generated_mesh_scenes"
LIBRARY_SCENE = (
    "res://source_library/sources/video-61b91dbeb9026dc7/rooms/"
    "chevron-cross-corridor-v2-north-south-socket/room.tscn"
)
MESH_SCENE_RES = f"res://generated_mesh_scenes/{SCENE_NAME}/scene_runtime.tscn"
FOV_DEG = 75.0
MESH_FLOOR_M = -0.610
SPLAT_SCENE_PLY = (
    Path("/mnt/sharedOs/backrooms-track-a-runtime/splat-seed-variance")
    / "2026-12-07-shell-seed-variance/chevron_cross_corridor_z_vggt_freeview_seed101/scene/scene.ply"
)
PRIMARY = (960, 540)
INTENDED_PLAY = (1920, 1080)
EYE_HEIGHT_M = 1.10

RUNTIME_SCENE_TEMPLATE = """[gd_scene load_steps=6 format=3]

[ext_resource type="Script" path="res://scripts/mesh_scene_runtime.gd" id="1_runtime"]
[ext_resource type="Script" path="res://scripts/psx/psx_post_effect.gd" id="2_psx_script"]

[sub_resource type="CompositorEffect" id="CompositorEffect_mesh_psx"]
script = ExtResource("2_psx_script")
pixel_size = 4
color_levels = 16
dither_strength = 1.0

[sub_resource type="Compositor" id="Compositor_mesh_psx"]
compositor_effects = Array[CompositorEffect]([SubResource("CompositorEffect_mesh_psx")])

[sub_resource type="Environment" id="Environment_mesh"]
background_mode = 1
background_color = Color(0.03, 0.035, 0.04, 1)
ambient_light_source = 2
ambient_light_color = Color(0.45, 0.48, 0.55, 1)
ambient_light_energy = 0.45

[node name="MeshChevronWalk" type="Node3D"]
script = ExtResource("1_runtime")
scene_glb = "res://generated_mesh_scenes/{scene_name}/scene.glb"
spawn_eye = Vector3({spawn_x:.6f}, {spawn_y:.6f}, {spawn_z:.6f})
spawn_yaw = {spawn_yaw:.6f}

[node name="WorldEnvironment" type="WorldEnvironment" parent="."]
environment = SubResource("Environment_mesh")
compositor = SubResource("Compositor_mesh_psx")

[node name="DirectionalLight3D" type="DirectionalLight3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 4, 0)
rotation = Vector3(-0.785398, 0.523599, 0)
"""


class BuildError(RuntimeError):
    """The evidence set could not be assembled."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n")


def ordered_cameras(scene_dir: Path) -> tuple[list[str], np.ndarray, np.ndarray]:
    """Return the twenty camera names and centres in source-frame order."""
    report = json.loads((GENERATED_SCENES / SCENE_NAME / "scene_report.json").read_text())
    positions = report["camera_path_positions"]
    names = list(positions)
    names.sort(key=lambda name: poses._frame_index(name))
    centres = np.asarray([positions[name] for name in names], dtype=np.float64)
    return names, centres, np.asarray(report["floor_height_by_view"], dtype=object)


def fit_frame(scene_dir: Path) -> tuple[poses.LaneMapping, np.ndarray, list[str]]:
    names, centres, _ = ordered_cameras(scene_dir)
    source_positions = poses.load_source_frame_positions()
    source = np.asarray([source_positions[poses._frame_index(name)] for name in names])
    forward = centres[-1] - centres[0]
    forward[1] = 0.0
    forward /= float(np.linalg.norm(forward))
    ups = np.tile(np.array([0.0, 1.0, 0.0]), (len(centres), 1))
    forwards = np.tile(forward, (len(centres), 1))
    mapping = poses.fit_lane_mapping(centres, forwards, ups, source)
    return mapping, centres, names


def spawn_eye_and_yaw(centres: np.ndarray) -> tuple[list[float], float]:
    """Spawn on the mid-walk camera, at the reviewed eye height above the floor."""
    forward = centres[-1] - centres[0]
    forward[1] = 0.0
    forward /= float(np.linalg.norm(forward))
    yaw = math.atan2(-float(forward[0]), -float(forward[2]))
    anchor = centres[len(centres) // 2]
    eye = [float(anchor[0]), MESH_FLOOR_M + EYE_HEIGHT_M, float(anchor[2])]
    return eye, yaw


def runtime_scene_source(spawn_eye: list[float], yaw: float, scene_name: str = SCENE_NAME) -> str:
    return RUNTIME_SCENE_TEMPLATE.format(
        scene_name=scene_name,
        spawn_x=spawn_eye[0],
        spawn_y=spawn_eye[1],
        spawn_z=spawn_eye[2],
        spawn_yaw=yaw,
    )


def stage_runtime_scene(scene_dir: Path, scene_name: str = SCENE_NAME) -> Path:
    output_dir = GENERATED_SCENES / scene_name
    output_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(scene_dir / "scene.glb", output_dir / "scene.glb")
    shutil.copy2(scene_dir / "textured_mesh/texture_report.json", output_dir / "texture_report.json")
    _, centres, _ = ordered_cameras(scene_dir)
    eye, yaw = spawn_eye_and_yaw(centres)
    scene_path = output_dir / "scene_runtime.tscn"
    scene_path.write_text(runtime_scene_source(eye, yaw, scene_name), encoding="utf-8")
    write_json(
        output_dir / "runtime_scene_report.json",
        {
            "schema": "mesh_runtime_scene_v1",
            "scene": f"res://generated_mesh_scenes/{scene_name}/scene_runtime.tscn",
            "scene_glb": f"res://generated_mesh_scenes/{scene_name}/scene.glb",
            "spawn_eye": eye,
            "spawn_yaw": yaw,
            "eye_height_m": EYE_HEIGHT_M,
            "mesh_floor_m": MESH_FLOOR_M,
            "note": (
                "the player origin sits 0.50 m below the eye (player.tscn Head offset); "
                "the load pass applies unshaded/nearest/cull-disabled and builds two-sided "
                "trimesh collision from the same GLB"
            ),
        },
    )
    return scene_path


def pose_documents(mapping: poses.LaneMapping) -> tuple[dict, dict]:
    mesh = poses.matched_pose_document(mapping, MESH_FLOOR_M)
    mesh["layout"] = "mesh"
    library = poses.library_pose_document()
    return mesh, library


def sized(document: dict, width: int, height: int) -> dict:
    copy = json.loads(json.dumps(document))
    copy["width"] = width
    copy["height"] = height
    copy["fov"] = FOV_DEG
    return copy


def spawn_pose_document(scene_dir: Path) -> dict:
    _, centres, _ = ordered_cameras(scene_dir)
    eye, yaw = spawn_eye_and_yaw(centres)
    heading = (-math.sin(yaw), 0.0, -math.cos(yaw))
    look_at = [eye[0] + heading[0] * 4.0, eye[1], eye[2] + heading[2] * 4.0]
    return {
        "layout": "mesh",
        "floor_m": MESH_FLOOR_M,
        "eye_height_m": EYE_HEIGHT_M,
        "poses": [
            {
                "name": "spawn_player",
                "eye": [round(value, 6) for value in eye],
                "look_at": [round(value, 6) for value in look_at],
                "description": "the runtime scene's own player spawn, looking along the walk",
            }
        ],
    }


def run_captures(evidence_dir: Path, poses_dir: Path, display: str | None) -> list[tuple[str, Path]]:
    manifests = []
    for resolution, label in ((PRIMARY, "960"), (INTENDED_PLAY, "1080")):
        for kind, scene, camera in (
            ("library", LIBRARY_SCENE, "player"),
            ("mesh", MESH_SCENE_RES, "free"),
        ):
            job = capture.CaptureJob(
                label=f"{kind}_{label}",
                scene=scene,
                poses_path=poses_dir / f"{kind}_{label}.json",
                out_dir=evidence_dir / "renders" / label / kind,
                camera=camera,
                width=resolution[0],
                height=resolution[1],
            )
            manifest = capture.run_capture(
                job, display=display, log_dir=evidence_dir / "renders" / "logs"
            )
            manifests.append((job.label, job.out_dir / "capture_manifest.json"))
            print(f"captured {job.label}: {len(manifest['captures'])} frames")
    for resolution, label in ((PRIMARY, "960"), (INTENDED_PLAY, "1080")):
        job = capture.CaptureJob(
            label=f"mesh_spawn_{label}",
            scene=MESH_SCENE_RES,
            poses_path=poses_dir / f"mesh_spawn_{label}.json",
            out_dir=evidence_dir / "renders" / label / "mesh_spawn",
            camera="player",
            width=resolution[0],
            height=resolution[1],
        )
        capture.run_capture(job, display=display, log_dir=evidence_dir / "renders" / "logs")
        manifests.append((job.label, job.out_dir / "capture_manifest.json"))
        print(f"captured {job.label}: {len(manifest['captures'])} frames")
    return manifests


def measured_assets(scene_dir: Path) -> dict:
    import trimesh

    glb = scene_dir / "scene.glb"
    mesh = trimesh.load(glb, force="mesh", process=False)
    report = json.loads((scene_dir / "textured_mesh/texture_report.json").read_text())
    floor_report = json.loads((GENERATED_SCENES / SCENE_NAME / "scene_report.json").read_text())
    transform = (scene_dir / "scene_transform.txt").read_text()
    scale = None
    for line in transform.splitlines():
        if line.startswith("scale:"):
            scale = float(line.split(":", 1)[1])
    return {
        "scene_glb": str(glb),
        "scene_glb_bytes": glb.stat().st_size,
        "scene_glb_sha256": sha256_file(glb),
        "vertices": len(mesh.vertices),
        "triangles": len(mesh.faces),
        "bounds_min": [round(float(value), 4) for value in mesh.bounds[0]],
        "bounds_max": [round(float(value), 4) for value in mesh.bounds[1]],
        "extent_m": [round(float(value), 4) for value in mesh.bounds[1] - mesh.bounds[0]],
        "textured_faces": report["textured_faces"],
        "input_faces": report["input_faces"],
        "textured_fraction": round(float(report["textured_fraction"]), 4),
        "used_views": report["used_views"],
        "blender_scale_factor": scale,
        "mesh_floor_used_m": MESH_FLOOR_M,
        "camera_path_floor_hits": floor_report["camera_path_floor_hits"],
        "camera_path_poses": floor_report["camera_path_poses"],
        "walkable": floor_report["walkable"],
        "low_horizontal_support_area_m2": floor_report["low_horizontal_support_area_m2"],
    }


def tool_versions() -> dict:
    def version(command: list[str]) -> str:
        try:
            completed = subprocess.run(
                command, capture_output=True, text=True, timeout=60, check=False
            )
            text = (completed.stdout or completed.stderr).strip().splitlines()
            return text[0] if text else ""
        except (OSError, subprocess.SubprocessError):
            return "unavailable"

    return {
        "blender": version(["blender", "--version"]),
        "colmap": version([str(Path.home() / "anaconda3/envs/nerfstudio/bin/colmap"), "-h"]),
        "godot": version(["godot4", "--version"]),
        "python": sys.version.split()[0],
        "numpy": np.__version__,
    }


def build(evidence_dir: Path, scene_dir: Path, display: str | None, force: bool) -> dict:
    evidence_dir = Path(evidence_dir).resolve()
    scene_dir = Path(scene_dir).resolve()
    if force:
        for generated in ("renders", "poses", "package.json"):
            target = evidence_dir / generated
            if target.is_dir():
                shutil.rmtree(target)
            elif target.exists():
                target.unlink()
    evidence_dir.mkdir(parents=True, exist_ok=True)
    if not (scene_dir / "scene.glb").is_file():
        raise BuildError(f"missing {scene_dir / 'scene.glb'}; run the mesh pipeline first")

    mapping, centres, names = fit_frame(scene_dir)
    mesh_document, library_document = pose_documents(mapping)
    poses_dir = evidence_dir / "poses"
    poses_dir.mkdir(parents=True, exist_ok=True)
    write_json(poses_dir / "mesh_960.json", sized(mesh_document, *PRIMARY))
    write_json(poses_dir / "mesh_1080.json", sized(mesh_document, *INTENDED_PLAY))
    write_json(poses_dir / "library_960.json", sized(library_document, *PRIMARY))
    write_json(poses_dir / "library_1080.json", sized(library_document, *INTENDED_PLAY))
    spawn_document = spawn_pose_document(scene_dir)
    write_json(poses_dir / "mesh_spawn_960.json", sized(spawn_document, *PRIMARY))
    write_json(poses_dir / "mesh_spawn_1080.json", sized(spawn_document, *INTENDED_PLAY))

    scene_path = stage_runtime_scene(scene_dir)
    manifests = run_captures(evidence_dir, poses_dir, display)
    analysis = capture.analyse_labels(
        [(label, manifest) for label, manifest in manifests]
    )
    write_json(evidence_dir / "renders" / "analysis.json", analysis)

    write_json(
        evidence_dir / "poses.json",
        {
            "schema": "mesh_polish_poses_v1",
            "source_pose_report": "godot_walk/evidence/2026-12-08-splat-parity-walk/poses.json",
            "room_poses": [
                {
                    "name": pose.name,
                    "x_m": pose.x_m,
                    "z_m": pose.z_m,
                    "heading": list(pose.heading),
                }
                for pose in poses.all_room_poses()
            ],
            "mapping": poses.mapping_summary(mapping),
            "mesh_floor_m": MESH_FLOOR_M,
            "eye_height_m": EYE_HEIGHT_M,
            "mesh": mesh_document,
            "library": library_document,
            "fitted_camera_names": names,
            "fitted_camera_centres": centres.round(6).tolist(),
        },
    )

    assets = measured_assets(scene_dir)
    splat_assets = {
        "splat_scene_ply": {
            "path": str(SPLAT_SCENE_PLY),
            "sha256": sha256_file(SPLAT_SCENE_PLY) if SPLAT_SCENE_PLY.is_file() else None,
        },
        "runtime_scene": {
            "path": str(scene_path),
            "sha256": sha256_file(scene_path),
        },
        "runtime_script": {
            "path": str(PROJECT / "scripts/mesh_scene_runtime.gd"),
            "sha256": sha256_file(PROJECT / "scripts/mesh_scene_runtime.gd"),
        },
        "texture_report": {
            "path": str(scene_dir / "textured_mesh/texture_report.json"),
            "sha256": sha256_file(scene_dir / "textured_mesh/texture_report.json"),
        },
        "textured_obj": {
            "path": str(scene_dir / "textured_mesh/mesh.obj"),
            "sha256": sha256_file(scene_dir / "textured_mesh/mesh.obj"),
            "bytes": (scene_dir / "textured_mesh/mesh.obj").stat().st_size,
        },
        "vggt_geometry": {
            "path": "/mnt/sharedOs/backrooms-track-a-runtime/splat-full-extent/2026-12-07-vggt-full/chevron_cross_corridor_z/run/datasets/vggt/vggt_geometry.npz",
        },
        "blender_log": {
            "path": str(scene_dir / "blender_cleanup.log"),
            "sha256": sha256_file(scene_dir / "blender_cleanup.log"),
        },
    }

    package = {
        "schema": "mesh_polish_walk_package_v1",
        "issue": 374,
        "created_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "inputs": {
            "splat_pass": "#371/#373 saved chevron cross-corridor seed101 VGGT freeview pass",
            "registered_cameras": 20,
            "source_frame_set": "godot_walk/evidence/2026-12-07-vggt-full/capture-chevron_cross_corridor_z.json",
            "no_new_video": True,
            "no_training": True,
            "no_hunyuan": True,
        },
        "mesh": assets,
        "assets": splat_assets,
        "launch": {
            "mesh": (
                "godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 "
                f"{MESH_SCENE_RES}"
            ),
            "library": (
                "godot4 --path godot_walk --rendering-driver vulkan --resolution 1920x1080 "
                + LIBRARY_SCENE
            ),
        },
        "tools": tool_versions(),
        "renders": {
            "primary": list(PRIMARY),
            "intended_play": list(INTENDED_PLAY),
            "manifests": [str(path) for _, path in manifests],
        },
    }
    write_json(evidence_dir / "package.json", package)
    return package


def build_variant(
    evidence_dir: Path,
    source_scene_dir: Path,
    variant_glb: Path,
    scene_name: str,
    label: str,
    display: str | None,
) -> dict:
    """Stage and render one variant GLB in the primary run's pose frame."""
    evidence_dir = Path(evidence_dir).resolve()
    source_scene_dir = Path(source_scene_dir).resolve()
    output_dir = GENERATED_SCENES / scene_name
    output_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(variant_glb, output_dir / "scene.glb")
    _, centres, _ = ordered_cameras(source_scene_dir)
    eye, yaw = spawn_eye_and_yaw(centres)
    scene_path = output_dir / "scene_runtime.tscn"
    scene_path.write_text(runtime_scene_source(eye, yaw, scene_name), encoding="utf-8")
    scene_res = f"res://generated_mesh_scenes/{scene_name}/scene_runtime.tscn"
    poses_dir = evidence_dir / "poses"
    manifests = []
    for resolution, suffix in ((PRIMARY, "960"), (INTENDED_PLAY, "1080")):
        job = capture.CaptureJob(
            label=f"{label}_{suffix}",
            scene=scene_res,
            poses_path=poses_dir / f"mesh_{suffix}.json",
            out_dir=evidence_dir / "renders" / suffix / label,
            camera="free",
            width=resolution[0],
            height=resolution[1],
        )
        manifest = capture.run_capture(
            job, display=display, log_dir=evidence_dir / "renders" / "logs"
        )
        manifests.append((job.label, job.out_dir / "capture_manifest.json"))
        print(f"captured {job.label}: {len(manifest['captures'])} frames")
        spawn_job = capture.CaptureJob(
            label=f"{label}_spawn_{suffix}",
            scene=scene_res,
            poses_path=poses_dir / f"mesh_spawn_{suffix}.json",
            out_dir=evidence_dir / "renders" / suffix / f"{label}_spawn",
            camera="player",
            width=resolution[0],
            height=resolution[1],
        )
        spawn_manifest = capture.run_capture(
            spawn_job, display=display, log_dir=evidence_dir / "renders" / "logs"
        )
        manifests.append((spawn_job.label, spawn_job.out_dir / "capture_manifest.json"))
        print(f"captured {spawn_job.label}: {len(spawn_manifest['captures'])} frames")
    analysis = capture.analyse_labels(manifests)
    write_json(evidence_dir / "renders" / f"analysis_{label}.json", analysis)
    package = {
        "schema": "mesh_polish_variant_v1",
        "label": label,
        "scene": scene_res,
        "scene_glb_sha256": sha256_file(output_dir / "scene.glb"),
        "scene_glb_bytes": (output_dir / "scene.glb").stat().st_size,
        "spawn_eye": eye,
        "spawn_yaw": yaw,
        "manifests": [str(path) for _, path in manifests],
    }
    write_json(evidence_dir / f"package_{label}.json", package)
    return package


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    run = subparsers.add_parser("run")
    run.add_argument("--scene-dir", required=True, type=Path)
    run.add_argument("--evidence-dir", required=True, type=Path)
    run.add_argument(
        "--display",
        default=None,
        help="optional private display >= :90; default uses virtual_display.sh",
    )
    run.add_argument("--force", action="store_true")
    variant = subparsers.add_parser("variant")
    variant.add_argument("--source-scene-dir", required=True, type=Path)
    variant.add_argument("--variant-glb", required=True, type=Path)
    variant.add_argument("--scene-name", required=True)
    variant.add_argument("--label", required=True)
    variant.add_argument("--evidence-dir", required=True, type=Path)
    variant.add_argument(
        "--display",
        default=None,
        help="optional private display >= :90; default uses virtual_display.sh",
    )
    args = parser.parse_args()
    if args.command == "run":
        try:
            build(args.evidence_dir, args.scene_dir, args.display, args.force)
        except (BuildError, capture.CaptureError) as error:
            print(f"ERROR: {error}", file=sys.stderr)
            return 1
    elif args.command == "variant":
        try:
            build_variant(
                args.evidence_dir,
                args.source_scene_dir,
                args.variant_glb,
                args.scene_name,
                args.label,
                args.display,
            )
        except (BuildError, capture.CaptureError) as error:
            print(f"ERROR: {error}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
