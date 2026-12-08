#!/usr/bin/env python3
"""Stage a Blender-cleaned splat as a walkable Godot scene beside its source.

The cleaned PLY keeps the source's raw coordinates, and the collision shell and
alignment contract are reused byte for byte. The only authored difference is the
splat node's translation: GDGS re-centres the loaded PLY on its own mean, so a
filtered cloud needs ``M * (kept_centroid - source_centroid)`` added to the node
or the room shifts by metres. That translation comes from the Blender report.

The staged asset directory is new (``<source_scene>_blender_<variant>``) and
lives under the git-ignored ``godot_walk/assets/splat_route_*`` tree; the
evidence carries the manifests and hashes.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
GODOT_PROJECT = REPO_ROOT / "godot_walk"
ASSETS = GODOT_PROJECT / "assets"
IMPORT_SCRIPT = "res://scripts/import_staged_assets.gd"
VERIFY_SCRIPT = "res://scripts/verify_staged_scene.gd"
AABB_SCRIPT = "res://scripts/probe_splat_aabb.gd"
SPLAT_NODE = "CorridorSplatNode"


class StageError(RuntimeError):
    """A staged scene could not be written or verified."""


def scene_name(source_scene: str, variant: str) -> str:
    return f"{source_scene}_blender_{variant}"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _replace_all(text: str, old: str, new: str) -> str:
    return text.replace(old, new)


def splat_transform_with_translation(tscn_text: str, translation: list[float]) -> str:
    """Return the scene text with the splat node's origin replaced.

    The splat node block is located by its node name; the transform inside that
    block is rewritten with the same basis and the report's world translation.
    """
    lines = tscn_text.splitlines()
    in_node = False
    replaced = False
    output: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[node name="):
            in_node = f'name="{SPLAT_NODE}"' in stripped
        elif in_node and stripped.startswith("transform = Transform3D("):
            values = stripped[len("transform = Transform3D(") : -1].split(",")
            if len(values) != 12:
                raise StageError("splat transform does not have 12 components: %r" % line)
            basis = [value.strip() for value in values[:9]]
            origin = ", ".join("%.6f" % float(value) for value in translation)
            output.append("transform = Transform3D(%s, %s)" % (", ".join(basis), origin))
            replaced = True
            continue
        output.append(line)
    if not replaced:
        raise StageError("no %s transform found in the source scene" % SPLAT_NODE)
    return "\n".join(output) + "\n"


def write_scene(
    *,
    source_scene: str,
    variant: str,
    cleaned_ply: Path,
    report: dict,
    assets_root: Path = ASSETS,
) -> dict:
    """Write the staged asset directory and return its paths and hashes."""
    name = scene_name(source_scene, variant)
    source_dir = assets_root / source_scene
    target = assets_root / name
    if not (source_dir / f"{source_scene}.tscn").is_file():
        raise StageError("source scene not found: %s" % (source_dir / f"{source_scene}.tscn"))
    if target.exists():
        shutil.rmtree(target)
    (target / "collision").mkdir(parents=True)

    shutil.copy2(cleaned_ply, target / "scene.ply")
    collision_source = source_dir / "collision" / f"{source_scene}.collision.glb"
    if not collision_source.is_file():
        raise StageError("collision GLB not found: %s" % collision_source)
    collision_target = target / "collision" / f"{name}.collision.glb"
    shutil.copy2(collision_source, collision_target)
    manifest_target = target / "alignment_manifest.json"
    shutil.copy2(source_dir / "alignment_manifest.json", manifest_target)

    source_tscn = (source_dir / f"{source_scene}.tscn").read_text()
    renamed = _replace_all(source_tscn, source_scene, name)
    staged_tscn = splat_transform_with_translation(renamed, report["node_translation_world"])
    (target / f"{name}.tscn").write_text(staged_tscn)

    manifest = {
        "schema": "blender_splat_staged_scene_v1",
        "scene_name": name,
        "source_scene": source_scene,
        "variant": variant,
        "assets": {
            "splat": {
                "path": f"res://assets/{name}/scene.ply",
                "sha256": sha256(target / "scene.ply"),
            },
            "collision": {
                "path": f"res://assets/{name}/collision/{name}.collision.glb",
                "sha256": sha256(collision_target),
            },
            "alignment_manifest": {
                "path": f"res://assets/{name}/alignment_manifest.json",
                "sha256": sha256(manifest_target),
            },
        },
        "splat_node_translation_m": report["node_translation_world"],
        "source_splat_count": report["input"]["splat_count"],
        "cleaned_splat_count": report["output"]["splat_count"],
        "note": (
            "The collision GLB and alignment contract are byte-identical to the "
            "source route. The splat node translation compensates for GDGS "
            "re-centring the filtered cloud."
        ),
    }
    (target / "scene_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return {
        "name": name,
        "dir": str(target),
        "scene": f"res://assets/{name}/{name}.tscn",
        "manifest": f"res://assets/{name}/alignment_manifest.json",
        "collision": str(collision_target),
        "scene_manifest": str(target / "scene_manifest.json"),
        "splat_sha256": manifest["assets"]["splat"]["sha256"],
    }


def run_godot(script: str, arguments: list[str], *, log_path: Path, timeout: int = 900) -> subprocess.CompletedProcess:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    completed = subprocess.run(
        ["godot4", "--headless", "--path", str(GODOT_PROJECT), "--script", script, "--", *arguments],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    log_path.write_text(completed.stdout + completed.stderr)
    return completed


def import_and_verify(
    *,
    staged: dict,
    receipts_dir: Path,
    logs_dir: Path,
) -> dict:
    """Import the staged assets and run the staged-scene and AABB probes."""
    receipts_dir.mkdir(parents=True, exist_ok=True)
    name = staged["name"]
    imported = run_godot(
        IMPORT_SCRIPT,
        [f"--scene-dir=res://assets/{name}"],
        log_path=logs_dir / f"{name}_import.log",
    )
    if imported.returncode != 0:
        raise StageError("%s: Godot import failed; see %s" % (name, logs_dir))
    verification_path = receipts_dir / f"{name}_verify.json"
    verified = run_godot(
        VERIFY_SCRIPT,
        [f"--scene={staged['scene']}", f"--manifest={staged['manifest']}", f"--out={verification_path.resolve()}"],
        log_path=logs_dir / f"{name}_verify.log",
    )
    if verified.returncode != 0:
        raise StageError("%s: staged-scene verification failed; see %s" % (name, logs_dir))
    aabb_path = receipts_dir / f"{name}_aabb.json"
    aabb = run_godot(
        AABB_SCRIPT,
        [f"--scene={staged['scene']}", f"--out={aabb_path.resolve()}"],
        log_path=logs_dir / f"{name}_aabb.log",
    )
    if aabb.returncode != 0 or not aabb_path.is_file():
        raise StageError("%s: AABB probe failed; see %s" % (name, logs_dir))
    return {
        "verification": json.loads(verification_path.read_text()),
        "aabb": json.loads(aabb_path.read_text()),
    }
