#!/usr/bin/env python3
"""Quantify the legacy-vs-opencv measurement delta per source and sampling.

Reads the receipts written by ``remeasure.py`` and emits
``provenance/measurement_delta.json``: per-frame camera-centre displacement,
camera-up rotation, band widths, wall height, path metrics, footprint and the
ceiling probe.  No loft is touched here; this is the measurement-level answer to
"did the stations and widths change?".

Run:
    ~/anaconda3/envs/nerfstudio/bin/python scripts/quantify.py
"""

from __future__ import annotations

import argparse

import convention_common as common
import numpy as np

PREFIX = ("canyon", "hall", "cathedral")
BANDS = ("floor", "waist", "upper")


def _series(values: list[float | None]) -> np.ndarray:
    return np.array([np.nan if value is None else value for value in values])


def _nan_median(values: np.ndarray) -> float | None:
    if not np.isfinite(values).any():
        return None
    return float(np.nanmedian(values))


def _angle_degrees(first: np.ndarray, second: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(first, axis=1) * np.linalg.norm(second, axis=1)
    cosine = np.clip((first * second).sum(axis=1) / norms, -1.0, 1.0)
    return np.degrees(np.arccos(cosine))


def _centre_delta(legacy: dict, opencv: dict) -> dict:
    left = _series([camera["centre_metres"] for camera in legacy["cameras"]])
    right = _series([camera["centre_metres"] for camera in opencv["cameras"]])
    displacement = np.linalg.norm(right - left, axis=1)
    ups = _angle_degrees(
        np.array([camera["up"] for camera in legacy["cameras"]]),
        np.array([camera["up"] for camera in opencv["cameras"]]),
    )
    forwards = _angle_degrees(
        np.array([camera["forward"] for camera in legacy["cameras"]]),
        np.array([camera["forward"] for camera in opencv["cameras"]]),
    )
    return {
        "per_frame_displacement_m": [round(float(value), 4) for value in displacement],
        "median_displacement_m": round(float(np.median(displacement)), 4),
        "max_displacement_m": round(float(np.max(displacement)), 4),
        "per_frame_up_angle_degrees": [round(float(value), 3) for value in ups],
        "median_up_angle_degrees": round(float(np.median(ups)), 3),
        "max_up_angle_degrees": round(float(np.max(ups)), 3),
        "median_forward_angle_degrees": round(float(np.median(forwards)), 3),
        "max_forward_angle_degrees": round(float(np.max(forwards)), 3),
    }


def _width_delta(legacy: dict, opencv: dict) -> dict:
    record: dict[str, object] = {}
    for band in BANDS:
        left = _series(legacy["width_bands"][band]["per_frame_width_metres"])
        right = _series(opencv["width_bands"][band]["per_frame_width_metres"])
        usable = np.isfinite(left) & np.isfinite(right)
        difference = np.abs(right - left)[usable]
        relative = difference / np.maximum(np.abs(left[usable]), 1e-9)
        record[band] = {
            "legacy_median_m": _round(_nan_median(left)),
            "opencv_median_m": _round(_nan_median(right)),
            "median_abs_change_m": _round(
                float(np.median(difference)) if difference.size else None
            ),
            "max_abs_change_m": _round(
                float(np.max(difference)) if difference.size else None
            ),
            "max_relative_change": _round(
                float(np.max(relative)) if relative.size else None
            ),
            "paired_frames": int(usable.sum()),
        }
    return record


def _round(value: float | None) -> float | None:
    if value is None:
        return None
    return round(float(value), 4)


def _path_delta(legacy: dict, opencv: dict) -> dict:
    keys = (
        "horizontal_length_metres",
        "sinuosity",
        "net_turn_degrees",
        "total_absolute_turn_degrees",
    )
    return {
        key: {
            "legacy": _round(legacy["path"].get(key)),
            "opencv": _round(opencv["path"].get(key)),
        }
        for key in keys
    }


def _scalar_delta(legacy: float | None, opencv: float | None) -> dict:
    return {"legacy": _round(legacy), "opencv": _round(opencv)}


def source_delta(source: str, sample: str) -> dict:
    legacy = common.read_json(common.MEASUREMENT / source / f"{sample}_legacy.json")
    opencv = common.read_json(common.MEASUREMENT / source / f"{sample}_opencv.json")
    return {
        "source": source,
        "sample": sample,
        "export_dir": legacy["export_dir"],
        "scale": _scalar_delta(
            legacy["scale"]["metres_per_unit"], opencv["scale"]["metres_per_unit"]
        ),
        "stations": _centre_delta(legacy, opencv),
        "width": _width_delta(legacy, opencv),
        "wall_height": _scalar_delta(
            legacy["wall_height"]["median_total_height_metres"],
            opencv["wall_height"]["median_total_height_metres"],
        ),
        "path": _path_delta(legacy, opencv),
        "footprint_area_m2": _scalar_delta(
            legacy["footprint"]["occupied_area_m2"],
            opencv["footprint"]["occupied_area_m2"],
        ),
        "ceiling": {
            "legacy_detected": legacy["ceiling"]["detected"],
            "opencv_detected": opencv["ceiling"]["detected"],
            "legacy_inlier_fraction": _round(
                legacy["ceiling"]["horizontal_plane_inlier_fraction"]
            ),
            "opencv_inlier_fraction": _round(
                opencv["ceiling"]["horizontal_plane_inlier_fraction"]
            ),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", nargs="*", default=list(PREFIX))
    arguments = parser.parse_args()
    receipt = {
        "schema_version": 1,
        "issue": 405,
        "legacy_convention": "legacy_camera_to_world",
        "opencv_convention": "opencv_world_to_camera",
        "sources": [
            source_delta(source, sample)
            for source in arguments.sources
            for sample in ("A", "B")
        ],
    }
    common.write_json(common.RECEIPTS / "measurement_delta.json", receipt)
    for entry in receipt["sources"]:
        print(
            f"{entry['source']} {entry['sample']}: "
            f"stations median {entry['stations']['median_displacement_m']:.3f} m "
            f"max {entry['stations']['max_displacement_m']:.3f} m; "
            f"up {entry['stations']['median_up_angle_degrees']:.1f} deg; "
            f"waist {entry['width']['waist']['legacy_median_m']:.3f} -> "
            f"{entry['width']['waist']['opencv_median_m']:.3f} m; "
            f"path {entry['path']['horizontal_length_metres']['legacy']:.3f} -> "
            f"{entry['path']['horizontal_length_metres']['opencv']:.3f} m"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
