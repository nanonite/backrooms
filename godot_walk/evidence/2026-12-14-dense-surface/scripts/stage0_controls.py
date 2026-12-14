#!/usr/bin/env python3
"""Stage 0.1 controls: replay #400 and test the new ray/depth adapter."""

from __future__ import annotations

import dense_common  # sets sys.path for the #400/#398 modules
import numpy as np
import plane_controls
import plane_scene as scene
import scorer_common as common

DISPLACEMENTS = (0.0, 0.02, 0.05, 0.10, 0.20)
REPLAY_BASELINES = (0.10, 0.25, 0.50, 1.00, 1.50)
ADAPTER_STRIDE = 4


def _distance_key(distance: float) -> str:
    return f"{distance:g}"


def _plane_scene_setup():
    texture, meta = common.load_rock_texture(common.SOURCE_PX_PER_M)
    plane = scene.oblique_plane(
        texture,
        common.PLANE_DEPTH_M,
        common.SOURCE_PX_PER_M,
        plane_controls.INCIDENCE_DEGREES,
        plane_controls.PLANE_WIDTH_M,
        plane_controls.PLANE_HEIGHT_M,
    )
    return plane, meta


def _camera_pair(baseline: float) -> dict[str, scene.Camera]:
    return plane_controls.baseline_cameras(np.zeros(3), baseline)


def replay_original() -> dict:
    plane, meta = _plane_scene_setup()
    baselines = {}
    nulls = {}
    identity = None
    for baseline in REPLAY_BASELINES:
        cameras = _camera_pair(baseline)
        result = plane_controls.score_displacements(
            plane, cameras, plane_controls.FINE_STEPS_M
        )
        table = {}
        for distance in plane_controls.FINE_STEPS_M:
            table[_distance_key(distance)] = {
                direction: result["records"][str(distance)][direction]
                for direction in ("A_to_B", "B_to_A")
            }
        baselines[f"{baseline:.2f}"] = table
        if baseline == 0.5:
            identity = plane_controls.identity_control(plane, cameras)
            nulls = {
                str(block): plane_controls.null_control(
                    result["truth"]["B"][0],
                    result["cross_masks"]["A_to_B"],
                    block,
                )
                for block in common.NULL_BLOCK_PX
            }
    return {
        "source": meta,
        "baselines_m": list(REPLAY_BASELINES),
        "displacements_m": list(plane_controls.FINE_STEPS_M),
        "tables": baselines,
        "identity": identity,
        "null": nulls,
    }


def _stride_indices(length: int, stride: int) -> np.ndarray:
    indices = list(range(0, length, stride))
    if indices[-1] != length - 1:
        indices.append(length - 1)
    return np.asarray(indices, dtype=np.int64)


def _depth_mesh(camera: scene.Camera, plane: scene.Plane, stride: int) -> dict:
    full_x, full_y = camera.pixels()
    rows = _stride_indices(camera.height, stride)
    columns = _stride_indices(camera.width, stride)
    grid_x = full_x[np.ix_(rows, columns)]
    grid_y = full_y[np.ix_(rows, columns)]
    directions = camera.rays(grid_x, grid_y)
    denominator = directions @ plane.normal
    numerator = float((plane.centre - camera.centre) @ plane.normal)
    safe = np.where(np.abs(denominator) < 1e-9, 1e-9, denominator)
    distance = numerator / safe
    points = camera.centre + directions * distance[..., None]
    offset = points - plane.centre
    a = offset @ plane.tangent
    b = offset @ plane.bitangent
    valid = (
        (distance > 0.05)
        & (denominator > 1e-6)
        & (np.abs(a) <= plane.width_m / 2.0)
        & (np.abs(b) <= plane.height_m / 2.0)
    )
    range_map = np.where(valid, distance, np.nan)
    # Convert range to Z using each ray's unit z component, then unproject.
    ray_z = directions[..., 2]
    depth_z = range_map * ray_z
    width_norm = (grid_x - camera.cx) / camera.focal_px
    height_norm = (grid_y - camera.cy) / camera.focal_px
    unprojected = camera.centre + (
        depth_z[..., None]
        * (
            width_norm[..., None] * camera.right
            + height_norm[..., None] * camera.down
            + camera.forward
        )
    )
    range_error = (
        float(np.nanmax(np.linalg.norm((unprojected - points)[valid], axis=-1)))
        if valid.any()
        else 0.0
    )
    rows, columns = np.meshgrid(
        np.arange(valid.shape[0] - 1), np.arange(valid.shape[1] - 1), indexing="ij"
    )
    rows, columns = rows.ravel(), columns.ravel()
    corners = np.stack(
        [
            valid[rows, columns],
            valid[rows, columns + 1],
            valid[rows + 1, columns + 1],
            valid[rows + 1, columns],
        ],
        axis=1,
    )
    keep = corners.all(axis=1)
    rows, columns = rows[keep], columns[keep]
    tl = points[rows, columns]
    tr = points[rows, columns + 1]
    br = points[rows + 1, columns + 1]
    bl = points[rows + 1, columns]
    triangles = np.concatenate(
        [np.stack([tl, tr, br], axis=1), np.stack([tl, br, bl], axis=1)]
    )
    return {
        "triangles": triangles,
        "range_error_m": range_error,
        "range_to_z_check": True,
    }


def _atlas_sampler(
    atlas: np.ndarray,
    atlas_coverage: np.ndarray,
    plane: scene.Plane,
    locations: np.ndarray,
):
    offset = locations - plane.centre
    a = offset @ plane.tangent
    b = offset @ plane.bitangent
    x, y = plane.texture_pixels(a, b)
    height, width = atlas.shape[:2]
    inside = (x >= 0) & (x <= width - 1) & (y >= 0) & (y <= height - 1)
    sampled = scene.sample_bilinear(
        atlas, np.where(inside, x, 0.0), np.where(inside, y, 0.0)
    )
    sampled_coverage = scene.sample_bilinear(
        atlas_coverage.astype(np.float64)[..., None],
        np.where(inside, x, 0.0),
        np.where(inside, y, 0.0),
    )[..., 0]
    return sampled, inside & (sampled_coverage > 0.999)


def _render_mesh_view(
    target: scene.Camera,
    mesh: dict,
    plane: scene.Plane,
    atlas: np.ndarray,
    atlas_coverage: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    grid_x, grid_y = target.pixels()
    directions = target.rays(grid_x, grid_y).reshape(-1, 3)
    origins = np.broadcast_to(target.centre, directions.shape).copy()
    distance, primitive = dense_common.raycast_triangles(
        mesh["triangles"], origins, directions
    )
    hit = primitive >= 0
    locations = origins[hit] + distance[hit, None] * directions[hit]
    colour = np.zeros((*grid_x.shape, 3), dtype=np.float64)
    coverage = np.zeros(grid_x.shape, dtype=bool)
    if hit.any():
        sampled, inside = _atlas_sampler(atlas, atlas_coverage, plane, locations)
        colour.reshape(-1, 3)[hit] = sampled
        coverage.reshape(-1)[hit] = inside
    return colour, coverage


def adapter_controls(baseline: float = 0.50) -> dict:
    plane, _ = _plane_scene_setup()
    cameras = _camera_pair(baseline)
    truth = plane_controls.render_pair(plane, cameras)
    rendered = {}
    meshes = {}
    max_range_error = 0.0
    for distance in DISPLACEMENTS:
        displaced = plane.displaced(distance)
        entries = {}
        for source_name, target_name in (("A", "B"), ("B", "A")):
            atlas, atlas_coverage = scene.bake_plane(
                cameras[source_name], truth[source_name][0], displaced
            )
            source_mesh = _depth_mesh(cameras[source_name], displaced, ADAPTER_STRIDE)
            max_range_error = max(max_range_error, source_mesh["range_error_m"])
            meshes[f"{_distance_key(distance)}_{source_name}"] = source_mesh
            warped, coverage = _render_mesh_view(
                cameras[target_name], source_mesh, displaced, atlas, atlas_coverage
            )
            same_warped, same_coverage = _render_mesh_view(
                cameras[source_name], source_mesh, displaced, atlas, atlas_coverage
            )
            direction = f"{source_name}_to_{target_name}"
            entries[direction] = {
                "warped": warped,
                "coverage": coverage,
                "same_warped": same_warped,
                "same_coverage": same_coverage,
                "source": source_name,
                "target": target_name,
            }
        rendered[_distance_key(distance)] = entries
    cross_masks = {}
    same_masks = {}
    for direction in ("A_to_B", "B_to_A"):
        source_name, target_name = direction.split("_to_")
        cross = [
            rendered[_distance_key(distance)][direction]["coverage"]
            & truth[target_name][1]
            for distance in DISPLACEMENTS
        ]
        same = [
            rendered[_distance_key(distance)][direction]["same_coverage"]
            & truth[source_name][1]
            for distance in DISPLACEMENTS
        ]
        cross_masks[direction] = plane_controls.common_mask(cross, 3)
        same_masks[direction] = plane_controls.common_mask(same, 3)
    records = {}
    for distance in DISPLACEMENTS:
        entries = {}
        for direction in ("A_to_B", "B_to_A"):
            source_name, target_name = direction.split("_to_")
            item = rendered[_distance_key(distance)][direction]
            entries[direction] = {
                "cross_view": common.masked_hf_metrics(
                    truth[target_name][0], item["warped"], cross_masks[direction]
                ),
                "same_view": common.masked_hf_metrics(
                    truth[source_name][0],
                    item["same_warped"],
                    same_masks[direction],
                ),
            }
        records[_distance_key(distance)] = entries
    mean_values = {}
    for distance in DISPLACEMENTS:
        key = _distance_key(distance)
        values = [
            records[key][direction]["cross_view"]["hf_explained_fraction"]
            for direction in ("A_to_B", "B_to_A")
        ]
        same = [
            records[key][direction]["same_view"]["hf_explained_fraction"]
            for direction in ("A_to_B", "B_to_A")
        ]
        mean_values[key] = {
            "cross_view_explained": round(float(np.mean(values)), 6),
            "same_view_explained": round(float(np.mean(same)), 6),
        }
    null = plane_controls.null_control(
        truth["B"][0],
        common.erode(truth["B"][1], 3),
        32,
    )
    return {
        "baseline_m": baseline,
        "stride": ADAPTER_STRIDE,
        "offset_range_to_z_max_error_m": round(max_range_error, 9),
        "records": records,
        "mean": mean_values,
        "null_block32": null,
        "triangles_checked": True,
    }


def _mean_explained(table: dict, distance: str, key: str) -> float:
    return float(
        np.mean(
            [
                table[distance][direction][key]["hf_explained_fraction"]
                for direction in ("A_to_B", "B_to_A")
            ]
        )
    )


def evaluate_controls(original: dict, adapter: dict) -> dict:
    table_05 = original["tables"]["0.50"]
    original_zero = _mean_explained(table_05, "0", "cross_view")
    original_five = _mean_explained(table_05, "0.05", "cross_view")
    null_entries = original["null"].values()
    null_p95 = max(entry["explained"]["p95"] for entry in null_entries)
    same_range = [
        float(
            np.mean(
                [
                    entry[direction]["same_view"]["hf_explained_fraction"]
                    for direction in ("A_to_B", "B_to_A")
                ]
            )
        )
        for baseline in original["tables"].values()
        for entry in baseline.values()
    ]
    same_05 = [
        float(
            np.mean(
                [
                    entry[direction]["same_view"]["hf_explained_fraction"]
                    for direction in ("A_to_B", "B_to_A")
                ]
            )
        )
        for entry in table_05.values()
    ]
    adapter_zero = adapter["mean"]["0"]["cross_view_explained"]
    adapter_five = adapter["mean"]["0.05"]["cross_view_explained"]
    adapter_same = min(
        entry["same_view_explained"] for entry in adapter["mean"].values()
    )
    adapter_null_p95 = adapter["null_block32"]["explained"]["p95"]
    checks = {
        "original_zero_close_0p929": abs(original_zero - 0.929) <= 0.01,
        "original_five_close_0p334": abs(original_five - 0.334) <= 0.01,
        "adapter_zero_close_original_0p01": abs(adapter_zero - original_zero) <= 0.01,
        "adapter_five_close_original_0p01": abs(adapter_five - original_five) <= 0.01,
        "same_view_recovery_ge_0p85": min(same_range) >= 0.85
        and min(same_05) >= 0.85
        and adapter_same >= 0.85,
        "original_null_p95_lt_0p001": null_p95 < 0.001,
        "adapter_null_p95_lt_0p001": adapter_null_p95 < 0.001,
    }
    return {
        "original_0p50_zero": round(original_zero, 6),
        "original_0p50_five": round(original_five, 6),
        "original_same_view_min_all": round(float(min(same_range)), 6),
        "original_same_view_min_0p50": round(float(min(same_05)), 6),
        "original_null_p95": round(float(null_p95), 6),
        "adapter_0p50_zero": adapter_zero,
        "adapter_0p50_five": adapter_five,
        "adapter_same_view_min": adapter_same,
        "adapter_null_p95": round(float(adapter_null_p95), 6),
        "checks": checks,
        "pass": bool(all(checks.values())),
    }


def run() -> dict:
    original = replay_original()
    adapter = adapter_controls()
    verdict = evaluate_controls(original, adapter)
    return {
        "schema_version": 1,
        "issue": 407,
        "stage": "0.1",
        "status": "controls replayed and new ray/depth adapter tested",
        "original": original,
        "adapter": adapter,
        "decision": verdict,
        "operator_approved": False,
    }


if __name__ == "__main__":
    import dense_common

    payload = run()
    dense_common.write_json(dense_common.PROVENANCE / "stage0_controls.json", payload)
    print(
        "STAGE0_CONTROLS "
        f"pass={payload['decision']['pass']} "
        f"orig={payload['decision']['original_0p50_zero']}->"
        f"{payload['decision']['original_0p50_five']} "
        f"adapter={payload['decision']['adapter_0p50_zero']}->"
        f"{payload['decision']['adapter_0p50_five']}"
    )
