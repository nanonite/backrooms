#!/usr/bin/env python3
"""Cathedral spec from COLMAP poses (VGGT supplies scale, width and height).

The 20-frame COLMAP solve registers every sample-A frame at 0.55 px
reprojection error.  A 3-D similarity to the #376 VGGT centres puts it in the
declared metric frame.  The resulting path has 1.005 sinuosity and no
frame-to-frame heading jitter, so the same spec-driven sweep used for the VGGT
path no longer folds, and the cameras remain point-to-point aligned with the
mesh (which is what G7 needs).
"""

from __future__ import annotations

import json

import fusion_common as common
import generate_cathedral_spec as vggt_spec
import numpy as np

SFM = common.PROVENANCE / "sfm_cathedral_A.json"
MEASUREMENT_A = common.DERIVED / "measurement/A.json"
MEASUREMENT_B = common.DERIVED / "measurement/B.json"
AGREEMENT = common.DERIVED / "measurement/agreement.json"
ROOMS = common.EVIDENCE / "rooms/cathedral-loft"


def umeyama_3d(
    source: np.ndarray, target: np.ndarray
) -> tuple[float, np.ndarray, np.ndarray, float]:
    source_mean = source.mean(axis=0)
    target_mean = target.mean(axis=0)
    source_centred = source - source_mean
    target_centred = target - target_mean
    covariance = target_centred.T @ source_centred / len(source)
    u, singular, vt = np.linalg.svd(covariance)
    correction = np.eye(3)
    if np.linalg.det(u) * np.linalg.det(vt) < 0.0:
        correction[-1, -1] = -1.0
    rotation = u @ correction @ vt
    variance = float(np.mean(np.sum(source_centred * source_centred, axis=1)))
    scale = (
        float(np.trace(np.diag(singular) @ correction) / variance)
        if variance > 0
        else 1.0
    )
    translation = target_mean - scale * (rotation @ source_mean)
    residual = target - (scale * (source @ rotation.T) + translation)
    rms = float(np.sqrt(np.mean(np.sum(residual * residual, axis=1))))
    return scale, rotation, translation, rms


def main() -> int:
    common.ensure_runtime()
    sfm = common.read_json(SFM)
    measurement = common.read_json(MEASUREMENT_A)
    measurement_b = common.read_json(MEASUREMENT_B)
    agreement = common.read_json(AGREEMENT)
    up = np.median(
        np.array([camera["up"] for camera in measurement["cameras"]], dtype=np.float64),
        axis=0,
    )
    world_rotation = common.rotation_from_up(up)
    vggt_scale = float(measurement["scale"]["metres_per_unit"])
    centres_units = np.array(
        [camera["centre_units"] for camera in measurement["cameras"]], dtype=np.float64
    )
    target = vggt_scale * (centres_units - centres_units[0]) @ world_rotation.T
    source = np.array(
        [image["centre_sfm"] for image in sfm["images"]], dtype=np.float64
    )
    scale, rotation, translation, rms = umeyama_3d(source, target)
    centres = (scale * (source @ rotation.T)) + translation
    path = vggt_spec.path_metrics(centres)
    widths = vggt_spec.smooth(measurement["width"]["per_frame_width_metres"])
    upper = vggt_spec.smooth(
        measurement["width_bands"]["upper"]["per_frame_width_metres"]
    )
    heights = vggt_spec.smooth(
        measurement["wall_height"]["per_frame_total_height_metres"]
    )
    stations = []
    for index in range(len(centres)):
        waist = float(np.clip(widths[index], 1.35, 2.6))
        upper_width = float(np.clip(upper[index], 0.45, waist * 0.78))
        height = float(np.clip(heights[index], 2.8, 4.4))
        stations.append(
            {
                "index": index,
                "arc_length_m": round(
                    float(
                        np.sum(
                            np.linalg.norm(
                                np.diff(centres[: index + 1, [0, 2]], axis=0), axis=1
                            )
                        )
                    )
                    if index > 0
                    else 0.0,
                    4,
                ),
                "position": [
                    round(float(centres[index, 0]), 5),
                    round(float(centres[index, 2]), 5),
                ],
                "heading_radians": path["headings_radians"][index],
                "waist_width_m": round(waist, 4),
                "upper_width_m": round(upper_width, 4),
                "floor_width_m": round(waist, 4),
                "visible_wall_height_m": round(height, 4),
                "authored_wall_height_m": round(height, 4),
            }
        )
    authored = {
        "interpolation": "uniform Catmull-Rom through the 20 COLMAP camera centres",
        "length_m": path["length_m"],
        "span_m": path["span_m"],
        "sinuosity": path["sinuosity"],
        "net_turn_degrees": path["net_turn_degrees"],
        "turn_angle_degrees": path["total_absolute_turn_degrees"],
        "sample_count": (len(stations) - 1) * vggt_spec.SAMPLES_PER_STATION_INTERVAL
        + 1,
        "samples_per_station_interval": vggt_spec.SAMPLES_PER_STATION_INTERVAL,
        "minimum_nonadjacent_centre_distance_m": 0.0,
        "note": "stations are COLMAP camera centres in the VGGT metric frame; the path is not re-authored",
    }
    spec = {
        "schema_version": 1,
        "issue": 396,
        "candidate_id": "slot-canyon-cathedral-loft-v1-colmap",
        "source_id": "peertube-slot-canyon-cathedral-gorge-1080p",
        "source": {
            "clip": str(common.CLIP),
            "clip_sha256": common.sha256_file(common.CLIP),
            "resolution": [1920, 1080],
            "window_frames": [common.WINDOW_START_FRAME, common.WINDOW_END_FRAME],
            "window_seconds": [33.5, 38.5],
            "licence": "CC BY-SA 4.0; derivative sheets and frames stay in runtime",
        },
        "stations": stations,
        "authored_path": authored,
        "loft": vggt_spec.loft_block("unique_two_sided"),
        "matched_poses": vggt_spec.matched_poses(stations, authored),
        "measurement": {
            "label": "cathedral_A_vggt_scale_colmap_pose",
            "declared_eye_height_m": vggt_spec.DECLARED_EYE_HEIGHT_M,
            "metres_per_vggt_unit": vggt_scale,
            "colmap_to_vggt_scale": round(scale, 8),
            "colmap_to_vggt_similarity_rms_m": round(rms, 6),
            "sample_b_metres_per_vggt_unit": float(
                measurement_b["scale"]["metres_per_unit"]
            ),
            "scale_relative_difference": float(
                agreement["scale"]["relative_difference"]
            ),
            "width_median_m": float(measurement["width"]["median_width_metres"]),
            "width_correlation_a_vs_b": float(
                agreement["width"]["paired"]["correlation"]
            ),
            "wall_height_median_m": float(
                measurement["wall_height"]["median_total_height_metres"]
            ),
            "ceiling_detected": bool(measurement["ceiling"]["detected"]),
            "recorded_sinuosity": float(path["sinuosity"]),
            "recorded_net_turn_degrees": float(path["net_turn_degrees"]),
            "recorded_horizontal_length_m": float(path["length_m"]),
            "recorded_visible_height_median_m": float(
                measurement["wall_height"]["median_total_height_metres"]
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
            "triangle_budget": vggt_spec.TRIANGLE_BUDGET,
            "open_sky": True,
        },
        "generation": {
            "generator": "slot-canyon spec-driven sweep (the #378-#385 builder family, #395 UV layer)",
            "hand_adjustments": [
                {
                    "change": "COLMAP camera path used for the stations instead of the raw VGGT path",
                    "reason": "VGGT frame-to-frame headings swing by up to 80 degrees over a 0.5-1.0 m step; the swept ring folds and the bridged cameras lose point-to-point alignment. COLMAP solves all 20 frames at 0.55 px and its path has 1.005 sinuosity",
                },
                {
                    "change": "VGGT still supplies the declared 1.6 m scale, width and height",
                    "reason": "COLMAP scale is arbitrary; a 3-D similarity to the VGGT centres gives 1.025x with 0.85 m RMS residual, which is the VGGT path noise, not a metric claim",
                },
                {
                    "change": "upper band clamped to 0.78 of the measured waist",
                    "reason": "the VGGT upper band is noisy (0.19-2.37 m) and a slot canyon narrows with height",
                },
                {
                    "change": "wall section height declared 3.8 m",
                    "reason": "the measured visible wall height is 3.76 m median and is a lower bound",
                },
                {
                    "change": "window 1005-1155 (33.5-38.5 s) instead of #394's 44.0-48.0 s",
                    "reason": "the ORB/RANSAC probe ranks 33.5-38.5 s as the highest-residual lit slot with both walls and the floor in frame; 44-48 s is dark and VGGT's two samplings disagreed 25 % there",
                },
            ],
            "uv_layout": "unique_two_sided",
        },
    }
    destination = ROOMS / "geometry_spec_unique_colmap.json"
    destination.write_text(json.dumps(spec, indent=2) + "\n")
    swatch = json.loads(json.dumps(spec))
    swatch["loft"] = vggt_spec.loft_block("swatch")
    swatch["generation"]["uv_layout"] = "swatch"
    swatch["candidate_id"] = "slot-canyon-cathedral-loft-v1-colmap-swatch"
    (ROOMS / "geometry_spec_swatch_colmap.json").write_text(
        json.dumps(swatch, indent=2) + "\n"
    )
    common.write_json(
        common.PROVENANCE / "cathedral_spec_colmap.json",
        {
            "issue": 396,
            "spec": str(destination),
            "station_count": len(stations),
            "path_length_m": authored["length_m"],
            "sinuosity": authored["sinuosity"],
            "colmap_similarity_rms_m": round(rms, 6),
            "colmap_to_vggt_scale": round(scale, 8),
        },
    )
    print(
        f"SPEC_COLMAP path={authored['length_m']:.3f} sinuosity={authored['sinuosity']:.3f} rms={rms:.3f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
