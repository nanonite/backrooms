#!/usr/bin/env python3
"""Density-matched projection/fusion helpers for the #397 follow-up.

The #396 arm baked a fixed 4608 x 512 wall sheet whatever the source could
actually supply: the atlas was 1.44x denser than the 1080p frames at the near
wall and far/oblique faces were painted with upsampled mush. This module turns
the sheet size into a measured quantity and refuses to draw a source texel
that the source cannot support.

Two changes over #394/#396:

1. ``choose_sheet_px`` sizes each surface atlas from the measured per-face
   source density so the median output density matches the source median.
2. ``bake_matched`` masks every face whose best source view is still coarser
   than the face's output texel density. Those faces fall back to the committed
   swatch sheet and are counted, so no atlas texel carries upsampled source.

The projection primitives (camera, rasterisation, triangle set, UV density) are
imported unchanged from #394/#396; only the bake loop is re-stated here because
it needs per-face view masking and sharpness/incidence weighting.
"""

from __future__ import annotations

import hashlib
import json
import sys
import warnings
from pathlib import Path

import cv2
import numpy as np

EVIDENCE = Path(__file__).resolve().parents[1]
ROOT = EVIDENCE.parents[2]
PROVENANCE = EVIDENCE / "provenance"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/fusion-followup")
DERIVED = RUNTIME / "derived"

MATCHED_SOURCE = ROOT / "godot_walk/evidence/2026-12-10-matched-source-fusion"
MATCHED_SCRIPTS = MATCHED_SOURCE / "scripts"
if str(MATCHED_SCRIPTS) not in sys.path:
    sys.path.append(str(MATCHED_SCRIPTS))
import fusion_common as common

FALLBACK_SCRIPTS = common.FALLBACK_SCRIPTS
sys.path.insert(0, str(FALLBACK_SCRIPTS))
import leave_one_out as fallback_g7
import project_fuse as projection

LADDER_SCRIPTS = ROOT / "godot_walk/evidence/2026-12-10-resolution-ladder/scripts"
sys.path.insert(0, str(LADDER_SCRIPTS))
import ladder_common

#: Faces nearer than this to grazing are not sampled from the source even when
#: their projected density is high; the incidence blur dominates at the rim.
MIN_SAMPLING_COS = 0.25
#: Views per face kept for the fusion arm.
MAX_VIEWS = 4
#: Supersample factor of the working bake grid.
SUPERSAMPLE = 2
#: Robust-mean rejection distance, in RGB units (#394/#396 value).
REJECT_RGB_DISTANCE = 42.0
#: Sheet pixel multiples for the chosen atlas sizes.
SHEET_STEP_PX = 32
#: Reference atlas size used only to express the measured UV scale.
WALL_REFERENCE_PX = (4608, 512)
FLOOR_REFERENCE_PX = (2048, 448)
#: Measured source medians from #396 (133 px/m wall, 143 px/m floor).
WALL_SOURCE_MEDIAN_PX_PER_M = 132.696
FLOOR_SOURCE_MEDIAN_PX_PER_M = 142.605
#: Fallback sheets committed with #395 (swatch atlas, twice for two sides).
SWATCH_WALL = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-v3-unique/textures/wall_section_sheet.png"
)
SWATCH_FLOOR = SWATCH_WALL.parent / "floor_sheet.png"
#: Hard ceiling so a bad measurement cannot ask for a giant atlas.
MAX_SHEET_PX = (8192, 2048)


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text())


def write_json(path: Path, payload: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ensure_runtime() -> None:
    for relative in ("sheets", "fields", "renders"):
        (DERIVED / relative).mkdir(parents=True, exist_ok=True)


def mesh_path() -> Path:
    return common.DERIVED / "fields/cathedral_colmap_mesh.json"


def bridge_path() -> Path:
    return common.PROVENANCE / "bridge_cathedral_colmap.json"


def frames_dir() -> Path:
    return common.DERIVED / "samples/A/chrono"


def load_cameras(bridge: Path, frames: Path) -> list[common.Camera]:
    """Load the #396 bridged cameras with the same luminance gain as the bake."""
    document = read_json(bridge)
    brightness = []
    for record in document["cameras"]:
        image = common.base.load_rgb(frames / record["name"])
        brightness.append(float(np.median(common.base.luminance(image))))
    target = float(np.median(brightness))
    cameras = []
    for record, luminance in zip(document["cameras"], brightness, strict=True):
        gain = 1.0 if luminance <= 0 else target / luminance
        cameras.append(
            common.Camera(
                name=record["name"],
                rotation_cam_to_world=np.array(record["rotation_cam_to_world_godot"]),
                centre_world=np.array(record["centre_godot"]),
                focal_px=float(record["focal_px"]),
                cx=float(record["width"]) / 2.0,
                cy=float(record["height"]) / 2.0,
                width=int(record["width"]),
                height=int(record["height"]),
                gain=float(np.clip(gain, 0.75, 1.35)),
                k1=0.0,
            )
        )
    return cameras


def frame_images(cameras: list[common.Camera], frames: Path) -> dict[str, np.ndarray]:
    return {
        camera.name: common.base.load_rgb(frames / camera.name).astype(np.float64)
        * camera.gain
        for camera in cameras
    }


def frame_sharpness(images: dict[str, np.ndarray]) -> dict[str, float]:
    """Per-frame sharpness relative to the set median.

    Laplacian variance is computed on the luminance image; the returned factor
    is clipped to [0.5, 2.0] so one very sharp frame cannot dominate a sheet.
    A blurry frame is a worse texture source at any projected pixel density.
    """
    raw = {}
    for name, image in images.items():
        grey = common.base.luminance(image).astype(np.float32)
        raw[name] = float(cv2.Laplacian(grey, cv2.CV_32F).var())
    median = float(np.median(list(raw.values())))
    median = median if median > 0 else 1.0
    return {
        name: float(np.clip(value / median, 0.5, 2.0)) for name, value in raw.items()
    }


def surface_assets() -> tuple[projection.TriangleSet, projection.TriangleSet]:
    mesh = read_json(mesh_path())
    wall = projection.TriangleSet(mesh["surfaces"], ("lower", "upper"))
    floor = projection.TriangleSet(mesh["surfaces"], ("floor",))
    return wall, floor


def output_density(
    triangles: projection.TriangleSet, sheet_px: tuple[int, int]
) -> dict[str, np.ndarray]:
    """Per-face output texel density: worst axis, best axis and geometric mean."""
    minimum, maximum = projection.evaluate_uv_scale(triangles, sheet_px)
    geometric = np.sqrt(np.maximum(minimum * maximum, 0.0))
    return {"minimum": minimum, "maximum": maximum, "geometric": geometric}


def measure_source(
    wall: projection.TriangleSet,
    floor: projection.TriangleSet,
    cameras: list[common.Camera],
    depths: dict[str, np.ndarray],
) -> dict:
    """Per-face best-view source density, incidence and view count.

    ``triangle_candidates`` truncates to the top four views by projected
    density. The selection statistic needs the untruncated count, so the module
    constant is raised for the measurement and restored afterwards.
    """
    original = projection.MAX_VIEWS
    projection.MAX_VIEWS = 64
    try:
        wall_candidates = projection.triangle_candidates(wall, cameras, depths)
        floor_candidates = projection.triangle_candidates(floor, cameras, depths)
    finally:
        projection.MAX_VIEWS = original
    return {
        "wall": _summarise_candidates(wall, wall_candidates),
        "floor": _summarise_candidates(floor, floor_candidates),
        "wall_candidates": wall_candidates,
        "floor_candidates": floor_candidates,
    }


def _summarise_candidates(
    triangles: projection.TriangleSet, candidates: list[list[dict]]
) -> dict[str, np.ndarray]:
    source = np.zeros(len(triangles.triangles))
    cosine = np.zeros(len(triangles.triangles))
    distance = np.zeros(len(triangles.triangles))
    views = np.zeros(len(triangles.triangles), dtype=np.int32)
    for index, entries in enumerate(candidates):
        if not entries:
            continue
        best = entries[0]
        source[index] = best["px_per_m"]
        cosine[index] = best["cosine"]
        distance[index] = best["distance_m"]
        views[index] = len(entries)
    return {
        "source_px_per_m": source,
        "cosine": cosine,
        "distance_m": distance,
        "views": views,
        "areas": np.asarray(triangles.areas),
    }


def choose_sheet_px(
    triangles: projection.TriangleSet,
    reference_px: tuple[int, int],
    target_px_per_m: float,
    covered: np.ndarray,
) -> dict:
    """Scale a reference atlas so its median output density equals the target."""
    reference = output_density(triangles, reference_px)["maximum"]
    current_median = float(np.median(reference[covered]))
    scale = target_px_per_m / max(current_median, 1e-9)
    width = max(
        int(np.floor(reference_px[0] * scale / SHEET_STEP_PX)) * SHEET_STEP_PX, 64
    )
    height = max(
        int(np.floor(reference_px[1] * scale / SHEET_STEP_PX)) * SHEET_STEP_PX, 64
    )
    width = min(width, MAX_SHEET_PX[0])
    height = min(height, MAX_SHEET_PX[1])
    chosen = (width, height)
    achieved = float(np.median(output_density(triangles, chosen)["maximum"][covered]))
    return {
        "reference_px": list(reference_px),
        "target_px_per_m": round(float(target_px_per_m), 3),
        "reference_median_px_per_m": round(current_median, 3),
        "scale": round(scale, 6),
        "chosen_px": list(chosen),
        "achieved_median_px_per_m": round(achieved, 3),
        "achieved_over_target": round(achieved / max(target_px_per_m, 1e-9), 6),
    }


def classify_faces(
    summary: dict[str, np.ndarray],
    output: dict[str, np.ndarray],
    min_cos: float = MIN_SAMPLING_COS,
) -> dict[str, np.ndarray]:
    """Split faces into source-sampled and explicit fallback classes."""
    source = summary["source_px_per_m"]
    cosine = summary["cosine"]
    seen = source > 0.0
    density_ok = source >= output["maximum"]
    incidence_ok = cosine >= min_cos
    sampled = seen & density_ok & incidence_ok
    below_density = seen & incidence_ok & ~density_ok
    grazing = seen & ~incidence_ok
    unseen = ~seen
    return {
        "sampled": sampled,
        "below_density": below_density & ~sampled,
        "grazing": grazing,
        "unseen": unseen,
    }


def _fusion_stack(
    stack: np.ndarray,
    weights: np.ndarray,
    valid: np.ndarray,
    mode: str,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Fuse per-view colours for one face; returns colour, weight and valid."""
    if mode == "argmax":
        best = np.argmax(np.where(valid, weights, -np.inf), axis=0)
        colour = np.take_along_axis(stack, best[None, ..., None], axis=0)[0]
        weight = np.take_along_axis(weights, best[None], axis=0)[0]
        selected = np.take_along_axis(valid, best[None], axis=0)[0]
        return colour, weight, selected
    if mode == "median":
        masked = np.where(valid[..., None], stack, np.nan)
        with np.errstate(invalid="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            fused = np.nanmedian(masked, axis=0)
        fused = np.nan_to_num(fused)
        weight = np.where(valid.any(axis=0), 1.0, 0.0)
        return fused, weight, valid.any(axis=0)
    # robust weighted mean (#394/#396), with the median outlier cut.
    masked = np.where(valid[..., None], stack, np.nan)
    with np.errstate(invalid="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        median = np.nanmedian(masked, axis=0)
        difference = np.nanmax(np.abs(masked - median[None, ...]), axis=-1)
    accepted = valid & (np.nan_to_num(difference, nan=1e9) <= REJECT_RGB_DISTANCE)
    accepted &= np.isfinite(median).all(axis=-1)[None, ...]
    any_accepted = accepted.any(axis=0)
    if not np.any(any_accepted):
        accepted = valid
    accepted_weights = weights * accepted
    total = accepted_weights.sum(axis=0)
    fused = np.sum(stack * accepted_weights[..., None], axis=0) / np.maximum(
        total[..., None], 1e-9
    )
    return fused, total, valid.any(axis=0)


def bake_matched(
    triangles: projection.TriangleSet,
    cameras: list[common.Camera],
    images: dict[str, np.ndarray],
    gradients: dict[str, np.ndarray],
    sharpness: dict[str, float],
    depths: dict[str, np.ndarray],
    sheet_px: tuple[int, int],
    candidates: list[list[dict]] | None = None,
    fallback: np.ndarray | None = None,
    exclude: str | None = None,
    single_camera: str | None = None,
    fusion_mode: str = "robust_mean",
    max_views: int = MAX_VIEWS,
    min_cos: float = MIN_SAMPLING_COS,
    enforce_no_upsample: bool = True,
    supersample: int = SUPERSAMPLE,
) -> dict:
    """Bake one surface at an atlas size the source can actually support.

    ``enforce_no_upsample`` drops any view whose projected source density is
    below the face's output texel density. A face left without a view falls
    back to the committed swatch and is recorded with the reason. The
    ``enforce_no_upsample=False`` path exists only for the G7 oracle control.
    """
    if candidates is None:
        original = projection.MAX_VIEWS
        projection.MAX_VIEWS = 64
        try:
            candidates = projection.triangle_candidates(triangles, cameras, depths)
        finally:
            projection.MAX_VIEWS = original
    output = output_density(triangles, sheet_px)
    width, height = sheet_px[0] * supersample, sheet_px[1] * supersample
    sum_colour = np.zeros((height, width, 3), dtype=np.float64)
    weight_total = np.zeros((height, width), dtype=np.float64)
    hit_count = np.zeros((height, width), dtype=np.int16)
    by_name = {camera.name: camera for camera in cameras}
    faces = {
        "sampled": [],
        "below_density": [],
        "grazing": [],
        "unseen": [],
        "excluded": [],
    }
    chosen_histogram: dict[str, int] = {}
    for index in range(len(triangles.triangles)):
        entries = candidates[index]
        out_max = float(output["maximum"][index])
        usable = [
            entry
            for entry in entries
            if entry["cosine"] >= min_cos
            and (not enforce_no_upsample or entry["px_per_m"] >= out_max)
        ]
        if single_camera is not None:
            usable = [entry for entry in usable if entry["camera"] == single_camera]
        if exclude is not None:
            usable = [entry for entry in usable if entry["camera"] != exclude]
        if not usable:
            _record_reason(faces, index, entries, exclude, min_cos, out_max)
            continue
        faces["sampled"].append(index)
        if fusion_mode == "top1":
            usable = usable[:1]
        else:
            usable = usable[:max_views]
        for entry in usable:
            chosen_histogram[entry["camera"]] = (
                chosen_histogram.get(entry["camera"], 0) + 1
            )
        uv = triangles.uvs[index] * np.array([width, height])
        minimum = np.floor(uv.min(axis=0)).astype(int) - 1
        maximum = np.ceil(uv.max(axis=0)).astype(int) + 1
        x0, y0 = max(minimum[0], 0), max(minimum[1], 0)
        x1, y1 = min(maximum[0], width - 1), min(maximum[1], height - 1)
        if x1 < x0 or y1 < y0:
            continue
        grid_x, grid_y = np.meshgrid(
            np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5
        )
        denominator = (uv[1, 1] - uv[2, 1]) * (uv[0, 0] - uv[2, 0]) + (
            uv[2, 0] - uv[1, 0]
        ) * (uv[0, 1] - uv[2, 1])
        if abs(denominator) < 1e-9:
            continue
        w0 = (
            (uv[1, 1] - uv[2, 1]) * (grid_x - uv[2, 0])
            + (uv[2, 0] - uv[1, 0]) * (grid_y - uv[2, 1])
        ) / denominator
        w1 = (
            (uv[2, 1] - uv[0, 1]) * (grid_x - uv[2, 0])
            + (uv[0, 0] - uv[2, 0]) * (grid_y - uv[2, 1])
        ) / denominator
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        if not np.any(inside):
            continue
        world = (
            w0[..., None] * triangles.triangles[index, 0]
            + w1[..., None] * triangles.triangles[index, 1]
            + w2[..., None] * triangles.triangles[index, 2]
        )
        stack = np.zeros((len(usable), grid_x.shape[0], grid_x.shape[1], 3))
        weights = np.zeros((len(usable), grid_x.shape[0], grid_x.shape[1]))
        valid = np.zeros((len(usable), grid_x.shape[0], grid_x.shape[1]), dtype=bool)
        for slot, entry in enumerate(usable):
            camera = by_name[entry["camera"]]
            pixels, camera_depth = camera.project(world)
            inside_image = camera.inside(pixels, margin=1.0) & (camera_depth > 0.05)
            visible = projection.visible_depth(
                depths[camera.name], pixels, camera_depth
            )
            mask = inside_image & visible & inside
            if not np.any(mask):
                continue
            colour = common.base.bilinear_sample(images[camera.name], pixels)
            gradient = common.base.bilinear_sample(
                gradients[camera.name][..., None], pixels[..., :2]
            )[..., 0]
            incidence = max(float(entry["cosine"]), 0.0)
            weight = (
                (entry["px_per_m"] / 100.0) ** 2
                * (0.2 + gradient / 80.0)
                * (0.25 + incidence * incidence)
                * sharpness.get(entry["camera"], 1.0)
            )
            stack[slot] = np.where(mask[..., None], colour, 0.0)
            weights[slot] = np.where(mask, weight, 0.0)
            valid[slot] = mask
        if not np.any(valid):
            continue
        fused, total, selected = _fusion_stack(stack, weights, valid, fusion_mode)
        target_weight = weight_total[y0 : y1 + 1, x0 : x1 + 1]
        target_colour = sum_colour[y0 : y1 + 1, x0 : x1 + 1]
        target_hits = hit_count[y0 : y1 + 1, x0 : x1 + 1]
        update = inside & selected
        target_colour[update] += fused[update] * total[update][:, None]
        target_weight[update] += total[update]
        target_hits[update] += valid.sum(axis=0)[update]
    coverage = weight_total > 0.0
    sheet = np.zeros_like(sum_colour)
    sheet[coverage] = sum_colour[coverage] / weight_total[coverage, None]
    filled, hole_record = projection.fill_holes(
        sheet, coverage.astype(np.float64), fallback
    )
    if fallback is not None:
        hole_record["method"] = "committed #395 swatch sheet fallback"
    downsampled = cv2.resize(
        np.clip(filled, 0, 255).astype(np.float32),
        sheet_px,
        interpolation=cv2.INTER_AREA,
    )
    final_coverage = (
        cv2.resize(
            coverage.astype(np.float32),
            sheet_px,
            interpolation=cv2.INTER_AREA,
        )
        > 0.02
    )
    face_record = _face_record(triangles, output, summary_faces=faces)
    return {
        "sheet": downsampled,
        "coverage": final_coverage,
        "coverage_fraction": round(float(final_coverage.mean()), 6),
        "holes": hole_record,
        "chosen_histogram": dict(
            sorted(chosen_histogram.items(), key=lambda item: -item[1])
        ),
        "faces": face_record,
        "mean_hits_per_covered_texel": round(
            float(hit_count[coverage].mean()) if np.any(coverage) else 0.0, 4
        ),
    }


def _record_reason(
    faces: dict[str, list[int]],
    index: int,
    entries: list[dict],
    exclude: str | None,
    min_cos: float,
    out_max: float,
) -> None:
    if not entries:
        faces["unseen"].append(index)
        return
    remaining = [
        entry for entry in entries if exclude is None or entry["camera"] != exclude
    ]
    if not remaining:
        faces["excluded"].append(index)
        return
    if all(entry["cosine"] < min_cos for entry in remaining):
        faces["grazing"].append(index)
        return
    faces["below_density"].append(index)


def _face_record(
    triangles: projection.TriangleSet,
    output: dict[str, np.ndarray],
    summary_faces: dict[str, list[int]],
) -> dict:
    reasons = {}
    for reason in ("below_density", "grazing", "unseen", "excluded"):
        mask = np.zeros(len(triangles.triangles), dtype=bool)
        indices = np.asarray(summary_faces[reason], dtype=np.int64)
        if len(indices):
            mask[indices] = True
        reasons[reason] = mask
    sampled = np.zeros(len(triangles.triangles), dtype=bool)
    sampled[np.asarray(summary_faces["sampled"], dtype=np.int64)] = True
    areas = np.asarray(triangles.areas)
    total_area = float(areas.sum())
    record = {
        "face_count": len(triangles.triangles),
        "sampled_faces": int(sampled.sum()),
        "sampled_area_m2": round(float(areas[sampled].sum()), 4),
        "sampled_area_fraction": round(float(areas[sampled].sum() / total_area), 6),
        "masked_faces": int((~sampled).sum()),
        "masked_area_m2": round(float(areas[~sampled].sum()), 4),
        "masked_area_fraction": round(float(areas[~sampled].sum() / total_area), 6),
        "reasons": {
            reason: {
                "faces": int(reasons[reason].sum()),
                "area_m2": round(float(areas[reasons[reason]].sum()), 4),
                "area_fraction": round(
                    float(areas[reasons[reason]].sum() / total_area), 6
                ),
            }
            for reason in reasons
        },
        "output_px_per_m": {
            "median_sampled": round(
                float(np.median(output["maximum"][sampled])) if sampled.any() else 0.0,
                3,
            ),
            "median_seen": round(
                float(np.median(output["maximum"][~reasons["unseen"]])), 3
            ),
        },
    }
    return record


def density_receipt(
    triangles: projection.TriangleSet,
    summary: dict[str, np.ndarray],
    output: dict[str, np.ndarray],
    classes: dict[str, np.ndarray],
) -> dict:
    """G5 instrument: source px per output texel on sampled and masked faces."""
    source = summary["source_px_per_m"]
    areas = summary["areas"]
    maximum = output["maximum"]
    minimum = output["minimum"]
    geometric = output["geometric"]
    seen = source > 0
    sampled = classes["sampled"]
    valid = sampled & (maximum > 0)
    ratio_worst = source / np.maximum(maximum, 1e-9)
    ratio_area = np.sqrt(source * source / np.maximum(minimum * maximum, 1e-9))
    quantiles = [0.0, 0.05, 0.25, 0.5, 0.75, 0.95, 1.0]
    sampled_note = {
        "faces": int(sampled.sum()),
        "area_m2": round(float(areas[sampled].sum()), 4),
        "source_px_per_m_median": round(
            float(np.median(source[sampled])) if sampled.any() else 0.0, 3
        ),
        "output_px_per_m_median": round(
            float(np.median(maximum[sampled])) if sampled.any() else 0.0, 3
        ),
        "source_over_output_worst_axis": {
            "min": round(float(ratio_worst[valid].min()) if valid.any() else 0.0, 6),
            "median": round(
                float(np.median(ratio_worst[valid])) if valid.any() else 0.0, 6
            ),
        },
        "source_over_output_texel_area": {
            "min": round(float(ratio_area[valid].min()) if valid.any() else 0.0, 6),
            "median": round(
                float(np.median(ratio_area[valid])) if valid.any() else 0.0, 6
            ),
        },
    }
    return {
        "covered_faces": int(seen.sum()),
        "covered_area_m2": round(float(areas[seen].sum()), 4),
        "sampled": sampled_note,
        "masked": {
            "faces": int((~sampled).sum()),
            "area_m2": round(float(areas[~sampled].sum()), 4),
            "area_fraction": round(float(areas[~sampled].sum() / areas.sum()), 6),
            "reasons": {
                reason: int(classes[reason].sum())
                for reason in ("below_density", "grazing", "unseen")
            },
        },
        "source_px_per_m": {
            "quantiles": {
                str(q): round(float(np.quantile(source[seen], q)), 3) for q in quantiles
            },
            "median": round(float(np.median(source[seen])) if seen.any() else 0.0, 3),
        },
        "output_px_per_m": {
            "worst_axis_median": round(
                float(np.median(maximum[seen])) if seen.any() else 0.0, 3
            ),
            "texel_area_median": round(
                float(np.median(geometric[seen])) if seen.any() else 0.0, 3
            ),
        },
        "density_match_median_ratio": round(
            float(np.median(maximum[seen]) / np.median(source[seen]))
            if seen.any()
            else 0.0,
            6,
        ),
        "gate_g5_sampled_pass": bool(
            valid.any() and float(ratio_worst[valid].min()) >= 1.0
        ),
        "gate_g5_interpretation": (
            "every source-sampled face supplies at least one source pixel per "
            "output texel on both axes (G5's both-axis rule); faces the source "
            "cannot support are masked to the swatch and counted, not painted"
        ),
    }


def render_sheet_view(
    triangles: projection.TriangleSet,
    sheet: np.ndarray,
    camera: common.Camera,
) -> tuple[np.ndarray, np.ndarray]:
    return fallback_g7.render_mesh_view(triangles, triangles.uvs, sheet, camera)


def hf_metrics(reference: np.ndarray, test: np.ndarray, mask: np.ndarray) -> dict:
    return fallback_g7.masked_hf_metrics(reference, test, mask)


def erode(mask: np.ndarray, radius: int = 3) -> np.ndarray:
    return fallback_g7.erode(mask, radius)


def save_crop(
    rgb: np.ndarray,
    path: Path,
    size: tuple[int, int] = (320, 180),
    quality: int = 90,
    center: tuple[int, int] | None = None,
) -> None:
    """Save a small review crop (JPEG); never a full derivative frame."""
    height, width = rgb.shape[:2]
    crop_width = min(size[0], width)
    crop_height = min(size[1], height)
    center_x = width // 2 if center is None else center[0]
    center_y = height // 2 if center is None else center[1]
    y0 = min(max(center_y - crop_height // 2, 0), max(height - crop_height, 0))
    x0 = min(max(center_x - crop_width // 2, 0), max(width - crop_width, 0))
    crop = np.clip(np.rint(rgb[y0 : y0 + crop_height, x0 : x0 + crop_width]), 0, 255)
    cv2.imwrite(
        str(path),
        cv2.cvtColor(crop.astype(np.uint8), cv2.COLOR_RGB2BGR),
        [cv2.IMWRITE_JPEG_QUALITY, quality],
    )


__all__ = [
    "DERIVED",
    "EVIDENCE",
    "FLOOR_REFERENCE_PX",
    "MIN_SAMPLING_COS",
    "PROVENANCE",
    "RUNTIME",
    "SWATCH_FLOOR",
    "SWATCH_WALL",
    "WALL_REFERENCE_PX",
    "bake_matched",
    "bridge_path",
    "choose_sheet_px",
    "classify_faces",
    "density_receipt",
    "ensure_runtime",
    "frame_images",
    "frame_sharpness",
    "frames_dir",
    "hf_metrics",
    "ladder_common",
    "load_cameras",
    "measure_source",
    "mesh_path",
    "output_density",
    "read_json",
    "render_sheet_view",
    "save_crop",
    "sha256_file",
    "surface_assets",
    "write_json",
]
