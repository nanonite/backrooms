#!/usr/bin/env python3
"""Write the Cathedral Gorge loft spec from its own VGGT measurement.

The candidate is a new room, not an edit of any library room.  Stations are the
20 measured camera centres of sample A, expressed in Godot Y-up metres with the
declared 1.6 m eye-height scale.  Width and height come from the same
measurement; the upper band is clamped to an inward overhang because a slot
canyon narrows with height.  Two specs share this geometry:

``swatch``          the #385 repeatable swatch UV layout, used as the visual
                    baseline of the same mesh;
``unique_two_sided`` the #395 UV layout, used for the fused sheet.

Everything the measurement cannot supply is recorded in
``generation.hand_adjustments``.
"""

from __future__ import annotations

import itertools
import json
import math
from pathlib import Path

import fusion_common as common
import numpy as np

MEASUREMENT_A = common.DERIVED / "measurement/A.json"
MEASUREMENT_B = common.DERIVED / "measurement/B.json"
AGREEMENT = common.DERIVED / "measurement/agreement.json"
ROOM_ROOT = common.EVIDENCE / "rooms"
STATION_COUNT = 20
TRIANGLE_BUDGET = 3000
SAMPLES_PER_STATION_INTERVAL = 3
END_OVERLAP_M = 0.5
#: Declared, not measured.  The #376 VGGT scale anchor is the 1.6 m eye height.
DECLARED_EYE_HEIGHT_M = 1.6
WALL_SECTION_HEIGHT_M = 3.8
FLOOR_CROSS_SECTION_M = 3.0
WALL_SHEET_PX = [2304, 512]
FLOOR_SHEET_PX = [2048, 448]
UNIQUE_WALL_SHEET_PX = [4608, 512]
SWATCH_U_REPEAT_PERIOD_M = 7.2


def smooth(values: list[float], radius: int = 1) -> list[float]:
    smoothed = []
    for index, value in enumerate(values):
        low = max(0, index - radius)
        high = min(len(values), index + radius + 1)
        smoothed.append(float(np.median(values[low:high])))
    return smoothed


def smooth_path(points: np.ndarray, passes: int = 7) -> np.ndarray:
    """Remove VGGT centre jitter before the loft is swept.

    Consecutive headings on the raw sampled path swing by up to 80 degrees over
    a 0.5-1.0 m step.  That is camera-path noise, not a walkable corridor, and a
    ring swept through it folds.  A short edge-padded moving average keeps the
    measured route and the measured arc length while removing the jitter.
    """
    smoothed = points.copy()
    for _ in range(passes):
        padded = np.vstack([smoothed[0], smoothed, smoothed[-1]])
        smoothed = padded[:-2] * 0.25 + padded[1:-1] * 0.5 + padded[2:] * 0.25
    return smoothed


def transform_centres(measurement: dict) -> tuple[np.ndarray, np.ndarray, float]:
    up = np.median(
        np.array([camera["up"] for camera in measurement["cameras"]], dtype=np.float64),
        axis=0,
    )
    rotation = common.rotation_from_up(up)
    centres_units = np.array(
        [camera["centre_units"] for camera in measurement["cameras"]],
        dtype=np.float64,
    )
    scale = float(measurement["scale"]["metres_per_unit"])
    origin = centres_units[0]
    centres = scale * (centres_units - origin) @ rotation.T
    centres[:, 1] += DECLARED_EYE_HEIGHT_M
    centres[:, [0, 2]] = smooth_path(centres[:, [0, 2]])
    return centres, rotation, scale


def path_metrics(positions: np.ndarray) -> dict:
    steps = np.linalg.norm(np.diff(positions[:, [0, 2]], axis=0), axis=1)
    length = float(steps.sum())
    span = float(np.linalg.norm(positions[-1, [0, 2]] - positions[0, [0, 2]]))
    headings = []
    for index in range(len(positions)):
        before = positions[max(index - 1, 0), [0, 2]]
        after = positions[min(index + 1, len(positions) - 1), [0, 2]]
        delta = after - before
        headings.append(math.atan2(float(delta[0]), float(delta[1])))
    turns = [
        math.degrees(math.atan2(math.sin(b - a), math.cos(b - a)))
        for a, b in itertools.pairwise(headings)
    ]
    return {
        "length_m": round(length, 4),
        "span_m": round(span, 4),
        "sinuosity": round(length / max(span, 1e-6), 4),
        "net_turn_degrees": round(sum(turns), 2),
        "total_absolute_turn_degrees": round(sum(abs(turn) for turn in turns), 2),
        "headings_radians": [round(value, 6) for value in headings],
        "steps_m": [round(float(value), 4) for value in steps],
    }


def stations_from_measurement(measurement: dict) -> tuple[list[dict], dict]:
    centres, rotation, scale = transform_centres(measurement)
    widths = smooth(measurement["width"]["per_frame_width_metres"])
    upper = smooth(measurement["width_bands"]["upper"]["per_frame_width_metres"])
    heights = smooth(measurement["wall_height"]["per_frame_total_height_metres"])
    metrics = path_metrics(centres)
    stations = []
    accumulated = 0.0
    for index in range(STATION_COUNT):
        if index > 0:
            accumulated += float(
                np.linalg.norm(centres[index, [0, 2]] - centres[index - 1, [0, 2]])
            )
        waist = float(np.clip(widths[index], 1.35, 2.6))
        upper_width = float(np.clip(upper[index], 0.45, waist * 0.78))
        height = float(np.clip(heights[index], 2.8, 4.4))
        stations.append(
            {
                "index": index,
                "arc_length_m": round(accumulated, 4),
                "position": [
                    round(float(centres[index, 0]), 5),
                    round(float(centres[index, 2]), 5),
                ],
                "heading_radians": metrics["headings_radians"][index],
                "waist_width_m": round(waist, 4),
                "upper_width_m": round(upper_width, 4),
                "floor_width_m": round(float(np.clip(waist, 1.35, 2.6)), 4),
                "visible_wall_height_m": round(height, 4),
                "authored_wall_height_m": round(height, 4),
            }
        )
    return stations, {
        "metres_per_vggt_unit": round(scale, 6),
        "world_up_vggt": [round(float(value), 6) for value in rotation[1]],
        "godot_rotation_rows": [
            [round(float(value), 6) for value in row] for row in rotation
        ],
        "path": metrics,
    }


def matched_poses(stations: list[dict], authored: dict) -> list[dict]:
    length = float(authored["length_m"])
    ids = [
        "spawn_up_corridor",
        "west_wall_strata",
        "bend_mid",
        "east_wall_strata",
        "bend_exit",
    ]
    fractions = [0.0, 0.25, 0.5, 0.75, 1.0]
    poses = []
    for pose_id, fraction in zip(ids, fractions):
        distance = length * fraction
        lower = stations[0]
        upper = stations[-1]
        for index in range(len(stations) - 1):
            if (
                float(stations[index]["arc_length_m"])
                <= distance
                <= float(stations[index + 1]["arc_length_m"])
            ):
                lower, upper = stations[index], stations[index + 1]
                break
        span = max(float(upper["arc_length_m"]) - float(lower["arc_length_m"]), 1e-6)
        ratio = float(
            np.clip((distance - float(lower["arc_length_m"])) / span, 0.0, 1.0)
        )
        x = float(lower["position"][0]) + ratio * (
            float(upper["position"][0]) - float(lower["position"][0])
        )
        z = float(lower["position"][1]) + ratio * (
            float(upper["position"][1]) - float(lower["position"][1])
        )
        heading = float(lower["heading_radians"]) + ratio * (
            float(upper["heading_radians"]) - float(lower["heading_radians"])
        )
        target_distance = min(6.0, max(2.0, length - distance))
        target = [
            x + math.sin(heading) * target_distance,
            1.1,
            z + math.cos(heading) * target_distance,
        ]
        poses.append(
            {
                "id": pose_id,
                "fraction": fraction,
                "eye_height_m": 1.1,
                "position": [round(x, 5), 0.6, round(z, 5)],
                "target": [round(value, 5) for value in target],
            }
        )
    return poses


def loft_block(uv_layout: str) -> dict:
    return {
        "ring_count": (STATION_COUNT - 1) * SAMPLES_PER_STATION_INTERVAL + 3,
        "samples_per_station_interval": SAMPLES_PER_STATION_INTERVAL,
        "end_overlap_m": END_OVERLAP_M,
        "cap_start": False,
        "cap_end": False,
        "rim_lip_m": 0.10,
        "waist_top_m": 1.5,
        "upper_shoulder_m": 2.7,
        "open_sky": {
            "ceiling": "none",
            "sky_start_elevation_degrees": 10.0,
            "sky_end_elevation_degrees": 24.0,
            "horizon_sky_colour_srgb": [0.68, 0.52, 0.40],
            "zenith_sky_colour_srgb": [0.34, 0.55, 0.78],
        },
        "subdivision": {
            "wall_vertices_per_side": 11,
            "lower_segments": 6,
            "waist_to_shoulder_segments": 2,
            "shoulder_to_rim_segments": 2,
            "triangle_budget": TRIANGLE_BUDGET,
            "mode": "bounded subdivision of the measured slot profile",
        },
        "strata": {
            "mode": "deterministic horizontal-layer lateral displacement",
            "seed": 396,
            "layer_spacing_m": 0.82,
            "layer_amplitude_m": 0.085,
            "grain_amplitude_m": 0.008,
            "fine_amplitude_m": 0.002,
            "phase_amplitude_m": 0.04,
            "phase_frequency_u": 4.0,
            "grain_frequency_u": 5.0,
            "grain_frequency_v": 8.0,
            "fine_frequency_u": 13.0,
            "fine_frequency_v": 20.0,
            "applied_offset_bound_m": 0.10,
            "floor_blend_m": 0.16,
            "end_fade_fraction": 0.05,
            "width_scale_fraction": 0.55,
            "width_scale_minimum": 0.25,
        },
        "uv": {
            "uv_layout": uv_layout,
            "mode": "unique two-sided atlas"
            if uv_layout == "unique_two_sided"
            else "repeatable swatch",
            "texture_filter": "nearest",
            "u_repeat_period_m": SWATCH_U_REPEAT_PERIOD_M,
            "wall_section_height_m": WALL_SECTION_HEIGHT_M,
            "floor_cross_section_m": FLOOR_CROSS_SECTION_M,
            "wall_sheet_px": UNIQUE_WALL_SHEET_PX
            if uv_layout == "unique_two_sided"
            else WALL_SHEET_PX,
            "floor_sheet_px": FLOOR_SHEET_PX,
            "wall_cell_world_m": SWATCH_U_REPEAT_PERIOD_M / 9.0,
            "wall_source_px_per_metre": 2304 / SWATCH_U_REPEAT_PERIOD_M,
            "wall_variants": 9,
            "floor_variants": 6,
            "vertical_variant_shift": 0.0,
            "floor_lateral_mirror_repeat": 1,
            "side_ranges": {"left": [0.0, 0.5], "right": [0.5, 1.0]},
        },
        "materials": {
            "floor": "floor_sheet.png",
            "lower_wall": "wall_section_sheet.png",
            "upper_wall": "wall_section_sheet.png",
        },
        "collision": "the same loft mesh as a ConcavePolygonShape3D; no VGGT point cloud",
    }


def build(uv_layout: str) -> dict:
    measurement_a = common.read_json(MEASUREMENT_A)
    measurement_b = common.read_json(MEASUREMENT_B)
    agreement = common.read_json(AGREEMENT)
    stations, transform = stations_from_measurement(measurement_a)
    path = transform["path"]
    authored = {
        "interpolation": "uniform Catmull-Rom through the 20 measured camera centres",
        "length_m": path["length_m"],
        "span_m": path["span_m"],
        "sinuosity": path["sinuosity"],
        "net_turn_degrees": path["net_turn_degrees"],
        "turn_angle_degrees": path["total_absolute_turn_degrees"],
        "sample_count": (STATION_COUNT - 1) * SAMPLES_PER_STATION_INTERVAL + 1,
        "samples_per_station_interval": SAMPLES_PER_STATION_INTERVAL,
        "minimum_nonadjacent_centre_distance_m": 0.0,
        "note": "stations are the measured camera centres, not an authored corridor",
    }
    return {
        "schema_version": 1,
        "issue": 396,
        "candidate_id": "slot-canyon-cathedral-loft-v1",
        "source_id": "peertube-slot-canyon-cathedral-gorge-1080p",
        "source": {
            "clip": str(common.CLIP),
            "clip_sha256": common.sha256_file(common.CLIP),
            "resolution": [1920, 1080],
            "window_frames": [1005, 1155],
            "window_seconds": [33.5, 38.5],
            "licence": "CC BY-SA 4.0; derivative sheets and frames stay in the runtime directory",
            "derivative_policy": "spec, scripts and swatch sheets only in the repo; fused sheets/captures in runtime",
        },
        "stations": stations,
        "authored_path": authored,
        "loft": loft_block(uv_layout),
        "matched_poses": matched_poses(stations, authored),
        "measurement": {
            "label": "cathedral_A",
            "declared_eye_height_m": DECLARED_EYE_HEIGHT_M,
            "metres_per_vggt_unit": transform["metres_per_vggt_unit"],
            "sample_b_metres_per_vggt_unit": float(
                measurement_b["scale"]["metres_per_unit"]
            ),
            "scale_relative_difference": float(
                agreement["scale"]["relative_difference"]
            ),
            "width_median_m": float(measurement_a["width"]["median_width_metres"]),
            "width_correlation_a_vs_b": float(
                agreement["width"]["paired"]["correlation"]
            ),
            "wall_height_median_m": float(
                measurement_a["wall_height"]["median_total_height_metres"]
            ),
            "ceiling_detected": bool(measurement_a["ceiling"]["detected"]),
            "recorded_sinuosity": float(path["sinuosity"]),
            "recorded_net_turn_degrees": float(path["net_turn_degrees"]),
            "recorded_horizontal_length_m": float(path["length_m"]),
            "recorded_visible_height_median_m": float(
                measurement_a["wall_height"]["median_total_height_metres"]
            ),
        },
        "summary": {
            "waist_median_m": round(
                float(np.median([s["waist_width_m"] for s in stations])), 4
            ),
            "upper_median_m": round(
                float(np.median([s["upper_width_m"] for s in stations])), 4
            ),
            "authored_wall_height_min_m": round(
                float(min(s["authored_wall_height_m"] for s in stations)), 4
            ),
            "authored_wall_height_max_m": round(
                float(max(s["authored_wall_height_m"] for s in stations)), 4
            ),
            "triangle_budget": TRIANGLE_BUDGET,
            "open_sky": True,
        },
        "generation": {
            "generator": "slot-canyon spec-driven sweep (the #378-#385 builder family, #395 UV layer)",
            "hand_adjustments": [
                {
                    "change": "window 1005-1155 (33.5-38.5 s) instead of #394's 44.0-48.0 s",
                    "reason": "the ORB/RANSAC probe ranks 33.5-38.5 s as the highest-residual lit slot with both walls and the floor in frame; 44-48 s is dark and close to the wall, where two VGGT samplings disagreed 25 % on scale and had negative width correlation",
                },
                {
                    "change": "upper band clamped to 0.78 of the measured waist",
                    "reason": "the VGGT upper band is noisy (0.19-2.37 m) and a slot canyon narrows with height; the clamp keeps an inward overhang instead of a physical widening",
                },
                {
                    "change": "wall section height declared 3.8 m",
                    "reason": "the measured visible wall height is 3.76 m median (3.76 m in both samplings) and is a lower bound; 3.8 m is the declared section used by the UV table",
                },
                {
                    "change": "scale keeps the 1.6 m eye-height anchor",
                    "reason": "VGGT does not recover metric scale; sample A gives 12.14 m/unit and sample B 10.63 m/unit, a 13.2 % spread that is the declared scale uncertainty",
                },
                {
                    "change": "measured camera path low-pass filtered before the sweep",
                    "reason": "consecutive raw VGGT headings swing by up to 80 degrees over a 0.5-1.0 m step; a ring swept through that jitter folds (16 inverted floor triangles). Two edge-padded 0.25/0.5/0.25 passes remove the jitter and keep the 16 m measured route; the camera poses are bridged to the filtered route with a declared yaw alignment",
                },
            ],
            "uv_layout": uv_layout,
        },
    }


def write(uv_layout: str, destination: Path) -> dict:
    spec = build(uv_layout)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(spec, indent=2) + "\n")
    return spec


def main() -> int:
    common.ensure_runtime()
    rooms = ROOM_ROOT / "cathedral-loft"
    swatch = write("swatch", rooms / "geometry_spec_swatch.json")
    unique = write("unique_two_sided", rooms / "geometry_spec_unique.json")
    common.write_json(
        common.PROVENANCE / "cathedral_spec.json",
        {
            "issue": 396,
            "swatch_spec": str(rooms / "geometry_spec_swatch.json"),
            "unique_spec": str(rooms / "geometry_spec_unique.json"),
            "station_count": len(unique["stations"]),
            "path_length_m": unique["authored_path"]["length_m"],
            "swatch_uv_layout": swatch["loft"]["uv"]["uv_layout"],
            "unique_uv_layout": unique["loft"]["uv"]["uv_layout"],
            "triangle_budget": TRIANGLE_BUDGET,
        },
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
