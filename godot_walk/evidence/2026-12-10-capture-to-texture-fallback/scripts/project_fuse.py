#!/usr/bin/env python3
"""Stage D: multi-frame projection and fusion onto ``slot-canyon-loft-v2``.

The implementation is deliberately small and CPU-only:

1. dump the committed loft mesh to JSON with ``fixture/dump_loft_mesh.gd``;
2. for every wall/floor triangle, score every bridged camera by projected
   pixels per metre (the #392 G5 quantity) with a normal-angle cut and a
   per-camera depth-buffer occlusion test;
3. bake the triangle into the loft's own UV sheet, sampling the best few
   cameras at the projected pixel, with per-frame exposure gain, a gradient
   weight and a robust per-texel median/mean fusion;
4. fill UV holes, downsample the supersampled bake, and record coverage,
   per-face density and per-face chosen views.

No library room, catalog or frozen file is written. The fused sheets go to the
runtime directory; only metrics and hashes are written to the evidence tree.

Run:
    /home/goya/anaconda3/envs/nerfstudio/bin/python project_fuse.py
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import warnings
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture_common as common

GODOT_SCENE = (
    "res://source_library/sources/video-22909eb734e4d8e2/rooms/"
    "slot-canyon-loft-v2/room.tscn"
)
MIN_COS_NORMAL = 0.12
DEPTH_TOLERANCE_M = 0.35
MAX_VIEWS = 4
SUPERSAMPLE = 2


def dump_mesh(force: bool = False) -> Path:
    output = common.DERIVED / "fields/loft_v2_mesh.json"
    if output.exists() and not force:
        return output
    command = [
        "godot4",
        "--headless",
        "--path",
        str(common.ROOT / "godot_walk"),
        "--script",
        "res://evidence/2026-12-10-capture-to-texture-fallback/fixture/dump_loft_mesh.gd",
        "--",
        f"--scene={GODOT_SCENE}",
        f"--out={output}",
    ]
    completed = subprocess.run(
        command,
        cwd=common.ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
    )
    if completed.returncode != 0:
        raise RuntimeError(completed.stdout + completed.stderr)
    return output


class TriangleSet:
    def __init__(self, surfaces: list[dict], names: tuple[str, ...]) -> None:
        positions = []
        uvs = []
        for surface in surfaces:
            if surface["name"] not in names:
                continue
            vertices = np.array(surface["positions"], dtype=np.float64).reshape(-1, 3)
            uv = np.array(surface["uvs"], dtype=np.float64).reshape(-1, 2)
            indices = np.array(surface["indices"], dtype=np.int64)
            positions.append(vertices[indices].reshape(-1, 3, 3))
            uvs.append(uv[indices].reshape(-1, 3, 2))
        self.triangles = np.concatenate(positions, axis=0)
        self.uvs = np.concatenate(uvs, axis=0)
        a = self.triangles[:, 1] - self.triangles[:, 0]
        b = self.triangles[:, 2] - self.triangles[:, 0]
        cross = np.cross(a, b)
        self.areas = 0.5 * np.linalg.norm(cross, axis=1)
        self.normals = cross / np.maximum(2.0 * self.areas[:, None], 1e-12)
        self.centroids = self.triangles.mean(axis=1)


def assign_wall_sides(triangles: TriangleSet, spec: dict) -> np.ndarray:
    points = np.array(
        [
            [float(station["position"][0]), float(station["position"][1])]
            for station in spec["stations"]
        ]
    )
    centroids = triangles.centroids[:, [0, 2]]
    sides = np.zeros(len(centroids), dtype=bool)
    for index, point in enumerate(centroids):
        best_distance = np.inf
        best_segment = 0
        best_ratio = 0.0
        for segment in range(len(points) - 1):
            start = points[segment]
            end = points[segment + 1]
            edge = end - start
            ratio = float(
                np.clip(
                    np.dot(point - start, edge) / max(np.dot(edge, edge), 1e-12),
                    0.0,
                    1.0,
                )
            )
            distance = float(np.linalg.norm(point - (start + ratio * edge)))
            if distance < best_distance:
                best_distance = distance
                best_segment = segment
                best_ratio = ratio
        start = points[best_segment]
        end = points[best_segment + 1]
        tangent = (end - start) / max(np.linalg.norm(end - start), 1e-12)
        offset = point - (start + best_ratio * (end - start))
        cross = tangent[0] * offset[1] - tangent[1] * offset[0]
        sides[index] = cross > 0.0
    return sides


def side_split_uv(triangles: TriangleSet, sides: np.ndarray) -> np.ndarray:
    uvs = triangles.uvs.copy()
    offsets = np.where(sides, 0.5, 0.0)
    uvs[:, :, 0] = 0.5 * uvs[:, :, 0] + offsets[:, None]
    return uvs


def load_cameras() -> list[common.Camera]:
    document = common.read_json(common.PROVENANCE / "sfm.json")
    sfm = document["reconstruction"]
    bridge = common.read_json(common.PROVENANCE / "bridge.json")
    frames_dir = Path(document["window"]["frames_dir"])
    frames = {path.name: path for path in frames_dir.glob("*.jpg")}
    brightness = []
    for record in bridge["cameras"]:
        image = common.load_rgb(frames[record["name"]])
        brightness.append(float(np.median(common.luminance(image))))
    target = float(np.median(brightness))
    cameras = []
    for record, median_luminance in zip(bridge["cameras"], brightness):
        gain = 1.0 if median_luminance <= 0 else target / median_luminance
        gain = float(np.clip(gain, 0.75, 1.35))
        cameras.append(
            common.Camera(
                name=record["name"],
                rotation_cam_to_world=np.array(
                    record["rotation_cam_to_world_godot"], dtype=np.float64
                ),
                centre_world=np.array(record["centre_godot"], dtype=np.float64),
                focal_px=float(sfm["focal_px"]),
                cx=float(sfm["cx"]),
                cy=float(sfm["cy"]),
                width=int(sfm["width"]),
                height=int(sfm["height"]),
                gain=gain,
                k1=float(sfm["k1"]),
            )
        )
    return cameras


def frame_images(cameras: list[common.Camera]) -> dict[str, np.ndarray]:
    document = common.read_json(common.PROVENANCE / "sfm.json")
    frames_dir = Path(document["window"]["frames_dir"])
    images = {}
    for camera in cameras:
        rgb = common.load_rgb(frames_dir / camera.name).astype(np.float64)
        images[camera.name] = rgb * camera.gain
    return images


def gradient_magnitude(rgb: np.ndarray) -> np.ndarray:
    grey = common.luminance(rgb).astype(np.float32)
    sobel_x = cv2.Sobel(grey, cv2.CV_32F, 1, 0, ksize=3)
    sobel_y = cv2.Sobel(grey, cv2.CV_32F, 0, 1, ksize=3)
    return cv2.magnitude(sobel_x, sobel_y)


def rasterize_depth(
    triangles: np.ndarray, camera: common.Camera, scale: float = 0.5
) -> np.ndarray:
    width = max(int(camera.width * scale), 8)
    height = max(int(camera.height * scale), 8)
    depth = np.full((height, width), np.inf, dtype=np.float64)
    pixels, camera_depth = camera.project(triangles.reshape(-1, 3))
    pixels = pixels.reshape(-1, 3, 2) * scale
    camera_depth = camera_depth.reshape(-1, 3)
    for index in range(len(triangles)):
        z = camera_depth[index]
        if np.any(z <= 0.05):
            continue
        xy = pixels[index]
        minimum = np.floor(xy.min(axis=0)).astype(int)
        maximum = np.ceil(xy.max(axis=0)).astype(int)
        x0, y0 = max(minimum[0], 0), max(minimum[1], 0)
        x1, y1 = min(maximum[0], width - 1), min(maximum[1], height - 1)
        if x1 < x0 or y1 < y0:
            continue
        grid_x, grid_y = np.meshgrid(
            np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5
        )
        v0 = xy[0]
        v1 = xy[1]
        v2 = xy[2]
        denominator = (v1[1] - v2[1]) * (v0[0] - v2[0]) + (v2[0] - v1[0]) * (
            v0[1] - v2[1]
        )
        if abs(denominator) < 1e-9:
            continue
        w0 = (
            (v1[1] - v2[1]) * (grid_x - v2[0]) + (v2[0] - v1[0]) * (grid_y - v2[1])
        ) / denominator
        w1 = (
            (v2[1] - v0[1]) * (grid_x - v2[0]) + (v0[0] - v2[0]) * (grid_y - v2[1])
        ) / denominator
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        if not np.any(inside):
            continue
        inverse_z = w0 / z[0] + w1 / z[1] + w2 / z[2]
        interpolated = 1.0 / np.maximum(inverse_z, 1e-12)
        region = depth[y0 : y1 + 1, x0 : x1 + 1]
        update = inside & (interpolated < region)
        region[update] = interpolated[update]
    return depth


def visible_depth(
    depth: np.ndarray, pixels: np.ndarray, camera_depth: np.ndarray, scale: float = 0.5
) -> np.ndarray:
    height, width = depth.shape
    x = np.clip((pixels[..., 0] * scale).astype(int), 0, width - 1)
    y = np.clip((pixels[..., 1] * scale).astype(int), 0, height - 1)
    reference = depth[y, x]
    return camera_depth <= reference + DEPTH_TOLERANCE_M


def triangle_candidates(
    triangles: TriangleSet,
    cameras: list[common.Camera],
    depths: dict[str, np.ndarray],
    exclude: str | None = None,
) -> list[list[dict]]:
    candidates: list[list[dict]] = [[] for _ in range(len(triangles.triangles))]
    for camera in cameras:
        if exclude is not None and camera.name == exclude:
            continue
        pixels, camera_depth = camera.project(triangles.centroids)
        inside = camera.inside(pixels, margin=2.0) & (camera_depth > 0.05)
        view = camera.centre_world[None, :] - triangles.centroids
        distance = np.linalg.norm(view, axis=1)
        direction = view / np.maximum(distance[:, None], 1e-9)
        cosine = np.abs(np.sum(triangles.normals * direction, axis=1))
        ground_scale = float(camera.focal_px) * cosine / np.maximum(distance, 1e-6)
        usable = inside & (cosine >= MIN_COS_NORMAL) & (distance > 0.15)
        visible = visible_depth(depths[camera.name], pixels, camera_depth)
        usable &= visible
        for index in np.nonzero(usable)[0]:
            candidates[int(index)].append(
                {
                    "camera": camera.name,
                    "px_per_m": float(ground_scale[index]),
                    "distance_m": float(distance[index]),
                    "cosine": float(cosine[index]),
                }
            )
    for index, entries in enumerate(candidates):
        entries.sort(key=lambda entry: entry["px_per_m"], reverse=True)
        candidates[index] = entries[:MAX_VIEWS]
    return candidates


def evaluate_uv_scale(
    triangles: TriangleSet,
    sheet_px: tuple[int, int],
    sheet_uvs: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Return per-triangle minimum and maximum output pixels per metre."""
    minimum = np.zeros(len(triangles.triangles))
    maximum = np.zeros(len(triangles.triangles))
    width, height = sheet_px
    for index in range(len(triangles.triangles)):
        points = triangles.triangles[index]
        e1 = points[1] - points[0]
        length = np.linalg.norm(e1)
        if length < 1e-9:
            minimum[index] = maximum[index] = 0.0
            continue
        e1 = e1 / length
        normal = triangles.normals[index]
        e2 = np.cross(normal, e1)
        matrix = np.array(
            [
                [length, float(np.dot(points[2] - points[0], e1))],
                [0.0, float(np.dot(points[2] - points[0], e2))],
            ]
        )
        if abs(np.linalg.det(matrix)) < 1e-9:
            minimum[index] = maximum[index] = 0.0
            continue
        uv0, uv1, uv2 = (triangles.uvs if sheet_uvs is None else sheet_uvs)[index]
        uv_matrix = np.array(
            [
                [uv1[0] - uv0[0], uv2[0] - uv0[0]],
                [uv1[1] - uv0[1], uv2[1] - uv0[1]],
            ]
        )
        jacobian = uv_matrix @ np.linalg.inv(matrix)
        pixel = np.diag([width, height]) @ jacobian
        singular = np.linalg.svd(pixel, compute_uv=False)
        maximum[index] = float(singular[0])
        minimum[index] = float(singular[-1])
    return minimum, maximum


def fill_holes(
    sheet: np.ndarray, coverage: np.ndarray, fallback: np.ndarray | None = None
) -> tuple[np.ndarray, dict]:
    """Fill uncovered texels from the committed #385 sheet, not invented detail.

    A level perspective camera at 1.6 m does not see the top of a 4.4 m wall, so
    roughly half the wall sheet has no projected source. Extending the nearest
    seen row produced flat bands and a hard waterline; Telea produced grey
    streaks. The candidate therefore falls back to the already-committed
    ``slot-canyon-loft-v2`` sheet for exactly those texels and records the
    fraction that is still the original swatch rather than the clip.
    """
    holes = coverage <= 1e-6
    hole_fraction = float(holes.mean())
    if not np.any(holes):
        return sheet, {"hole_fraction": 0.0, "method": "none"}
    filled = sheet.copy()
    if fallback is not None:
        fallback = cv2.resize(
            fallback,
            (coverage.shape[1], coverage.shape[0]),
            interpolation=cv2.INTER_AREA,
        )
        filled[holes] = fallback[holes]
        method = "committed slot-canyon-loft-v2 sheet fallback"
    else:
        method = "unfilled"
    return filled, {"hole_fraction": round(hole_fraction, 6), "method": method}


def bake(
    triangles: TriangleSet,
    cameras: list[common.Camera],
    images: dict[str, np.ndarray],
    gradients: dict[str, np.ndarray],
    depths: dict[str, np.ndarray],
    sheet_px: tuple[int, int],
    sheet_uvs: np.ndarray | None = None,
    fallback: np.ndarray | None = None,
    exclude: str | None = None,
    single_camera: str | None = None,
    fusion_mode: str = "mean",
    supersample: int = SUPERSAMPLE,
) -> dict:
    width, height = sheet_px[0] * supersample, sheet_px[1] * supersample
    sum_colour = np.zeros((height, width, 3), dtype=np.float64)
    weight_total = np.zeros((height, width), dtype=np.float64)
    hit_count = np.zeros((height, width), dtype=np.int16)
    candidates = triangle_candidates(triangles, cameras, depths, exclude)
    by_name = {camera.name: camera for camera in cameras}
    chosen_histogram: dict[str, int] = {}
    for index in range(len(triangles.triangles)):
        entries = candidates[index]
        if single_camera is not None:
            entries = [entry for entry in entries if entry["camera"] == single_camera][
                :1
            ]
        if fusion_mode == "top1":
            entries = entries[:1]
        if not entries:
            continue
        for entry in entries:
            chosen_histogram[entry["camera"]] = (
                chosen_histogram.get(entry["camera"], 0) + 1
            )
        source_uv = triangles.uvs if sheet_uvs is None else sheet_uvs
        uv = source_uv[index] * np.array([width, height])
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
        stack = np.zeros((len(entries), grid_x.shape[0], grid_x.shape[1], 3))
        weights = np.zeros((len(entries), grid_x.shape[0], grid_x.shape[1]))
        valid = np.zeros((len(entries), grid_x.shape[0], grid_x.shape[1]), dtype=bool)
        for slot, entry in enumerate(entries):
            camera = by_name[entry["camera"]]
            pixels, camera_depth = camera.project(world)
            inside_image = camera.inside(pixels, margin=1.0) & (camera_depth > 0.05)
            visible = visible_depth(depths[camera.name], pixels, camera_depth)
            mask = inside_image & visible & inside
            if not np.any(mask):
                continue
            colour = common.bilinear_sample(images[camera.name], pixels)
            gradient = common.bilinear_sample(
                gradients[camera.name][..., None], pixels[..., :2]
            )[..., 0]
            weight = (entry["px_per_m"] / 100.0) ** 2 * (0.2 + gradient / 80.0)
            stack[slot] = np.where(mask[..., None], colour, 0.0)
            weights[slot] = np.where(mask, weight, 0.0)
            valid[slot] = mask
        any_valid = valid.any(axis=0)
        if not np.any(any_valid):
            continue
        if fusion_mode == "top1":
            total = weights[0]
            fused = stack[0]
            target_weight = weight_total[y0 : y1 + 1, x0 : x1 + 1]
            target_colour = sum_colour[y0 : y1 + 1, x0 : x1 + 1]
            target_hits = hit_count[y0 : y1 + 1, x0 : x1 + 1]
            update = inside & any_valid
            target_colour[update] += fused[update] * total[update][:, None]
            target_weight[update] += total[update]
            target_hits[update] += valid.sum(axis=0)[update]
            continue
        stack_masked = np.where(valid[..., None], stack, np.nan)
        with np.errstate(invalid="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            median = np.nanmedian(stack_masked, axis=0)
            difference = np.nanmax(np.abs(stack_masked - median[None, ...]), axis=-1)
        median_finite = np.isfinite(median).all(axis=-1)
        accepted = valid & (np.nan_to_num(difference, nan=1e9) <= 42.0)
        accepted &= median_finite[None, ...]
        if not np.any(accepted):
            accepted = valid
        accepted_weights = weights * accepted
        total = accepted_weights.sum(axis=0)
        fused = np.sum(stack * accepted_weights[..., None], axis=0) / np.maximum(
            total[..., None], 1e-9
        )
        target_weight = weight_total[y0 : y1 + 1, x0 : x1 + 1]
        target_colour = sum_colour[y0 : y1 + 1, x0 : x1 + 1]
        target_hits = hit_count[y0 : y1 + 1, x0 : x1 + 1]
        update = inside & any_valid
        target_colour[update] += fused[update] * total[update][:, None]
        target_weight[update] += total[update]
        target_hits[update] += valid.sum(axis=0)[update]
    coverage = weight_total > 0.0
    sheet = np.zeros_like(sum_colour)
    sheet[coverage] = sum_colour[coverage] / weight_total[coverage, None]
    sheet, hole_record = fill_holes(sheet, coverage.astype(np.float64), fallback)
    downsampled = cv2.resize(
        np.clip(sheet, 0, 255).astype(np.float32),
        sheet_px,
        interpolation=cv2.INTER_AREA,
    )
    return {
        "sheet": downsampled,
        "coverage_fraction": round(float(coverage.mean()), 6),
        "holes": hole_record,
        "chosen_histogram": dict(
            sorted(chosen_histogram.items(), key=lambda item: -item[1])
        ),
        "candidates": candidates,
        "mean_hits_per_covered_texel": round(
            float(hit_count[coverage].mean()) if np.any(coverage) else 0.0, 4
        ),
    }


def density_receipt(
    triangles: TriangleSet,
    candidates: list[list[dict]],
    sheet_px: tuple[int, int],
    sheet_uvs: np.ndarray | None = None,
) -> dict:
    output_minimum, output_maximum = evaluate_uv_scale(triangles, sheet_px, sheet_uvs)
    source = np.zeros(len(triangles.triangles))
    covered = np.zeros(len(triangles.triangles), dtype=bool)
    for index, entries in enumerate(candidates):
        if entries:
            source[index] = entries[0]["px_per_m"]
            covered[index] = True
    valid = covered & (output_maximum > 0.0)
    ratio_min = source[valid] / output_maximum[valid]
    ratio_max = source[valid] / np.maximum(output_minimum[valid], 1e-9)
    quantiles = [0.0, 0.05, 0.25, 0.5, 0.75, 0.95, 1.0]
    return {
        "face_count": len(triangles.triangles),
        "covered_faces": int(covered.sum()),
        "covered_fraction": round(float(covered.mean()), 6),
        "output_px_per_m": {
            "median": round(
                float(np.median(output_maximum[valid])) if np.any(valid) else 0.0, 3
            ),
            "min": round(
                float(output_minimum[valid].min()) if np.any(valid) else 0.0, 3
            ),
            "max": round(
                float(output_maximum[valid].max()) if np.any(valid) else 0.0, 3
            ),
        },
        "source_px_per_m": {
            "quantiles": {
                str(q): round(float(np.quantile(source[covered], q)), 3)
                for q in quantiles
            },
            "median": round(
                float(np.median(source[covered])) if np.any(covered) else 0.0, 3
            ),
            "min": round(float(source[covered].min()) if np.any(covered) else 0.0, 3),
        },
        "source_px_per_output_texel": {
            "conservative": round(float(ratio_min.min()) if np.any(valid) else 0.0, 6),
            "median": round(float(np.median(ratio_min)) if np.any(valid) else 0.0, 6),
            "p95": round(
                float(np.quantile(ratio_min, 0.95)) if np.any(valid) else 0.0, 6
            ),
            "max_axis_median": round(
                float(np.median(ratio_max)) if np.any(valid) else 0.0, 6
            ),
        },
        "gate_g5_pass": bool(np.any(valid) and float(ratio_min.min()) >= 1.0),
        "gate_g5_interpretation": (
            "per-face projected source px/m divided by the worst output axis; the "
            "gate asks every face to reach 1.0, so the minimum is the pass value"
        ),
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force-mesh", action="store_true")
    options = parser.parse_args(arguments)
    common.ensure_runtime()
    mesh_path = dump_mesh(options.force_mesh)
    mesh = common.read_json(mesh_path)
    surfaces = mesh["surfaces"]
    cameras = load_cameras()
    images = frame_images(cameras)
    gradients = {name: gradient_magnitude(image) for name, image in images.items()}
    depths = {}
    all_triangles = TriangleSet(surfaces, ("floor", "lower", "upper"))
    for camera in cameras:
        depths[camera.name] = rasterize_depth(all_triangles.triangles, camera)

    wall = TriangleSet(surfaces, ("lower", "upper"))
    spec = common.read_json(common.BASE_ROOM / "geometry_spec.json")
    base_wall = common.load_rgb(
        common.BASE_ROOM / "textures/wall_section_sheet.png"
    ).astype(np.float64)
    base_floor = common.load_rgb(common.BASE_ROOM / "textures/floor_sheet.png").astype(
        np.float64
    )
    wall_fallback = np.concatenate([base_wall, base_wall], axis=1)
    wall_sides = assign_wall_sides(wall, spec)
    wall_sheet_uvs = side_split_uv(wall, wall_sides)
    floor = TriangleSet(surfaces, ("floor",))
    wall_bake = bake(
        wall,
        cameras,
        images,
        gradients,
        depths,
        common.WALL_SHEET_PX,
        sheet_uvs=wall_sheet_uvs,
        fallback=wall_fallback,
    )
    floor_bake = bake(
        floor,
        cameras,
        images,
        gradients,
        depths,
        common.FLOOR_SHEET_PX,
        fallback=base_floor,
    )
    wall_path = common.DERIVED / "sheets/wall_fused_4608x512.png"
    floor_path = common.DERIVED / "sheets/floor_fused_2048x448.png"
    common.save_rgb(wall_path, wall_bake["sheet"])
    common.save_rgb(floor_path, floor_bake["sheet"])

    wall_density = density_receipt(
        wall, wall_bake["candidates"], common.WALL_SHEET_PX, wall_sheet_uvs
    )
    floor_density = density_receipt(
        floor, floor_bake["candidates"], common.FLOOR_SHEET_PX
    )
    payload = {
        "schema_version": 1,
        "issue": 394,
        "status": "CPU projection and fusion completed",
        "mesh": {
            "path": str(mesh_path),
            "sha256": common.sha256_file(mesh_path),
            "triangle_count": mesh["triangle_count"],
            "wall_triangles": len(wall.triangles),
            "floor_triangles": len(floor.triangles),
            "room_meta": mesh["room_meta"],
        },
        "parameters": {
            "min_cos_normal": MIN_COS_NORMAL,
            "depth_tolerance_m": DEPTH_TOLERANCE_M,
            "max_views_per_face": MAX_VIEWS,
            "supersample": SUPERSAMPLE,
            "fusion": (
                "per-texel robust mean: median across accepted views, reject "
                "samples more than 42 RGB from the median, weight by "
                "(source px/m / 100)^2 * (0.2 + gradient/80)"
            ),
            "output_sheets": {
                "wall": list(common.WALL_SHEET_PX),
                "wall_base_sheet": list(common.BASE_WALL_SHEET_PX),
                "floor": list(common.FLOOR_SHEET_PX),
            },
            "wall_uv": (
                "candidate-only side split: left wall keeps u in [0,0.5], right "
                "wall is u+0.5, v stays height/4.8. The base loft maps both walls "
                "onto the same u because it was authored for a swatch, so the "
                "unmodified UV convention cannot hold unique two-sided texture."
            ),
            "exposure": "per-frame median-luminance gain, clipped to 0.75-1.35",
        },
        "cameras": [
            {
                "name": camera.name,
                "centre_godot": camera.centre_world.tolist(),
                "gain": round(camera.gain, 6),
            }
            for camera in cameras
        ],
        "wall": {
            "sheet_path": str(wall_path),
            "sheet_sha256": common.sha256_file(wall_path),
            "coverage_fraction": wall_bake["coverage_fraction"],
            "holes": wall_bake["holes"],
            "mean_hits_per_covered_texel": wall_bake["mean_hits_per_covered_texel"],
            "chosen_histogram": wall_bake["chosen_histogram"],
            "density": wall_density,
        },
        "floor": {
            "sheet_path": str(floor_path),
            "sheet_sha256": common.sha256_file(floor_path),
            "coverage_fraction": floor_bake["coverage_fraction"],
            "holes": floor_bake["holes"],
            "mean_hits_per_covered_texel": floor_bake["mean_hits_per_covered_texel"],
            "chosen_histogram": floor_bake["chosen_histogram"],
            "density": floor_density,
        },
        "wall_sides": {
            "left_faces": int(np.sum(~wall_sides)),
            "right_faces": int(np.sum(wall_sides)),
            "side_split_applied": True,
        },
        "gate_g5_pass": bool(
            wall_density["gate_g5_pass"] and floor_density["gate_g5_pass"]
        ),
        "note": (
            "the project mesh is the Antelope-derived loft; the clip is Cathedral "
            "Gorge. This is a cross-canyon transplant that tests the bridge, "
            "projection and metrics, not a claim that the filmed geometry matches "
            "this mesh"
        ),
        "operator_approved": False,
    }
    common.write_json(common.PROVENANCE / "projection.json", payload)
    print(
        f"PROJECTION_OK wall_cov={wall_bake['coverage_fraction']:.3f} "
        f"floor_cov={floor_bake['coverage_fraction']:.3f} "
        f"g5={payload['gate_g5_pass']} "
        f"wall_min_ratio={wall_density['source_px_per_output_texel']['conservative']:.3f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
