"""Checks for the #405 VGGT extrinsic-convention audit.

These run on the committed receipts in this evidence directory; none of them
needs a GPU or a Godot capture.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import convention_common as common

sys.path.insert(0, str(common.SCRIPTS))
import measure_open_world_vggt as measure
from vggt_scene_geometry import (
    EXTRINSIC_CONVENTION_LEGACY,
    EXTRINSIC_CONVENTION_OPENCV,
    camera_path,
)


def _measurement(source: str, sample: str, convention: str) -> dict:
    suffix = "legacy" if convention == EXTRINSIC_CONVENTION_LEGACY else "opencv"
    return common.read_json(common.MEASUREMENT / source / f"{sample}_{suffix}.json")


class ReproducibilityTest(unittest.TestCase):
    def test_legacy_receipts_match_the_committed_measurements(self) -> None:
        for source, base in common.COMMITTED_MEASUREMENT.items():
            for sample in ("A", "B"):
                with self.subTest(source=source, sample=sample):
                    committed = common.read_json(base / f"{sample}.json")
                    legacy = _measurement(source, sample, EXTRINSIC_CONVENTION_LEGACY)
                    self.assertEqual(
                        [camera["centre_metres"] for camera in committed["cameras"]],
                        [camera["centre_metres"] for camera in legacy["cameras"]],
                    )
                    self.assertEqual(
                        committed["width"]["per_frame_width_metres"],
                        legacy["width"]["per_frame_width_metres"],
                    )
                    self.assertEqual(
                        committed["path"]["horizontal_length_metres"],
                        legacy["path"]["horizontal_length_metres"],
                    )

    def test_measurement_tool_default_convention_is_legacy(self) -> None:
        parser = measure._parser()
        arguments = parser.parse_args(
            ["analyse", "--export-dir", "/tmp/x", "--out", "/tmp/y", "--label", "A"]
        )
        self.assertEqual(arguments.convention, EXTRINSIC_CONVENTION_LEGACY)


class ConventionInvarianceTest(unittest.TestCase):
    def test_waist_widths_are_stable_but_centres_are_not(self) -> None:
        # Local camera-frame quantities barely move: the helper is self-consistent
        # within a frame, so a wrong world frame bends the path without rescaling
        # the measured cross-section.  World camera centres do move.
        receipt = common.read_json(common.RECEIPTS / "measurement_delta.json")
        for entry in receipt["sources"]:
            with self.subTest(source=entry["source"], sample=entry["sample"]):
                waist = entry["width"]["waist"]
                self.assertLessEqual(waist["max_abs_change_m"], 0.07)
                self.assertLessEqual(waist["max_relative_change"], 0.01)
                legacy = _measurement(
                    entry["source"], entry["sample"], EXTRINSIC_CONVENTION_LEGACY
                )
                opencv = _measurement(
                    entry["source"], entry["sample"], EXTRINSIC_CONVENTION_OPENCV
                )
                left = np.array(
                    [camera["centre_metres"] for camera in legacy["cameras"]]
                )
                right = np.array(
                    [camera["centre_metres"] for camera in opencv["cameras"]]
                )
                self.assertGreater(
                    float(np.max(np.linalg.norm(right - left, axis=1))), 0.01
                )

    def test_opencv_up_is_the_transposed_world_axis(self) -> None:
        rotation = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
        pose = np.eye(3, 4)
        pose[:3, :3] = rotation
        pose[0, 3] = 1.0
        path = camera_path(pose[None], convention=EXTRINSIC_CONVENTION_OPENCV)
        np.testing.assert_allclose(path.ups[0], rotation.T @ np.array([0.0, -1.0, 0.0]))
        np.testing.assert_allclose(path.centres[0], -rotation.T @ pose[:, 3])


class LoftDeltaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.receipt = common.read_json(common.RECEIPTS / "loft_delta.json")
        cls.pairs = {row["loft"]: row for row in cls.receipt["pairs"]}

    def test_every_listed_loft_was_rebuilt(self) -> None:
        self.assertEqual(
            set(self.pairs),
            {
                "canyon-loft-v1",
                "canyon-loft-v2",
                "hall-loft-v1",
                "cathedral-loft-v1-vggt",
                "cathedral-loft-v1-colmap",
            },
        )

    def test_canyon_lofts_keep_their_authored_stations(self) -> None:
        for loft in ("canyon-loft-v1", "canyon-loft-v2"):
            row = self.pairs[loft]
            self.assertEqual(row["station_displacement_m"]["max"], 0.0)
            self.assertLess(row["waist_m"]["max_station_change_m"], 0.02)
            self.assertEqual(
                row["g4"]["triangle_count"][0], row["g4"]["triangle_count"][1]
            )

    def test_hall_path_stations_move_but_g4_holds(self) -> None:
        row = self.pairs["hall-loft-v1"]
        self.assertGreater(row["station_displacement_m"]["median"], 1.0)
        self.assertEqual(row["g4"]["triangle_count"], [2400, 2400])
        self.assertLess(
            abs(row["g4"]["waist_min_m"][1] - row["g4"]["waist_min_m"][0]), 0.01
        )
        self.assertLess(
            abs(
                row["g4"]["max_dihedral_degrees"][1]
                - row["g4"]["max_dihedral_degrees"][0]
            ),
            0.05,
        )

    def test_cathedral_vggt_stations_move_less_than_two_metres(self) -> None:
        row = self.pairs["cathedral-loft-v1-vggt"]
        self.assertLess(row["station_displacement_m"]["median"], 1.0)
        self.assertLess(row["station_displacement_m"]["max"], 2.0)
        self.assertEqual(row["g4"]["triangle_count"], [2832, 2832])

    def test_candidate_specs_record_the_fixed_convention(self) -> None:
        for spec in sorted(common.ROOMS.rglob("geometry_spec*.json")):
            payload = common.read_json(spec)
            self.assertEqual(
                payload["convention_audit"]["extrinsic_convention"],
                EXTRINSIC_CONVENTION_OPENCV,
                spec,
            )


if __name__ == "__main__":
    unittest.main()
