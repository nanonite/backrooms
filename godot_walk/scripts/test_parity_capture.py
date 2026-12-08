"""GPU-free tests for #373's capture measurement."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

from parity_capture import black_tile_stats, png_size


class BlackTileStatsTests(unittest.TestCase):
    def _write(self, directory: Path, pixels: np.ndarray) -> Path:
        path = directory / "frame.png"
        Image.fromarray(pixels.astype(np.uint8), mode="RGB").save(path)
        return path

    def test_flat_grey_frame_has_no_tiles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pixels = np.full((120, 160, 3), 90)
            stats = black_tile_stats(self._write(Path(tmp), pixels))
        self.assertEqual(stats["tile_count"], 0)
        self.assertEqual(stats["black_fraction"], 0.0)
        self.assertEqual(stats["width"], 160)
        self.assertEqual(stats["height"], 120)

    def test_interior_black_square_is_a_tile(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pixels = np.full((120, 160, 3), 90)
            pixels[40:50, 50:60] = 0
            stats = black_tile_stats(self._write(Path(tmp), pixels))
        self.assertEqual(stats["tile_count"], 1)
        self.assertEqual(stats["largest_tile_area"], 100)
        self.assertGreater(stats["black_fraction"], 0.0)

    def test_border_black_region_is_void_not_a_tile(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pixels = np.full((120, 160, 3), 90)
            pixels[:, :40] = 0
            stats = black_tile_stats(self._write(Path(tmp), pixels))
        self.assertEqual(stats["tile_count"], 0)
        self.assertGreater(stats["void_fraction"], 0.2)

    def test_scene_clear_colour_is_not_counted_as_black(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pixels = np.zeros((50, 50, 3), dtype=np.uint8)
            pixels[:, :] = (8, 9, 10)
            stats = black_tile_stats(self._write(Path(tmp), pixels))
        self.assertEqual(stats["black_fraction"], 0.0)
        self.assertEqual(stats["dark_fraction"], 1.0)

    def test_png_size_reads_the_header(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "size.png"
            Image.new("RGB", (96, 54), (1, 2, 3)).save(path)
            self.assertEqual(png_size(path), (96, 54))


if __name__ == "__main__":
    unittest.main()
