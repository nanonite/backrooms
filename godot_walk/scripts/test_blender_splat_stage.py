#!/usr/bin/env python3
"""Tests for staging a Blender-cleaned splat as a Godot scene (#375).

The load-bearing behaviour is the splat node translation: GDGS subtracts the
loaded PLY's mean, so a filtered cloud needs the compensating origin or the room
moves. Everything else in the staged directory is a byte copy of the source
route, and these tests check that it stays that way.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import blender_splat_stage as stage

SOURCE = "splat_route_demo"
TSCN = """[gd_scene load_steps=3 format=3]

[ext_resource type="Script" path="res://addons/gdgs/runtime/nodes/gaussian_splat_node.gd" id="1"]

[node name="splat_route_demo" type="Node3D"]

[node name="CorridorSplatNode" type="VisualInstance3D" parent="."]
transform = Transform3D(0, 5.7, 0, 0, 0, 5.7, 5.7, 0, 0, 0, 0, 0)
script = ExtResource("1")

[node name="PlayerSpawn" type="Marker3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0.5, 0.6, -0.5)
"""


def make_source(root: Path) -> Path:
    source = root / SOURCE
    (source / "collision").mkdir(parents=True)
    (source / f"{SOURCE}.tscn").write_text(TSCN)
    (source / "scene.ply").write_bytes(b"source ply")
    (source / "collision" / f"{SOURCE}.collision.glb").write_bytes(b"collision bytes")
    (source / "alignment_manifest.json").write_text(json.dumps({"scene_id": SOURCE}, indent=2))
    return source


def report() -> dict:
    return {
        "input": {"splat_count": 10},
        "output": {"splat_count": 7},
        "node_translation_world": [-2.0, 0.5, 0.25],
    }


def test_scene_name_is_derived_from_source_and_variant() -> None:
    assert stage.scene_name(SOURCE, "crop") == "splat_route_demo_blender_crop"


def test_splat_transform_is_replaced_and_others_kept() -> None:
    text = stage.splat_transform_with_translation(TSCN, [-2.0, 0.5, 0.25])
    assert "transform = Transform3D(0, 5.7, 0, 0, 0, 5.7, 5.7, 0, 0, -2.000000, 0.500000, 0.250000)" in text
    assert "transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0.5, 0.6, -0.5)" in text


def test_missing_splat_node_is_an_error() -> None:
    with pytest.raises(stage.StageError):
        stage.splat_transform_with_translation("[gd_scene]\n", [0.0, 0.0, 0.0])


def test_write_scene_copies_route_and_records_hashes(tmp_path: Path) -> None:
    make_source(tmp_path)
    cleaned = tmp_path / "cleaned.ply"
    cleaned.write_bytes(b"cleaned ply")
    staged = stage.write_scene(
        source_scene=SOURCE,
        variant="crop",
        cleaned_ply=cleaned,
        report=report(),
        assets_root=tmp_path,
    )
    target = tmp_path / staged["name"]
    assert (target / "scene.ply").read_bytes() == b"cleaned ply"
    assert (target / f"{staged['name']}.tscn").is_file()
    manifest = json.loads((target / "scene_manifest.json").read_text())
    assert manifest["assets"]["splat"]["sha256"] == stage.sha256(target / "scene.ply")
    assert manifest["assets"]["collision"]["sha256"] == stage.sha256(
        target / "collision" / f"{staged['name']}.collision.glb"
    )
    assert manifest["assets"]["alignment_manifest"]["sha256"] == stage.sha256(
        target / "alignment_manifest.json"
    )
    assert manifest["source_splat_count"] == 10
    assert manifest["cleaned_splat_count"] == 7
    assert manifest["splat_node_translation_m"] == [-2.0, 0.5, 0.25]
    assert staged["scene"] == f"res://assets/{staged['name']}/{staged['name']}.tscn"


def test_write_scene_is_reproducible(tmp_path: Path) -> None:
    make_source(tmp_path)
    cleaned = tmp_path / "cleaned.ply"
    cleaned.write_bytes(b"cleaned ply")
    first = stage.write_scene(
        source_scene=SOURCE, variant="floater", cleaned_ply=cleaned, report=report(), assets_root=tmp_path
    )
    second = stage.write_scene(
        source_scene=SOURCE, variant="floater", cleaned_ply=cleaned, report=report(), assets_root=tmp_path
    )
    assert first["splat_sha256"] == second["splat_sha256"]
    assert first["scene"] == second["scene"]


def test_missing_source_scene_is_an_error(tmp_path: Path) -> None:
    cleaned = tmp_path / "cleaned.ply"
    cleaned.write_bytes(b"cleaned ply")
    with pytest.raises(stage.StageError):
        stage.write_scene(
            source_scene="absent",
            variant="crop",
            cleaned_ply=cleaned,
            report=report(),
            assets_root=tmp_path,
        )
