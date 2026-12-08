"""GPU-free tests for #374's mesh polish evidence builder."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_mesh_polish_walk import MESH_FLOOR_M, runtime_scene_source, spawn_eye_and_yaw
from parity_poses import (
    EYE_HEIGHT_M,
    LaneMapping,
    library_pose_document,
    matched_pose_document,
)


def _identity_mapping() -> LaneMapping:
    return LaneMapping(
        rotation=np.identity(3),
        scale=1.0,
        translation=np.zeros(3),
        residual_m=np.zeros(3),
        camera_count=3,
    )


class MeshPoseDocumentTest(unittest.TestCase):
    def test_floor_zero_matches_the_library_poses(self):
        self.assertEqual(
            matched_pose_document(_identity_mapping(), 0.0)["poses"],
            library_pose_document()["poses"],
        )

    def test_eye_is_one_point_one_metres_above_the_mesh_floor(self):
        document = matched_pose_document(_identity_mapping(), MESH_FLOOR_M)
        for pose in document["poses"]:
            self.assertAlmostEqual(pose["eye"][1], MESH_FLOOR_M + EYE_HEIGHT_M, places=6)


class SpawnTest(unittest.TestCase):
    def test_spawn_uses_the_mid_camera_and_faces_the_walk(self):
        centres = np.array(
            [[0.0, 0.0, 10.0], [0.0, 0.0, 5.0], [0.0, 0.0, 0.0]], dtype=np.float64
        )
        eye, yaw = spawn_eye_and_yaw(centres)
        self.assertEqual(eye[:2], [0.0, MESH_FLOOR_M + EYE_HEIGHT_M])
        self.assertEqual(eye[2], 5.0)
        self.assertAlmostEqual(yaw, 0.0)

    def test_spawn_yaw_follows_a_diagonal_walk(self):
        centres = np.array(
            [[0.0, 0.0, 0.0], [1.0, 0.0, 1.0], [2.0, 0.0, 2.0]], dtype=np.float64
        )
        _, yaw = spawn_eye_and_yaw(centres)
        self.assertAlmostEqual(yaw, np.arctan2(-1.0, -1.0))


class RuntimeSceneTest(unittest.TestCase):
    def test_scene_references_the_runtime_loader_and_glb(self):
        source = runtime_scene_source([1.0, 2.0, 3.0], 0.5, "example_scene")
        self.assertIn('path="res://scripts/mesh_scene_runtime.gd"', source)
        self.assertIn(
            'scene_glb = "res://generated_mesh_scenes/example_scene/scene.glb"', source
        )
        self.assertIn("spawn_eye = Vector3(1.000000, 2.000000, 3.000000)", source)
        self.assertIn("spawn_yaw = 0.500000", source)
        self.assertIn("psx_post_effect.gd", source)


if __name__ == "__main__":
    unittest.main()
