"""Deterministic measured-mesh voxeliser for Luanti node lattices (#410).

The input is an OBJ exported from the Godot loft builder (triangles, UVs and
one ``usemtl surface_<k>`` marker per surface, written after that surface's
faces). The voxeliser:

* samples each surface texture at the mesh UVs to get a colour per surface point;
* builds a dense oriented surface point cloud whose face normals point inward;
* classifies voxel centres with an inside test: the sign of the nearest
  oriented surface sample (`dot(p - q, n) >= 0` means interior/air);
* adds a watertight surface shell: every voxel whose *interior* intersects a
  triangle is solid (strict triangle/AABB separating-axis test, so a floor
  lying exactly on a lattice plane does not thicken upward);
* adds one voxel of exterior backing behind the shell, keeping open-top meshes
  open above the rim;
* carries one sampled texture colour per Luanti node (6x6x6 RGB palette, 216
  colours addressed by ``param2``);
* emits Luanti node cells at 1 m pitch, with 0.5 m / 0.25 m sub-voxels encoded
  as fixed nodebox patterns inside the 1 m nodes.

All sampling is deterministic (fixed RNG seed). Pure Python + numpy + scipy +
Pillow; no engine or GPU use.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

PALETTE_LEVELS = 6  # 6x6x6 = 216 colours, fits Luanti's 256-entry palette
PALETTE_SIZE = PALETTE_LEVELS**3
SAMPLE_DENSITY_PER_M2 = 150.0  # ~8 cm surface sample spacing
DEVIATION_SAMPLES = 30000
DEVATION_QUERY_NEIGHBOURS = 64
CAPSULE_RADIUS_M = 0.3
CAPSULE_HEIGHT_M = 1.2
CAPSULE_SAMPLE_HEIGHTS_M = (0.05, 0.3, 0.6, 0.9, 1.15)
BACKING_LAYERS = 1


@dataclass
class Mesh:
    triangles: np.ndarray  # (T, 3, 3) float64 positions
    uvs: np.ndarray  # (T, 3, 2) float64
    surface_ids: np.ndarray  # (T,) int32
    normals: np.ndarray  # (T, 3) geometric unit normals (inward)


def parse_obj(path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Parse the OBJ form written by the Godot loft export scripts.

    Returns (triangles, uvs, surface_ids). Faces precede their surface's
    ``usemtl surface_<k>`` line in these exports, so pending faces are assigned
    when the marker is read.
    """
    vertices: list[tuple[float, float, float]] = []
    texture_coords: list[tuple[float, float]] = []
    pending: list[tuple[tuple[int, int], ...]] = []
    triangles: list[list[tuple[int, int]]] = []
    uvs: list[list[tuple[float, float]]] = []
    surface_ids: list[int] = []

    def flush(surface_id: int) -> None:
        for face in pending:
            for offset in range(1, len(face) - 1):
                corners = (face[0], face[offset], face[offset + 1])
                triangles.append([vertices[v] for v, _ in corners])
                uvs.append([texture_coords[t] for _, t in corners])
                surface_ids.append(surface_id)
        pending.clear()

    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("v "):
            _, x, y, z = line.split()[:4]
            vertices.append((float(x), float(y), float(z)))
        elif line.startswith("vt "):
            _, u, v = line.split()[:3]
            texture_coords.append((float(u), float(v)))
        elif line.startswith("f "):
            corners = line.split()[1:]
            face = []
            for corner in corners:
                parts = corner.split("/")
                vertex_index = int(parts[0]) - 1
                uv_index = (
                    int(parts[1]) - 1 if len(parts) > 1 and parts[1] else vertex_index
                )
                face.append((vertex_index, uv_index))
            pending.append(tuple(face))
        elif line.startswith("usemtl "):
            marker = line.split()[1]
            if not marker.startswith("surface_"):
                raise ValueError(f"unexpected material marker {marker!r}")
            flush(int(marker.split("_", 1)[1]))
    if pending:
        raise ValueError("OBJ ended with faces that have no usemtl marker")

    positions = np.array(triangles, dtype=np.float64)
    uv_array = np.array(uvs, dtype=np.float64)
    surface_array = np.array(surface_ids, dtype=np.int32)
    return positions, uv_array, surface_array


def load_mesh(obj_path: Path) -> Mesh:
    triangles, uvs, surface_ids = parse_obj(obj_path)
    edge_a = triangles[:, 1] - triangles[:, 0]
    edge_b = triangles[:, 2] - triangles[:, 0]
    normals = np.cross(edge_a, edge_b)
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    normals = np.divide(normals, lengths, out=np.zeros_like(normals), where=lengths > 0)
    return Mesh(triangles=triangles, uvs=uvs, surface_ids=surface_ids, normals=normals)


def orient_normals_inward(
    mesh: Mesh, path_centres: np.ndarray, centre_height: float = 1.5
) -> Mesh:
    """Orient every face normal toward the room interior.

    The loft walls and floor already wind inward; the cap fans wind outward in
    the #406 builder, which would flip the inside test near the end caps. The
    room centreline is the interior reference: the face normal must point
    toward the nearest centreline station, lifted to ``centre_height``.
    """
    centre_tree = cKDTree(path_centres)
    centroids = mesh.triangles.mean(axis=1)
    _, nearest = centre_tree.query(centroids[:, [0, 2]])
    reference = np.column_stack(
        [
            path_centres[nearest, 0],
            np.full(centroids.shape[0], centre_height),
            path_centres[nearest, 1],
        ]
    )
    toward_interior = reference - centroids
    flip = np.einsum("ij,ij->i", mesh.normals, toward_interior) < 0.0
    normals = mesh.normals.copy()
    normals[flip] *= -1.0
    return Mesh(
        triangles=mesh.triangles,
        uvs=mesh.uvs,
        surface_ids=mesh.surface_ids,
        normals=normals,
    )


def load_surface_images(
    surface_map: dict[int, Path],
) -> dict[int, np.ndarray]:
    images: dict[int, np.ndarray] = {}
    for surface_id, path in surface_map.items():
        with Image.open(path) as image:
            images[surface_id] = (
                np.asarray(image.convert("RGB"), dtype=np.float64) / 255.0
            )
    return images


def sample_texture(image: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    height, width = image.shape[:2]
    u_wrapped = np.mod(u, 1.0)
    v_wrapped = np.mod(v, 1.0)
    columns = np.minimum((u_wrapped * width).astype(np.int32), width - 1)
    rows = np.minimum((v_wrapped * height).astype(np.int32), height - 1)
    return image[rows, columns]


def triangle_areas(mesh: Mesh) -> np.ndarray:
    cross = np.cross(
        mesh.triangles[:, 1] - mesh.triangles[:, 0],
        mesh.triangles[:, 2] - mesh.triangles[:, 0],
    )
    return 0.5 * np.linalg.norm(cross, axis=1)


def surface_point_cloud(
    mesh: Mesh,
    surface_images: dict[int, np.ndarray],
    seed: int = 410,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Area-weighted deterministic point cloud with inward normals and colours."""
    rng = np.random.default_rng(seed)
    areas = triangle_areas(mesh)
    positions = []
    normals = []
    colours = []
    for index in range(mesh.triangles.shape[0]):
        count = max(1, round(float(areas[index]) * SAMPLE_DENSITY_PER_M2))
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
        u = w0 * uv[0, 0] + w1 * uv[1, 0] + w2 * uv[2, 0]
        v = w0 * uv[0, 1] + w1 * uv[1, 1] + w2 * uv[2, 1]
        image = surface_images[int(mesh.surface_ids[index])]
        colours.append(sample_texture(image, u, v))
    return np.concatenate(positions), np.concatenate(normals), np.concatenate(colours)


def sample_mesh_points(mesh: Mesh, count: int, seed: int = 411) -> np.ndarray:
    """Uniform area-weighted sample points on the original mesh triangles."""
    rng = np.random.default_rng(seed)
    areas = triangle_areas(mesh)
    probabilities = areas / areas.sum()
    triangle_indices = rng.choice(mesh.triangles.shape[0], size=count, p=probabilities)
    triangle = mesh.triangles[triangle_indices]
    r1 = np.sqrt(rng.random(count))
    r2 = rng.random(count)
    w0 = (1.0 - r1)[:, None]
    w1 = (r1 * (1.0 - r2))[:, None]
    w2 = (r1 * r2)[:, None]
    return w0 * triangle[:, 0] + w1 * triangle[:, 1] + w2 * triangle[:, 2]


def grid_centres(
    bounds_min: np.ndarray,
    bounds_max: np.ndarray,
    resolution: float,
    padding_cells: int = 3,
) -> tuple[np.ndarray, np.ndarray, tuple[int, int, int], tuple[int, int, int]]:
    """Voxel centres on the lattice whose cell boundaries are multiples of h."""
    index_min = np.floor(bounds_min / resolution).astype(np.int32) - padding_cells
    index_max = np.floor(bounds_max / resolution).astype(np.int32) + padding_cells
    counts = tuple(int(value) for value in (index_max - index_min + 1))
    axes = [
        (np.arange(counts[axis], dtype=np.float64) + index_min[axis] + 0.5) * resolution
        for axis in range(3)
    ]
    mesh_x, mesh_y, mesh_z = np.meshgrid(axes[0], axes[1], axes[2], indexing="ij")
    centres = np.stack([mesh_x, mesh_y, mesh_z], axis=-1)
    return (
        centres,
        centres.reshape(-1, 3),
        counts,
        tuple(int(value) for value in index_min),
    )


def triangle_box_overlap_mask(
    triangles: np.ndarray,
    centres: np.ndarray,
    half_extent: float,
    eps: float = 1e-6,
) -> np.ndarray:
    """Vectorised strict triangle/AABB overlap for a batch of equal boxes.

    ``triangles`` is (N, 3, 3) or (1, 3, 3); ``centres`` is (N, 3). A triangle
    that merely lies on a box face is not an overlap (strict interior test).
    """
    count = centres.shape[0]
    box_half = half_extent - eps
    tri = np.broadcast_to(triangles, (count, 3, 3))
    vertices = tri - centres[:, None, :]
    mins = vertices.min(axis=1)
    maxs = vertices.max(axis=1)
    overlap = np.all(maxs > -box_half, axis=1) & np.all(mins < box_half, axis=1)
    if not np.any(overlap):
        return overlap

    edge_a = tri[:, 1, :] - tri[:, 0, :]
    edge_b = tri[:, 2, :] - tri[:, 0, :]
    edge_c = tri[:, 2, :] - tri[:, 1, :]
    normal = np.cross(edge_a, edge_b)
    plane_distance = np.abs(np.einsum("nc,nc->n", normal, vertices[:, 0, :]))
    normal_radius = box_half * np.sum(np.abs(normal), axis=1)
    overlap &= plane_distance < normal_radius

    for edge in (edge_a, edge_b, edge_c):
        for axis_index in range(3):
            axis = np.zeros(3, dtype=np.float64)
            axis[axis_index] = 1.0
            edge_axis = np.cross(edge, axis[None, :])
            projections = np.einsum("nvc,nc->nv", vertices, edge_axis)
            radius = box_half * np.sum(np.abs(edge_axis), axis=1)
            overlap &= ~(
                (projections.min(axis=1) >= radius)
                | (projections.max(axis=1) <= -radius)
            )
            if not np.any(overlap):
                return overlap
    return overlap


def surface_shell_mask(
    mesh: Mesh,
    centres: np.ndarray,
    shape: tuple[int, int, int],
    index_min: tuple[int, int, int],
    resolution: float,
) -> np.ndarray:
    """Voxels whose interior is intersected by any original mesh triangle."""
    shell = np.zeros(shape, dtype=bool)
    triangles = mesh.triangles
    for triangle in triangles:
        tri_min = triangle.min(axis=0)
        tri_max = triangle.max(axis=0)
        lo = np.floor(tri_min / resolution).astype(np.int32) - 1 - np.array(index_min)
        hi = np.floor(tri_max / resolution).astype(np.int32) + 1 - np.array(index_min)
        lo = np.maximum(lo, 0)
        hi = np.minimum(hi, np.array(shape) - 1)
        if np.any(hi < lo):
            continue
        candidates = centres[lo[0] : hi[0] + 1, lo[1] : hi[1] + 1, lo[2] : hi[2] + 1]
        flat = candidates.reshape(-1, 3)
        overlap = triangle_box_overlap_mask(
            triangle[None, :, :], flat, resolution / 2.0
        )
        if not np.any(overlap):
            continue
        local = overlap.reshape(hi - lo + 1)
        shell[lo[0] : hi[0] + 1, lo[1] : hi[1] + 1, lo[2] : hi[2] + 1] |= local
    return shell


def dilate6(mask: np.ndarray) -> np.ndarray:
    dilated = mask.copy()
    for axis in range(3):
        for direction in (-1, 1):
            shifted = np.zeros_like(mask)
            source = [slice(None), slice(None), slice(None)]
            target = [slice(None), slice(None), slice(None)]
            if direction < 0:
                source[axis] = slice(0, -1)
                target[axis] = slice(1, None)
            else:
                source[axis] = slice(1, None)
                target[axis] = slice(0, -1)
            shifted[tuple(target)] = mask[tuple(source)]
            dilated |= shifted
    return dilated


def quantize_rgb(rgb: np.ndarray) -> int:
    channels = np.clip(
        np.rint(rgb * (PALETTE_LEVELS - 1)), 0, PALETTE_LEVELS - 1
    ).astype(int)
    return int(
        channels[0] * PALETTE_LEVELS * PALETTE_LEVELS
        + channels[1] * PALETTE_LEVELS
        + channels[2]
    )


def palette_index_to_rgb(index: int) -> tuple[int, int, int]:
    red = index // (PALETTE_LEVELS * PALETTE_LEVELS)
    green = (index // PALETTE_LEVELS) % PALETTE_LEVELS
    blue = index % PALETTE_LEVELS
    scale = 255 // (PALETTE_LEVELS - 1)
    return (red * scale, green * scale, blue * scale)


def build_patterns(
    solid_indices: np.ndarray,
    colours: np.ndarray,
    resolution: float,
    subdivisions: int,
) -> tuple[list[dict], list[list[int]], tuple[int, int, int], tuple[int, int, int]]:
    """Group solid sub-voxels into 1 m Luanti node cells, patterns and colours."""
    all_subvoxels = subdivisions**3
    full_mask = (1 << all_subvoxels) - 1
    cell_patterns: dict[tuple[int, int, int], int] = {}
    cell_colour_sums: dict[tuple[int, int, int], np.ndarray] = {}
    cell_colour_counts: dict[tuple[int, int, int], int] = {}

    for row, indices in enumerate(solid_indices):
        ix, iy, iz = (int(indices[0]), int(indices[1]), int(indices[2]))
        centre_x = (ix + 0.5) * resolution
        centre_y = (iy + 0.5) * resolution
        centre_z = (iz + 0.5) * resolution
        node_x = math.floor(centre_x) + 1
        node_y = math.floor(centre_y) + 1
        node_z = math.floor(centre_z) + 1
        local_x = ix - (node_x - 1) * subdivisions
        local_y = iy - (node_y - 1) * subdivisions
        local_z = iz - (node_z - 1) * subdivisions
        bit = local_x + subdivisions * (local_y + subdivisions * local_z)
        key = (node_x, node_y, node_z)
        cell_patterns[key] = cell_patterns.get(key, 0) | (1 << bit)
        cell_colour_sums.setdefault(key, np.zeros(3, dtype=np.float64))
        cell_colour_sums[key] += colours[row]
        cell_colour_counts[key] = cell_colour_counts.get(key, 0) + 1

    # Pattern 0 is always the full cube so the mod can use a fast normal node.
    pattern_ids: dict[int, int] = {full_mask: 0}
    patterns: list[dict] = [
        {"full": True, "boxes": [[-0.5, -0.5, -0.5, 0.5, 0.5, 0.5]]}
    ]
    for mask in sorted(set(cell_patterns.values())):
        if mask == full_mask:
            continue
        pattern_id = len(patterns)
        pattern_ids[mask] = pattern_id
        boxes = []
        for bit in range(all_subvoxels):
            if not (mask >> bit) & 1:
                continue
            local_x = bit % subdivisions
            local_y = (bit // subdivisions) % subdivisions
            local_z = bit // (subdivisions * subdivisions)
            boxes.append(
                [
                    round(local_x / subdivisions - 0.5, 4),
                    round(local_y / subdivisions - 0.5, 4),
                    round(local_z / subdivisions - 0.5, 4),
                    round((local_x + 1) / subdivisions - 0.5, 4),
                    round((local_y + 1) / subdivisions - 0.5, 4),
                    round((local_z + 1) / subdivisions - 0.5, 4),
                ]
            )
        patterns.append({"full": False, "boxes": boxes})

    nodes: list[list[int]] = []
    min_node = [10**9, 10**9, 10**9]
    max_node = [-(10**9), -(10**9), -(10**9)]
    for key in sorted(cell_patterns):
        mask = cell_patterns[key]
        mean_colour = cell_colour_sums[key] / cell_colour_counts[key]
        nodes.append(
            [
                key[0],
                key[1],
                key[2],
                pattern_ids[mask],
                quantize_rgb(mean_colour),
            ]
        )
        for axis in range(3):
            min_node[axis] = min(min_node[axis], key[axis])
            max_node[axis] = max(max_node[axis], key[axis])
    return (
        patterns,
        nodes,
        (min_node[0], min_node[1], min_node[2]),
        (max_node[0], max_node[1], max_node[2]),
    )


def boundary_faces(
    solid: np.ndarray,
    index_min: tuple[int, int, int],
    resolution: float,
) -> dict[str, np.ndarray]:
    """All exposed faces of the solid voxel union as axis-aligned quads."""
    axis_list = []
    plane_list = []
    u_axis_list = []
    v_axis_list = []
    u0_list = []
    u1_list = []
    v0_list = []
    v1_list = []
    centre_list = []
    for axis in range(3):
        u_axis = (axis + 1) % 3
        v_axis = (axis + 2) % 3
        for direction in (-1, 1):
            neighbour = np.zeros_like(solid)
            source = [slice(None), slice(None), slice(None)]
            target = [slice(None), slice(None), slice(None)]
            if direction < 0:
                source[axis] = slice(0, -1)
                target[axis] = slice(1, None)
            else:
                source[axis] = slice(1, None)
                target[axis] = slice(0, -1)
            neighbour[tuple(target)] = solid[tuple(source)]
            exposed = solid & ~neighbour
            cells = np.argwhere(exposed)
            if cells.size == 0:
                continue
            world_cells = cells + np.array(index_min, dtype=np.int32)
            lower = world_cells.astype(np.float64) * resolution
            upper = lower + resolution
            plane = lower[:, axis] if direction < 0 else upper[:, axis]
            u0 = lower[:, u_axis]
            u1 = upper[:, u_axis]
            v0 = lower[:, v_axis]
            v1 = upper[:, v_axis]
            centres = 0.5 * (lower + upper)
            centres[:, axis] = plane
            axis_list.append(np.full(cells.shape[0], axis, dtype=np.int32))
            plane_list.append(plane)
            u_axis_list.append(np.full(cells.shape[0], u_axis, dtype=np.int32))
            v_axis_list.append(np.full(cells.shape[0], v_axis, dtype=np.int32))
            u0_list.append(u0)
            u1_list.append(u1)
            v0_list.append(v0)
            v1_list.append(v1)
            centre_list.append(centres)
    return {
        "axis": np.concatenate(axis_list),
        "plane": np.concatenate(plane_list),
        "u_axis": np.concatenate(u_axis_list),
        "v_axis": np.concatenate(v_axis_list),
        "u0": np.concatenate(u0_list),
        "u1": np.concatenate(u1_list),
        "v0": np.concatenate(v0_list),
        "v1": np.concatenate(v1_list),
        "centres": np.concatenate(centre_list),
    }


def surface_deviation(
    mesh: Mesh, faces: dict[str, np.ndarray], seed: int = 412
) -> dict:
    """Mesh surface -> nearest solid-voxel boundary face, in metres."""
    points = sample_mesh_points(mesh, DEVIATION_SAMPLES, seed=seed)
    face_centres = faces["centres"]
    tree = cKDTree(face_centres)
    k = min(DEVATION_QUERY_NEIGHBOURS, face_centres.shape[0])
    distances, indices = tree.query(points, k=k)
    if k == 1:
        distances = distances[:, None]
        indices = indices[:, None]
    point_expanded = points[:, None, :]
    face_axis = faces["axis"][indices]
    face_u_axis = faces["u_axis"][indices]
    face_v_axis = faces["v_axis"][indices]
    point_axis = np.take_along_axis(point_expanded, face_axis[..., None], axis=2)[
        ..., 0
    ]
    point_u = np.take_along_axis(point_expanded, face_u_axis[..., None], axis=2)[..., 0]
    point_v = np.take_along_axis(point_expanded, face_v_axis[..., None], axis=2)[..., 0]
    along = np.abs(point_axis - faces["plane"][indices])
    offset_u = np.maximum(
        np.maximum(faces["u0"][indices] - point_u, 0.0), point_u - faces["u1"][indices]
    )
    offset_v = np.maximum(
        np.maximum(faces["v0"][indices] - point_v, 0.0), point_v - faces["v1"][indices]
    )
    exact = np.sqrt(along * along + offset_u * offset_u + offset_v * offset_v)
    nearest = exact.min(axis=1)
    ordered = np.sort(nearest)
    return {
        "samples": int(nearest.size),
        "mean_m": round(float(nearest.mean()), 4),
        "p50_m": round(float(ordered[len(ordered) // 2]), 4),
        "p95_m": round(
            float(ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))]), 4
        ),
        "max_m": round(float(ordered[-1]), 4),
    }


def ray_mesh_distance(
    origin: np.ndarray,
    direction: np.ndarray,
    triangles: np.ndarray,
    min_distance: float = 1e-4,
) -> float | None:
    edge1 = triangles[:, 1] - triangles[:, 0]
    edge2 = triangles[:, 2] - triangles[:, 0]
    h = np.cross(direction[None, :], edge2)
    a = np.einsum("ij,ij->i", edge1, h)
    valid = np.abs(a) > 1e-9
    if not np.any(valid):
        return None
    f = np.zeros_like(a)
    f[valid] = 1.0 / a[valid]
    s = origin[None, :] - triangles[:, 0]
    u = f * np.einsum("ij,ij->i", s, h)
    valid &= (u >= -1e-6) & (u <= 1.0 + 1e-6)
    q = np.cross(s, edge1)
    v = f * np.einsum("j,ij->i", direction, q)
    valid &= (v >= -1e-6) & (u + v <= 1.0 + 1e-6)
    t = f * np.einsum("ij,ij->i", edge2, q)
    valid &= t > min_distance
    if not np.any(valid):
        return None
    return float(t[valid].min())


def voxel_ray_distance(
    origin_xz: np.ndarray,
    height: float,
    direction_xz: np.ndarray,
    solid: np.ndarray,
    index_min: tuple[int, int, int],
    resolution: float,
) -> float | None:
    step = resolution / 32.0
    iy = math.floor(height / resolution) - index_min[1]
    if iy < 0 or iy >= solid.shape[1]:
        return None
    max_steps = int(80.0 / step)
    for step_index in range(1, max_steps + 1):
        point = origin_xz + direction_xz * (step_index * step)
        ix = math.floor(point[0] / resolution) - index_min[0]
        iz = math.floor(point[1] / resolution) - index_min[2]
        if ix < 0 or ix >= solid.shape[0] or iz < 0 or iz >= solid.shape[2]:
            return None
        if solid[ix, iy, iz]:
            return (step_index - 0.5) * step
    return None


def voxel_headroom(
    origin_xz: np.ndarray,
    solid: np.ndarray,
    index_min: tuple[int, int, int],
    resolution: float,
) -> float | None:
    step = resolution / 32.0
    ix = math.floor(origin_xz[0] / resolution) - index_min[0]
    iz = math.floor(origin_xz[1] / resolution) - index_min[2]
    if ix < 0 or ix >= solid.shape[0] or iz < 0 or iz >= solid.shape[2]:
        return None
    max_steps = int(80.0 / step)
    for step_index in range(1, max_steps + 1):
        height = 0.01 + step_index * step
        iy = math.floor(height / resolution) - index_min[1]
        if iy < 0 or iy >= solid.shape[1]:
            return None
        if solid[ix, iy, iz]:
            return height
    return None


def resample_path(
    path_centres: np.ndarray, spacing_m: float = 0.5, inset_m: float = 0.0
) -> np.ndarray:
    """Resample the station polyline evenly, optionally inset from both ends."""
    starts = path_centres[:-1]
    ends = path_centres[1:]
    lengths = np.linalg.norm(ends - starts, axis=1)
    cumulative = np.concatenate([[0.0], np.cumsum(lengths)])
    total = float(cumulative[-1])
    start_distance = min(inset_m, max(0.0, total / 2.0 - spacing_m))
    end_distance = max(start_distance + spacing_m, total - inset_m)
    distances = np.arange(start_distance, end_distance + 1e-9, spacing_m)
    if distances.size == 0 or distances[-1] < end_distance - 1e-6:
        distances = np.append(distances, end_distance)
    samples = []
    segment = 0
    for distance in distances:
        while segment < len(lengths) - 1 and distance > cumulative[segment + 1]:
            segment += 1
        if lengths[segment] == 0:
            weight = 0.0
        else:
            weight = (distance - cumulative[segment]) / lengths[segment]
        samples.append(starts[segment] * (1.0 - weight) + ends[segment] * weight)
    return np.array(samples)


def stations_and_laterals(path_centres: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    tangents = np.zeros_like(path_centres)
    tangents[0] = path_centres[1] - path_centres[0]
    tangents[-1] = path_centres[-1] - path_centres[-2]
    tangents[1:-1] = path_centres[2:] - path_centres[:-2]
    lengths = np.linalg.norm(tangents, axis=1, keepdims=True)
    tangents = np.divide(
        tangents, lengths, out=np.zeros_like(tangents), where=lengths > 0
    )
    # right = (cos heading, -sin heading) in x,z for tangent (sin h, cos h)
    laterals = np.stack([tangents[:, 1], -tangents[:, 0]], axis=1)
    return tangents, laterals


def clearance_metrics(
    mesh: Mesh,
    solid: np.ndarray,
    index_min: tuple[int, int, int],
    resolution: float,
    path_centres: np.ndarray,
) -> dict:
    _, laterals = stations_and_laterals(path_centres)
    mesh_clearances = []
    voxel_clearances = []
    blocked_centreline = 0
    for station_index, centre in enumerate(path_centres):
        lateral = laterals[station_index]
        station_mesh_clearance = math.inf
        station_voxel_clearance = math.inf
        for height in CAPSULE_SAMPLE_HEIGHTS_M:
            for sign in (-1.0, 1.0):
                direction = lateral * sign
                origin = np.array([centre[0], height, centre[1]])
                mesh_hit = ray_mesh_distance(
                    origin, np.array([direction[0], 0.0, direction[1]]), mesh.triangles
                )
                if mesh_hit is not None:
                    station_mesh_clearance = min(
                        station_mesh_clearance, mesh_hit - CAPSULE_RADIUS_M
                    )
                voxel_hit = voxel_ray_distance(
                    np.array([centre[0], centre[1]]),
                    height,
                    direction,
                    solid,
                    index_min,
                    resolution,
                )
                if voxel_hit is not None:
                    station_voxel_clearance = min(
                        station_voxel_clearance, voxel_hit - CAPSULE_RADIUS_M
                    )
        mesh_clearances.append(station_mesh_clearance)
        voxel_clearances.append(station_voxel_clearance)

    # Every 0.25 m along the station polyline must be in air at capsule mid-height.
    for station_index in range(path_centres.shape[0] - 1):
        start = path_centres[station_index]
        end = path_centres[station_index + 1]
        span = float(np.linalg.norm(end - start))
        count = max(1, math.ceil(span / 0.25))
        for sample_index in range(count + 1):
            point = start + (end - start) * (sample_index / count)
            ix = math.floor(point[0] / resolution) - index_min[0]
            iz = math.floor(point[1] / resolution) - index_min[2]
            iy = math.floor(0.6 / resolution) - index_min[1]
            if (
                ix < 0
                or ix >= solid.shape[0]
                or iz < 0
                or iz >= solid.shape[2]
                or iy < 0
                or iy >= solid.shape[1]
                or solid[ix, iy, iz]
            ):
                blocked_centreline += 1

    headrooms = []
    for centre in path_centres:
        headroom = voxel_headroom(
            np.array([centre[0], centre[1]]), solid, index_min, resolution
        )
        if headroom is not None:
            headrooms.append(headroom)

    def summarise(values: list[float]) -> dict:
        finite = [value for value in values if math.isfinite(value)]
        if not finite:
            return {"samples": 0}
        ordered = sorted(finite)
        return {
            "samples": len(ordered),
            "min_m": round(ordered[0], 4),
            "p50_m": round(ordered[len(ordered) // 2], 4),
            "max_m": round(ordered[-1], 4),
        }

    return {
        "mesh_capsule_clearance": summarise(mesh_clearances),
        "voxel_capsule_clearance": summarise(voxel_clearances),
        "clearance_loss_min_m": round(min(voxel_clearances) - min(mesh_clearances), 4)
        if min(mesh_clearances) < math.inf and min(voxel_clearances) < math.inf
        else None,
        "voxel_headroom_min_m": round(min(headrooms), 4) if headrooms else None,
        "centreline_blocked_samples": blocked_centreline,
        "capsule": {
            "radius_m": CAPSULE_RADIUS_M,
            "height_m": CAPSULE_HEIGHT_M,
            "sample_heights_m": list(CAPSULE_SAMPLE_HEIGHTS_M),
        },
    }


def voxelise(
    mesh: Mesh,
    surface_images: dict[int, np.ndarray],
    resolution: float,
    name: str,
    obj_path: Path,
    seed: int = 410,
) -> dict:
    started = time.perf_counter()
    subdivisions = round(1.0 / resolution)
    if abs(subdivisions * resolution - 1.0) > 1e-9:
        raise ValueError("resolution must divide 1 m evenly")
    bounds_min = mesh.triangles.reshape(-1, 3).min(axis=0)
    bounds_max = mesh.triangles.reshape(-1, 3).max(axis=0)

    cloud_positions, cloud_normals, cloud_colours = surface_point_cloud(
        mesh, surface_images, seed=seed
    )
    tree = cKDTree(cloud_positions)

    centres, flat_centres, shape, index_min = grid_centres(
        bounds_min, bounds_max, resolution
    )
    nearest_distance, nearest_sample = tree.query(flat_centres)
    nearest_distance = nearest_distance.reshape(shape)
    nearest_sample = nearest_sample.reshape(shape)
    sample_points = cloud_positions[nearest_sample]
    sample_normals = cloud_normals[nearest_sample]
    signed = np.einsum("ijkl,ijkl->ijk", centres - sample_points, sample_normals)
    inside = signed >= 0.0
    cell_colours = cloud_colours[nearest_sample]

    intersected = surface_shell_mask(mesh, centres, shape, index_min, resolution)
    outside = ~inside
    # Surface shell on the rock side: an exterior voxel whose cube is at or
    # near the surface (covers a flat floor lying exactly on a cell boundary,
    # which the strict triangle test does not flag) plus six-neighbour dilation
    # of the strict triangle-intersecting voxels. An *interior* voxel is never
    # solidified just because a wall clips its edge: at 1 m lattice pitch that
    # would close the 2-3 m Cathedral slot with a single corner contact.
    backing_reach = resolution * (math.sqrt(3.0) / 2.0 + 0.75 * BACKING_LAYERS)
    shell = intersected & outside
    backing = (
        outside & ~shell & ((nearest_distance <= backing_reach) | dilate6(intersected))
    )
    solid = shell | backing
    interior_triangle_clipped = inside & intersected
    interior_air = inside & ~solid
    exterior_air = outside & ~solid

    local_solid_indices = np.argwhere(solid)
    world_solid_indices = local_solid_indices + np.array(index_min, dtype=np.int32)
    patterns, nodes, node_bbox_min, node_bbox_max = build_patterns(
        world_solid_indices,
        cell_colours[solid],
        resolution,
        subdivisions,
    )

    faces = boundary_faces(solid, index_min, resolution)
    deviation = surface_deviation(mesh, faces)
    voxel_metrics_elapsed = time.perf_counter() - started

    return {
        "scene": {
            "name": name,
            "resolution_m": resolution,
            "subdivisions_per_node": subdivisions,
            "mesh_bounds_min_m": [round(float(v), 4) for v in bounds_min],
            "mesh_bounds_max_m": [round(float(v), 4) for v in bounds_max],
            "mesh_to_world_offset_m": 0.5,
            "node_bbox_min": list(node_bbox_min),
            "node_bbox_max": list(node_bbox_max),
            "patterns": patterns,
            "nodes": nodes,
        },
        "voxels": {
            "resolution_m": resolution,
            "grid_cells": int(np.prod(shape)),
            "triangle_intersected_cells": int(intersected.sum()),
            "interior_triangle_clipped_cells_kept_air": int(
                interior_triangle_clipped.sum()
            ),
            "shell_cells": int(shell.sum()),
            "backing_cells": int(backing.sum()),
            "solid_cells": int(solid.sum()),
            "interior_air_cells": int(interior_air.sum()),
            "exterior_air_cells": int(exterior_air.sum()),
            "solid_voxel_volume_m3": round(float(solid.sum()) * resolution**3, 4),
            "interior_air_volume_m3": round(
                float(interior_air.sum()) * resolution**3, 4
            ),
            "luanti_nodes": len(nodes),
            "pattern_types_used": len({node[3] for node in nodes}),
            "full_node_cells": sum(1 for node in nodes if node[3] == 0),
            "partial_node_cells": sum(1 for node in nodes if node[3] != 0),
            "pattern_boxes_total": sum(len(pattern["boxes"]) for pattern in patterns),
            "node_bbox_size": [
                node_bbox_max[axis] - node_bbox_min[axis] + 1 for axis in range(3)
            ],
        },
        "surface_deviation": deviation,
        "solid_mask": solid,
        "index_min": index_min,
        "voxelise_metrics_ms": round(voxel_metrics_elapsed * 1000.0, 3),
        "obj_path": str(obj_path),
        "mesh_triangles": int(mesh.triangles.shape[0]),
    }


def palette_image() -> Image.Image:
    image = Image.new("RGB", (16, 16), (0, 0, 0))
    pixels = image.load()
    for index in range(PALETTE_SIZE):
        pixels[index % 16, index // 16] = palette_index_to_rgb(index)
    return image


def white_texture() -> Image.Image:
    """16x16 white tile with subtle deterministic grain; palette-tinted per node."""
    pixels = np.full((16, 16, 3), 255, dtype=np.uint8)
    for y in range(16):
        for x in range(16):
            value = 236 + ((x * 7 + y * 13 + x * y * 3) % 20)
            pixels[y, x, :] = value
    return Image.fromarray(pixels, mode="RGB")
