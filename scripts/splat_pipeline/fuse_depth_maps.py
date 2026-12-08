#!/usr/bin/env python3
"""Back-project filtered COLMAP depth maps into a multi-view consistent cloud.

COLMAP's ``stereo_fusion`` requires the geometric-consistency graph, and on the
VGGT-posed chevron walk that graph rejects almost every pixel. The per-view
depth maps themselves are usable, so this tool does the fusion directly:

* read the filtered ``*.photometric.bin`` / ``*.geometric.bin`` maps,
* back-project every stride-th pixel with its camera pose and intrinsics,
* keep a point only when a neighbouring view sees it at a compatible depth,
* sample the source image colour and write a binary PLY.

The result is a metric point cloud in the COLMAP model frame, ready for Poisson
meshing. It is not a replacement for ``stereo_fusion``; it exists because the
VGGT model has no tracks for COLMAP's own fusion path.

Usage::

    python3 fuse_depth_maps.py --dense-dir dense \
        --depth-kind photometric --stride 2 --output dense/fused_manual.ply
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

MIN_VALID_DEPTH = 1e-4


@dataclass(frozen=True)
class CameraView:
    name: str
    image_path: Path
    camera: object
    cam_from_world: object
    center: np.ndarray
    depth_path: Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dense-dir", required=True, type=Path)
    parser.add_argument("--depth-kind", choices=("photometric", "geometric"), default="photometric")
    parser.add_argument("--stride", type=int, default=2)
    parser.add_argument("--neighbours", type=int, default=3)
    parser.add_argument("--relative-tolerance", type=float, default=0.04)
    parser.add_argument("--absolute-tolerance", type=float, default=0.03)
    parser.add_argument("--min-consistent-views", type=int, default=1)
    parser.add_argument("--max-depth", type=float, default=20.0)
    parser.add_argument("--output", required=True, type=Path)
    return parser.parse_args()


def read_depth_map(path: Path) -> np.ndarray:
    raw = path.read_bytes()
    header_end = 0
    for _ in range(3):
        header_end = raw.index(b"&", header_end) + 1
    width, height, channels = (int(part) for part in raw[: header_end - 1].split(b"&")[:3])
    if channels != 1:
        raise ValueError(f"{path}: expected one channel, got {channels}")
    depth = np.frombuffer(raw[header_end:], dtype="<f4")
    if depth.size != width * height:
        raise ValueError(f"{path}: {depth.size} values for {width}x{height}")
    return depth.reshape(height, width)


def load_views(dense_dir: Path, depth_kind: str) -> list[CameraView]:
    import pycolmap

    reconstruction = pycolmap.Reconstruction(str(dense_dir / "sparse"))
    depth_dir = dense_dir / "stereo" / "depth_maps"
    image_dir = dense_dir / "images"
    views = []
    for image in reconstruction.images.values():
        depth_path = depth_dir / f"{image.name}.{depth_kind}.bin"
        image_path = image_dir / image.name
        if not depth_path.is_file() or not image_path.is_file():
            continue
        center = image.cam_from_world.inverse().translation
        views.append(
            CameraView(
                name=image.name,
                image_path=image_path,
                camera=reconstruction.cameras[image.camera_id],
                cam_from_world=image.cam_from_world,
                center=np.asarray(center, dtype=np.float64),
                depth_path=depth_path,
            )
        )
    if not views:
        raise ValueError(f"no {depth_kind} depth maps found under {depth_dir}")
    return sorted(views, key=lambda view: view.name)


def nearest_views(views: list[CameraView], index: int, count: int) -> list[CameraView]:
    distances = [
        (float(np.linalg.norm(views[index].center - other.center)), other_index)
        for other_index, other in enumerate(views)
        if other_index != index
    ]
    distances.sort()
    return [views[other_index] for _, other_index in distances[:count]]


def sample_depth(depth: np.ndarray, pixels: np.ndarray) -> np.ndarray:
    height, width = depth.shape
    columns = np.clip(np.rint(pixels[:, 0]).astype(np.int64), 0, width - 1)
    rows = np.clip(np.rint(pixels[:, 1]).astype(np.int64), 0, height - 1)
    values = depth[rows, columns].astype(np.float64)
    inside = (
        (pixels[:, 0] >= 0.0)
        & (pixels[:, 0] < width)
        & (pixels[:, 1] >= 0.0)
        & (pixels[:, 1] < height)
    )
    values[~inside] = 0.0
    return values


def consistent_points(
    view: CameraView,
    neighbours: list[CameraView],
    points: np.ndarray,
    depths: np.ndarray,
    relative_tolerance: float,
    absolute_tolerance: float,
    min_consistent_views: int,
) -> np.ndarray:
    agreements = np.zeros(len(points), dtype=np.int32)
    for neighbour in neighbours:
        camera_points = points @ neighbour.cam_from_world.rotation.matrix().T
        camera_points += neighbour.cam_from_world.translation
        in_front = camera_points[:, 2] > MIN_VALID_DEPTH
        pixels = np.zeros((len(points), 2), dtype=np.float64)
        if in_front.any():
            pixels[in_front] = neighbour.camera.img_from_cam(camera_points[in_front])
        neighbour_depth = sample_depth(read_depth_map(neighbour.depth_path), pixels)
        tolerance = np.maximum(
            absolute_tolerance, relative_tolerance * np.abs(depths)
        )
        agrees = (
            in_front
            & (neighbour_depth > MIN_VALID_DEPTH)
            & (np.abs(neighbour_depth - camera_points[:, 2]) <= tolerance)
        )
        agreements += agrees.astype(np.int32)
    return agreements >= min_consistent_views


def back_project(
    view: CameraView, depth: np.ndarray, stride: int, max_depth: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    height, width = depth.shape
    rows, columns = np.mgrid[0:height:stride, 0:width:stride]
    valid = (depth[rows, columns] > MIN_VALID_DEPTH) & (depth[rows, columns] < max_depth)
    rows = rows[valid].astype(np.float64)
    columns = columns[valid].astype(np.float64)
    values = depth[rows.astype(np.int64), columns.astype(np.int64)].astype(np.float64)

    # Pixel centre in COLMAP's convention. ``cam_from_img`` returns the
    # normalized image plane (x = X/Z, y = Y/Z), so the camera ray is
    # [x, y, 1] and the filtered depth is its Z coordinate.
    normalized = view.camera.cam_from_img(np.column_stack((columns, rows)))
    camera_points = np.column_stack((normalized, np.ones(len(normalized)))) * values[:, None]
    rotation = view.cam_from_world.rotation.matrix()
    world_points = (camera_points - view.cam_from_world.translation) @ rotation
    with Image.open(view.image_path) as image:
        colours = np.asarray(image.convert("RGB"))
    pixels = np.clip(
        np.column_stack((np.rint(columns), np.rint(rows))).astype(np.int64),
        [0, 0],
        [colours.shape[1] - 1, colours.shape[0] - 1],
    )
    return world_points, colours[pixels[:, 1], pixels[:, 0]], values


def write_ply(path: Path, points: np.ndarray, colours: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = (
        "ply\nformat binary_little_endian 1.0\n"
        f"element vertex {len(points)}\n"
        "property float x\nproperty float y\nproperty float z\n"
        "property uchar red\nproperty uchar green\nproperty uchar blue\n"
        "end_header\n"
    )
    structured = np.empty(
        len(points),
        dtype=[("x", "<f4"), ("y", "<f4"), ("z", "<f4"), ("red", "u1"), ("green", "u1"), ("blue", "u1")],
    )
    structured["x"], structured["y"], structured["z"] = points.T
    structured["red"], structured["green"], structured["blue"] = colours.T
    path.write_bytes(header.encode("ascii") + structured.tobytes())


def main() -> int:
    args = parse_args()
    views = load_views(args.dense_dir, args.depth_kind)
    all_points = []
    all_colours = []
    kept_total = 0
    for index, view in enumerate(views):
        depth = read_depth_map(view.depth_path)
        points, colours, depths = back_project(view, depth, args.stride, args.max_depth)
        neighbours = nearest_views(views, index, args.neighbours)
        keep = consistent_points(
            view,
            neighbours,
            points,
            depths,
            args.relative_tolerance,
            args.absolute_tolerance,
            args.min_consistent_views,
        )
        kept_total += int(keep.sum())
        all_points.append(points[keep])
        all_colours.append(colours[keep])
        print(f"{view.name}: {keep.sum()} / {len(points)} points kept")
    points = np.concatenate(all_points)
    colours = np.concatenate(all_colours)
    write_ply(args.output, points, colours)
    print(f"wrote {len(points)} points ({kept_total} before concatenation) to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
