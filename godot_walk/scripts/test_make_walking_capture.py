"""GPU-free tests for walking-baseline render captures (#355)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

from make_walking_capture import (
    PRESETS,
    CaptureError,
    path_plan,
    sha256_file,
    validate,
)


class PathPlanTests(unittest.TestCase):
    def test_chevron_corridor_walks_fifteen_metres(self) -> None:
        plan = path_plan("chevron_corridor_z", 96, (1920, 1080))
        self.assertEqual(plan["travel_metres"], 15.0)
        self.assertEqual(plan["frames"], 96)
        self.assertEqual(plan["resolution"], [1920, 1080])
        start, end = plan["waypoints"]
        self.assertEqual(start["position"], [0.0, 1.6, 9.0])
        self.assertEqual(end["position"], [0.0, 1.6, -6.0])

    def test_corridor_splat_walks_eight_metres_along_x(self) -> None:
        plan = path_plan("corridor_splat_x", 90, (1920, 1080))
        self.assertEqual(plan["travel_metres"], 8.2)
        start, end = plan["waypoints"]
        self.assertLess(start["position"][0], end["position"][0])
        self.assertAlmostEqual(start["position"][1], -0.071)

    def test_look_ahead_follows_travel_direction(self) -> None:
        plan = path_plan("chevron_corridor_z", 10, (640, 480))
        start = plan["waypoints"][0]
        self.assertEqual(start["look_at"][0], 0.0)
        self.assertLess(start["look_at"][2], start["position"][2])


class ValidateTests(unittest.TestCase):
    def _manifest(self, directory: Path, count: int, size: tuple[int, int]) -> dict:
        captures = []
        for index in range(count):
            path = directory / f"frame_{index:04d}.png"
            Image.new("RGB", size, (index, index, index)).save(path)
            captures.append(
                {
                    "index": index,
                    "file": path.name,
                    "path": str(path),
                    "sha256": sha256_file(path),
                    "position": [0.0, 0.0, 0.0],
                    "look_at": [0.0, 0.0, 1.0],
                }
            )
        return {"engine_version": "4.6.3", "captures": captures}

    def test_validate_accepts_matching_frames(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            manifest = self._manifest(directory, 3, (64, 48))
            (directory / "frames_manifest.json").write_text(json.dumps(manifest))
            plan = path_plan("chevron_corridor_z", 3, (64, 48))
            provenance = validate(
                directory,
                plan,
                preset="chevron_corridor_z",
                config=PRESETS["chevron_corridor_z"],
                frames=3,
            )
            self.assertEqual(provenance["frames"], 3)
            self.assertEqual(len(provenance["frames_detail"]), 3)
            self.assertEqual(provenance["resolution"], [64, 48])
            self.assertEqual(len(provenance["frame_set_sha256"]), 64)

    def test_validate_rejects_wrong_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            manifest = self._manifest(directory, 2, (32, 32))
            (directory / "frames_manifest.json").write_text(json.dumps(manifest))
            plan = path_plan("chevron_corridor_z", 2, (64, 48))
            with self.assertRaises(CaptureError):
                validate(
                    directory,
                    plan,
                    preset="chevron_corridor_z",
                    config=PRESETS["chevron_corridor_z"],
                    frames=2,
                )

    def test_validate_rejects_missing_frame(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            manifest = self._manifest(directory, 3, (64, 48))
            Path(manifest["captures"][1]["path"]).unlink()
            (directory / "frames_manifest.json").write_text(json.dumps(manifest))
            plan = path_plan("chevron_corridor_z", 3, (64, 48))
            with self.assertRaises(CaptureError):
                validate(
                    directory,
                    plan,
                    preset="chevron_corridor_z",
                    config=PRESETS["chevron_corridor_z"],
                    frames=3,
                )


if __name__ == "__main__":
    unittest.main()
