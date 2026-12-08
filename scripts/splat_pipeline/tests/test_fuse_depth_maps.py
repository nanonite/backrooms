"""Tests for the manual depth-map fusion helper."""

import sys
from pathlib import Path

import numpy as np
from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPT_DIR))

from fuse_depth_maps import back_project, read_depth_map, sample_depth


class _Rotation:
    def matrix(self):
        return np.identity(3)


class _Pose:
    rotation = _Rotation()
    translation = np.zeros(3)


class _Camera:
    def __init__(self, width, height, focal):
        self.width = width
        self.height = height
        self.focal = focal

    def cam_from_img(self, pixels):
        pixels = np.asarray(pixels, dtype=np.float64)
        centre = np.array([self.width / 2.0, self.height / 2.0])
        return (pixels - centre) / self.focal


class _View:
    def __init__(self, image_path):
        self.camera = _Camera(4, 4, 2.0)
        self.cam_from_world = _Pose()
        self.image_path = image_path


def _write_depth(path: Path, depth: np.ndarray) -> None:
    height, width = depth.shape
    header = f"{width}&{height}&1&".encode("ascii")
    path.write_bytes(header + depth.astype("<f4").tobytes())


def test_read_depth_map_round_trip(tmp_path):
    depth = np.array([[0.0, 1.0], [2.0, 3.0]], dtype=np.float32)
    path = tmp_path / "depth.photometric.bin"
    _write_depth(path, depth)
    assert np.allclose(read_depth_map(path), depth)


def test_sample_depth_clips_outside_pixels():
    depth = np.array([[1.0, 2.0], [3.0, 4.0]], dtype=np.float32)
    pixels = np.array([[0.4, 0.4], [-1.0, 0.0], [1.0, 5.0]], dtype=np.float64)
    values = sample_depth(depth, pixels)
    assert values[0] == 1.0
    assert values[1] == 0.0
    assert values[2] == 0.0


def test_back_project_returns_camera_z_at_image_centre(tmp_path):
    image_path = tmp_path / "frame.png"
    Image.new("RGB", (4, 4), (10, 20, 30)).save(image_path)
    depth = np.zeros((4, 4), dtype=np.float32)
    depth[2, 2] = 2.0
    view = _View(image_path)
    points, colours, depths = back_project(view, depth, stride=1, max_depth=10.0)
    assert len(points) == 1
    assert np.allclose(points[0], [0.0, 0.0, 2.0])
    assert np.allclose(depths, [2.0])
    assert tuple(colours[0]) == (10, 20, 30)
