"""GPU-free tests for #373's matched room poses."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from parity_poses import (
    EYE_HEIGHT_M,
    ROOM_POSES,
    SOURCE_CAPTURE,
    fit_lane_mapping,
    library_pose_document,
    load_source_frame_positions,
    matched_pose_document,
    source_pose_for_world,
)


def _synthetic_path(scale: float = 0.7, offset: float = 2.0) -> tuple:
    source_z = np.linspace(9.0, -6.0, 20)
    source = np.column_stack(
        [np.zeros_like(source_z), np.full_like(source_z, 1.6), source_z]
    )
    world = np.column_stack(
        [
            -scale * source_z + offset,
            np.full_like(source_z, 0.09),
            np.full_like(source_z, -0.05),
        ]
    )
    forwards = np.tile(np.array([1.0, 0.0, 0.0]), (20, 1))
    ups = np.tile(np.array([0.0, 1.0, 0.0]), (20, 1))
    return world, forwards, ups, source


class FitLaneMappingTests(unittest.TestCase):
    def test_recovers_scale_translation_and_axes(self) -> None:
        world, forwards, ups, source = _synthetic_path()
        mapping = fit_lane_mapping(world, forwards, ups, source)
        self.assertAlmostEqual(mapping.scale, 0.7, places=5)
        self.assertAlmostEqual(mapping.residual_rms_m, 0.0, places=6)
        ground = mapping.map_ground(0.0, 9.0)
        self.assertAlmostEqual(ground[0], -4.3, places=5)
        self.assertAlmostEqual(ground[1], -0.05, places=5)

    def test_room_north_maps_to_world_forward(self) -> None:
        mapping = fit_lane_mapping(*_synthetic_path())
        self.assertAlmostEqual(mapping.map_heading(0.0, -1.0)[0], 1.0, places=6)
        self.assertAlmostEqual(mapping.map_heading(0.0, -1.0)[1], 0.0, places=6)

    def test_room_east_maps_to_camera_right(self) -> None:
        mapping = fit_lane_mapping(*_synthetic_path())
        right_x, right_z = mapping.map_heading(1.0, 0.0)
        self.assertAlmostEqual(right_x, 0.0, places=6)
        self.assertAlmostEqual(right_z, 1.0, places=6)

    def test_scale_is_reported_to_four_places(self) -> None:
        world, forwards, ups, source = _synthetic_path(scale=0.657123)
        mapping = fit_lane_mapping(world, forwards, ups, source)
        self.assertEqual(round(mapping.scale, 3), 0.657)


class PoseDocumentTests(unittest.TestCase):
    def test_library_spawn_uses_the_player_eye_and_room_heading(self) -> None:
        document = library_pose_document()
        self.assertEqual(len(document["poses"]), len(ROOM_POSES))
        spawn = document["poses"][0]
        self.assertEqual(spawn["eye"], [0.0, EYE_HEIGHT_M, 8.4])
        self.assertAlmostEqual(spawn["look_at"][2], 8.4 - 4.0, places=5)

    def test_reverse_looks_the_other_way_from_the_same_spot(self) -> None:
        poses = {pose["name"]: pose for pose in library_pose_document()["poses"]}
        self.assertEqual(poses["spawn"]["eye"], poses["reverse"]["eye"])
        self.assertLess(poses["spawn"]["look_at"][2], poses["spawn"]["eye"][2])
        self.assertGreater(poses["reverse"]["look_at"][2], poses["reverse"]["eye"][2])

    def test_matched_document_uses_the_route_floor(self) -> None:
        mapping = fit_lane_mapping(*_synthetic_path())
        document = matched_pose_document(mapping, floor_m=-0.853136)
        for pose in document["poses"]:
            self.assertAlmostEqual(pose["eye"][1], -0.853136 + EYE_HEIGHT_M, places=6)

    def test_inverse_mapping_round_trips(self) -> None:
        mapping = fit_lane_mapping(*_synthetic_path())
        world_x, world_z = mapping.map_ground(3.0, 1.5)
        x, z = source_pose_for_world(mapping, world_x, world_z)
        self.assertAlmostEqual(x, 3.0, places=6)
        self.assertAlmostEqual(z, 1.5, places=6)


class SourceCaptureTests(unittest.TestCase):
    def test_source_capture_spans_the_fifteen_metre_walk(self) -> None:
        positions = load_source_frame_positions(SOURCE_CAPTURE)
        self.assertEqual(len(positions), 96)
        self.assertAlmostEqual(float(positions[0][2]), 9.0, places=6)
        self.assertAlmostEqual(float(positions[95][2]), -6.0, places=6)
        self.assertAlmostEqual(float(positions[0][1]), 1.6, places=6)


if __name__ == "__main__":
    unittest.main()
