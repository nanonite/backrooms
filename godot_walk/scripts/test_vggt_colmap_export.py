"""Unit tests for the VGGT -> COLMAP export helpers (no GPU)."""

from __future__ import annotations

import struct
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from vggt_colmap_export import (
    ExportFrame,
    confidence_summary,
    rotation_matrix_to_quaternion,
    scaled_pinhole_params,
    select_dense_points,
    write_colmap_model,
    write_points_ply,
)


def _rotation_z(angle: float) -> np.ndarray:
    cos, sin = np.cos(angle), np.sin(angle)
    return np.array([[cos, -sin, 0.0], [sin, cos, 0.0], [0.0, 0.0, 1.0]])


def _quaternion_to_rotation(quaternion: np.ndarray) -> np.ndarray:
    w, x, y, z = quaternion
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


class RotationTests(unittest.TestCase):
    def test_quaternion_round_trip(self) -> None:
        for angle in (0.0, 0.3, np.pi / 2, np.pi, -2.5):
            rotation = _rotation_z(angle)
            quaternion = rotation_matrix_to_quaternion(rotation)
            self.assertAlmostEqual(float(np.linalg.norm(quaternion)), 1.0, places=9)
            np.testing.assert_allclose(
                _quaternion_to_rotation(quaternion), rotation, atol=1e-9
            )

    def test_quaternion_handles_180_degree_rotations(self) -> None:
        rotations = [np.diag([1.0, -1.0, -1.0]), np.diag([-1.0, 1.0, -1.0])]
        for rotation in rotations:
            quaternion = rotation_matrix_to_quaternion(rotation)
            np.testing.assert_allclose(
                _quaternion_to_rotation(quaternion), rotation, atol=1e-9
            )


class IntrinsicTests(unittest.TestCase):
    def test_intrinsics_scale_to_original_pixels(self) -> None:
        camera = np.array([[518.0, 0.0, 259.0], [0.0, 518.0, 259.0], [0.0, 0.0, 1.0]])
        frame = ExportFrame("frame.png", np.eye(3, 4), camera, 1920, 1080)
        fx, fy, cx, cy = scaled_pinhole_params(frame)
        scale = 1920.0 / 518.0
        self.assertAlmostEqual(fx, 518.0 * scale, places=6)
        self.assertAlmostEqual(fy, 518.0 * scale, places=6)
        self.assertAlmostEqual(cx, 960.0, places=6)
        self.assertAlmostEqual(cy, 540.0, places=6)


class PointSelectionTests(unittest.TestCase):
    def _cloud(self, frames: int = 3, size: int = 4) -> tuple:
        confidence = np.zeros((frames, size, size), dtype=np.float32)
        points = np.zeros((frames, size, size, 3), dtype=np.float32)
        colors = np.zeros((frames, size, size, 3), dtype=np.uint8)
        for frame in range(frames):
            points[frame, ..., 0] = frame
            confidence[frame] = np.linspace(0.0, 1.0, size * size).reshape(size, size)
        return points, confidence, colors

    def test_selection_is_bounded_and_balanced(self) -> None:
        points, confidence, colors = self._cloud()
        valid = np.ones(confidence.shape, dtype=bool)
        xyz, _, frame_index, _ = select_dense_points(
            points, confidence, colors, valid, max_points=12
        )
        self.assertEqual(len(xyz), 12)
        counts = np.bincount(frame_index, minlength=3)
        self.assertTrue(np.all(counts > 0), counts)

    def test_selection_drops_invalid_and_non_finite_points(self) -> None:
        points, confidence, colors = self._cloud()
        valid = np.ones(confidence.shape, dtype=bool)
        valid[1] = False
        points[2, 0, 0] = np.nan
        xyz, _, frame_index, pixel_xy = select_dense_points(
            points, confidence, colors, valid, max_points=30
        )
        self.assertTrue(np.isfinite(xyz).all())
        self.assertFalse(np.any(frame_index == 1))
        nan_selected = (
            (frame_index == 2) & (pixel_xy[:, 0] == 0) & (pixel_xy[:, 1] == 0)
        )
        self.assertFalse(np.any(nan_selected))

    def test_selection_returns_all_when_fewer_than_budget(self) -> None:
        points, confidence, colors = self._cloud(frames=2, size=2)
        valid = np.ones(confidence.shape, dtype=bool)
        xyz, _, _, _ = select_dense_points(
            points, confidence, colors, valid, max_points=100
        )
        self.assertEqual(len(xyz), 8)


class ColmapWriterTests(unittest.TestCase):
    def _frame(self, name: str, width: int = 1920, height: int = 1080) -> ExportFrame:
        camera = np.array([[900.0, 0.0, 259.0], [0.0, 900.0, 259.0], [0.0, 0.0, 1.0]])
        pose = np.array(
            [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]]
        )
        return ExportFrame(name, pose, camera, width, height)

    def test_binary_counts_and_values_round_trip(self) -> None:
        frames = [self._frame("a.png"), self._frame("b.png")]
        points = np.array([[0.1, 0.2, 0.3], [1.0, 2.0, 3.0]], dtype=np.float64)
        colors = np.array([[10, 20, 30], [40, 50, 60]], dtype=np.uint8)
        with tempfile.TemporaryDirectory() as directory:
            model = Path(directory) / "sparse" / "0"
            write_colmap_model(model, frames, points, colors)
            self._assert_cameras(model / "cameras.bin", frames)
            self._assert_images(model / "images.bin", frames)
            self._assert_points(model / "points3D.bin", points, colors)

    def _assert_cameras(self, path: Path, frames: list[ExportFrame]) -> None:
        with path.open("rb") as handle:
            count = struct.unpack("<Q", handle.read(8))[0]
            self.assertEqual(count, len(frames))
            for camera_id, frame in enumerate(frames, start=1):
                raw = struct.unpack("<iiQQ", handle.read(24))
                self.assertEqual(raw[:2], (camera_id, 1))
                self.assertEqual(raw[2:], (frame.width, frame.height))
                params = struct.unpack("<dddd", handle.read(32))
                self.assertAlmostEqual(params[0], 900.0 * 1920.0 / 518.0, places=4)
                self.assertEqual(params[2:], (960.0, 540.0))

    def _assert_images(self, path: Path, frames: list[ExportFrame]) -> None:
        with path.open("rb") as handle:
            count = struct.unpack("<Q", handle.read(8))[0]
            self.assertEqual(count, len(frames))
            for image_id, frame in enumerate(frames, start=1):
                self.assertEqual(struct.unpack("<i", handle.read(4))[0], image_id)
                quaternion = struct.unpack("<dddd", handle.read(32))
                np.testing.assert_allclose(quaternion, (1.0, 0.0, 0.0, 0.0))
                np.testing.assert_allclose(
                    struct.unpack("<ddd", handle.read(24)), (0.0, 0.0, 0.0)
                )
                self.assertEqual(struct.unpack("<i", handle.read(4))[0], image_id)
                name = b""
                while (char := handle.read(1)) != b"\x00":
                    name += char
                self.assertEqual(name.decode(), frame.name)
                self.assertEqual(struct.unpack("<Q", handle.read(8))[0], 0)

    def _assert_points(
        self, path: Path, points: np.ndarray, colors: np.ndarray
    ) -> None:
        with path.open("rb") as handle:
            count = struct.unpack("<Q", handle.read(8))[0]
            self.assertEqual(count, len(points))
            for index, (xyz, rgb) in enumerate(zip(points, colors), start=1):
                raw = struct.unpack("<QdddBBBd", handle.read(43))
                self.assertEqual(raw[0], index)
                np.testing.assert_allclose(raw[1:4], xyz)
                self.assertEqual(raw[4:7], tuple(int(value) for value in rgb))
                self.assertEqual(struct.unpack("<Q", handle.read(8))[0], 0)

    def test_points_ply_header(self) -> None:
        points = np.array([[1.0, 2.0, 3.0]], dtype=np.float64)
        colors = np.array([[1, 2, 3]], dtype=np.uint8)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "points.ply"
            write_points_ply(path, points, colors)
            raw = path.read_bytes()
            self.assertTrue(raw.startswith(b"ply\nformat binary_little_endian 1.0\n"))
            self.assertIn(b"element vertex 1\n", raw)


class ConfidenceSummaryTest(unittest.TestCase):
    def test_reports_each_frame_and_drops_the_singleton_axis(self) -> None:
        confidence = np.array(
            [
                [[1.0, 2.0], [3.0, np.inf]],
                [[5.0, 5.0], [5.0, 5.0]],
            ]
        )
        summary = confidence_summary(confidence[..., None])
        self.assertEqual(len(summary), 2)
        self.assertEqual(summary[0]["median"], 2.0)
        self.assertEqual(summary[0]["finite_fraction"], 0.75)
        self.assertEqual(summary[1]["mean"], 5.0)
        self.assertEqual(summary[1]["min"], 5.0)

    def test_rejects_an_unexpected_shape(self) -> None:
        with self.assertRaises(ValueError):
            confidence_summary(np.zeros((2, 3)))

    def test_empty_finite_frame_is_marked(self) -> None:
        summary = confidence_summary(np.full((1, 2, 2), np.nan))
        self.assertIsNone(summary[0]["median"])
        self.assertEqual(summary[0]["finite_fraction"], 0.0)


if __name__ == "__main__":
    unittest.main()
