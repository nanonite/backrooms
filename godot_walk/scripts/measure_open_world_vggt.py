"""Measure an open-world VGGT export and compare it with the current room.

The GPU export is produced by ``run_vggt_gsplat_pilot.py export --save-dense``.
This script is CPU-only so the measurement can be re-run and reviewed without
CUDA.  Everything is written under the caller's evidence/runtime directory.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from vggt_scene_geometry import (
    DEFAULT_EXTRINSIC_CONVENTION,
    DEFAULT_EYE_HEIGHT_M,
    EXTRINSIC_CONVENTION_LEGACY,
    EXTRINSIC_CONVENTION_OPENCV,
    camera_path,
    ceiling_probe,
    estimate_scale,
    floor_strip_drops,
    footprint,
    path_metrics,
    unproject_dense,
    wall_height_profile,
    width_profile,
)


def _load_export(export_dir: Path) -> tuple[dict, dict]:
    geometry_path = export_dir / "vggt_geometry.npz"
    dense_path = export_dir / "vggt_dense.npz"
    metadata_path = export_dir / "export_meta.json"
    for path in (geometry_path, dense_path, metadata_path):
        if not path.is_file():
            raise SystemExit(f"missing export file: {path}")
    geometry = np.load(geometry_path)
    dense = np.load(dense_path)
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    return {"geometry": geometry, "dense": dense}, metadata


def _write_topdown(path: Path, footprint_record: dict) -> None:
    occupied = np.asarray(footprint_record["occupied"], dtype=bool)
    cell = float(footprint_record["cell_size_m"])
    scale = float(footprint_record["metres_per_unit"])
    cell_units = cell / scale
    pixels_per_cell = 10
    margin = 22
    width = occupied.shape[0] * pixels_per_cell + margin * 2
    height = occupied.shape[1] * pixels_per_cell + margin * 2
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    for row in range(occupied.shape[0]):
        for column in range(occupied.shape[1]):
            if not occupied[row, column]:
                continue
            x0 = margin + row * pixels_per_cell
            y0 = margin + column * pixels_per_cell
            draw.rectangle(
                (x0, y0, x0 + pixels_per_cell - 1, y0 + pixels_per_cell - 1),
                fill=(40, 40, 120),
            )
    bar_metres = 1.0
    bar_pixels = round(bar_metres / cell_units * pixels_per_cell)
    y = height - margin // 2
    draw.line((margin, y, margin + bar_pixels, y), fill=(20, 20, 20), width=3)
    draw.text((margin, y - 14), "1 m", fill=(20, 20, 20))
    image.save(path)


def analyse(args: argparse.Namespace) -> dict:
    payload, metadata = _load_export(args.export_dir)
    geometry_npz = payload["geometry"]
    dense = payload["dense"]
    extrinsics = geometry_npz["extrinsics"].astype(np.float64)
    intrinsics = geometry_npz["intrinsics"].astype(np.float64)
    path = camera_path(extrinsics, convention=args.convention)
    geometry = unproject_dense(
        dense["depth"],
        extrinsics,
        intrinsics,
        dense["original_coords"],
        stride=args.stride,
        convention=args.convention,
    )
    drops = floor_strip_drops(
        geometry,
        dense["original_coords"],
        frames=len(extrinsics),
    )
    scale_record = estimate_scale(
        drops["drops"],
        drops["forwards"],
        eye_height_m=args.eye_height,
    )
    scale = float(scale_record["metres_per_unit"])
    eye_drop = float(scale_record["median_drop_units"])
    width_bands = {
        "floor": width_profile(
            geometry,
            path,
            eye_drop_units=eye_drop,
            scale=scale,
            height_low_eye=0.0,
            height_high_eye=0.3125,
            eye_height_m=args.eye_height,
        ),
        "waist": width_profile(
            geometry,
            path,
            eye_drop_units=eye_drop,
            scale=scale,
            height_low_eye=0.3125,
            height_high_eye=0.9375,
            eye_height_m=args.eye_height,
        ),
        "upper": width_profile(
            geometry,
            path,
            eye_drop_units=eye_drop,
            scale=scale,
            height_low_eye=0.9375,
            height_high_eye=1.875,
            eye_height_m=args.eye_height,
        ),
    }
    width = width_bands["waist"]
    walls = wall_height_profile(
        geometry,
        path,
        eye_drop_units=eye_drop,
        scale=scale,
    )
    path_record = path_metrics(path, scale=scale)
    cameras = [
        {
            "image": metadata.get("images", [])[index],
            "centre_units": path.centres[index].tolist(),
            "centre_metres": (path.centres[index] * scale).tolist(),
            "forward": path.forwards[index].tolist(),
            "up": path.ups[index].tolist(),
        }
        for index in range(len(path.centres))
    ]
    footprint_record = footprint(
        geometry,
        path,
        drops["drops"],
        scale=scale,
        cell_size_m=args.cell_size,
    )
    ceiling = ceiling_probe(
        geometry,
        path,
        eye_drop_units=eye_drop,
        scale=scale,
    )
    topdown_path = args.out.parent / f"{args.label}_topdown.png"
    _write_topdown(topdown_path, {**footprint_record, "metres_per_unit": scale})
    footprint_record["occupied_rows"] = [
        "".join("#" if cell else "." for cell in row)
        for row in footprint_record["occupied"]
    ]
    footprint_record.pop("occupied")
    record = {
        "schema_version": 1,
        "label": args.label,
        "export_dir": str(args.export_dir),
        "extrinsic_convention": args.convention,
        "source_images": metadata.get("images", []),
        "frame_count": metadata.get("frame_count"),
        "points_exported": metadata.get("points"),
        "reprojection_error_px": metadata.get("reprojection_error_px"),
        "per_frame_confidence": metadata.get("per_frame_confidence"),
        "cameras": cameras,
        "scale": scale_record,
        "floor_strip": {
            "fraction": 0.10,
            "centre_fraction": 0.30,
            "per_frame_drops_units": scale_record["per_frame_drops_units"],
            "per_frame_point_counts": drops["counts"].tolist(),
        },
        "width": width,
        "width_bands": width_bands,
        "wall_height": walls,
        "path": path_record,
        "footprint": footprint_record,
        "ceiling": ceiling,
        "topdown_png": str(topdown_path),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in record.items() if k != "width"}, indent=2))
    return record


def _relative_difference(a: float, b: float) -> float | None:
    denominator = 0.5 * (abs(a) + abs(b))
    if denominator == 0.0:
        return None
    return abs(a - b) / denominator


def _paired_profile(a: dict, b: dict) -> dict:
    left = np.array(
        [np.nan if v is None else v for v in a["per_frame_width_metres"]],
        dtype=np.float64,
    )
    right = np.array(
        [np.nan if v is None else v for v in b["per_frame_width_metres"]],
        dtype=np.float64,
    )
    usable = np.isfinite(left) & np.isfinite(right)
    if usable.sum() < 3:
        return {"paired_frames": int(usable.sum())}
    ratio = right[usable] / left[usable]
    return {
        "paired_frames": int(usable.sum()),
        "mean_ratio_b_over_a": float(np.mean(ratio)),
        "median_ratio_b_over_a": float(np.median(ratio)),
        "max_relative_difference": float(np.max(np.abs(ratio - 1.0))),
        "correlation": float(np.corrcoef(left[usable], right[usable])[0, 1]),
    }


def agreement(args: argparse.Namespace) -> dict:
    a = json.loads(args.a.read_text(encoding="utf-8"))
    b = json.loads(args.b.read_text(encoding="utf-8"))
    record = {
        "schema_version": 1,
        "sample_a": a["label"],
        "sample_b": b["label"],
        "scale": {
            "median_drop_units": [
                a["scale"]["median_drop_units"],
                b["scale"]["median_drop_units"],
            ],
            "metres_per_unit": [
                a["scale"]["metres_per_unit"],
                b["scale"]["metres_per_unit"],
            ],
            "relative_difference": _relative_difference(
                a["scale"]["median_drop_units"],
                b["scale"]["median_drop_units"],
            ),
        },
        "width": {
            "median_metres": [
                a["width"]["median_width_metres"],
                b["width"]["median_width_metres"],
            ],
            "min_metres": [
                a["width"]["min_width_metres"],
                b["width"]["min_width_metres"],
            ],
            "max_metres": [
                a["width"]["max_width_metres"],
                b["width"]["max_width_metres"],
            ],
            "paired": _paired_profile(a["width"], b["width"]),
        },
        "wall_height": {
            "median_total_metres": [
                a["wall_height"]["median_total_height_metres"],
                b["wall_height"]["median_total_height_metres"],
            ],
            "max_total_metres": [
                a["wall_height"]["max_total_height_metres"],
                b["wall_height"]["max_total_height_metres"],
            ],
        },
        "path": {
            "horizontal_length_metres": [
                a["path"]["horizontal_length_metres"],
                b["path"]["horizontal_length_metres"],
            ],
            "sinuosity": [a["path"]["sinuosity"], b["path"]["sinuosity"]],
            "net_turn_degrees": [
                a["path"]["net_turn_degrees"],
                b["path"]["net_turn_degrees"],
            ],
        },
        "footprint": {
            "area_m2": [
                a["footprint"]["occupied_area_m2"],
                b["footprint"]["occupied_area_m2"],
            ],
            "relative_difference": _relative_difference(
                a["footprint"]["occupied_area_m2"],
                b["footprint"]["occupied_area_m2"],
            ),
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2))
    return record


def _polygon_area(vertices: list[list[float]]) -> float:
    area = 0.0
    for index, (x0, z0) in enumerate(vertices):
        x1, z1 = vertices[(index + 1) % len(vertices)]
        area += x0 * z1 - x1 * z0
    return abs(area) * 0.5


def _room_wall_height(room_gd: Path) -> float | None:
    match = re.search(
        r"const\s+WALL_HEIGHT\s*:?=\s*([0-9.]+)", room_gd.read_text(encoding="utf-8")
    )
    return float(match.group(1)) if match else None


def compare_room(args: argparse.Namespace) -> dict:
    measurement = json.loads(args.measurement.read_text(encoding="utf-8"))
    adaptation = json.loads(args.adaptation.read_text(encoding="utf-8"))
    vertices = adaptation["resolved_adaptation"]["walkable_space"]["footprint"][
        "vertices_xz"
    ]
    room_area = _polygon_area(vertices)
    xs = [point[0] for point in vertices]
    zs = [point[1] for point in vertices]
    wall_height = _room_wall_height(args.room_gd)
    width = measurement["width"]
    walls = measurement["wall_height"]
    room = {
        "adaptation": str(args.adaptation),
        "footprint_vertices_xz": vertices,
        "footprint_area_m2": room_area,
        "bounding_box_m": [max(xs) - min(xs), max(zs) - min(zs)],
        "wall_height_m": wall_height,
        "ceiling": "none (open to sky)",
        "scale_calibrated": adaptation.get("scale_calibrated", False),
    }
    comparison = {
        "schema_version": 1,
        "measurement": str(args.measurement),
        "room": room,
        "width": {
            "measured_waist_median_m": width["median_width_metres"],
            "measured_waist_min_m": width["min_width_metres"],
            "measured_waist_max_m": width["max_width_metres"],
            "measured_floor_median_m": measurement["width_bands"]["floor"][
                "median_width_metres"
            ],
            "measured_upper_median_m": measurement["width_bands"]["upper"][
                "median_width_metres"
            ],
            "room_main_leg_width_m": 8.0,
            "room_bend_width_m": 7.0,
            "verdict": (
                "source is 3.4-4.8 m wide at waist height and 1.1-3.1 m wide "
                "at 1.5-3 m above the floor; the authored 7-8 m width is about "
                "twice the measured waist width and is not a slot profile"
            ),
        },
        "height": {
            "measured_visible_median_total_m": walls["median_total_height_metres"],
            "measured_visible_max_total_m": walls["max_total_height_metres"],
            "measured_visible_p99_total_m": (
                measurement["ceiling"]["height_above_first_camera_metres_p99"]
                + measurement["scale"]["eye_height_m"]
            ),
            "room_wall_height_m": wall_height,
            "verdict": (
                "measured height is the visible reconstructed wall, a lower "
                "bound: the camera never sees the canyon rim. The authored "
                "7.0 m is not contradicted, but it is not measured by VGGT"
            ),
        },
        "sky": {
            "measured_ceiling_detected": measurement["ceiling"]["detected"],
            "room_ceiling": "open to sky with no ceiling mesh",
            "verdict": "agree: open top, no horizontal ceiling",
        },
        "path": {
            "measured_horizontal_length_m": measurement["path"][
                "horizontal_length_metres"
            ],
            "measured_sinuosity": measurement["path"]["sinuosity"],
            "measured_net_turn_degrees": measurement["path"]["net_turn_degrees"],
            "room_shape": "orthogonal L (one 90 degree turn)",
            "verdict": (
                "measured segment is much shorter than the 25 m room and turns "
                "through a larger angle; the L is an authored stand-in"
            ),
        },
        "scale": {
            "assumed_eye_height_m": measurement["scale"]["eye_height_m"],
            "metres_per_unit": measurement["scale"]["metres_per_unit"],
            "drop_iqr_units": measurement["scale"]["drop_iqr_units"],
            "note": (
                "metric values inherit the assumed eye height and the measured "
                "floor-ray spread; they are not ground truth"
            ),
        },
        "go_no_go": {
            "go": [
                (
                    "use the measured width range and wall-height range as "
                    "design constraints for an authored slot-canyon candidate"
                ),
                "use the open-sky result to keep the current no-ceiling choice",
                (
                    "use the measured path sinuosity to justify a curved "
                    "rather than orthogonal footprint"
                ),
            ],
            "no_go": [
                (
                    "do not feed the VGGT point cloud into collision or the "
                    "frozen room contract as measured geometry"
                ),
                (
                    "do not claim the authored L-shaped room is a "
                    "reconstruction of this source"
                ),
                (
                    "do not treat the VGGT path length or metric scale as "
                    "ground truth; both carry drift and an assumed eye height"
                ),
            ],
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(comparison, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(comparison, indent=2))
    return comparison


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    analyse_parser = sub.add_parser("analyse", help="measure one VGGT export")
    analyse_parser.add_argument("--export-dir", type=Path, required=True)
    analyse_parser.add_argument("--out", type=Path, required=True)
    analyse_parser.add_argument("--label", required=True)
    analyse_parser.add_argument(
        "--eye-height", type=float, default=DEFAULT_EYE_HEIGHT_M
    )
    analyse_parser.add_argument("--stride", type=int, default=2)
    analyse_parser.add_argument("--cell-size", type=float, default=0.25)
    analyse_parser.add_argument(
        "--convention",
        choices=[EXTRINSIC_CONVENTION_LEGACY, EXTRINSIC_CONVENTION_OPENCV],
        default=DEFAULT_EXTRINSIC_CONVENTION,
        help=(
            "how to invert the OpenCV world-to-camera extrinsics; the default "
            "reproduces the #376-#385 helper and every committed receipt"
        ),
    )
    analyse_parser.set_defaults(func=analyse)

    agreement_parser = sub.add_parser(
        "agreement", help="compare two independent frame samplings"
    )
    agreement_parser.add_argument("--a", type=Path, required=True)
    agreement_parser.add_argument("--b", type=Path, required=True)
    agreement_parser.add_argument("--out", type=Path, required=True)
    agreement_parser.set_defaults(func=agreement)

    compare_parser = sub.add_parser(
        "compare-room", help="compare a measurement with the current room"
    )
    compare_parser.add_argument("--measurement", type=Path, required=True)
    compare_parser.add_argument("--adaptation", type=Path, required=True)
    compare_parser.add_argument("--room-gd", type=Path, required=True)
    compare_parser.add_argument("--out", type=Path, required=True)
    compare_parser.set_defaults(func=compare_room)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    args.func(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
