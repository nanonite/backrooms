#!/usr/bin/env python3
"""Poisson surface from a VGGT point export.

The saved VGGT run exposes 150k sampled points (7,500 per frame) rather than
per-pixel depth maps. COLMAP's dense fusion cannot consume the model because its
points3D carry no 2D tracks, and the reconstruction is one-sided. This tool is
the last-resort surface step: clean the points, estimate normals, run Poisson
and trim the low-density hull that Poisson adds around unobserved space.

Usage::

    python3 poisson_mesh_from_points.py \
        --numpy-geometry run/datasets/vggt/vggt_geometry.npz \
        --output mesh.obj --depth 9
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import open3d as o3d


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--numpy-geometry", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--depth", type=int, default=9)
    parser.add_argument("--normal-radius", type=float, default=0.05)
    parser.add_argument("--normal-neighbours", type=int, default=30)
    parser.add_argument("--outlier-neighbours", type=int, default=30)
    parser.add_argument("--outlier-std-ratio", type=float, default=2.0)
    parser.add_argument("--trim-quantile", type=float, default=0.05)
    parser.add_argument("--threads", type=int, default=8)
    return parser.parse_args()


def load_cloud(geometry_path: Path) -> o3d.geometry.PointCloud:
    geometry = np.load(geometry_path, allow_pickle=False)
    cloud = o3d.geometry.PointCloud()
    cloud.points = o3d.utility.Vector3dVector(geometry["points"].astype(np.float64))
    cloud.colors = o3d.utility.Vector3dVector(
        geometry["colors"].astype(np.float64) / 255.0
    )
    return cloud


def clean_cloud(cloud: o3d.geometry.PointCloud, args: argparse.Namespace) -> o3d.geometry.PointCloud:
    cloud, _ = cloud.remove_statistical_outlier(
        nb_neighbors=args.outlier_neighbours, std_ratio=args.outlier_std_ratio
    )
    cloud.estimate_normals(
        o3d.geometry.KDTreeSearchParamHybrid(
            radius=args.normal_radius, max_nn=args.normal_neighbours
        )
    )
    cloud.orient_normals_towards_camera_location(np.zeros(3))
    cloud.orient_normals_consistent_tangent_plane(args.normal_neighbours)
    return cloud


def main() -> int:
    args = parse_args()
    cloud = clean_cloud(load_cloud(args.numpy_geometry), args)
    mesh, densities = o3d.geometry.TriangleMesh.create_from_point_cloud_poisson(
        cloud, depth=args.depth, linear_fit=True, n_threads=args.threads
    )
    densities = np.asarray(densities)
    mesh.remove_vertices_by_mask(densities < np.quantile(densities, args.trim_quantile))
    mesh.compute_vertex_normals()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if not o3d.io.write_triangle_mesh(str(args.output), mesh):
        print(f"ERROR: failed to write {args.output}")
        return 1
    print(
        f"wrote {len(mesh.triangles)} triangles / {len(mesh.vertices)} vertices "
        f"from {len(cloud.points)} cleaned points to {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
