#!/usr/bin/env python3
"""#404: score the MapAnything surface with the #400 withheld wall labels.

Two instruments, unchanged from #400:

* **signed normal bias** - each reserved SFM wall label is matched to the
  nearest same-side candidate wall face and the distance is signed along that
  face's normal, oriented toward the path;
* **first-hit cross-view transfer** - each reserved trial casts the source
  observation ray into the candidate surface, takes the first hit, reprojects
  it into the target camera and compares it with that camera's observation,
  over *all* reserved trials, reporting success within 1 and 3 px.

The candidate surface is the MapAnything point map, triangulated on the
prediction grid with per-frame quad drops at depth seams.  A per-frame point
map reproduces its own pixels, so a ray cast from a frame into a surface that
contains that frame would be a self-projection: the primary arm removes the
source frame's triangles.  The all-frames arm is reported only as the size of
that leak.

Labels, bins and the ray marcher are imported from #400/#398, not restated.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python score_surface.py
"""

from __future__ import annotations

import ma_common  # isort: skip - must be imported before the #400 modules

import geometry_common as geometry
import geometry_replacement as replacement
import numpy as np

#: Candidate triangles whose longest edge exceeds this are depth seams.
MAX_EDGE_M = 0.30
#: The native prediction grid is 294 x 518 (1.6 cm wall spacing).  The NumPy
#: ray marcher is the #400 code and tests every ray against every face, so the
#: grid is decimated by this stride before triangulation: 49 x 86 samples,
#: about 10 cm on the wall, still finer than the 2 832-triangle loft the
#: scorer was validated on, and 168 k instead of 5.8 M triangles.
GRID_STRIDE = 6
#: Rays per cast chunk; chosen so one temporary stays under ~150 MB.
CAST_CHUNK = 32
#: Wall-like candidate face: radial distance band and radial-normal agreement.
WALL_RADIUS_M = (0.6, 3.0)
WALL_RADIAL_DOT = 0.6


def load_point_maps() -> dict:
    path = ma_common.POINT_MAPS
    if not path.is_file():
        raise RuntimeError(f"run run_mapanything.py first: {path} is missing")
    with np.load(path, allow_pickle=False) as bundle:
        return {key: bundle[key] for key in bundle.files}


def registration(bundle: dict) -> dict:
    fitted = ma_common.point_map_registration(bundle)
    scale = fitted["scale"]
    rotation = fitted["rotation"]
    translation = fitted["translation"]
    rms = fitted["rms_m"]
    colmap = ma_common.colmap_similarity()
    relative = rotation.T @ colmap["rotation"]
    angle = float(
        np.degrees(np.arccos(np.clip((np.trace(relative) - 1.0) / 2.0, -1.0, 1.0)))
    )
    return {
        "method": "MapAnything predicted camera centres -> bridge centre_godot",
        "scale": float(scale),
        "rotation": rotation,
        "translation": translation,
        "rms_m": float(rms),
        "colmap_similarity": {
            "scale": float(colmap["scale"]),
            "rms_m": float(colmap["rms_m"]),
        },
        "agreement_with_colmap": {
            "scale_ratio": float(scale / colmap["scale"]),
            "rotation_angle_deg": angle,
            "note": (
                "a locked-camera run should reproduce the COLMAP similarity up "
                "to the learned metric scale; a large angle means the model did "
                "not hold the supplied poses"
            ),
        },
    }


def triangulate(points: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """Two triangles per fully valid grid quad, dropping long-edge seams."""
    height, width = valid.shape
    rows, columns = np.meshgrid(
        np.arange(height - 1), np.arange(width - 1), indexing="ij"
    )
    rows = rows.ravel()
    columns = columns.ravel()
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
    top_left = points[rows, columns]
    top_right = points[rows, columns + 1]
    bottom_right = points[rows + 1, columns + 1]
    bottom_left = points[rows + 1, columns]
    first = np.stack([top_left, top_right, bottom_right], axis=1)
    second = np.stack([top_left, bottom_right, bottom_left], axis=1)
    triangles = np.concatenate([first, second], axis=0)
    edges = np.stack(
        [
            np.linalg.norm(triangles[:, 1] - triangles[:, 0], axis=1),
            np.linalg.norm(triangles[:, 2] - triangles[:, 1], axis=1),
            np.linalg.norm(triangles[:, 0] - triangles[:, 2], axis=1),
        ],
        axis=1,
    )
    return triangles[edges.max(axis=1) <= MAX_EDGE_M]


def build_mesh(bundle: dict, registration_result: dict, exclude: int | None = None):
    scale = registration_result["scale"]
    rotation = registration_result["rotation"]
    translation = registration_result["translation"]
    triangles = []
    ownership = []
    for frame, name in enumerate(bundle["frame_names"]):
        if exclude is not None and frame == exclude:
            continue
        points = bundle["pts3d"][frame].astype(np.float64)[::GRID_STRIDE, ::GRID_STRIDE]
        mask = bundle["mask"][frame][::GRID_STRIDE, ::GRID_STRIDE]
        depth = bundle["depth_z"][frame][::GRID_STRIDE, ::GRID_STRIDE, 0]
        valid = mask & np.isfinite(points).all(axis=2) & (depth > 0.0)
        room = (scale * (points.reshape(-1, 3) @ rotation.T) + translation).reshape(
            points.shape
        )
        candidate = triangulate(room, valid)
        if len(candidate):
            triangles.append(candidate)
            ownership.append(np.full(len(candidate), frame, dtype=np.int16))
    if not triangles:
        raise RuntimeError("no valid candidate triangles")
    triangles = np.concatenate(triangles)
    ownership = np.concatenate(ownership)
    return {
        "vertices": triangles.reshape(-1, 3),
        "faces": np.arange(triangles.size // 3).reshape(-1, 3),
        "triangles": triangles,
        "ownership": ownership,
        "frame_names": [str(value) for value in bundle["frame_names"]],
    }


def classify_faces(triangles: np.ndarray, path: dict, up: np.ndarray) -> dict:
    centroids = triangles.mean(axis=1)
    nearest = geometry.nearest_path(centroids, path)
    radial = centroids - nearest["closest"]
    radial_length = np.linalg.norm(radial, axis=1)
    direction = radial / np.maximum(radial_length, 1e-12)[:, None]
    normals = np.cross(
        triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    )
    normals /= np.maximum(np.linalg.norm(normals, axis=1), 1e-12)[:, None]
    radial_dot = np.abs(np.einsum("ij,ij->i", normals, direction))
    wall = (
        (radial_length >= WALL_RADIUS_M[0])
        & (radial_length <= WALL_RADIUS_M[1])
        & (radial_dot >= WALL_RADIAL_DOT)
    )
    lateral_axis = np.cross(nearest["tangent"], up)
    lateral_axis /= np.maximum(np.linalg.norm(lateral_axis, axis=1), 1e-12)[:, None]
    signed = np.einsum("ij,ij->i", centroids - nearest["closest"], lateral_axis)
    side = np.where(signed < 0.0, "left", "right")
    toward_path = nearest["closest"] - centroids
    flip = np.einsum("ij,ij->i", normals, toward_path) < 0.0
    normals = np.where(flip[:, None], -normals, normals)
    return {
        "wall": wall,
        "side": side,
        "normals": normals,
        "radial_m": radial_length,
    }


def build_labels(rec) -> dict:
    sfm = geometry.read_json(geometry.SFM)
    bridge = geometry.read_json(geometry.BRIDGE)
    _, rotation, _, _ = geometry.similarity()
    points, point_ids = geometry.cloud()
    path = geometry.path_arrays(bridge)
    labels = geometry.build_labels(points, point_ids, rec, sfm, rotation, path)
    return {
        "points": points,
        "point_ids": point_ids,
        "path": path,
        "labels": labels,
        "hash": geometry.label_hash(labels, point_ids),
        "bridge": bridge,
    }


def score_bias(mesh: dict, faces: dict, labels: dict, points: np.ndarray) -> dict:
    wall_faces = np.nonzero(faces["wall"])[0]
    submesh = {"vertices": mesh["vertices"], "wall_faces": mesh["faces"][wall_faces]}
    frame = {
        "side": faces["side"][wall_faces],
        "normals": faces["normals"][wall_faces],
    }
    wall_mask = labels["wall"] & labels["reserved"]
    bias = geometry.signed_wall_bias(points, labels, submesh, frame, wall_mask)
    return {
        "summary": replacement.summarise(bias["signed_m"][wall_mask]),
        "bins": replacement.binned_bias(bias["signed_m"], labels, wall_mask),
    }


def cast_and_measure(trials: list[dict], mesh: dict) -> dict:
    """The #400 ray rule, stated here so the cast chunk can be bounded.

    Each trial lifts the source observation through the COLMAP camera model,
    casts that ray into the candidate triangle soup, takes the first hit and
    compares its reprojection with the target camera's observation.
    """
    origins = np.zeros((len(trials), 3))
    directions = np.zeros((len(trials), 3))
    target_pixels = np.zeros((len(trials), 2))
    for index, trial in enumerate(trials):
        observed_source = np.array(
            trial["source_image"].points2D[trial["source_index"]].xy
        )
        observed_target = np.array(
            trial["target_image"].points2D[trial["target_index"]].xy
        )
        source_normalized = np.asarray(
            trial["source_model"].cam_from_img(observed_source)
        )
        target_normalized = np.asarray(
            trial["target_model"].cam_from_img(observed_target)
        )
        target_pixels[index] = np.array(
            [
                trial["target_camera"]["focal"] * target_normalized[0]
                + trial["target_camera"]["width"] / 2.0,
                trial["target_camera"]["focal"] * target_normalized[1]
                + trial["target_camera"]["height"] / 2.0,
            ]
        )
        origins[index] = trial["source_camera"]["centre"]
        directions[index] = geometry.ray_direction(
            trial["source_camera"], source_normalized
        )
    distance, face = geometry.cast_rays(origins, directions, mesh, chunk=CAST_CHUNK)
    hit = face >= 0
    hit_point = origins + distance[:, None] * directions
    errors = np.full(len(trials), np.nan)
    for index, trial in enumerate(trials):
        if not hit[index]:
            continue
        pixels, depth = geometry.project_bridge(
            trial["target_camera"], hit_point[index : index + 1]
        )
        if depth[0] > 0.05:
            errors[index] = float(np.linalg.norm(pixels[0] - target_pixels[index]))
    return {"hit": hit, "errors": errors, "hit_point": hit_point}


def summarise_transfer(
    labels: dict,
    trials: list[dict],
    positions: np.ndarray,
    cast: dict,
    path: dict,
    up: np.ndarray,
) -> dict:
    hit = cast["hit"]
    errors = cast["errors"]
    hit_point = cast["hit_point"]
    count = len(errors)
    within_one = errors <= 1.0
    within_three = errors <= 3.0
    out_of_view = hit & np.isnan(errors)
    side = labels["side"][positions]
    station = labels["station"][positions]
    elevation = labels["elevation"][positions]
    triangulation = labels["triangulation_deg"][positions]

    # Failure modes beyond the pixel error: depth order against the label,
    # a wall label hitting a floor/background surface, and the wrong wall side.
    nearest = geometry.nearest_path(np.where(hit[:, None], hit_point, 0.0), path)
    radial = hit_point - nearest["closest"]
    radial_length = np.linalg.norm(radial, axis=1)
    wall_like = (
        hit
        & (radial_length >= WALL_RADIUS_M[0])
        & (radial_length <= WALL_RADIUS_M[1])
        & (hit_point[:, 1] > 0.3)
    )
    lateral_axis = np.cross(nearest["tangent"], up)
    lateral_axis /= np.maximum(np.linalg.norm(lateral_axis, axis=1), 1e-12)[:, None]
    signed = np.einsum("ij,ij->i", radial, lateral_axis)
    hit_side = np.where(signed < 0.0, "left", "right")
    wrong_side = wall_like & (hit_side != side)
    depth_fail = np.zeros(count, dtype=bool)
    for index, trial in enumerate(trials):
        if not hit[index]:
            continue
        _, hit_depth = geometry.project_bridge(
            trial["target_camera"], hit_point[index : index + 1]
        )
        _, point_depth = geometry.project_bridge(
            trial["target_camera"], trial["xyz"][None, :]
        )
        depth_fail[index] = abs(float(hit_depth[0]) - float(point_depth[0])) > 0.5

    def record(selected: np.ndarray) -> dict:
        total = int(selected.sum())
        if total == 0:
            return {"trials": 0}
        finite = selected & np.isfinite(errors)
        return {
            "trials": total,
            "hit": int((selected & hit).sum()),
            "no_hit": int((selected & ~hit).sum()),
            "out_of_view": int((selected & out_of_view).sum()),
            "wrong_side": int((selected & wrong_side).sum()),
            "surface_mismatch": int((selected & hit & ~wall_like).sum()),
            "depth_order_fail": int((selected & depth_fail).sum()),
            "within_1px": int((selected & within_one).sum()),
            "within_3px": int((selected & within_three).sum()),
            "within_1px_over_all": round(
                float((selected & within_one).sum()) / total, 6
            ),
            "within_3px_over_all": round(
                float((selected & within_three).sum()) / total, 6
            ),
            "median_error_px": round(float(np.median(errors[finite])), 4)
            if finite.any()
            else None,
            "p95_error_px": round(float(np.quantile(errors[finite], 0.95)), 4)
            if finite.any()
            else None,
        }

    output = {
        "all": record(np.ones(count, dtype=bool)),
        "side": {},
        "station": {},
        "elevation": {},
        "triangulation": {},
    }
    for value in geometry.SIDE_BINS:
        output["side"][value] = record(side == value)
    for name, edges, values in (
        ("station", geometry.STATION_BINS, station),
        ("elevation", geometry.ELEVATION_BINS, elevation),
        ("triangulation", geometry.TRIANGULATION_BINS, triangulation),
    ):
        for index in range(len(edges) - 1):
            label = f"{edges[index]:g}_{edges[index + 1]:g}"
            output[name][label] = record(
                (values >= edges[index]) & (values < edges[index + 1])
            )
    return output


def transfer_arms(
    bundle: dict,
    registration_result: dict,
    labels: dict,
    point_index: dict[int, int],
    trials: list[dict],
    path: dict,
    up: np.ndarray,
) -> dict:
    full = build_mesh(bundle, registration_result)
    cast = cast_and_measure(trials, full)
    positions = np.array([point_index[trial["point_id"]] for trial in trials])
    arms = {"all_frames": summarise_transfer(labels, trials, positions, cast, path, up)}

    source_frames = np.array(
        [full["frame_names"].index(trial["source_image"].name) for trial in trials]
    )
    hit = np.zeros(len(trials), dtype=bool)
    errors = np.full(len(trials), np.nan)
    hit_point = np.zeros((len(trials), 3))
    for frame in range(len(full["frame_names"])):
        selected = np.nonzero(source_frames == frame)[0]
        if not len(selected):
            continue
        submesh = build_mesh(bundle, registration_result, exclude=frame)
        subset = [trials[index] for index in selected]
        subset_cast = cast_and_measure(subset, submesh)
        hit[selected] = subset_cast["hit"]
        errors[selected] = subset_cast["errors"]
        hit_point[selected] = subset_cast["hit_point"]
    arms["leave_source_out"] = summarise_transfer(
        labels,
        trials,
        positions,
        {"hit": hit, "errors": errors, "hit_point": hit_point},
        path,
        up,
    )
    return arms


def main() -> int:
    bundle = load_point_maps()
    rec = geometry.reconstruction()
    setup = build_labels(rec)
    labels = setup["labels"]
    labels["index"] = {key: index for index, key in enumerate(setup["point_ids"])}
    path = setup["path"]
    registered = registration(bundle)

    mesh = build_mesh(bundle, registered)
    faces = classify_faces(mesh["triangles"], path, labels["up"])
    bias = score_bias(mesh, faces, labels, setup["points"])

    trials = replacement.observation_trials(
        rec,
        labels,
        setup["bridge"],
        labels["index"],
        path,
        setup["points"],
    )
    arms = transfer_arms(
        bundle, registered, labels, labels["index"], trials, path, labels["up"]
    )

    payload = {
        "schema_version": 1,
        "issue": 404,
        "status": "MapAnything depth surface scored with the #400 instrument",
        "candidate": {
            "surface": "triangulated MapAnything point maps (all 20 frames)",
            "grid_stride": GRID_STRIDE,
            "cast_chunk": CAST_CHUNK,
            "max_edge_m": MAX_EDGE_M,
            "wall_radius_m": list(WALL_RADIUS_M),
            "wall_radial_dot": WALL_RADIAL_DOT,
            "triangles": len(mesh["triangles"]),
            "wall_triangles": int(faces["wall"].sum()),
            "frames": len(mesh["frame_names"]),
        },
        "registration": {
            key: value
            for key, value in registered.items()
            if key not in ("rotation", "translation")
        },
        "registration_transform": {
            "scale": registered["scale"],
            "rotation": np.round(registered["rotation"], 8).tolist(),
            "translation": np.round(registered["translation"], 8).tolist(),
        },
        "labels": {
            "hash": setup["hash"],
            "hash_matches_400_prefix": setup["hash"].startswith("14c96555"),
            "population": {
                "wall_reserved": int((labels["wall"] & labels["reserved"]).sum()),
                "floor_reserved": int((labels["floor"] & labels["reserved"]).sum()),
            },
        },
        "signed_wall_bias": {
            "summary": bias["summary"],
            "bins": bias["bins"],
        },
        "first_hit_transfer": {"trials": len(trials), "arms": arms},
        "operator_approved": False,
    }
    ma_common.write_json(ma_common.PROVENANCE / "surface.json", payload)
    print(
        "SURFACE "
        f"bias_median_abs={bias['summary'].get('median_abs_m')} "
        f"bias_signed={bias['summary'].get('median_signed_m')} "
        f"transfer3={arms['leave_source_out']['all'].get('within_3px_over_all')} "
        f"triangles={len(mesh['triangles'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
