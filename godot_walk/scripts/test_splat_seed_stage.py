"""GPU-free tests for the training-seed variance stage (#371)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from splat_seed_stage import (
    SeedStageError,
    parse_routes,
    parse_seeds,
    retained_sets,
    retained_summary,
    seed_scene_directory,
    source_inputs,
)

CLIP = "chevron_cross_corridor_z"


def _frame(index: int, group: str, order: int) -> dict[str, object]:
    return {
        "filename": f"{group}_{order:02d}_idx{index:04d}.png",
        "group": group,
        "order": order,
        "source_index": index,
    }


def _write_tree(root: Path, route_paths: dict[str, str]) -> dict[str, object]:
    """Create a #355-shaped clip directory and return its route record."""
    run_root = root / "2026-12-07-vggt-full"
    clip_dir = run_root / CLIP
    images = clip_dir / "images"
    freeview_images = clip_dir / "images_vggt_freeview"
    images.mkdir(parents=True)
    freeview_images.mkdir(parents=True)
    (images / "train_00_idx0000.png").write_bytes(b"frame")
    (images / "train_01_idx0005.png").write_bytes(b"frame")
    for name in ("train_00_idx0000.png", "train_01_idx0005.png"):
        (freeview_images / name).write_bytes((images / name).read_bytes())
    filter_dir = clip_dir / "run" / "filter"
    filter_dir.mkdir(parents=True)
    (filter_dir / "vggt_freeview_report.json").write_text(
        json.dumps({"algorithm": "freeview", "rejected_frame_ids": []})
    )
    routes = []
    for label, path in route_paths.items():
        sparse = clip_dir / "run" / "datasets" / label / "sparse" / "0"
        sparse.mkdir(parents=True)
        for name in ("cameras.bin", "images.bin", "points3D.bin"):
            (sparse / name).write_bytes(b"model")
        routes.append(
            {
                "route": label,
                "status": "trained",
                "sparse_model": path,
            }
        )
    return {
        "clip": CLIP,
        "run_id": "2026-12-07-vggt-full",
        "source": {"source_id": f"render-capture-{CLIP}", "source_path": "/tmp/x"},
        "frame_set": {
            "frames": [_frame(0, "train", 0), _frame(5, "train", 1)],
        },
        "routes": routes,
    }


class ParseSeedsTests(unittest.TestCase):
    def test_reads_comma_and_space_separated_seeds(self) -> None:
        self.assertEqual(parse_seeds("42,101 202"), [42, 101, 202])

    def test_rejects_duplicates(self) -> None:
        with self.assertRaises(Exception):
            parse_seeds("42,42")

    def test_rejects_negative(self) -> None:
        with self.assertRaises(Exception):
            parse_seeds("-1")

    def test_rejects_empty(self) -> None:
        with self.assertRaises(Exception):
            parse_seeds("  ")


class ParseRoutesTests(unittest.TestCase):
    def test_accepts_the_known_labels(self) -> None:
        self.assertEqual(parse_routes("vggt,vggt_freeview"), ["vggt", "vggt_freeview"])

    def test_rejects_unknown_label(self) -> None:
        with self.assertRaises(Exception):
            parse_routes("robustvggt")


class SeedSceneDirectoryTests(unittest.TestCase):
    def test_names_encode_label_and_seed(self) -> None:
        self.assertEqual(
            seed_scene_directory(CLIP, "vggt_freeview", 202),
            f"{CLIP}_vggt_freeview_seed202",
        )


class RetainedSetsTests(unittest.TestCase):
    def test_identical_inputs_are_proven_by_hash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = _write_tree(
                root,
                {
                    "vggt": "2026-12-07-vggt-full/" + CLIP + "/run/datasets/vggt/sparse/0",
                    "vggt_freeview": "2026-12-07-vggt-full/"
                    + CLIP
                    + "/run/datasets/vggt_freeview/sparse/0",
                },
            )
            clip_dir = root / "2026-12-07-vggt-full" / CLIP
            evidence = retained_sets(record, clip_dir, root)
            self.assertTrue(evidence["identical_retained_set"])
            self.assertEqual(evidence["frame_count"], 2)
            self.assertEqual(evidence["labels"]["vggt_freeview"]["rejected_frames"], [])

    def test_different_frames_are_not_identical(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = _write_tree(
                root,
                {
                    "vggt": "2026-12-07-vggt-full/" + CLIP + "/run/datasets/vggt/sparse/0",
                    "vggt_freeview": "2026-12-07-vggt-full/"
                    + CLIP
                    + "/run/datasets/vggt_freeview/sparse/0",
                },
            )
            extra = (
                root / "2026-12-07-vggt-full" / CLIP / "images_vggt_freeview" / "extra.png"
            )
            extra.write_bytes(b"different")
            clip_dir = root / "2026-12-07-vggt-full" / CLIP
            evidence = retained_sets(record, clip_dir, root)
            self.assertFalse(evidence["identical_retained_set"])

    def test_missing_plain_route_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = _write_tree(root, {"vggt_freeview": "x/sparse/0"})
            with self.assertRaises(SeedStageError):
                retained_sets(record, root / "2026-12-07-vggt-full" / CLIP, root)


class SourceInputsTests(unittest.TestCase):
    def test_refuses_a_non_identical_comparison(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = _write_tree(
                root,
                {
                    "vggt": "2026-12-07-vggt-full/" + CLIP + "/run/datasets/vggt/sparse/0",
                    "vggt_freeview": "2026-12-07-vggt-full/"
                    + CLIP
                    + "/run/datasets/vggt_freeview/sparse/0",
                },
            )
            (
                root / "2026-12-07-vggt-full" / CLIP / "images_vggt_freeview" / "extra.png"
            ).write_bytes(b"x")
            with self.assertRaises(SeedStageError):
                source_inputs(record, root / "2026-12-07-vggt-full" / CLIP, root)


class RetainedSummaryTests(unittest.TestCase):
    def test_keeps_hashes_but_not_the_filter_details(self) -> None:
        evidence = {
            "frame_count": 2,
            "frame_names": ["a.png", "b.png"],
            "identical_retained_set": True,
            "sparse_models_identical": True,
            "labels": {
                "vggt": {
                    "rejected_frames": [],
                    "input_matches_plain_vggt": True,
                    "images_sha256": {"a.png": "0" * 64},
                    "sparse_sha256": {"cameras.bin": "1" * 64},
                    "filter_report": "/somewhere/report.json",
                }
            },
        }
        summary = retained_summary(evidence)
        self.assertTrue(summary["identical_retained_set"])
        self.assertNotIn("filter_report", summary["labels"]["vggt"])
        self.assertEqual(summary["labels"]["vggt"]["images_sha256"], {"a.png": "0" * 64})


if __name__ == "__main__":
    unittest.main()
