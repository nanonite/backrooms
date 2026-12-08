"""Tests for the VGGT point-observation attach helper."""

import sys
from pathlib import Path

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPT_DIR))

from attach_vggt_point_observations import vggt_pixel_to_image


def test_centred_square_maps_to_image_centre():
    assert vggt_pixel_to_image(np.array([259.0, 259.0]), 1920, 1080) == (960.0, 540.0)


def test_left_edge_maps_to_image_left_edge():
    x, y = vggt_pixel_to_image(np.array([0.0, 259.0]), 1920, 1080)
    assert x == 0.0
    assert y == 540.0


def test_scaling_is_uniform_and_crops_square_to_wide_frame():
    x, y = vggt_pixel_to_image(np.array([259.0, 0.0]), 1920, 1080)
    assert x == 960.0
    assert y == 540.0 - 259.0 * (1920.0 / 518.0)
    assert y < 0.0
