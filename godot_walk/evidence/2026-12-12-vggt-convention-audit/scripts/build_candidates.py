#!/usr/bin/env python3
"""Build convention-fixed loft candidates into this evidence tree.

Every candidate is a NEW directory under ``rooms/``; no library room, catalog
entry, ``layout_eligible`` flag or frozen file is edited or replaced.  The
candidate specs are produced by the original generators with only the
measurement receipts swapped for the ``opencv_world_to_camera`` ones, so the
only difference from the committed spec is the extrinsic convention.

Families:

``canyon-loft-v1`` / ``canyon-loft-v2``  widths are measurement-invariant, so
    the station records are copied from the committed spec and only the
    measurement-derived width/height fields are refreshed (mirroring
    ``generate_loft_spec.measured_profile``).  The authored path is unchanged.
``hall-loft-v1``  ``generate_general_loft_spec.build_spec`` with the corrected
    hall measurement; stations are the measured camera centres.
``cathedral-loft-v1``  ``generate_cathedral_spec.build`` with the corrected
    cathedral measurement (VGGT path).
``cathedral-loft-v1-colmap``  ``generate_cathedral_colmap_spec.main`` with the
    corrected measurement (COLMAP path, VGGT scale/width/height).

Run:
    ~/anaconda3/envs/nerfstudio/bin/python scripts/build_candidates.py
"""

from __future__ import annotations

import argparse
import copy
import sys
from pathlib import Path

import convention_common as common

CANYON_SPECS = {
    "canyon-loft-v1": Path(
        "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
        "/slot-canyon-loft-v1/geometry_spec.json"
    ),
    "canyon-loft-v2": Path(
        "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
        "/slot-canyon-loft-v2/geometry_spec.json"
    ),
}
HALL_GENERATOR = Path("godot_walk/evidence/2026-12-09-measured-loft-generalize/scripts")
FUSION_SCRIPTS = Path("godot_walk/evidence/2026-12-10-matched-source-fusion/scripts")
RIM_ALLOWANCE_M = 0.55


def candidate_dir(name: str) -> Path:
    return common.ROOMS / name


def write_spec(name: str, filename: str, spec: dict) -> Path:
    destination = candidate_dir(name) / filename
    common.write_json(destination, spec)
    return destination


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2.0


def canyon_candidate(name: str, committed: Path) -> dict:
    measurement = common.read_json(common.MEASUREMENT / "canyon/A_opencv.json")
    bands = measurement["width_bands"]
    profile = {
        "waist": bands["waist"]["per_frame_width_metres"],
        "floor": bands["floor"]["per_frame_width_metres"],
        "upper": bands["upper"]["per_frame_width_metres"],
        "wall_height": measurement["wall_height"]["per_frame_total_height_metres"],
    }
    spec = copy.deepcopy(common.read_json(common.ROOT / committed))
    for index, station in enumerate(spec["stations"]):
        station["floor_width_m"] = round(float(profile["floor"][index]), 4)
        station["waist_width_m"] = round(float(profile["waist"][index]), 4)
        station["upper_width_m"] = round(float(profile["upper"][index]), 4)
        station["visible_wall_height_m"] = round(
            float(profile["wall_height"][index]), 4
        )
        station["authored_wall_height_m"] = round(
            float(profile["wall_height"][index]) + RIM_ALLOWANCE_M, 4
        )
    waist = [station["waist_width_m"] for station in spec["stations"]]
    upper = [station["upper_width_m"] for station in spec["stations"]]
    floor = [station["floor_width_m"] for station in spec["stations"]]
    heights = [station["authored_wall_height_m"] for station in spec["stations"]]
    summary = spec["summary"]
    summary["waist_median_m"] = round(_median(waist), 4)
    summary["waist_min_m"] = min(waist)
    summary["waist_max_m"] = max(waist)
    summary["floor_median_m"] = round(_median(floor), 4)
    summary["upper_median_m"] = round(_median(upper), 4)
    summary["upper_min_m"] = min(upper)
    summary["upper_max_m"] = max(upper)
    summary["authored_wall_height_min_m"] = min(heights)
    summary["authored_wall_height_max_m"] = max(heights)
    spec["candidate_id"] = f"{name}-convention-fixed"
    _mark_candidate(spec, "canyon/A_opencv.json", committed)
    return spec


def _mark_candidate(spec: dict, receipt: str, committed: Path) -> None:
    spec["convention_audit"] = {
        "issue": 405,
        "extrinsic_convention": "opencv_world_to_camera",
        "measurement_receipt": common.relative(common.MEASUREMENT / receipt),
        "measurement_sha256": common.sha256(common.MEASUREMENT / receipt),
        "committed_spec": common.relative(common.ROOT / committed),
        "committed_spec_sha256": common.sha256(common.ROOT / committed),
        "note": (
            "derivative candidate for the #405 convention audit; not a library "
            "room, not catalogued, not layout_eligible"
        ),
    }


def hall_candidate() -> dict:
    scripts = str(common.ROOT / HALL_GENERATOR)
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import generate_general_loft_spec as hall

    hall.MEASUREMENT_A = common.MEASUREMENT / "hall/A_opencv.json"
    hall.MEASUREMENT_B = common.MEASUREMENT / "hall/B_opencv.json"
    hall.AGREEMENT = common.MEASUREMENT / "hall/agreement_opencv.json"
    spec = hall.build_spec()
    spec["candidate_id"] = "industrial-hall-loft-v1-convention-fixed"
    spec["convention_audit"] = {
        "issue": 405,
        "extrinsic_convention": "opencv_world_to_camera",
        "generator": str(HALL_GENERATOR / "generate_general_loft_spec.py"),
        "measurement_receipt": common.relative(
            common.MEASUREMENT / "hall/A_opencv.json"
        ),
        "measurement_sha256": common.sha256(common.MEASUREMENT / "hall/A_opencv.json"),
        "note": (
            "derivative candidate for the #405 convention audit; not a library "
            "room, not catalogued, not layout_eligible"
        ),
    }
    return spec


def cathedral_candidates() -> dict[str, dict]:
    scripts = str(common.ROOT / FUSION_SCRIPTS)
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import fusion_common
    import generate_cathedral_colmap_spec as colmap
    import generate_cathedral_spec as vggt

    measurements = {
        "a": common.MEASUREMENT / "cathedral/A_opencv.json",
        "b": common.MEASUREMENT / "cathedral/B_opencv.json",
        "agreement": common.MEASUREMENT / "cathedral/agreement_opencv.json",
    }
    vggt.MEASUREMENT_A = measurements["a"]
    vggt.MEASUREMENT_B = measurements["b"]
    vggt.AGREEMENT = measurements["agreement"]
    candidates = {}
    for layout, filename in (
        ("swatch", "geometry_spec_swatch.json"),
        ("unique_two_sided", "geometry_spec_unique.json"),
    ):
        spec = vggt.build(layout)
        spec["candidate_id"] = (
            f"slot-canyon-cathedral-loft-v1-{layout}-convention-fixed"
        )
        _cathedral_audit(spec, layout, "vggt")
        candidates[filename] = spec

    colmap.MEASUREMENT_A = measurements["a"]
    colmap.MEASUREMENT_B = measurements["b"]
    colmap.AGREEMENT = measurements["agreement"]
    colmap.ROOMS = candidate_dir("cathedral-loft-v1-colmap")
    colmap.ROOMS.mkdir(parents=True, exist_ok=True)
    original_provenance = fusion_common.PROVENANCE
    fusion_common.PROVENANCE = common.RECEIPTS / "cathedral-colmap"
    try:
        colmap.main()
    finally:
        fusion_common.PROVENANCE = original_provenance
    for filename, layout in (
        ("geometry_spec_unique_colmap.json", "unique_two_sided"),
        ("geometry_spec_swatch_colmap.json", "swatch"),
    ):
        path = candidate_dir("cathedral-loft-v1-colmap") / filename
        spec = common.read_json(path)
        spec["candidate_id"] = (
            f"slot-canyon-cathedral-loft-v1-colmap-{layout}-convention-fixed"
        )
        _cathedral_audit(spec, layout, "colmap")
        common.write_json(path, spec)
        candidates[f"colmap-{filename}"] = spec
    return candidates


def _cathedral_audit(spec: dict, layout: str, path_source: str) -> None:
    spec["convention_audit"] = {
        "issue": 405,
        "extrinsic_convention": "opencv_world_to_camera",
        "path_source": path_source,
        "uv_layout": layout,
        "measurement_receipt": common.relative(
            common.MEASUREMENT / "cathedral/A_opencv.json"
        ),
        "measurement_sha256": common.sha256(
            common.MEASUREMENT / "cathedral/A_opencv.json"
        ),
        "note": (
            "derivative candidate for the #405 convention audit; not a library "
            "room, not catalogued, not layout_eligible"
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--families",
        nargs="*",
        default=["canyon", "hall", "cathedral"],
        choices=["canyon", "hall", "cathedral"],
    )
    arguments = parser.parse_args()
    if "canyon" in arguments.families:
        for name, committed in CANYON_SPECS.items():
            spec = canyon_candidate(name, committed)
            destination = write_spec(name, "geometry_spec.json", spec)
            print(
                f"{destination.relative_to(common.ROOT)} sha={common.sha256(destination)}"
            )
    if "hall" in arguments.families:
        spec = hall_candidate()
        destination = write_spec("hall-loft-v1", "geometry_spec.json", spec)
        print(
            f"{destination.relative_to(common.ROOT)} sha={common.sha256(destination)}"
        )
    if "cathedral" in arguments.families:
        for filename, spec in cathedral_candidates().items():
            directory = (
                "cathedral-loft-v1-colmap"
                if filename.startswith("colmap-")
                else "cathedral-loft-v1"
            )
            clean_name = filename.removeprefix("colmap-")
            destination = write_spec(directory, clean_name, spec)
            print(
                f"{destination.relative_to(common.ROOT)} sha={common.sha256(destination)}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
