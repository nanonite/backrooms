#!/usr/bin/env python3
"""G7 leave-one-view-out on held-out Cathedral frames with real overlap.

Two defects in #396's G7 are fixed here:

1. the held-out frame was still included in the training bake (``exclude=None``
   on a camera list containing it), so the "leave one out" leaked;
2. the four held-out frames were picked by index, not by whether the rest of
   the clip actually sees their footprint. frame_18 sees 0.8 m2 of wall, so its
   score is noise.

This run selects held-out frames whose visible wall footprint has at least four
other views over at least 90 % of its area, excludes the held-out frame from
the bake, and weights each view by projected density, source gradient,
incidence cosine and frame sharpness. The gate's own numbers are reported:

* frame-space ``hf_explained_fraction`` of fused vs single arm on the same mask,
* a sheet-space control against the held-out frame's own warp of the atlas,
* an oracle arm that textures the atlas with the held-out frame itself. The
  oracle is the instrument ceiling: no fusion arm can beat the exact frame.

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python leave_one_out_overlap_g7.py
"""

from __future__ import annotations

import numpy as np

import fusion_match as match

OVERLAP_MIN_OTHER_VIEWS = 4
OVERLAP_MIN_COVERED_FRACTION = 0.90
OVERLAP_MIN_VISIBLE_AREA_M2 = 8.0
#: A mask smaller than this has too few pixels for the high-pass statistic.
MIN_MASK_PIXELS = 20_000
#: The gate's own bounds (#392 section 5.3).
GATE_GAIN = 2.0
GATE_ENERGY = (0.8, 1.3)


def overlap_table(cameras, candidates, wall) -> list[dict]:
    areas = np.asarray(wall.areas)
    names = [camera.name for camera in cameras]
    views = np.zeros((len(cameras), len(wall.triangles)), dtype=np.int32)
    for index in range(len(wall.triangles)):
        for entry in candidates[index]:
            if entry["camera"] in names:
                views[names.index(entry["camera"]), index] += 1
    table = []
    for position, camera in enumerate(cameras):
        visible = views[position] > 0
        others = (views > 0).sum(axis=0) - visible.astype(np.int32)
        visible_area = float(areas[visible].sum())
        covered = visible & (others >= OVERLAP_MIN_OTHER_VIEWS)
        covered_fraction = (
            float(areas[covered].sum() / visible_area) if visible_area > 0 else 0.0
        )
        table.append(
            {
                "frame": camera.name,
                "visible_faces": int(visible.sum()),
                "visible_area_m2": round(visible_area, 4),
                "covered_by_4_plus_area_fraction": round(covered_fraction, 4),
                "median_other_views": int(np.median(others[visible]))
                if visible.any()
                else 0,
                "eligible": bool(
                    visible_area >= OVERLAP_MIN_VISIBLE_AREA_M2
                    and covered_fraction >= OVERLAP_MIN_COVERED_FRACTION
                ),
            }
        )
    return table


def validity_pixels(
    run: dict,
    triangles,
    camera,
    radius: int = 3,
) -> np.ndarray:
    """Pixels whose rendered colour came from a genuine source texel."""
    sheet = np.repeat(run["coverage"][..., None].astype(np.float64), 3, axis=2)
    colour, coverage = match.render_sheet_view(triangles, sheet, camera)
    valid = coverage & (match.common.base.luminance(colour) > 0.9)
    return match.erode(valid, radius)


def safe_gain(fused: dict, single: dict) -> float | None:
    base = float(single["hf_explained_fraction"])
    if base <= 0.0:
        return None
    return round(float(fused["hf_explained_fraction"]) / base, 4)


def sheet_crop_center(coverage: np.ndarray) -> tuple[int, int]:
    rows, columns = np.nonzero(coverage)
    if len(rows) == 0:
        return coverage.shape[1] // 2, coverage.shape[0] // 2
    return int(np.median(columns)), int(np.median(rows))


def main() -> int:
    match.ensure_runtime()
    resolution = match.read_json(match.PROVENANCE / "atlas_resolution.json")
    wall_px = tuple(resolution["chosen_sheets_px"]["wall"])
    cameras = match.load_cameras(match.bridge_path(), match.frames_dir())
    images = match.frame_images(cameras, match.frames_dir())
    sharpness = match.frame_sharpness(images)
    gradients = {
        name: match.projection.gradient_magnitude(image)
        for name, image in images.items()
    }
    wall, floor = match.surface_assets()
    all_triangles = match.projection.TriangleSet(
        match.common.read_json(match.mesh_path())["surfaces"],
        ("floor", "lower", "upper"),
    )
    depths = {
        camera.name: match.projection.rasterize_depth(all_triangles.triangles, camera)
        for camera in cameras
    }
    measured = match.measure_source(wall, floor, cameras, depths)
    table = overlap_table(cameras, measured["wall_candidates"], wall)
    selected = [row["frame"] for row in table if row["eligible"]]
    if len(selected) < 3:
        raise RuntimeError(f"only {len(selected)} held-out frames meet the overlap bar")
    wall_fallback = np.concatenate(
        [match.common.base.load_rgb(match.SWATCH_WALL)] * 2, axis=1
    ).astype(np.float64)
    by_name = {camera.name: camera for camera in cameras}
    records = []
    for name in selected:
        camera = by_name[name]
        actual = match.common.base.load_rgb(match.frames_dir() / name).astype(
            np.float64
        )
        oracle = match.bake_matched(
            wall,
            cameras,
            images,
            gradients,
            sharpness,
            depths,
            wall_px,
            candidates=measured["wall_candidates"],
            fallback=wall_fallback,
            single_camera=name,
            fusion_mode="top1",
            enforce_no_upsample=False,
        )
        single = match.bake_matched(
            wall,
            cameras,
            images,
            gradients,
            sharpness,
            depths,
            wall_px,
            candidates=measured["wall_candidates"],
            fallback=wall_fallback,
            exclude=name,
            fusion_mode="top1",
        )
        fused = match.bake_matched(
            wall,
            cameras,
            images,
            gradients,
            sharpness,
            depths,
            wall_px,
            candidates=measured["wall_candidates"],
            fallback=wall_fallback,
            exclude=name,
            fusion_mode="robust_mean",
        )
        fused_render, fused_cover = match.render_sheet_view(
            wall, fused["sheet"], camera
        )
        single_render, single_cover = match.render_sheet_view(
            wall, single["sheet"], camera
        )
        oracle_render, _ = match.render_sheet_view(wall, oracle["sheet"], camera)
        geometric = match.erode(fused_cover & single_cover, 3)
        fused_valid = validity_pixels(fused, wall, camera)
        single_valid = validity_pixels(single, wall, camera)
        oracle_valid = validity_pixels(oracle, wall, camera)
        joint_valid = match.erode(fused_valid & single_valid, 3)
        frames = {}
        for label, mask in (
            ("geometric", geometric),
            ("joint_valid", joint_valid),
            ("oracle_valid", oracle_valid),
        ):
            if int(mask.sum()) < MIN_MASK_PIXELS:
                frames[label] = {"pixels": int(mask.sum()), "skipped": True}
                continue
            frames[label] = {
                "pixels": int(mask.sum()),
                "fused": match.hf_metrics(actual, fused_render, mask),
                "single": match.hf_metrics(actual, single_render, mask),
                "oracle": match.hf_metrics(actual, oracle_render, mask),
            }
            frames[label]["gain"] = safe_gain(
                frames[label]["fused"], frames[label]["single"]
            )
        sheet_mask = match.erode(
            oracle["coverage"] & fused["coverage"] & single["coverage"], 3
        )
        sheet = None
        if int(sheet_mask.sum()) >= 5_000:
            sheet = {
                "pixels": int(sheet_mask.sum()),
                "fused": match.hf_metrics(oracle["sheet"], fused["sheet"], sheet_mask),
                "single": match.hf_metrics(
                    oracle["sheet"], single["sheet"], sheet_mask
                ),
                "gain": None,
            }
            sheet["gain"] = safe_gain(sheet["fused"], sheet["single"])
        stem = name.rsplit(".", 1)[0]
        center = sheet_crop_center(fused["coverage"])
        match.save_crop(actual, match.EVIDENCE / f"crops/g7_{stem}_actual.jpg")
        match.save_crop(fused_render, match.EVIDENCE / f"crops/g7_{stem}_fused.jpg")
        match.save_crop(single_render, match.EVIDENCE / f"crops/g7_{stem}_single.jpg")
        match.save_crop(oracle_render, match.EVIDENCE / f"crops/g7_{stem}_oracle.jpg")
        match.save_crop(
            fused["sheet"],
            match.EVIDENCE / f"crops/g7_{stem}_sheet_fused.jpg",
            size=(320, 180),
            center=center,
        )
        match.save_crop(
            oracle["sheet"],
            match.EVIDENCE / f"crops/g7_{stem}_sheet_oracle.jpg",
            size=(320, 180),
            center=center,
        )
        records.append(
            {
                "held_out": name,
                "frame_sharpness": round(sharpness[name], 4),
                "wall_sheet_px": list(wall_px),
                "oracle_coverage_fraction": oracle["coverage_fraction"],
                "single_coverage_fraction": single["coverage_fraction"],
                "fused_coverage_fraction": fused["coverage_fraction"],
                "frames": frames,
                "sheet": sheet,
            }
        )
        print(
            f"G7 {name} geometric_gain={frames['geometric'].get('gain')} "
            f"joint_gain={frames['joint_valid'].get('gain')} "
            f"fused_energy={frames['geometric'].get('fused', {}).get('hf_energy_ratio')}"
        )
    geometric = [record["frames"]["geometric"] for record in records]
    joint = [record["frames"]["joint_valid"] for record in records]
    gate_frames = [
        frame
        for frame in geometric
        if "skipped" not in frame and frame.get("gain") is not None
    ]
    undefined_gain = [
        record["held_out"]
        for record in records
        if "skipped" not in record["frames"]["geometric"]
        and record["frames"]["geometric"].get("gain") is None
    ]
    mask_pixels = [frame["pixels"] for frame in geometric if "skipped" not in frame]
    noise_floor = (
        round(1.0 / max(float(np.median(mask_pixels)), 1.0), 10) if mask_pixels else 0.0
    )
    oracle_median = (
        float(
            np.median(
                [
                    record["frames"]["oracle_valid"]["oracle"]["hf_explained_fraction"]
                    for record in records
                    if "skipped" not in record["frames"]["oracle_valid"]
                ]
            )
        )
        if any("skipped" not in record["frames"]["oracle_valid"] for record in records)
        else 0.0
    )
    fused_median = (
        float(
            np.median(
                [frame["fused"]["hf_explained_fraction"] for frame in gate_frames]
            )
        )
        if gate_frames
        else 0.0
    )
    gate_pass = bool(
        len(gate_frames) == len(geometric)
        and all(frame["gain"] >= GATE_GAIN for frame in gate_frames)
        and all(
            GATE_ENERGY[0] <= frame["fused"]["hf_energy_ratio"] <= GATE_ENERGY[1]
            for frame in gate_frames
        )
    )
    payload = {
        "schema_version": 1,
        "issue": 397,
        "status": "overlap-selected leave-one-view-out completed",
        "method": {
            "held_out_selection": (
                "visible wall footprint >= 8 m2 and at least 90 % of it seen by "
                ">= 4 other cameras"
            ),
            "training": "all sample-A frames except the held-out frame",
            "fused_arm": (
                "top-4 views per face, robust weighted mean; weight = "
                "(density/100)^2 * (0.2 + gradient/80) * (0.25 + cos^2) * sharpness"
            ),
            "single_arm": "top-1 view per face (Waechter-style)",
            "oracle_arm": (
                "the held-out frame alone textures the atlas; the instrument "
                "ceiling for this mesh, not a fusion result"
            ),
            "frame_space_metric": (
                "same mesh rendered from the held-out bridged pose; high-pass "
                "explained fraction (#386 sigma 1.0) against the frame"
            ),
            "sheet_space_metric": (
                "fused sheet against the held-out frame's own warp of the atlas, "
                "on texels both cover"
            ),
            "masks": (
                "geometric = rendered coverage of both arms eroded 3 px; "
                "joint_valid = texels genuinely sourced in both arms; "
                "oracle_valid = texels genuinely sourced by the oracle"
            ),
        },
        "overlap_table": table,
        "selected_held_out": selected,
        "records": records,
        "summary": {
            "frames": len(records),
            "undefined_gain_frames": undefined_gain,
            "noise_floor": {
                "explained_at_one_over_pixels": noise_floor,
                "note": (
                    "under the null a mask of N independent pixels gives an "
                    "explained fraction of order 1/N; both arms sit near it"
                ),
                "oracle_over_fused_explained": round(
                    oracle_median / max(fused_median, 1e-12), 3
                ),
            },
            "geometric": {
                "median_explained_fused": round(
                    float(
                        np.median(
                            [f["fused"]["hf_explained_fraction"] for f in gate_frames]
                        )
                    ),
                    8,
                )
                if gate_frames
                else 0.0,
                "median_explained_single": round(
                    float(
                        np.median(
                            [f["single"]["hf_explained_fraction"] for f in gate_frames]
                        )
                    ),
                    8,
                )
                if gate_frames
                else 0.0,
                "median_gain": round(
                    float(np.median([f["gain"] for f in gate_frames])), 4
                )
                if gate_frames
                else 0.0,
                "median_fused_energy_ratio": round(
                    float(
                        np.median([f["fused"]["hf_energy_ratio"] for f in gate_frames])
                    ),
                    4,
                )
                if gate_frames
                else 0.0,
            },
            "joint_valid": {
                "median_explained_fused": round(
                    float(
                        np.median(
                            [
                                f["fused"]["hf_explained_fraction"]
                                for f in joint
                                if "skipped" not in f
                            ]
                        )
                    ),
                    8,
                )
                if any("skipped" not in f for f in joint)
                else 0.0,
                "median_gain": round(
                    float(np.median([f["gain"] for f in joint if "skipped" not in f])),
                    4,
                )
                if any("skipped" not in f for f in joint)
                else 0.0,
            },
            "oracle_ceiling": {
                "median_explained": round(
                    float(
                        np.median(
                            [
                                record["frames"]["oracle_valid"]["oracle"][
                                    "hf_explained_fraction"
                                ]
                                for record in records
                                if "skipped" not in record["frames"]["oracle_valid"]
                            ]
                        )
                    ),
                    6,
                )
                if any(
                    "skipped" not in record["frames"]["oracle_valid"]
                    for record in records
                )
                else 0.0,
                "median_energy_ratio": round(
                    float(
                        np.median(
                            [
                                record["frames"]["oracle_valid"]["oracle"][
                                    "hf_energy_ratio"
                                ]
                                for record in records
                                if "skipped" not in record["frames"]["oracle_valid"]
                            ]
                        )
                    ),
                    4,
                )
                if any(
                    "skipped" not in record["frames"]["oracle_valid"]
                    for record in records
                )
                else 0.0,
                "note": (
                    "texturing the atlas with the held-out frame itself is the "
                    "best this mesh and renderer can score; a fusion arm cannot "
                    "exceed it"
                ),
            },
            "sheet_space": {
                "median_gain": round(
                    float(
                        np.median(
                            [
                                record["sheet"]["gain"]
                                for record in records
                                if record["sheet"] and record["sheet"]["gain"]
                            ]
                        )
                    ),
                    4,
                )
                if any(
                    record["sheet"] and record["sheet"]["gain"] for record in records
                )
                else 0.0,
            },
            "gate_g7": {
                "required_gain": GATE_GAIN,
                "required_energy_ratio": list(GATE_ENERGY),
                "pass": gate_pass,
                "why": (
                    "passes only when every selected frame reaches 2x the single "
                    "arm with the fused energy ratio in band"
                ),
            },
        },
        "operator_approved": False,
    }
    geometry = match.PROVENANCE / "geometry_vs_points.json"
    if geometry.exists():
        payload["geometry"] = match.read_json(geometry)
    match.write_json(match.PROVENANCE / "leave_one_out_overlap_g7.json", payload)
    print(
        "G7_OVERLAP_OK "
        f"frames={len(records)} "
        f"median_gain={payload['summary']['geometric']['median_gain']} "
        f"oracle_explained={payload['summary']['oracle_ceiling']['median_explained']} "
        f"pass={gate_pass}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
