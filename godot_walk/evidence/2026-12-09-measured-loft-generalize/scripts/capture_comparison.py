#!/usr/bin/env python3
"""Build the #383 comparison record from the committed specs and captures.

Pixel differences are only meaningful between scenes that share a coordinate
frame and geometry.  The second-source hall and the existing room have
different footprints, and the canyon loft is a different source, so this
record compares:

* the measured constraints against each room's authored geometry;
* the method metrics (profile mode, ring/triangle counts, dihedrals, UV run,
  displacement bound, path source) between the two loft outputs;
* the capture inventories and per-pose image statistics of the three scenes,
  with the pose lists recorded so the matched-convention claim is checkable.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-09-measured-loft-generalize"
HALL_SPEC = (
    ROOT
    / "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms"
    / "industrial-hall-loft-v1/geometry_spec.json"
)
HALL_MANIFEST = (
    ROOT
    / "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms"
    / "industrial-hall-loft-v1/captures/capture_manifest.json"
)
EXISTING_MANIFEST = EVIDENCE / "captures/existing/capture_manifest.json"
CANYON_SPEC = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-displace-v1/geometry_spec.json"
)
CANYON_MANIFEST = EVIDENCE / "captures/canyon/capture_manifest.json"
CANYON_MESH = (
    ROOT / "godot_walk/evidence/2026-12-09-canyon-displace/provenance/mesh_metrics.json"
)
HALL_MESH = EVIDENCE / "provenance/mesh_metrics.json"


def parse(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", type=Path, default=EVIDENCE / "provenance/comparison.json"
    )
    return parser.parse_args(arguments)


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resolve(path: str) -> Path:
    if path.startswith("res://"):
        return ROOT / "godot_walk" / path[len("res://") :]
    return ROOT / path


def image_stats(path: Path) -> dict:
    pixels = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64) / 255.0
    luminance = pixels @ np.array([0.2126, 0.7152, 0.0722])
    gradient_x = np.abs(np.diff(luminance, axis=1)).mean()
    gradient_y = np.abs(np.diff(luminance, axis=0)).mean()
    return {
        "mean_rgb": [
            round(float(value), 4) for value in pixels.reshape(-1, 3).mean(axis=0)
        ],
        "luminance_std": round(float(luminance.std()), 4),
        "detail_energy": round(float(gradient_x + gradient_y), 4),
    }


def scene_record(manifest_path: Path) -> dict:
    manifest = load(manifest_path)
    views = []
    for view in manifest["views"]:
        path = resolve(view["path"])
        views.append(
            {
                "id": view["id"],
                "position": view["position"],
                "target": view["target"],
                "sha256": view["sha256"],
                **image_stats(path),
            }
        )
    return {
        "scene": manifest["scene"],
        "geometry_spec": manifest["geometry_spec"],
        "geometry_spec_sha256": manifest["geometry_spec_sha256"],
        "pose_ids": manifest["pose_ids"],
        "camera": manifest["camera"],
        "views": views,
    }


def main() -> int:
    arguments = parse()
    hall = load(HALL_SPEC)
    existing = load(
        ROOT
        / "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms"
        / "industrial-hall-panorama-v1/adaptation_candidate.json"
    )
    canyon = load(CANYON_SPEC)
    hall_mesh = load(HALL_MESH)
    canyon_mesh = load(CANYON_MESH)
    hall_summary = hall["summary"]
    canyon_summary = canyon["summary"]
    canyon_loft = canyon["loft"]
    canyon_path = canyon["authored_path"]
    canyon_meta = canyon_mesh["room_meta"]
    hall_loft = hall["loft"]
    existing_footprint = existing["resolved_adaptation"]["walkable_space"]["footprint"][
        "vertices_xz"
    ]
    xs = [float(point[0]) for point in existing_footprint]
    zs = [float(point[1]) for point in existing_footprint]
    existing_width = max(xs) - min(xs)
    existing_depth = max(zs) - min(zs)
    existing_height = existing["resolved_adaptation"]["rendered_placement_envelope"][
        "bounds_xyz"
    ]["max"][1]

    record = {
        "schema_version": 1,
        "task": "#383",
        "comparison_kind": (
            "structural and measurement comparison; the three scenes do not share "
            "a coordinate frame, so no cross-scene pixel difference is claimed"
        ),
        "hall_loft_vs_existing_room": {
            "existing_room_id": "industrial-hall-panorama-v1",
            "existing_geometry": {
                "width_m": existing_width,
                "depth_m": existing_depth,
                "height_m": existing_height,
                "footprint_area_m2": existing_width * existing_depth,
                "walls": "four authored walls, six support posts, roof beam grid",
                "source_frame": "frame_1097 single still",
            },
            "hall_loft_geometry": {
                "waist_median_m": hall_summary["waist_median_m"],
                "waist_range_m": [
                    hall_summary["waist_min_m"],
                    hall_summary["waist_max_m"],
                ],
                "ceiling_height_m": hall_summary["ceiling_height_m"],
                "path_length_m": hall_summary["path_length_m"],
                "path_sinuosity": hall_summary["path_sinuosity"],
                "mesh_bounds_m": hall_mesh["bounds"],
                "triangles": hall_mesh["triangle_count"],
            },
            "reading": [
                "the existing room is a 16 x 13 m single-still panorama stand-in with a 5 m ceiling and posts; the loft is a 25 m measured-width sweep with a 4.5 m declared ceiling and no posts",
                "the measured waist width 9.34 m (6.13-10.91 m) is inside the existing room's 16 m width but narrower, and the loft is 25 m long against the room's 13 m depth",
                "the loft derives its width and path from the VGGT segment; the existing room derives its layout from one still and an authored footprint",
            ],
        },
        "hall_loft_vs_canyon_loft": {
            "profile_mode": [hall["profile"]["mode"], "open_top (slot)"],
            "station_source": [
                "measured camera centres of the GoPro hall segment",
                "measured #376 stations carried through #377",
            ],
            "path_source": [
                f"measured camera path, sinuosity {float(hall_summary['path_sinuosity']):.3f}",
                f"authored U-turn, sinuosity {float(canyon_path['sinuosity']):.3f}",
            ],
            "path_length_m": [hall_summary["path_length_m"], canyon_path["length_m"]],
            "waist_median_m": [
                hall_summary["waist_median_m"],
                canyon_summary["waist_median_m"],
            ],
            "ceiling_or_rim": [
                f"closed flat ceiling {float(hall_summary['ceiling_height_m']):.2f} m",
                "open top; authored rim 3.63-4.40 m",
            ],
            "ring_vertices": [
                hall_summary["ring_vertex_count"],
                canyon_summary["ring_vertex_count"],
            ],
            "ring_count": [hall_summary["ring_count"], canyon_summary["ring_count"]],
            "triangles": [
                hall_mesh["triangle_count"],
                canyon_meta["mesh_triangle_count"],
            ],
            "max_dihedral_degrees": [
                hall_mesh["max_dihedral_degrees"],
                canyon_meta["mesh_max_dihedral_degrees"],
            ],
            "max_longitudinal_dihedral_degrees": [
                hall_mesh["max_longitudinal_dihedral_degrees"],
                canyon_meta["mesh_max_longitudinal_dihedral_degrees"],
            ],
            "strata_applied_bound_m": [
                hall_loft["strata"]["applied_offset_bound_m"],
                canyon_loft["strata"]["applied_offset_bound_m"],
            ],
            "strata_seed": [hall_loft["strata"]["seed"], canyon_loft["strata"]["seed"]],
            "uv_mode": [hall_loft["uv"]["mode"], canyon_meta["uv_mode"]],
            "captures": [9, 5],
            "reading": (
                "the sweep, arc-length UVs, bounded displacement and same-mesh "
                "collision transfer unchanged; the profile template and the path "
                "rule are the two parts that had to change, and the second source "
                "needed the ceiling and the noisy upper/floor bands declared rather "
                "than trusted"
            ),
        },
        "captures": {
            "hall_loft": scene_record(HALL_MANIFEST),
            "existing_room": scene_record(EXISTING_MANIFEST),
            "canyon_loft": scene_record(CANYON_MANIFEST),
        },
        "hashes": {
            "hall_spec": sha256(HALL_SPEC),
            "hall_mesh_receipt": sha256(HALL_MESH),
            "canyon_spec": sha256(CANYON_SPEC),
            "canyon_mesh_receipt": sha256(CANYON_MESH),
        },
    }
    arguments.out.parent.mkdir(parents=True, exist_ok=True)
    arguments.out.write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(record, indent=2)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
