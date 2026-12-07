"""GPU-free tests for the full-extent route stage (#355)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

from splat_full_extent_stage import (
    FullExtentError,
    _materialise_filtered,
    materialise_frames,
    parse_captures,
)
from splat_route_scoring import FrameSpec, plan_frames


def _write_capture(directory: Path, count: int) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    captures = []
    for index in range(count):
        path = directory / f"frame_{index:04d}.png"
        Image.new("RGB", (32, 32), (index, 0, 0)).save(path)
        captures.append(
            {
                "index": index,
                "file": path.name,
                "path": str(path),
                "sha256": "",
                "position": [0.0, 0.0, 0.0],
                "look_at": [0.0, 0.0, 1.0],
            }
        )
    (directory / "frames_manifest.json").write_text(json.dumps({"captures": captures}))


class ParseCapturesTests(unittest.TestCase):
    def test_parses_name_directory_pairs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            capture = Path(tmp) / "clip"
            _write_capture(capture, 2)
            captures = parse_captures([f"clip={capture}"])
            self.assertEqual(list(captures), ["clip"])
            self.assertEqual(captures["clip"], capture.resolve())

    def test_rejects_directory_without_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(FullExtentError):
            parse_captures([f"clip={tmp}"])

    def test_rejects_malformed_pair(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _write_capture(Path(tmp) / "clip", 2)
            with self.assertRaises(FullExtentError):
                parse_captures([f"{(Path(tmp) / 'clip').as_posix()}"])


class MaterialiseFramesTests(unittest.TestCase):
    def test_links_split_labelled_names(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            capture = Path(tmp) / "capture"
            _write_capture(capture, 10)
            frames = list(plan_frames([0, 3], [6], [8, 9]))
            images = Path(tmp) / "images"
            manifest = materialise_frames(capture, frames, images)
            self.assertEqual(len(manifest["frames"]), 5)
            names = sorted(
                path.name for path in images.iterdir() if path.suffix == ".png"
            )
            self.assertIn("train_00_idx0000.png", names)
            self.assertIn("evalnear_00_idx0006.png", names)
            self.assertIn("evalfar_01_idx0009.png", names)
            self.assertTrue((images / "extraction_manifest.json").is_file())

    def test_refuses_existing_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            capture = Path(tmp) / "capture"
            _write_capture(capture, 4)
            images = Path(tmp) / "images"
            images.mkdir()
            with self.assertRaises(FileExistsError):
                materialise_frames(capture, [FrameSpec(0, "train", 0)], images)


class MaterialiseFilteredTests(unittest.TestCase):
    def test_only_keeps_named_frames(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            images = Path(tmp) / "images"
            images.mkdir()
            for name in ("train_00_idx0000.png", "train_01_idx0005.png"):
                Image.new("RGB", (8, 8)).save(images / name)
            destination = Path(tmp) / "filtered"
            _materialise_filtered(images, destination, {"train_00_idx0000.png"})
            kept = [path.name for path in destination.iterdir()]
            self.assertEqual(kept, ["train_00_idx0000.png"])

    def test_refuses_existing_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            images = Path(tmp) / "images"
            images.mkdir()
            destination = Path(tmp) / "filtered"
            destination.mkdir()
            with self.assertRaises(FileExistsError):
                _materialise_filtered(images, destination, set())


if __name__ == "__main__":
    unittest.main()
