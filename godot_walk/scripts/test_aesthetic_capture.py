"""Tests for #417 aesthetic measurement, sections and profile fitting."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

from aesthetic_capture import main as capture_main
from aesthetic_luanti_palette import transform_palette
from aesthetic_lut import grade_rgb01, sample_lut
from aesthetic_metrics import frame_metrics
from aesthetic_oklab import (
    kmeans_oklab,
    linear_to_oklab,
    oklab_to_linear,
    srgb_to_linear,
)
from aesthetic_profile import fit_profile
from aesthetic_sections import aggregate_sections, detect_boundaries
from aesthetic_temporal import temporal_summary


class OklabTests(unittest.TestCase):
    def test_round_trip_near_identity(self) -> None:
        colors = np.asarray([[0.2, 0.4, 0.7], [0.9, 0.1, 0.3], [0.5, 0.5, 0.5]])
        linear = srgb_to_linear(colors)
        recovered = oklab_to_linear(linear_to_oklab(linear))
        np.testing.assert_allclose(recovered, linear, atol=1e-6)

    def test_kmeans_finds_two_clusters_with_weights(self) -> None:
        red = np.tile(np.asarray([[0.8, 0.1, 0.1]]), (100, 1))
        blue = np.tile(np.asarray([[0.1, 0.2, 0.8]]), (300, 1))
        palette = kmeans_oklab(np.vstack((red, blue)), k=2, seed=1)
        self.assertEqual(palette["k"], 2)
        weights = sorted(item["weight"] for item in palette["swatches"])
        self.assertAlmostEqual(sum(weights), 1.0, places=3)
        self.assertAlmostEqual(weights[0], 0.25, places=3)
        self.assertAlmostEqual(weights[1], 0.75, places=3)


class MetricTests(unittest.TestCase):
    def test_half_black_half_white_frame(self) -> None:
        pixels = np.zeros((80, 120, 3), dtype=np.uint8)
        pixels[:40] = 255
        metrics, luma = frame_metrics(pixels, palette_k=8)
        self.assertEqual(luma.shape, (40, 60))
        self.assertAlmostEqual(metrics["mean_luma"], 0.5, places=2)
        self.assertAlmostEqual(metrics["black_fraction"], 0.5, places=2)
        self.assertEqual(len(metrics["palette"]["swatches"]), 2)
        self.assertAlmostEqual(metrics["saturation_mean"], 0.0, places=3)
        self.assertLess(metrics["grain_sigma"], 0.01)

    def test_key_colour_frame_reports_warm_tint_and_high_chroma(self) -> None:
        pixels = np.zeros((64, 64, 3), dtype=np.uint8)
        pixels[:, :] = (220, 150, 60)
        metrics, _ = frame_metrics(pixels, palette_k=8)
        self.assertGreater(metrics["warm_cool_index"], 0.2)
        self.assertGreater(metrics["oklab_chroma_mean"], 0.05)
        self.assertEqual(metrics["contrast_std"], 0.0)
        self.assertIsNotNone(metrics["cct"]["cct_kelvin"])

    def test_vignette_dark_edges_are_detected(self) -> None:
        height, width = 90, 120
        y = np.linspace(-1.0, 1.0, height)[:, None]
        x = np.linspace(-1.0, 1.0, width)[None, :]
        radius = np.sqrt(x * x + y * y) / np.sqrt(2.0)
        values = np.clip(255.0 * (1.0 - 0.8 * radius), 0, 255).astype(np.uint8)
        pixels = np.repeat(values[..., None], 3, axis=2)
        metrics, _ = frame_metrics(pixels, palette_k=8)
        self.assertGreater(metrics["vignette_index"], 0.4)
        self.assertLess(metrics["outer_to_center_ratio"], 0.7)


class SectionAndTemporalTests(unittest.TestCase):
    def _frames(self, count: int = 30) -> list[dict]:
        frames = []
        for index in range(count):
            base = 0.1 if index < 12 else 0.7
            frames.append(
                {
                    "frame_diff": 0.0 if index != 12 else 0.5,
                    "mean_luma": base,
                    "saturation_mean": 0.1,
                    "contrast_std": 0.05,
                    "black_fraction": 0.2 if index < 12 else 0.0,
                    "oklab_mean": [base, 0.0, 0.0],
                    "oklab_chroma_mean": 0.02,
                    "dominant_hue_degrees": 30.0 if index < 12 else 120.0,
                    "luminance_percentiles": {key: base for key in ("p05", "p25", "p50", "p75", "p95")},
                    "palette": {"swatches": [{"oklab": [base, 0.0, 0.0], "hex": "#808080", "weight": 1.0}]},
                    "cct": {"cct_kelvin": 5000.0},
                    "texture": None,
                    "vignette_index": 0.1,
                    "outer_to_center_ratio": 0.9,
                    "grain_sigma": 0.01,
                    "bloom_halo": 0.0,
                    "bright_fraction": 0.0,
                }
            )
        return frames

    def test_cut_detection_and_section_palette(self) -> None:
        frames = self._frames()
        boundaries = detect_boundaries(frames, fps=2.0, min_section_seconds=1.0)
        self.assertEqual(boundaries, [0, 12, 30])
        sections = aggregate_sections(frames, boundaries, fps=2.0)
        self.assertEqual(len(sections), 2)
        self.assertEqual(len(sections[0]["palette"]["swatches"]), 1)
        self.assertEqual(sections[0]["dominant_hue_degrees"], 30.0)
        self.assertAlmostEqual(sections[1]["dominant_hue_shift_degrees"], 90.0)

    def test_flicker_peak_frequency(self) -> None:
        fps = 10.0
        frames = []
        for index in range(100):
            value = 0.5 + 0.1 * np.sin(2 * np.pi * 2.0 * index / fps)
            frames.append(
                {
                    "frame_diff": 0.0,
                    "mean_luma": float(value),
                    "saturation_mean": 0.1,
                    "contrast_std": 0.1,
                    "black_fraction": 0.0,
                }
            )
        temporal = temporal_summary(frames, fps)
        self.assertAlmostEqual(temporal["flicker"]["flicker_peak_hz"], 2.0, places=1)
        self.assertGreater(temporal["flicker"]["flicker_index"], 0.05)


class ProfileTests(unittest.TestCase):
    def _metrics(self) -> dict:
        frames = []
        for index in range(6):
            frames.append(
                {
                    "mean_luma": 0.32,
                    "saturation_mean": 0.08,
                    "oklab_chroma_mean": 0.025,
                    "oklab_mean": [0.42, 0.005, -0.01],
                    "luminance_percentiles": {
                        "p05": 0.05, "p25": 0.16, "p50": 0.30, "p75": 0.47, "p95": 0.72
                    },
                    "haze_rgb": [0.42, 0.43, 0.45],
                    "outer_to_center_ratio": 0.8,
                    "vignette_index": 0.22,
                    "radial_slope": -0.1,
                    "grain_sigma": 0.012,
                    "bloom_halo": 0.03,
                    "bright_fraction": 0.02,
                }
            )
        palette = {"swatches": [
            {"hex": "#2f3236", "oklab": [0.32, 0.002, -0.006], "weight": 0.6},
            {"hex": "#8a8b8c", "oklab": [0.62, 0.004, -0.012], "weight": 0.4},
        ]}
        return {
            "tool_version": "0.1.0",
            "label": "synthetic",
            "source": {"sha256": "abc"},
            "summary": {
                "global_palette": palette,
                "oklab_chroma_mean": 0.025,
                "luminance_percentiles": {
                    "p05": 0.05, "p25": 0.16, "p50": 0.30, "p75": 0.47, "p95": 0.72
                },
                "haze_rgb": [0.42, 0.43, 0.45],
                "outer_to_center_ratio": 0.8,
                "vignette_index": 0.22,
                "radial_slope": -0.1,
                "grain_sigma": 0.012,
            },
            "sections": [],
            "frames": frames,
        }

    def test_fit_profile_contains_lut_and_curves(self) -> None:
        profile = fit_profile(self._metrics(), "test_profile", "synthetic test")
        self.assertEqual(profile["schema_version"], 1)
        self.assertEqual(profile["review_status"], "proposed")
        self.assertEqual(profile["lut"]["size"], 9)
        self.assertEqual(len(profile["lut"]["values"]), 9**3 * 3)
        self.assertEqual(len(profile["palette"]["swatches"]), 2)
        self.assertGreater(profile["fog"]["density"], 0.0)
        self.assertEqual(profile["fog"]["color_hex"], "#6b6e73")
        self.assertGreater(profile["vignette"]["strength_0_1"], 0.0)
        self.assertGreater(profile["grain"]["sigma_luma"], 0.0)

    def test_lut_matches_analytical_grade(self) -> None:
        profile = fit_profile(self._metrics(), "test_profile", "synthetic test")
        rng = np.random.default_rng(7)
        colors = rng.random((40, 3))
        via_lut = sample_lut(colors, profile["lut"])
        direct = grade_rgb01(
            colors, profile["grade"]["tone_curve"], profile["grade"]
        )
        self.assertLess(float(np.abs(via_lut - direct).mean()), 0.03)


class LuantiPaletteTests(unittest.TestCase):
    def test_palette_transform_writes_mapping_and_copy(self) -> None:
        profile = fit_profile(ProfileTests()._metrics(), "test_profile", "synthetic test")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "voxel_palette.png"
            pixels = np.zeros((16, 16, 3), dtype=np.uint8)
            for index in range(256):
                pixels[index // 16, index % 16] = (index, 255 - index, index // 2)
            Image.fromarray(pixels, mode="RGB").save(source)
            out_png = root / "mapped_palette.png"
            payload = transform_palette(source, profile, out_png, root / "mapping.json")
            self.assertEqual(payload["pixel_count"], 256)
            self.assertEqual(payload["width"], 16)
            self.assertTrue(out_png.is_file())
            self.assertNotEqual(np.asarray(Image.open(out_png)).tobytes(), pixels.tobytes())
            saved = json.loads((root / "mapping.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["profile_id"], "test_profile")
            self.assertEqual(len(saved["entries"]), 256)


class CaptureCliTests(unittest.TestCase):
    def test_cli_measures_synthetic_frames_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            frames = root / "frames"
            frames.mkdir()
            for index in range(6):
                bias = 10 if index < 3 else 110
                grid = np.zeros((64, 96, 3), dtype=np.uint8)
                grid[:, :, 0] = np.linspace(bias, bias + 90, 96)[None, :]
                grid[:, :, 1] = np.linspace(bias, bias + 70, 64)[:, None]
                grid[:, :, 2] = bias + index * 3
                Image.fromarray(grid, mode="RGB").save(frames / f"f{index:03d}.png")
            out = root / "out"
            argv = sys.argv
            try:
                sys.argv = [
                    "aesthetic_capture.py", "--frames-dir", str(frames),
                    "--out", str(out), "--fps", "2", "--palette-k", "8",
                ]
                self.assertEqual(capture_main(), 0)
            finally:
                sys.argv = argv
            payload = json.loads((out / "metrics.json").read_text(encoding="utf-8"))
            self.assertEqual(len(payload["frames"]), 6)
            self.assertTrue(8 <= payload["summary"]["global_palette"]["k"] <= 12)
            self.assertTrue((out / "frames.csv").is_file())
            self.assertTrue((out / "plots" / "luminance_over_time.svg").is_file())
            self.assertTrue((out / "plots" / "global_palette.svg").is_file())


if __name__ == "__main__":
    unittest.main()
