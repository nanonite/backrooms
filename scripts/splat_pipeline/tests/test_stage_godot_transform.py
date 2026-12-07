#!/usr/bin/env python3
"""End-to-end test of the collision node ``stage_godot.sh`` writes (#357).

The staging script had the contract's basis **columns** in a variable and used
them as rows for the collision node -- the splat node two lines above transposes
them correctly.  The resulting transform is still a rotation, so the scene
imported, rendered and collided; only the floor height gave it away.  This test
runs the real script and compares the emitted ``Transform3D`` with
:func:`collision_params.collision_node_transform`, so that duplication cannot
drift again.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from collider_parity import read_scene_collider
from collision_mesh_world import load_world_mesh
from collision_params import collision_node_transform, contract_from_path

ROOT = Path(__file__).resolve().parents[3]
STAGE = ROOT / "scripts" / "splat_pipeline" / "stage_godot.sh"
MANIFEST = ROOT / "godot_walk" / "assets" / "corridor_splat" / "alignment_manifest.json"
GLB = ROOT / "godot_walk" / "assets" / "corridor_splat" / "collision" / "corridor_splat.collision.glb"


def _scene_dir(tmp_path: Path) -> Path:
    scene_dir = tmp_path / "asymmetric_stage"
    scene_dir.mkdir()
    (scene_dir / "scene.ply").write_bytes(b"ply\nformat ascii 1.0\nelement vertex 0\nend_header\n")
    shutil.copy2(MANIFEST, scene_dir / "alignment_manifest.json")
    shutil.copy2(GLB, scene_dir / "collision.collision.glb")
    (scene_dir / "collision_benchmark.json").write_text("{}", encoding="utf-8")
    return scene_dir


def _run_stage(scene_dir: Path, assets_root: Path) -> tuple[Path, Path]:
    env = os.environ.copy()
    env["GODOT_ASSETS_ROOT"] = str(assets_root)
    result = subprocess.run(
        ["bash", str(STAGE), str(scene_dir), "--allow-missing-traversal"],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(ROOT),
        check=False,
    )
    assert result.returncode == 0, result.stderr
    staged_dir = assets_root / scene_dir.name
    return (
        staged_dir / ("%s.tscn" % scene_dir.name),
        staged_dir / "collision" / ("%s.collision.glb" % scene_dir.name),
    )


class TestStagedCollisionTransform:
    def test_collision_transform_equals_the_contract(self, tmp_path):
        scene_dir = _scene_dir(tmp_path)
        scene, glb = _run_stage(scene_dir, tmp_path / "assets")
        staged = read_scene_collider(scene, glb)
        assert staged is not None
        expected = collision_node_transform(contract_from_path(MANIFEST))
        assert np.allclose(staged.transform, expected, atol=1e-5), (
            "staged collision transform drifted from collision_node_transform:\n%s\n%s"
            % (staged.transform, expected)
        )

    def test_the_written_transform_is_not_the_historical_transpose(self, tmp_path):
        """A regression guard that names the bug rather than just the fix."""
        scene_dir = _scene_dir(tmp_path)
        scene, glb = _run_stage(scene_dir, tmp_path / "assets")
        staged = read_scene_collider(scene, glb)
        expected = collision_node_transform(contract_from_path(MANIFEST))
        wrong = expected.copy()
        wrong[:, :3] = expected[:, :3].T
        assert not np.allclose(staged.transform, wrong, atol=1e-3)

    def test_splat_transform_still_uses_the_manifest_columns(self, tmp_path):
        """The correct branch two lines above must not regress."""
        scene_dir = _scene_dir(tmp_path)
        scene, _ = _run_stage(scene_dir, tmp_path / "assets")
        contract = contract_from_path(MANIFEST)
        expected = contract.ply_to_world.rotation() * contract.ply_to_world.metres_per_unit
        text = scene.read_text(encoding="utf-8")
        splat_block = text.split('[node name="CorridorSplatNode"', 1)[1].split("[node ", 1)[0]
        literal = splat_block.split("Transform3D(", 1)[1].split(")", 1)[0]
        values = [float(value) for value in literal.split(",")]
        staged = np.asarray(values[:9], dtype=np.float64).reshape(3, 3)
        assert np.allclose(staged, expected, atol=1e-4)

    def test_player_stands_on_the_collision_floor(self, tmp_path):
        """The capsule follows the mesh the backend wrote, not the contract sheet.

        The staged player used to be placed at ``contract floor + 0.6``, which
        starts it inside a floor whose surface is above the contract plane --
        exactly the authored shell's case.  It also left it hovering above
        splat-transform's mesh here, 0.128 m below the contract floor.
        """
        scene_dir = _scene_dir(tmp_path)
        scene, glb = _run_stage(scene_dir, tmp_path / "assets")
        text = scene.read_text(encoding="utf-8")
        player_block = text.split('[node name="Player"', 1)[1].split("[node ", 1)[0]
        literal = player_block.split("Transform3D(", 1)[1].split(")", 1)[0]
        values = [float(value) for value in literal.split(",")]
        player_y = values[10]
        contract = contract_from_path(MANIFEST)
        mesh = load_world_mesh(glb, contract)
        surfaces = mesh.surfaces_under(contract.spawn[0], contract.spawn[2])
        floor = float(contract.collider.floor_height)
        near = surfaces[(surfaces >= floor - 0.5) & (surfaces <= floor + 0.5)]
        expected = float(near[np.argmin(np.abs(near - floor))])
        assert abs(player_y - 0.6 - expected) < 1e-4
        assert abs(expected - floor) > 0.01, "the mesh must differ from the contract sheet here"
