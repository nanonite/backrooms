"""Bake per-node fused-atlas texture tiles onto the #410 0.5 m voxel scenes (#413).

The #410 geometry is reused unchanged: the same deterministic voxeliser and
seed produce the same 260 / 1388 Luanti nodes and nodebox patterns.  This module
adds two 16x16 RGB tiles per 1 m node cell, sampled from the same fused atlas
sheets that texture the Godot loft:

* a horizontal tile over the node's x/z footprint (used on +Y / -Y faces);
* a vertical tile on a plane aligned with the node's dominant horizontal
  surface normal (used on +X / -X / +Z / -Z faces).

Each tile texel is projected to the nearest point of the oriented mesh surface
cloud; that point carries the triangle's UV, so the atlas texel is looked up in
the exact fused sheet patch for that surface.  Tiles are packed into one PNG
atlas and addressed in Lua with the ``[sheet:WxH:X,Y`` texture modifier.
No third-party media is introduced: the sheets are the repository's own fused
source-frame atlases already used by the #398/#410 measured scenes.
"""

from __future__ import annotations

import hashlib
import math
import time
from dataclasses import dataclass
from pathlib import Path

import mesh_voxelizer as mv
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

TILE_PX = 16
SURFACE_SAMPLE_DENSITY_PER_M2 = mv.SAMPLE_DENSITY_PER_M2


@dataclass
class SurfaceCloud:
    positions: np.ndarray
    normals: np.ndarray
    uvs: np.ndarray
    surface_ids: np.ndarray


def surface_cloud_with_uv(mesh: mv.Mesh, seed: int = 410) -> SurfaceCloud:
    """Area-weighted oriented surface cloud carrying UVs and surface ids."""
    rng = np.random.default_rng(seed)
    areas = mv.triangle_areas(mesh)
    positions = []
    normals = []
    uvs = []
    surface_ids = []
    for index in range(mesh.triangles.shape[0]):
        count = max(1, round(float(areas[index]) * SURFACE_SAMPLE_DENSITY_PER_M2))
        r1 = np.sqrt(rng.random(count))
        r2 = rng.random(count)
        w0 = 1.0 - r1
        w1 = r1 * (1.0 - r2)
        w2 = r1 * r2
        triangle = mesh.triangles[index]
        uv = mesh.uvs[index]
        positions.append(
            w0[:, None] * triangle[0]
            + w1[:, None] * triangle[1]
            + w2[:, None] * triangle[2]
        )
        normals.append(np.repeat(mesh.normals[index][None, :], count, axis=0))
        uvs.append(w0[:, None] * uv[0] + w1[:, None] * uv[1] + w2[:, None] * uv[2])
        surface_ids.append(np.full(count, int(mesh.surface_ids[index]), dtype=np.int32))
    return SurfaceCloud(
        positions=np.concatenate(positions),
        normals=np.concatenate(normals),
        uvs=np.concatenate(uvs),
        surface_ids=np.concatenate(surface_ids),
    )


def surface_images_uint8(
    surface_images: dict[int, np.ndarray],
) -> dict[int, np.ndarray]:
    images: dict[int, np.ndarray] = {}
    for surface_id, image in surface_images.items():
        scaled = np.clip(np.asarray(image, dtype=np.float64), 0.0, 1.0) * 255.0
        images[int(surface_id)] = np.rint(scaled).astype(np.uint8)
    return images


def sample_colours(
    cloud: SurfaceCloud,
    nearest_indices: np.ndarray,
    images: dict[int, np.ndarray],
) -> np.ndarray:
    """Look up the fused-sheet RGB colour for each queried surface point."""
    uvs = cloud.uvs[nearest_indices]
    surface_ids = cloud.surface_ids[nearest_indices]
    colours = np.zeros((nearest_indices.shape[0], 3), dtype=np.uint8)
    for surface_id, image in images.items():
        mask = surface_ids == surface_id
        if not np.any(mask):
            continue
        height, width = image.shape[:2]
        u = np.mod(uvs[mask, 0], 1.0)
        v = np.mod(uvs[mask, 1], 1.0)
        columns = np.minimum((u * width).astype(np.int32), width - 1)
        rows = np.minimum((v * height).astype(np.int32), height - 1)
        colours[mask] = image[rows, columns]
    return colours


def node_query_points(
    node_key: tuple[int, int, int], normal: np.ndarray, tile_px: int
) -> np.ndarray:
    """Return 2*tile_px^2 query points: horizontal plane then vertical plane."""
    nx, ny, nz = node_key
    x0 = nx - 1.0
    y1 = float(ny)
    z0 = nz - 1.0
    cx, cy, cz = nx - 0.5, ny - 0.5, nz - 0.5
    step = 1.0 / tile_px
    offsets = (np.arange(tile_px, dtype=np.float64) + 0.5) * step
    cols_x = x0 + offsets
    cols_z = z0 + offsets
    rows_y_top_down = y1 - offsets
    rows_z = z0 + offsets

    gx = np.broadcast_to(cols_x[None, :], (tile_px, tile_px))
    gz = np.broadcast_to(cols_z[None, :], (tile_px, tile_px))
    horizontal = np.stack([gx, np.full_like(gx, cy), gz], axis=-1).reshape(-1, 3)

    if abs(float(normal[0])) >= abs(float(normal[2])):
        gx_v = np.full((tile_px, tile_px), cx)
        gy_v = np.broadcast_to(rows_y_top_down[:, None], (tile_px, tile_px))
        gz_v = np.broadcast_to(rows_z[None, :], (tile_px, tile_px))
        vertical = np.stack([gx_v, gy_v, gz_v], axis=-1).reshape(-1, 3)
    else:
        gx_v = np.broadcast_to(cols_x[None, :], (tile_px, tile_px))
        gy_v = np.broadcast_to(rows_y_top_down[:, None], (tile_px, tile_px))
        gz_v = np.full((tile_px, tile_px), cz)
        vertical = np.stack([gx_v, gy_v, gz_v], axis=-1).reshape(-1, 3)
    return np.concatenate([horizontal, vertical], axis=0)


def _register_tile(
    tiles: list[np.ndarray],
    tile_lookup: dict[bytes, int],
    tile: np.ndarray,
) -> int:
    payload = tile.tobytes()
    tile_id = tile_lookup.get(payload)
    if tile_id is None:
        tile_id = len(tiles)
        tile_lookup[payload] = tile_id
        tiles.append(tile)
    return tile_id


def pack_atlas(tiles: list[np.ndarray], tile_px: int) -> tuple[Image.Image, int, int]:
    cols = max(1, math.ceil(math.sqrt(len(tiles))))
    rows = max(1, math.ceil(len(tiles) / cols))
    atlas = Image.new("RGB", (cols * tile_px, rows * tile_px), (0, 0, 0))
    for tile_id, tile in enumerate(tiles):
        x = (tile_id % cols) * tile_px
        y = (tile_id // cols) * tile_px
        atlas.paste(Image.fromarray(tile, mode="RGB"), (x, y))
    return atlas, cols, rows


def bake_textured_scene(
    mesh: mv.Mesh,
    surface_images: dict[int, np.ndarray],
    resolution: float,
    name: str,
    obj_path: Path,
    seed: int = 410,
    tile_px: int = TILE_PX,
) -> dict:
    started = time.perf_counter()
    base = mv.voxelise(mesh, surface_images, resolution, name, obj_path, seed=seed)
    voxel_ms = round((time.perf_counter() - started) * 1000.0, 3)

    bake_started = time.perf_counter()
    images_u8 = surface_images_uint8(surface_images)
    cloud = surface_cloud_with_uv(mesh, seed=seed)
    cloud_tree = cKDTree(cloud.positions)
    base_nodes = base["scene"]["nodes"]
    node_keys = [(n[0], n[1], n[2]) for n in base_nodes]
    centres = np.array(
        [[key[0] - 0.5, key[1] - 0.5, key[2] - 0.5] for key in node_keys],
        dtype=np.float64,
    )
    _, centre_indices = cloud_tree.query(centres, workers=-1)
    dominant_normals = cloud.normals[centre_indices]

    query_blocks = [
        node_query_points(key, dominant_normals[i], tile_px)
        for i, key in enumerate(node_keys)
    ]
    all_queries = np.concatenate(query_blocks, axis=0)
    _, nearest_indices = cloud_tree.query(all_queries, workers=-1)
    colours = sample_colours(cloud, nearest_indices, images_u8)
    per_node = 2 * tile_px * tile_px

    tiles: list[np.ndarray] = []
    tile_lookup: dict[bytes, int] = {}
    node_tiles: list[list[int]] = []
    for node_index in range(len(node_keys)):
        start = node_index * per_node
        horizontal = colours[start : start + tile_px * tile_px].reshape(
            tile_px, tile_px, 3
        )
        vertical = colours[start + tile_px * tile_px : start + per_node].reshape(
            tile_px, tile_px, 3
        )
        h_id = _register_tile(tiles, tile_lookup, horizontal)
        v_id = _register_tile(tiles, tile_lookup, vertical)
        node_tiles.append([h_id, v_id])

    definitions: list[dict] = []
    definition_lookup: dict[tuple[int, int, int], int] = {}
    out_nodes: list[list[int]] = []
    for node_index, node in enumerate(base_nodes):
        h_id, v_id = node_tiles[node_index]
        def_key = (int(node[3]), h_id, v_id)
        def_id = definition_lookup.get(def_key)
        if def_id is None:
            def_id = len(definitions)
            definition_lookup[def_key] = def_id
            definitions.append({"pattern": int(node[3]), "tiles": [h_id, v_id]})
        out_nodes.append([int(node[0]), int(node[1]), int(node[2]), def_id])

    atlas, cols, rows = pack_atlas(tiles, tile_px)
    bake_ms = round((time.perf_counter() - bake_started) * 1000.0, 3)
    total_ms = round((time.perf_counter() - started) * 1000.0, 3)

    scene = dict(base["scene"])
    scene["nodes"] = out_nodes
    scene["node_definitions"] = definitions
    scene["atlas"] = {
        "file": "fused_atlas.png",
        "tile_px": tile_px,
        "cols": cols,
        "rows": rows,
        "tiles": len(tiles),
        "padding_tiles": 0,
        "palette": None,
    }
    scene["texture_method"] = (
        "per-node 16x16 RGB tiles projected to nearest oriented mesh surface "
        "point and sampled at its UV in the fused atlas sheet"
    )

    tile_means = np.array(
        [tile.reshape(-1, 3).mean(axis=0) for tile in tiles], dtype=np.float64
    )
    tile_stds = np.array(
        [tile.reshape(-1, 3).std(axis=0).mean() for tile in tiles], dtype=np.float64
    )
    base_palette = np.array(
        [mv.palette_index_to_rgb(int(node[4])) for node in base_nodes],
        dtype=np.float64,
    )
    node_tile_means = np.array(
        [tile_means[node_tiles[i][0]] for i in range(len(base_nodes))],
        dtype=np.float64,
    )
    colour_delta = np.abs(node_tile_means - base_palette).mean()

    metrics = {
        "scene": name,
        "resolution_m": resolution,
        "voxelise_ms": voxel_ms,
        "texture_bake_ms": bake_ms,
        "total_ms": total_ms,
        "surface_cloud_points": int(cloud.positions.shape[0]),
        "surface_sample_density_per_m2": SURFACE_SAMPLE_DENSITY_PER_M2,
        "tile_px": tile_px,
        "texels_per_node": 2 * tile_px * tile_px,
        "atlas_cols": cols,
        "atlas_rows": rows,
        "unique_tiles": len(tiles),
        "atlas_pixels": [cols * tile_px, rows * tile_px],
        "node_definitions": len(definitions),
        "unique_patterns": len({d["pattern"] for d in definitions}),
        "tile_mean_rgb_range": [
            [round(float(v), 2) for v in tile_means.min(axis=0)],
            [round(float(v), 2) for v in tile_means.max(axis=0)],
        ],
        "tile_mean_channel_std": round(float(tile_stds.mean()), 3),
        "tiles_with_detail_std_gt_4": int((tile_stds > 4.0).sum()),
        "mean_abs_tile_vs_palette_rgb_delta": round(float(colour_delta), 3),
        "nodes": len(out_nodes),
        "geometry_matches_410": (
            [(n[0], n[1], n[2], n[3]) for n in base_nodes]
            == [(n[0], n[1], n[2], definitions[n[3]]["pattern"]) for n in out_nodes]
        ),
    }
    return {
        "scene": scene,
        "atlas": atlas,
        "metrics": metrics,
        "base_voxels": base["voxels"],
        "surface_deviation": base["surface_deviation"],
        "solid_mask": base["solid_mask"],
        "index_min": base["index_min"],
        "clearance_inputs": {
            "resolution": resolution,
            "index_min": base["index_min"],
        },
    }


def atlas_sha256(atlas: Image.Image) -> str:
    digest = hashlib.sha256()
    digest.update(atlas.tobytes())
    return digest.hexdigest()
