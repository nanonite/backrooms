#!/usr/bin/env python3
"""Tests for the Luanti voxelisation evidence scripts (#410).

Run: python3 -m pytest godot_walk/evidence/2026-12-14-luanti-voxel-cathedral/scripts -q
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import collect_provenance as provenance
import mesh_voxelizer as mv

SMALL_OBJ = """v 0 0 0
v 1 0 0
v 0 1 0
v 0 0 1
vt 0 0
vt 1 0
vt 0 1
f 1/1 2/2 3/3
f 1/1 4/2 2/3
usemtl surface_0
"""


def test_parse_obj_assigns_faces_to_their_following_marker(tmp_path: Path) -> None:
    path = tmp_path / "small.obj"
    path.write_text(SMALL_OBJ, encoding="utf-8")
    triangles, uvs, surface_ids = mv.parse_obj(path)
    assert triangles.shape == (2, 3, 3)
    assert uvs.shape == (2, 3, 2)
    assert list(surface_ids) == [0, 0]
    mesh = mv.load_mesh(path)
    assert mesh.normals.shape == (2, 3)


def test_triangle_on_a_lattice_plane_does_not_thicken_the_upper_cell() -> None:
    triangle = np.array([[[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]])
    centres = np.array([[-0.5, -0.5, 0.5], [-0.5, 0.5, 0.5]], dtype=np.float64)
    mask = mv.triangle_box_overlap_mask(triangle, centres, 0.5)
    assert not mask.any()
    # A triangle cutting the cell interior is an overlap.
    cutting = np.array([[[-0.5, -0.2, 0.2], [0.0, -0.2, 0.8], [-0.8, -0.2, 0.5]]])
    mask = mv.triangle_box_overlap_mask(cutting, centres[:1], 0.5)
    assert mask.tolist() == [True]


def test_orient_normals_inward_flips_outward_caps() -> None:
    path_triangles = np.array(
        [
            [
                [-1.0, 0.0, 0.0],
                [0.0, 0.0, 1.0],
                [0.0, 0.0, -1.0],
            ],  # floor, +y after orientation
            [
                [0.0, 2.0, 0.0],
                [0.0, 2.0, 1.0],
                [1.0, 2.0, 0.0],
            ],  # ceiling, -y after orientation
        ]
    )
    normals = np.cross(
        path_triangles[:, 1] - path_triangles[:, 0],
        path_triangles[:, 2] - path_triangles[:, 0],
    )
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    mesh = mv.Mesh(
        triangles=path_triangles,
        uvs=np.zeros((2, 3, 2)),
        surface_ids=np.zeros(2, dtype=np.int32),
        normals=normals,
    )
    oriented = mv.orient_normals_inward(mesh, np.array([[0.0, 1.0]]))
    assert oriented.normals[0, 1] > 0.9
    assert oriented.normals[1, 1] < -0.9


def test_palette_quantisation_and_images() -> None:
    assert mv.quantize_rgb(np.array([0.0, 0.0, 0.0])) == 0
    assert mv.quantize_rgb(np.array([1.0, 1.0, 1.0])) == 215
    assert mv.palette_index_to_rgb(0) == (0, 0, 0)
    assert mv.palette_index_to_rgb(215) == (255, 255, 255)
    palette = mv.palette_image()
    assert palette.size == (16, 16)
    assert palette.getpixel((0, 0)) == (0, 0, 0)
    assert palette.getpixel((215 % 16, 215 // 16)) == (255, 255, 255)
    assert palette.getpixel((15, 15)) == (0, 0, 0)
    assert mv.white_texture().size == (16, 16)


def test_build_patterns_groups_subvoxels_into_1m_nodes() -> None:
    # Two 0.5 m sub-voxels in the same 1 m node cell [0,1] x [0,1] x [0,1].
    indices = np.array([[0, 0, 0], [1, 0, 0]], dtype=np.int32)
    colours = np.array([[1.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
    patterns, nodes, node_min, node_max = mv.build_patterns(indices, colours, 0.5, 2)
    assert patterns[0]["full"] is True
    assert len(nodes) == 1
    assert nodes[0][:3] == [1, 1, 1]
    assert nodes[0][3] == 1  # two-x half boxes pattern
    assert patterns[1]["boxes"] == [
        [-0.5, -0.5, -0.5, 0.0, 0.0, 0.0],
        [0.0, -0.5, -0.5, 0.5, 0.0, 0.0],
    ]
    assert nodes[0][4] == mv.quantize_rgb(np.array([1.0, 0.0, 0.0]))
    assert node_min == (1, 1, 1) and node_max == (1, 1, 1)


def test_resample_path_inset() -> None:
    path = np.array([[0.0, 0.0], [0.0, 10.0]])
    samples = mv.resample_path(path, 1.0, 2.0)
    assert np.allclose(samples[0], [0.0, 2.0])
    assert np.allclose(samples[-1], [0.0, 8.0])
    assert len(samples) == 7


def _box_room_mesh(size: float = 2.0) -> mv.Mesh:
    """Closed cube with inward-winding triangles and a single surface id."""
    corners = {
        (x, y, z): np.array([x * size, y * size, z * size], dtype=np.float64)
        for x in (0, 1)
        for y in (0, 1)
        for z in (0, 1)
    }
    quads = [
        [(0, 0, 0), (0, 0, 1), (1, 0, 1), (1, 0, 0)],  # floor, normal +y
        [(0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)],  # ceiling, normal -y
        [(0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)],  # x=0 wall, normal +x
        [(1, 0, 0), (1, 0, 1), (1, 1, 1), (1, 1, 0)],  # x=1 wall, normal -x
        [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)],  # z=0 wall, normal +z
        [(0, 0, 1), (0, 1, 1), (1, 1, 1), (1, 0, 1)],  # z=1 wall, normal -z
    ]
    triangles = []
    for quad in quads:
        a, b, c, d = (corners[point] for point in quad)
        triangles.append([a, b, c])
        triangles.append([a, c, d])
    tri_array = np.array(triangles)
    normals = np.cross(
        tri_array[:, 1] - tri_array[:, 0], tri_array[:, 2] - tri_array[:, 0]
    )
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    normals = normals / lengths
    return mv.Mesh(
        triangles=tri_array,
        uvs=np.zeros((tri_array.shape[0], 3, 2)),
        surface_ids=np.zeros(tri_array.shape[0], dtype=np.int32),
        normals=normals,
    )


def test_voxelise_small_box_has_floor_air_and_shell() -> None:
    mesh = _box_room_mesh(2.0)
    # Verify the synthetic mesh really closes with inward normals: floor points up.
    floor_mask = mesh.triangles[:, :, 1].max(axis=1) == 0.0
    assert mesh.normals[floor_mask, 1].mean() > 0.9
    image = np.full((4, 4, 3), 0.5, dtype=np.float64)
    result = mv.voxelise(mesh, {0: image}, 1.0, "box", Path("synthetic.obj"))
    voxels = result["voxels"]
    assert voxels["solid_cells"] > 0
    assert voxels["interior_air_cells"] > 0
    assert voxels["luanti_nodes"] == len(result["scene"]["nodes"])
    assert result["surface_deviation"]["samples"] > 0


def test_provenance_parsers() -> None:
    log = (
        "[voxel:view] start id=spawn_up_corridor index=1 pos=(1.000,2.000,3.000)\n"
        "[voxel:walk] start pos=(10.000,20.000,30.000) collision_height=2.21\n"
        "[voxel:walk] t=0.5 pos=(10.000,20.000,30.000)\n"
        "[voxel:walk] t=1.0 pos=(10.000,20.000,32.000)\n"
    )
    views = provenance.parse_view_log(log)
    assert views == [{"id": "spawn_up_corridor", "index": 1, "pos": [1.0, 2.0, 3.0]}]
    walk = provenance.parse_walk_log(log)
    assert walk["found"] is True
    assert walk["moved"] is True
    assert walk["stayed_on_floor"] is True
    assert walk["horizontal_displacement_m"] == 2.0


def test_evidence_metrics_shape() -> None:
    metrics_path = provenance.PROVENANCE / "voxel_metrics.json"
    data = json.loads(metrics_path.read_text(encoding="utf-8"))
    assert sorted(data["scenes"]) == sorted(provenance.SCENES)
    for scene in provenance.SCENES:
        record = data["scenes"][scene]
        assert (
            record["server_measure"]["phases"]["census"]["placed_readback_mismatches"]
            == 0
        )
        assert record["serve_capture"]["walk"]["moved"] is True
        assert record["capture"]["fps"] > 0
    for frame in provenance.CAPTURE_OBSERVED:
        image_path = provenance.CAPTURES / f"{frame}_view1_1280x720.jpg"
        with Image.open(image_path) as image:
            assert image.size == (1280, 720)
