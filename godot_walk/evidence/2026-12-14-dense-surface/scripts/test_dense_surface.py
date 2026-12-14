#!/usr/bin/env python3
"""CPU-only checks for the #407 dense-surface adapter and Stage 1 tools."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import dense_common as common
import dense_scoring as scoring
import numpy as np
import pytest
import stage1_mesh as mesh_tools
import stage1_support as support_tools
import stage1_tsdf as tsdf_tools


def _read(name: str) -> dict:
    path = common.PROVENANCE / name
    if not path.is_file():
        pytest.skip(f"{name} not built yet")
    return json.loads(path.read_text(encoding="utf-8"))


def test_exact_crop_adapter_beats_isotropic_k_at_edges() -> None:
    adapter = common.grid_adapter()
    full_k = np.array(
        [[920.36584974, 0.0, 960.0], [0.0, 920.36584974, 540.0], [0.0, 0.0, 1.0]]
    )
    adapter_k = common.adapter_intrinsics(full_k, adapter)
    crop_k = common.mapanything_crop_matrix(full_k, adapter)
    points = np.array([[0.0, 540.0], [1919.0, 540.0], [960.0, 0.0], [960.0, 1079.0]])
    normalized = np.column_stack(
        [
            (points[:, 0] - 960.0) / 920.36584974,
            (points[:, 1] - 540.0) / 920.36584974,
            np.ones(4),
        ]
    )
    reference = common.full_to_grid_pixels(points, adapter)
    projected = (normalized @ adapter_k.T)[:, :2]
    projected /= (normalized @ adapter_k.T)[:, 2:3]
    isotropic = (normalized @ crop_k.T)[:, :2]
    isotropic /= (normalized @ crop_k.T)[:, 2:3]
    assert np.max(np.linalg.norm(projected - reference, axis=1)) < 1e-6
    assert np.percentile(np.linalg.norm(isotropic - reference, axis=1), 95) > 0.1
    back = common.grid_to_full_pixels(reference, adapter)
    assert np.max(np.linalg.norm(back - points, axis=1)) < 1e-6


def test_range_to_z_uses_unit_ray_z() -> None:
    intrinsics = np.array([[500.0, 0.0, 260.0], [0.0, 500.0, 150.0], [0.0, 0.0, 1.0]])
    pixels = np.array([[10.0, 20.0], [500.0, 280.0], [260.0, 150.0]])
    depth_z = np.array([2.5, 4.0, 3.0])
    ranges = common.z_to_range(depth_z, intrinsics, pixels)
    assert np.allclose(common.range_to_z(ranges, intrinsics, pixels), depth_z)
    assert np.all(ranges >= depth_z)


def test_similarity_applies_once_and_normals_only_rotate() -> None:
    theta = np.radians(25.0)
    rotation = np.array(
        [
            [np.cos(theta), 0.0, np.sin(theta)],
            [0.0, 1.0, 0.0],
            [-np.sin(theta), 0.0, np.cos(theta)],
        ]
    )
    fitted = {
        "scale": 3.5,
        "rotation": rotation,
        "translation": np.array([1.0, 2.0, 3.0]),
    }
    points = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    room = common.apply_similarity(points, fitted)
    assert np.allclose(room[0], 3.5 * (rotation @ points[0]) + fitted["translation"])
    assert not np.allclose(common.apply_similarity(room, fitted), room)
    normal = np.array([[0.0, 0.0, 1.0]])
    rotated = common.rotate_normals(normal, fitted)
    assert np.allclose(np.linalg.norm(rotated, axis=1), 1.0)
    assert np.allclose(rotated, normal @ rotation.T)


def test_triangulate_drops_invalid_corners_and_long_edges() -> None:
    rows, columns = np.meshgrid(np.arange(3) * 0.1, np.arange(4) * 0.1, indexing="ij")
    points = np.stack([columns, rows, np.full_like(rows, 2.0)], axis=-1)
    valid = np.ones((3, 4), dtype=bool)
    triangles, _ = mesh_tools.triangulate_grid(points, valid, max_edge_m=0.3)
    assert len(triangles) == 12
    valid[1, 1] = False
    reduced, _ = mesh_tools.triangulate_grid(points, valid, max_edge_m=0.3)
    assert len(reduced) == 4
    long_points = points.copy()
    long_points[2, 3, 2] += 5.0
    long_tri, _ = mesh_tools.triangulate_grid(
        long_points, np.ones((3, 4), dtype=bool), max_edge_m=0.3
    )
    assert len(long_tri) < 12


def test_depth_jump_prediction_flags_a_spike() -> None:
    depth = np.full((5, 5), 2.0)
    depth[2, 2] = 2.5
    mask = np.ones((5, 5), dtype=bool)
    residual, valid = mesh_tools.smooth_depth_residual_m(depth, mask, 1.0)
    assert valid[2, 2]
    assert residual[2, 2] > 0.25
    assert residual[1, 1] < 0.01


def test_confidence_rank_drops_the_bottom_fifth() -> None:
    rng = np.random.default_rng(407)
    depth = rng.uniform(1.0, 3.0, size=(40, 40))
    confidence = rng.uniform(0.0, 1.0, size=(40, 40))
    valid = np.ones_like(depth, dtype=bool)
    rank, keep = mesh_tools._confidence_rank(depth, confidence, valid)
    assert 0.75 < keep.mean() < 0.85
    assert rank[keep].min() >= mesh_tools.CONFIDENCE_DROP_FRACTION
    index = np.unravel_index(np.argmax(confidence), confidence.shape)
    lowest = np.unravel_index(np.argmin(confidence), confidence.shape)
    assert keep[index]
    assert not keep[lowest]


def _synthetic_frame(depth_value: float, offset: float, frame_id: int) -> dict:
    height, width = 12, 16
    pixels = mesh_tools.pixel_grid(height, width)
    intrinsics = np.array(
        [[10.0, 0.0, width / 2.0], [0.0, 10.0, height / 2.0], [0.0, 0.0, 1.0]]
    )
    centre = np.array([offset, 0.0, 0.0])
    rotation = np.eye(3)
    x = (pixels[..., 0] - width / 2.0) / 10.0 * depth_value
    y = (pixels[..., 1] - height / 2.0) / 10.0 * depth_value
    points = np.stack([x, y, np.full_like(x, depth_value)], axis=-1) + centre
    depth = np.full((height, width), depth_value)
    mask = np.ones((height, width), dtype=bool)
    return {
        "frame": frame_id,
        "name": f"f{frame_id}",
        "depth_z": depth,
        "depth_m": depth,
        "mask": mask,
        "pixels": pixels,
        "points_pred": points,
        "points_room": points,
        "normals_room": np.tile(np.array([0.0, 0.0, -1.0]), (height, width, 1)),
        "normals_ok": mask,
        "incidence_cos": np.ones((height, width)),
        "residual_m": np.zeros((height, width)),
        "smooth_ok": mask,
        "grazing_ok": mask,
        "confidence": np.ones((height, width)),
        "confidence_rank": np.ones((height, width)),
        "confidence_ok": mask,
        "intrinsics": intrinsics,
        "pose_pred": np.eye(4),
        "centre_room": centre,
        "rotation_room": rotation,
        "scale": 1.0,
    }


def test_support_classifies_occlusion_and_contradiction() -> None:
    source = _synthetic_frame(2.0, 0.0, 1)
    neighbour = _synthetic_frame(2.0, 0.0, 2)
    points = np.array([[0.0, 0.0, 2.0], [0.0, 0.0, 1.0], [0.0, 0.0, 3.0]])
    pixels = np.array([[8.0, 6.0], [8.0, 6.0], [8.0, 6.0]])
    result = support_tools._pair_measurements(
        source, neighbour, points, pixels, tolerance_m=0.05
    )
    # depth 2.0 agrees; 1.0 is in observed free space; 3.0 is behind the surface
    assert result["axial_ok"][0]
    assert result["contradiction"][1]
    assert result["occluded"][2]


def test_tsdf_fuses_a_synthetic_plane() -> None:
    frames = [
        _synthetic_frame(2.0, 0.0, 1),
        _synthetic_frame(2.0, 0.2, 2),
    ]
    support = {"stride": 4, "frames": {}}
    for frame in frames:
        rows = support_tools.sample_indices(frame["depth_m"].shape[0], 4)
        columns = support_tools.sample_indices(frame["depth_m"].shape[1], 4)
        mask = frame["mask"][np.ix_(rows, columns)]
        support["frames"][frame["frame"]] = {
            "rows": rows,
            "columns": columns,
            "grid_mask": mask,
            "grid_support": mask,
            "grid_votes": np.ones(mask.shape, dtype=np.int16),
            "grid_contradiction": np.zeros(mask.shape, dtype=bool),
            "grid_occluded": np.zeros(mask.shape, dtype=bool),
            "stats": {},
            "pairs": {},
        }
    fused = tsdf_tools.fuse_tsdf(frames, support, voxel_size_m=0.1, truncation_m=0.2)
    assert len(fused["triangles"]) > 0
    assert fused["metadata"]["supported_voxels"] > 0
    assert fused["triangles"].shape[1:] == (3, 3)


def test_receipts_pin_the_locked_test() -> None:
    controls = _read("stage0_controls.json")
    assert controls["decision"]["pass"] is True
    assert abs(controls["decision"]["original_0p50_zero"] - 0.929) <= 0.01
    assert abs(controls["decision"]["original_0p50_five"] - 0.334) <= 0.01
    frame = _read("stage0_frame.json")
    assert frame["labels_hash_matches_400"] is True
    assert frame["reserved_wall_labels"] == 2375
    assert frame["trials"] == 15374
    assert frame["adapter_checks"]["pass"] is True
    assert all(frame["pose_and_transform"]["checks"].values())
    stage1 = _read("stage1.json")
    assert stage1["labels"]["hash_matches_400"] is True
    assert stage1["labels"]["reserved_wall"] == 2375
    assert stage1["labels"]["all_trials"] == 15374
    assert stage1["selection"]["indices"] == [5, 6, 7, 8]
    for arm in stage1["step2_masks_and_support"]["arms"].values():
        transfer = arm["segment_transfer"]
        assert "45_90" in transfer["triangulation"]
        assert 0.0 <= transfer["all"]["strict_over_all"] <= 1.0
    assert stage1["decision"]["go_no_go"] in ("go", "no-go")


def test_advance_gate_requires_all_checks() -> None:
    base = {
        "bias": {"summary": {"median_abs_m": 0.2, "p95_abs_m": 0.5}},
        "transfer": {
            "all": {
                "strict_over_all": 0.1,
                "within_1px_over_all": 0.1,
                "within_3px_over_all": 0.2,
                "ray_coverage": 0.9,
                "depth_order_fail": 100,
                "trials": 1000,
            },
            "triangulation": {"45_90": {"trials": 0}},
        },
    }
    better = {
        "bias": {"summary": {"median_abs_m": 0.1, "p95_abs_m": 0.4}},
        "transfer": {
            "all": {
                "strict_over_all": 0.2,
                "within_1px_over_all": 0.2,
                "within_3px_over_all": 0.3,
                "ray_coverage": 0.9,
                "depth_order_fail": 50,
                "trials": 1000,
            },
            "triangulation": {"45_90": {"trials": 0}},
        },
    }
    assert scoring.advance_gate(better, base)["advance"]
    worse = json.loads(json.dumps(better))
    worse["bias"]["summary"]["p95_abs_m"] = 0.6
    assert not scoring.advance_gate(worse, base)["advance"]
