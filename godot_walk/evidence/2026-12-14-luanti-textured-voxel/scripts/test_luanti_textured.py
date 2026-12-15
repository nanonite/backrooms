#!/usr/bin/env python3
"""Tests for the Luanti textured 0.5 m voxel evidence (#413).

Run: python3 -m pytest godot_walk/evidence/2026-12-14-luanti-textured-voxel/scripts -q
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
EVIDENCE = SCRIPT_DIR.parent
REPO_ROOT = EVIDENCE.parents[2]
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.append(str(EVIDENCE.parent / "2026-12-14-luanti-voxel-cathedral/scripts"))

import mesh_voxelizer as mv
import textured_voxelizer as tv


def _load_local_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


provenance = _load_local_module(
    "textured_collect_provenance", SCRIPT_DIR / "collect_provenance.py"
)


def _box_room_mesh(size: float = 2.0) -> mv.Mesh:
    corners = {
        (x, y, z): np.array([x * size, y * size, z * size], dtype=np.float64)
        for x in (0, 1)
        for y in (0, 1)
        for z in (0, 1)
    }
    quads = [
        [(0, 0, 0), (0, 0, 1), (1, 0, 1), (1, 0, 0)],
        [(0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)],
        [(0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)],
        [(1, 0, 0), (1, 0, 1), (1, 1, 1), (1, 1, 0)],
        [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)],
        [(0, 0, 1), (0, 1, 1), (1, 1, 1), (1, 0, 1)],
    ]
    triangles = []
    uvs = []
    for face_index, quad in enumerate(quads):
        a, b, c, d = (corners[point] for point in quad)
        triangles.append([a, b, c])
        triangles.append([a, c, d])
        u0 = (face_index % 3) * 0.33
        u1 = u0 + 0.3
        uvs.append([[u0, 0.0], [u0, 1.0], [u1, 1.0]])
        uvs.append([[u0, 0.0], [u1, 1.0], [u1, 0.0]])
    tri_array = np.array(triangles)
    uv_array = np.array(uvs)
    normals = np.cross(
        tri_array[:, 1] - tri_array[:, 0], tri_array[:, 2] - tri_array[:, 0]
    )
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    normals = normals / lengths
    return mv.Mesh(
        triangles=tri_array,
        uvs=uv_array,
        surface_ids=np.zeros(tri_array.shape[0], dtype=np.int32),
        normals=normals,
    )


def test_surface_cloud_with_uv_and_bake_are_deterministic() -> None:
    mesh = _box_room_mesh(2.0)
    yy, xx = np.mgrid[0:8, 0:8]
    image = np.stack([xx / 7.0, yy / 7.0, ((xx + yy) % 8) / 7.0], axis=-1).astype(
        np.float64
    )
    cloud = tv.surface_cloud_with_uv(mesh, seed=410)
    assert cloud.positions.shape[0] == cloud.uvs.shape[0]
    assert cloud.surface_ids.shape[0] == cloud.positions.shape[0]
    first = tv.bake_textured_scene(
        mesh, {0: image}, 1.0, "box", Path("synthetic.obj"), tile_px=4
    )
    second = tv.bake_textured_scene(
        mesh, {0: image}, 1.0, "box", Path("synthetic.obj"), tile_px=4
    )
    assert first["metrics"]["geometry_matches_410"] is True
    assert first["atlas"].tobytes() == second["atlas"].tobytes()
    deterministic_keys = [
        "scene",
        "nodes",
        "node_definitions",
        "unique_tiles",
        "atlas_cols",
        "atlas_rows",
        "atlas_pixels",
        "tile_mean_rgb_range",
        "mean_abs_tile_vs_palette_rgb_delta",
        "geometry_matches_410",
    ]
    for key in deterministic_keys:
        assert first["metrics"][key] == second["metrics"][key]
    scene = first["scene"]
    assert len(scene["nodes"]) == first["metrics"]["nodes"]
    assert len(scene["node_definitions"]) == first["metrics"]["node_definitions"]
    tile_count = scene["atlas"]["tiles"]
    assert 0 < tile_count <= 2 * len(scene["nodes"])
    assert scene["atlas"]["cols"] * scene["atlas"]["rows"] >= tile_count
    for node in scene["nodes"]:
        definition = scene["node_definitions"][node[3]]
        assert 0 <= definition["tiles"][0] < tile_count
        assert 0 <= definition["tiles"][1] < tile_count
        assert 0 <= definition["pattern"] < len(scene["patterns"])
    assert first["metrics"]["tiles_with_detail_std_gt_4"] >= 0
    assert first["metrics"]["atlas_pixels"] == list(first["atlas"].size)


def test_node_query_points_cover_both_planes() -> None:
    points = tv.node_query_points((3, 4, 5), np.array([1.0, 0.0, 0.0]), 4)
    assert points.shape == (2 * 16, 3)
    horizontal = points[:16]
    vertical = points[16:]
    assert np.allclose(horizontal[:, 1], 3.5)
    assert np.allclose(vertical[:, 0], 2.5)
    assert horizontal[:, 0].min() == 2.125
    assert horizontal[:, 0].max() == 2.875
    assert vertical[:, 1].max() == 4.0 - 0.125
    assert vertical[:, 1].min() == 3.0 + 0.125


def test_provenance_parsers() -> None:
    log = (
        "[textured:view] start id=spawn_up_corridor index=1 pos=(1.000,2.000,3.000)\n"
        "[textured:walk] start pos=(10.000,20.000,30.000) collision_height=2.21\n"
        "[textured:walk] t=0.5 pos=(10.000,20.000,30.000)\n"
        "[textured:walk] t=1.0 pos=(10.000,20.000,32.000)\n"
        "2026-12-15 00:00:01: INFO[Main]:   Game::updateFrame(): update frame "
        "[ms] __________   60x    0.816\n"
        "2026-12-15 00:00:02: INFO[Main]:   Game::updateFrame(): update frame "
        "[ms] __________  997x    0.12\n"
    )
    views = provenance.parse_view_log(log)
    assert views == [{"id": "spawn_up_corridor", "index": 1, "pos": [1.0, 2.0, 3.0]}]
    walk = provenance.parse_walk_log(log)
    assert walk["found"] is True
    assert walk["moved"] is True
    assert walk["stayed_on_floor"] is True
    assert walk["horizontal_displacement_m"] == 2.0
    assert provenance.FPS_RE.search(log) is not None
    overlay = provenance.parse_overlay_text("FPS: 60  drawtime: 0.1 ms")
    assert overlay["fps"] == 60
    assert overlay["drawtime_ms"] == 0.1


def _load_metrics() -> dict:
    return json.loads(
        (EVIDENCE / "provenance/textured_metrics.json").read_text(encoding="utf-8")
    )


def test_evidence_metrics_and_captures() -> None:
    metrics = _load_metrics()
    assert metrics["schema"] == "luanti-textured-evidence-metrics/1"
    assert metrics["issue"] == 413
    assert sorted(metrics["scenes"]) == sorted(provenance.SCENES)
    for scene in provenance.SCENES:
        record = metrics["scenes"][scene]
        python = record["python"]
        assert python["geometry_matches_410"] is True
        assert python["resolution_m"] == 0.5
        assert python["node_definitions"] == python["nodes"]
        assert python["unique_tiles"] <= 2 * python["nodes"]
        assert python["atlas_bytes"] > 0
        assert python["total_media_bytes"] < 1_000_000
        assert (
            python["atlas_sha256"]
            == hashlib.sha256(
                Path(python["mod_dir"], "textures", "fused_atlas.png").read_bytes()
            ).hexdigest()
        )
        assert (
            python["scene_json_sha256"]
            == hashlib.sha256(
                Path(python["mod_dir"], "scene.json").read_bytes()
            ).hexdigest()
        )
        measure = record["server_measure"]
        if measure is not None:
            assert measure["phases"]["census"]["placed_readback_mismatches"] == 0
            assert measure["node_definitions"] == python["node_definitions"]
        for tag, run in record["runs"].items():
            assert run["client_errors"] == 0
            assert run["server_errors"] == 0
            assert run["walk"]["moved"] is True
            assert run["walk"]["stayed_on_floor"] is True
            assert run["fps"]["samples"] > 0
            if tag.startswith("gpu"):
                assert run["renderer"]["vendor_is_nvidia"] is True
                assert run["renderer"]["software_llvmpipe"] is False
                assert "during" in run["vram"]
            for label in provenance.SCENE_VIEWS[scene] + ["walk_end"]:
                capture = run["captures"].get(label)
                assert capture is not None, f"missing {scene} {tag} {label}"
                with Image.open(capture["path"]) as image:
                    assert image.size == (1280, 720)
        if record["runs"]:
            assert any(run["fps_overlay_ocr"] for run in record["runs"].values())
    for tag, guard in metrics["guards"].items():
        assert guard["ok"] is True, f"guard {tag} did not pass"
    for tag, display in metrics["virtual_displays"].items():
        assert display["exit_code"] == 0
        assert display["backend"] in {"xvfb", "offscreen-egl"}
        if display["backend"] == "offscreen-egl":
            assert display["display"] is None
        else:
            assert display["display"] is not None
            number = int(display["display"].lstrip(":"))
            assert number >= 90
    for poses in metrics["comparisons"].values():
        for comparison in poses.values():
            assert Path(comparison["path"]).exists()
            assert comparison["resolution"][0] <= 1280


def test_manifest_hashes_match_evidence() -> None:
    manifest = json.loads(
        (EVIDENCE / "provenance/manifest.json").read_text(encoding="utf-8")
    )
    assert manifest["schema"] == "luanti-textured-manifest/1"
    assert manifest["issue"] == 413
    for relative, record in manifest["evidence"].items():
        path = EVIDENCE / relative
        assert path.exists(), relative
        assert hashlib.sha256(path.read_bytes()).hexdigest() == record["sha256"]


def test_fixture_mod_and_no_third_party_media() -> None:
    mod_dir = EVIDENCE / "fixture/mod_luanti_textured"
    assert {path.name for path in mod_dir.iterdir()} == {"init.lua", "mod.conf"}
    init_text = (mod_dir / "init.lua").read_text(encoding="utf-8")
    assert "[sheet:" in init_text
    assert "scene.node_definitions" in init_text
    assert "no third-party" in init_text.lower() or "fused" in init_text.lower()
    fixture_media = [
        path
        for path in (EVIDENCE / "fixture").rglob("*")
        if path.suffix.lower() in {".png", ".jpg", ".ogg", ".b3d", ".obj"}
    ]
    assert fixture_media == []
