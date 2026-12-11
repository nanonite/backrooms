#!/usr/bin/env python3
"""Choose the wall/floor atlas size from measured source texel density (G5).

The #396 atlas was a fixed 4608 x 512 wall sheet. At the near wall that is
173 px/m against a measured source median of 133 px/m (1.44x denser than the
source), and far/oblique faces fall to 15.6 px/m. This script measures the
per-face source density on the Cathedral COLMAP loft and sizes each surface
atlas so its median output density equals the measured source median. It also
sweeps nearby targets so the report can show the coverage trade-off, and
classifies the far/oblique faces the source cannot support at the chosen size.

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python select_atlas_resolution.py
"""

from __future__ import annotations

import numpy as np

import fusion_match as match

#: Target densities for the trade-off sweep, in output px/m.
SWEEP_TARGETS = (64.0, 80.0, 100.0, 115.0, 132.696, 150.0, 175.0)


def surface_plan(
    name: str,
    triangles,
    summary: dict[str, np.ndarray],
    reference_px: tuple[int, int],
    source_median: float,
) -> dict:
    covered = summary["source_px_per_m"] > 0.0
    choice = match.choose_sheet_px(triangles, reference_px, source_median, covered)
    sweep = []
    for target in SWEEP_TARGETS:
        candidate = match.choose_sheet_px(triangles, reference_px, target, covered)
        sheet = tuple(candidate["chosen_px"])
        output = match.output_density(triangles, sheet)
        classes = match.classify_faces(summary, output)
        receipt = match.density_receipt(triangles, summary, output, classes)
        sweep.append(
            {
                "target_px_per_m": target,
                "chosen_px": list(sheet),
                "achieved_median_px_per_m": candidate["achieved_median_px_per_m"],
                "sampled_area_fraction": receipt["sampled"]["area_m2"]
                / float(summary["areas"].sum()),
                "sampled_gate_pass": receipt["gate_g5_sampled_pass"],
                "masked_reasons": receipt["masked"]["reasons"],
            }
        )
    return {
        "surface": name,
        "reference_px": list(reference_px),
        "source_median_px_per_m": round(float(source_median), 3),
        "choice": choice,
        "sweep": sweep,
    }


def main() -> int:
    match.ensure_runtime()
    cameras = match.load_cameras(match.bridge_path(), match.frames_dir())
    wall, floor = match.surface_assets()
    common = match.common
    all_triangles = match.projection.TriangleSet(
        common.read_json(match.mesh_path())["surfaces"], ("floor", "lower", "upper")
    )
    depths = {
        camera.name: match.projection.rasterize_depth(all_triangles.triangles, camera)
        for camera in cameras
    }
    measured = match.measure_source(wall, floor, cameras, depths)
    wall_plan = surface_plan(
        "wall",
        wall,
        measured["wall"],
        match.WALL_REFERENCE_PX,
        match.WALL_SOURCE_MEDIAN_PX_PER_M,
    )
    floor_plan = surface_plan(
        "floor",
        floor,
        measured["floor"],
        match.FLOOR_REFERENCE_PX,
        match.FLOOR_SOURCE_MEDIAN_PX_PER_M,
    )
    payload = {
        "schema_version": 1,
        "issue": 397,
        "status": "atlas resolution chosen from measured source density",
        "method": {
            "source_density": (
                "per-face best-view projected px/m from the 20 #396 COLMAP "
                "cameras on the Cathedral loft, occlusion and incidence tested"
            ),
            "choice": (
                "scale the reference atlas so the covered-face median output "
                "density equals the measured source median"
            ),
            "mask": (
                "a face is source-sampled only when its best view supplies at "
                "least one source pixel per output texel on the worst axis and "
                "its incidence cosine is at least the sampling floor; other "
                "faces fall back to the committed #395 swatch and are counted"
            ),
            "min_sampling_cos": match.MIN_SAMPLING_COS,
        },
        "wall": wall_plan,
        "floor": floor_plan,
        "chosen_sheets_px": {
            "wall": wall_plan["choice"]["chosen_px"],
            "floor": floor_plan["choice"]["chosen_px"],
        },
        "operator_approved": False,
    }
    match.write_json(match.PROVENANCE / "atlas_resolution.json", payload)
    wall_choice = payload["wall"]["choice"]
    floor_choice = payload["floor"]["choice"]
    print(
        "ATLAS_RESOLUTION_OK "
        f"wall={wall_choice['chosen_px']} at {wall_choice['achieved_median_px_per_m']} px/m "
        f"(source {payload['wall']['source_median_px_per_m']}), "
        f"floor={floor_choice['chosen_px']} at {floor_choice['achieved_median_px_per_m']} px/m "
        f"(source {payload['floor']['source_median_px_per_m']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
