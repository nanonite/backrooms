"""GPU-free tests for the append-only dual-route events (#351)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import splat_route_events as events
from register_video_sources import register_video
from video_source_library import SourceLibraryError


def fake_probe(_path: Path) -> dict[str, object]:
    return {
        "width": 1920,
        "height": 1080,
        "fps": 24.0,
        "frame_count": 96,
        "duration_seconds": 4.0,
    }


class RouteEventTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        video_dir = self.root / "data/videos"
        video_dir.mkdir(parents=True)
        video = video_dir / "room.mp4"
        video.write_bytes(b"video bytes")
        self.source_id = register_video(video, self.root, fake_probe)
        self.events_path = (
            self.root
            / "godot_walk/source_library/sources"
            / self.source_id
            / "events.jsonl"
        )

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _read(self) -> list[dict]:
        return [
            json.loads(line)
            for line in self.events_path.read_text(encoding="utf-8").splitlines()
        ]

    def test_events_append_without_rewriting_history(self) -> None:
        before = self.events_path.read_text(encoding="utf-8")
        events.record_authorized(
            self.source_id,
            run_id="run",
            frame_set_sha256="f" * 64,
            routes=["vggt", "colmap_sequential", "colmap_exhaustive"],
            guard_receipt="/runtime/guard.json",
            guard_receipt_sha256="g" * 64,
            root=self.root,
        )
        events.record_started(
            self.source_id,
            run_id="run",
            route="vggt",
            frame_set_sha256="f" * 64,
            frames=20,
            guard_receipt="/runtime/guard.json",
            guard_receipt_sha256="g" * 64,
            root=self.root,
        )
        events.record_result(
            self.source_id,
            run_id="run",
            route={
                "route": "vggt",
                "status": "trained",
                "registered_frames": 20,
                "extracted_frames": 20,
                "registration_fraction": 1.0,
                "gaussian_count": 1000,
                "eval": {"aggregate": {"psnr": 21.0, "ssim": 0.6}},
            },
            root=self.root,
        )
        records = self._read()
        self.assertEqual(records[0]["event_type"], "source_registered")
        self.assertTrue(self.events_path.read_text(encoding="utf-8").startswith(before))
        self.assertEqual([record["sequence"] for record in records], [1, 2, 3, 4])
        self.assertEqual(
            [record["event_type"] for record in records[1:]],
            ["splat_route_authorized", "splat_route_started", "splat_route_result"],
        )
        self.assertEqual(records[1]["payload"]["issue"], "351")
        self.assertEqual(records[3]["payload"]["psnr"], 21.0)
        self.assertEqual(records[3]["payload"]["near"], None)

    def test_unknown_source_is_rejected(self) -> None:
        with self.assertRaises(SourceLibraryError):
            events.record_authorized(
                "video-" + "0" * 16,
                run_id="run",
                frame_set_sha256="f" * 64,
                routes=["vggt"],
                guard_receipt="/runtime/guard.json",
                guard_receipt_sha256="g" * 64,
                root=self.root,
            )


if __name__ == "__main__":
    unittest.main()
