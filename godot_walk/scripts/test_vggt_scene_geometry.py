"""CPU tests for the VGGT open-world geometry helpers (no GPU)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from vggt_scene_geometry import (
    EXTRINSIC_CONVENTION_LEGACY,
    EXTRINSIC_CONVENTION_OPENCV,
    CameraPath,
    DenseGeometry,
    camera_path,
    ceiling_probe,
    estimate_scale,
    floor_strip_drops,
    footprint,
    path_metrics,
    unproject_dense,
    width_profile,
)


def _identity_extrinsics(frames: int) -> np.ndarray:
    return np.repeat(np.array([np.eye(3, 4)]), frames, axis=0)


def _quarter_turn_pose() -> np.ndarray:
    """A pose whose rotation is not its own transpose, so the conventions differ."""
    pose = np.eye(3, 4)
    pose[:3, :3] = np.array(
        [
            [0.0, -1.0, 0.0],
            [1.0, 0.0, 0.0],
            [0.0, 0.0, 1.0],
        ]
    )
    pose[0, 3] = 1.0
    return pose


def _straight_path(points: np.ndarray) -> CameraPath:
    return CameraPath(
        centres=points,
        ups=np.repeat(np.array([[0.0, -1.0, 0.0]]), len(points), axis=0),
        rights=np.repeat(np.array([[1.0, 0.0, 0.0]]), len(points), axis=0),
        forwards=np.repeat(np.array([[0.0, 0.0, 1.0]]), len(points), axis=0),
        up_mean=np.array([0.0, -1.0, 0.0]),
    )


def _geometry(
    points: np.ndarray,
    camera_xyz: np.ndarray,
    frame_index: np.ndarray,
    pixels: np.ndarray,
    shape: tuple[int, int],
) -> DenseGeometry:
    return DenseGeometry(
        points=points,
        camera_xyz=camera_xyz,
        frame_index=frame_index,
        pixel_xy=pixels,
        image_shape=shape,
    )


class CameraPathTest(unittest.TestCase):
    def test_identity_camera_is_at_the_origin(self) -> None:
        path = camera_path(_identity_extrinsics(2))
        np.testing.assert_allclose(path.centres, np.zeros((2, 3)))
        np.testing.assert_allclose(path.ups[0], [0.0, -1.0, 0.0])
        np.testing.assert_allclose(path.forwards[0], [0.0, 0.0, 1.0])

    def test_rotation_moves_the_camera_centre(self) -> None:
        pose = np.eye(3, 4)
        pose[0, 3] = 1.0
        path = camera_path(pose[None])
        np.testing.assert_allclose(path.centres[0], [-1.0, 0.0, 0.0])

    def test_default_convention_is_the_legacy_helper(self) -> None:
        pose = _quarter_turn_pose()
        legacy = camera_path(pose[None])
        explicit = camera_path(pose[None], convention=EXTRINSIC_CONVENTION_LEGACY)
        self.assertEqual(legacy.convention, EXTRINSIC_CONVENTION_LEGACY)
        np.testing.assert_array_equal(legacy.centres, explicit.centres)
        np.testing.assert_array_equal(legacy.ups, explicit.ups)

    def test_opencv_convention_inverts_with_the_transposed_rotation(self) -> None:
        pose = _quarter_turn_pose()
        path = camera_path(pose[None], convention=EXTRINSIC_CONVENTION_OPENCV)
        self.assertEqual(path.convention, EXTRINSIC_CONVENTION_OPENCV)
        np.testing.assert_allclose(path.centres[0], [0.0, 1.0, 0.0])
        np.testing.assert_allclose(path.ups[0], [-1.0, 0.0, 0.0])
        np.testing.assert_allclose(path.rights[0], [0.0, -1.0, 0.0])
        np.testing.assert_allclose(path.forwards[0], [0.0, 0.0, 1.0])

    def test_legacy_convention_is_not_the_transpose(self) -> None:
        pose = _quarter_turn_pose()
        legacy = camera_path(pose[None], convention=EXTRINSIC_CONVENTION_LEGACY)
        self.assertFalse(np.allclose(legacy.centres[0], [0.0, 1.0, 0.0]))
        self.assertFalse(np.allclose(legacy.ups[0], [-1.0, 0.0, 0.0]))

    def test_unknown_convention_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            camera_path(_identity_extrinsics(1), convention="not_a_convention")


class UnprojectDenseTest(unittest.TestCase):
    def test_constant_depth_unprojects_on_the_image_pyramid(self) -> None:
        depth = np.full((1, 4, 4), 2.0)
        intrinsics = np.array([[[2.0, 0.0, 2.0], [0.0, 2.0, 2.0], [0.0, 0.0, 1.0]]])
        coords = np.array([[0.0, 0.0, 1024.0, 1024.0, 4.0, 4.0]])
        geometry = unproject_dense(
            depth,
            _identity_extrinsics(1),
            intrinsics,
            coords,
            stride=1,
            model_resolution=4,
        )
        self.assertEqual(len(geometry.points), 16)
        index = np.flatnonzero(
            (geometry.pixel_xy[:, 0] == 0) & (geometry.pixel_xy[:, 1] == 0)
        )[0]
        np.testing.assert_allclose(geometry.camera_xyz[index], [-2.0, -2.0, 2.0])
        np.testing.assert_allclose(geometry.points[index], [-2.0, -2.0, 2.0])

    def test_opencv_convention_round_trips_a_world_point(self) -> None:
        intrinsics = np.array([[[1.0, 0.0, 0.5], [0.0, 1.0, 0.5], [0.0, 0.0, 1.0]]])
        coords = np.array([[0.0, 0.0, 1024.0, 1024.0, 4.0, 4.0]])
        geometry = unproject_dense(
            np.full((1, 1, 1), 2.0),
            _quarter_turn_pose()[None],
            intrinsics,
            coords,
            stride=1,
            model_resolution=4,
            convention=EXTRINSIC_CONVENTION_OPENCV,
        )
        np.testing.assert_allclose(geometry.camera_xyz[0], [-1.0, -1.0, 2.0])
        np.testing.assert_allclose(geometry.points[0], [-1.0, 2.0, 2.0])

    def test_legacy_unprojection_uses_the_untransposed_rotation(self) -> None:
        intrinsics = np.array([[[1.0, 0.0, 0.5], [0.0, 1.0, 0.5], [0.0, 0.0, 1.0]]])
        coords = np.array([[0.0, 0.0, 1024.0, 1024.0, 4.0, 4.0]])
        geometry = unproject_dense(
            np.full((1, 1, 1), 2.0),
            _quarter_turn_pose()[None],
            intrinsics,
            coords,
            stride=1,
            model_resolution=4,
        )
        np.testing.assert_allclose(geometry.camera_xyz[0], [-1.0, -1.0, 2.0])
        np.testing.assert_allclose(geometry.points[0], [1.0, -2.0, 2.0])
        self.assertFalse(np.allclose(geometry.points[0], [-1.0, 2.0, 2.0]))

    def test_unknown_convention_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            unproject_dense(
                np.zeros((1, 4, 4)),
                _identity_extrinsics(1),
                np.eye(3),
                np.array([[0.0, 0.0, 1024.0, 1024.0, 4.0, 4.0]]),
                convention="not_a_convention",
            )

    def test_rejects_a_two_dimensional_depth_map(self) -> None:
        with self.assertRaises(ValueError):
            unproject_dense(
                np.zeros((4, 4)), _identity_extrinsics(1), np.eye(3), np.zeros((1, 6))
            )


class FloorAndScaleTest(unittest.TestCase):
    def test_bottom_strip_drop_is_camera_space_y(self) -> None:
        pixels = np.array([[256.0, 500.0], [256.0, 510.0], [256.0, 100.0]])
        camera_xyz = np.array([[0.0, 1.0, 2.0], [0.0, 1.2, 2.0], [0.0, 0.0, 2.0]])
        geometry = _geometry(
            points=camera_xyz.copy(),
            camera_xyz=camera_xyz,
            frame_index=np.zeros(3, dtype=np.int32),
            pixels=pixels,
            shape=(518, 518),
        )
        coords = np.array([[0.0, 0.0, 1024.0, 1024.0, 512.0, 512.0]])
        record = floor_strip_drops(geometry, coords, model_resolution=518, frames=1)
        self.assertAlmostEqual(float(record["drops"][0]), 1.1)
        self.assertAlmostEqual(float(record["forwards"][0]), 2.0)

    def test_scale_is_eye_height_over_drop(self) -> None:
        record = estimate_scale(
            np.array([0.5, 0.5, 0.5]),
            np.array([1.0, 1.0, 1.0]),
            eye_height_m=1.6,
        )
        self.assertAlmostEqual(record["metres_per_unit"], 3.2)
        self.assertEqual(record["valid_frames"], 3)

    def test_scale_needs_three_valid_frames(self) -> None:
        with self.assertRaises(ValueError):
            estimate_scale(np.array([0.5, np.nan]), np.array([1.0, 1.0]))


class WidthTest(unittest.TestCase):
    def _walls(self) -> DenseGeometry:
        lateral = np.concatenate([np.full(50, -2.0), np.full(50, 2.0)])
        vertical = np.full(100, 0.1)
        points = np.stack([lateral, vertical, np.ones(100)], axis=-1)
        pixels = np.stack([np.full(100, 200.0), np.full(100, 300.0)], axis=-1)
        return _geometry(
            points=points,
            camera_xyz=points,
            frame_index=np.zeros(100, dtype=np.int32),
            pixels=pixels,
            shape=(518, 518),
        )

    def test_width_is_the_lateral_span(self) -> None:
        path = _straight_path(np.zeros((1, 3)))
        record = width_profile(
            self._walls(),
            path,
            eye_drop_units=0.4,
            scale=4.0,
            height_low_eye=0.0,
            height_high_eye=0.25,
        )
        self.assertAlmostEqual(record["median_width_units"], 4.0)
        self.assertAlmostEqual(record["median_width_metres"], 16.0)

    def test_frames_without_wall_points_are_nan(self) -> None:
        geometry = self._walls()
        path = _straight_path(np.zeros((2, 3)))
        record = width_profile(
            geometry,
            path,
            eye_drop_units=0.4,
            scale=4.0,
        )
        self.assertIsNone(record["per_frame_width_metres"][1])


class PathTest(unittest.TestCase):
    def test_straight_path_has_unit_sinuosity(self) -> None:
        path = _straight_path(
            np.array([[0.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, 0.0, 2.0]])
        )
        record = path_metrics(path, scale=2.0)
        self.assertAlmostEqual(record["horizontal_length_metres"], 4.0)
        self.assertAlmostEqual(record["sinuosity"], 1.0)
        self.assertAlmostEqual(record["net_turn_degrees"], 0.0)

    def test_right_angle_turn_is_ninety_degrees(self) -> None:
        path = _straight_path(
            np.array([[0.0, 0.0, 0.0], [0.0, 0.0, 1.0], [1.0, 0.0, 1.0]])
        )
        record = path_metrics(path, scale=1.0)
        self.assertAlmostEqual(record["total_absolute_turn_degrees"], 90.0)
        self.assertAlmostEqual(record["sinuosity"], 2.0 / np.sqrt(2.0), places=5)


class FootprintAndCeilingTest(unittest.TestCase):
    def test_footprint_area_is_positive(self) -> None:
        points = np.array(
            [
                [-1.0, 0.0, -1.0],
                [1.0, 0.0, -1.0],
                [1.0, 0.0, 1.0],
                [-1.0, 0.0, 1.0],
            ]
        )
        geometry = _geometry(
            points=points,
            camera_xyz=points,
            frame_index=np.zeros(len(points), dtype=np.int32),
            pixels=np.zeros((len(points), 2)),
            shape=(518, 518),
        )
        path = _straight_path(np.array([[0.0, 0.0, -1.0], [0.0, 0.0, 1.0]]))
        record = footprint(
            geometry,
            path,
            np.array([1.6, 1.6]),
            scale=1.0,
            cell_size_m=0.25,
            height_band_m=(0.0, 3.0),
            path_radius_m=5.0,
        )
        self.assertGreater(record["occupied_area_m2"], 0.0)
        self.assertGreater(record["occupied_cells"], 0)

    def test_ceiling_is_detected_for_a_horizontal_plane_above(self) -> None:
        rows, cols = np.meshgrid(np.linspace(-1.0, 1.0, 60), np.linspace(-1.0, 1.0, 60))
        points = np.stack(
            [rows.ravel(), np.full(rows.size, -2.0), cols.ravel()], axis=-1
        )
        geometry = _geometry(
            points=points,
            camera_xyz=points,
            frame_index=np.zeros(len(points), dtype=np.int32),
            pixels=np.zeros((len(points), 2)),
            shape=(518, 518),
        )
        path = _straight_path(np.zeros((1, 3)))
        record = ceiling_probe(
            geometry, path, eye_drop_units=0.4, scale=4.0, iterations=300
        )
        self.assertTrue(record["detected"])


if __name__ == "__main__":
    unittest.main()
