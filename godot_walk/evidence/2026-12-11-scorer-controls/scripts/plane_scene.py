#!/usr/bin/env python3
"""A synthetic textured-plane scene for the #400 scorer controls.

The scene is deliberately small and analytic:

* a single plane painted with the CC0 sandstone still at the #397 atlas density;
* one or two pinhole cameras with the bridge focal length and a fixed baseline;
* a displaced copy of the same plane along its normal.

The fusion pipeline is reproduced without a mesh: bake the source camera's view
onto the candidate plane, then render that atlas from another camera.  At zero
displacement the bake and render are the same ray, so the same-view score is an
identity control; cross-view transfer is a resampling control.  Moving the
plane while holding the cameras fixed leaves the same-view score alone and
changes only the separated-view transfer, which is the property the issue asks
us to measure.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def unit(vector: np.ndarray) -> np.ndarray:
    norm = float(np.linalg.norm(vector))
    return vector / norm if norm > 1e-12 else vector


@dataclass
class Camera:
    centre: np.ndarray
    right: np.ndarray
    down: np.ndarray
    forward: np.ndarray
    focal_px: float
    width: int
    height: int

    @property
    def cx(self) -> float:
        return self.width / 2.0

    @property
    def cy(self) -> float:
        return self.height / 2.0

    def pixels(self) -> tuple[np.ndarray, np.ndarray]:
        grid_x, grid_y = np.meshgrid(
            np.arange(self.width, dtype=np.float64),
            np.arange(self.height, dtype=np.float64),
        )
        return grid_x, grid_y

    def rays(self, grid_x: np.ndarray, grid_y: np.ndarray) -> np.ndarray:
        x = (grid_x - self.cx) / self.focal_px
        y = (grid_y - self.cy) / self.focal_px
        camera = np.stack([x, y, np.ones_like(x)], axis=-1)
        world = (
            camera[..., 0, None] * self.right
            + camera[..., 1, None] * self.down
            + camera[..., 2, None] * self.forward
        )
        return world / np.linalg.norm(world, axis=-1, keepdims=True)

    def project(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        offset = points - self.centre
        x = offset @ self.right
        y = offset @ self.down
        z = offset @ self.forward
        safe = np.where(np.abs(z) < 1e-9, 1e-9, z)
        pixels = np.stack(
            [self.focal_px * x / safe + self.cx, self.focal_px * y / safe + self.cy],
            axis=-1,
        )
        return pixels, z

    def inside(self, pixels: np.ndarray, margin: float = 0.0) -> np.ndarray:
        return (
            (pixels[..., 0] >= margin)
            & (pixels[..., 0] <= self.width - 1 - margin)
            & (pixels[..., 1] >= margin)
            & (pixels[..., 1] <= self.height - 1 - margin)
        )


def camera_looking_forward(
    centre: np.ndarray, focal_px: float, width: int, height: int
) -> Camera:
    return Camera(
        centre=np.asarray(centre, dtype=np.float64),
        right=np.array([1.0, 0.0, 0.0]),
        down=np.array([0.0, 1.0, 0.0]),
        forward=np.array([0.0, 0.0, 1.0]),
        focal_px=float(focal_px),
        width=int(width),
        height=int(height),
    )


@dataclass
class Plane:
    centre: np.ndarray
    normal: np.ndarray
    tangent: np.ndarray
    bitangent: np.ndarray
    width_m: float
    height_m: float
    texture: np.ndarray
    px_per_m: float

    def displaced(self, distance_m: float) -> Plane:
        return Plane(
            centre=self.centre + distance_m * self.normal,
            normal=self.normal.copy(),
            tangent=self.tangent.copy(),
            bitangent=self.bitangent.copy(),
            width_m=self.width_m,
            height_m=self.height_m,
            texture=self.texture,
            px_per_m=self.px_per_m,
        )

    def intersect(self, camera: Camera) -> dict:
        grid_x, grid_y = camera.pixels()
        directions = camera.rays(grid_x, grid_y)
        denominator = directions @ self.normal
        numerator = float((self.centre - camera.centre) @ self.normal)
        safe = np.where(np.abs(denominator) < 1e-9, 1e-9, denominator)
        distance = numerator / safe
        points = camera.centre + directions * distance[..., None]
        offset = points - self.centre
        a = offset @ self.tangent
        b = offset @ self.bitangent
        valid = (
            (distance > 0.05)
            & (denominator > 1e-6)
            & (np.abs(a) <= self.width_m / 2.0)
            & (np.abs(b) <= self.height_m / 2.0)
        )
        return {
            "points": points,
            "a": a,
            "b": b,
            "distance": distance,
            "valid": valid,
        }

    def texture_pixels(
        self, a: np.ndarray, b: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray]:
        x = (a + self.width_m / 2.0) * self.px_per_m
        y = (b + self.height_m / 2.0) * self.px_per_m
        return x, y

    def atlas_shape(self) -> tuple[int, int]:
        return (
            max(2, round(self.height_m * self.px_per_m)),
            max(2, round(self.width_m * self.px_per_m)),
        )

    def atlas_coordinates(
        self, shape: tuple[int, int]
    ) -> tuple[np.ndarray, np.ndarray]:
        height, width = shape
        grid_x, grid_y = np.meshgrid(
            np.arange(width, dtype=np.float64),
            np.arange(height, dtype=np.float64),
        )
        a = grid_x / self.px_per_m - self.width_m / 2.0
        b = grid_y / self.px_per_m - self.height_m / 2.0
        return a, b


def sample_bilinear(image: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    height, width = image.shape[:2]
    x = np.clip(x, 0.0, width - 1.001)
    y = np.clip(y, 0.0, height - 1.001)
    x0 = np.floor(x).astype(np.int64)
    y0 = np.floor(y).astype(np.int64)
    x1 = np.minimum(x0 + 1, width - 1)
    y1 = np.minimum(y0 + 1, height - 1)
    fx = (x - x0)[..., None]
    fy = (y - y0)[..., None]
    top = image[y0, x0] * (1.0 - fx) + image[y0, x1] * fx
    bottom = image[y1, x0] * (1.0 - fx) + image[y1, x1] * fx
    return top * (1.0 - fy) + bottom * fy


def render_plane(camera: Camera, plane: Plane) -> tuple[np.ndarray, np.ndarray]:
    """Ground-truth view of a plane painted with its own texture."""
    hit = plane.intersect(camera)
    x, y = plane.texture_pixels(hit["a"], hit["b"])
    height, width = plane.texture.shape[:2]
    inside = hit["valid"] & (x >= 0) & (x <= width - 1) & (y >= 0) & (y <= height - 1)
    colour = sample_bilinear(
        plane.texture, np.where(inside, x, 0), np.where(inside, y, 0)
    )
    return colour, inside


def bake_plane(
    source: Camera, source_image: np.ndarray, target: Plane
) -> tuple[np.ndarray, np.ndarray]:
    """Project ``source_image`` onto ``target`` (the wrong-geometry bake)."""
    shape = target.atlas_shape()
    a, b = target.atlas_coordinates(shape)
    points = (
        target.centre + a[..., None] * target.tangent + b[..., None] * target.bitangent
    )
    pixels, depth = source.project(points)
    inside = source.inside(pixels, margin=1.0) & (depth > 0.05)
    colour = sample_bilinear(
        source_image,
        np.where(inside, pixels[..., 0], 0),
        np.where(inside, pixels[..., 1], 0),
    )
    return colour, inside


def render_atlas(
    camera: Camera, plane: Plane, atlas: np.ndarray, coverage: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    hit = plane.intersect(camera)
    x, y = plane.texture_pixels(hit["a"], hit["b"])
    height, width = atlas.shape[:2]
    inside = hit["valid"] & (x >= 0) & (x <= width - 1) & (y >= 0) & (y <= height - 1)
    colour = sample_bilinear(atlas, np.where(inside, x, 0), np.where(inside, y, 0))
    coverage_sample = sample_bilinear(
        coverage.astype(np.float64)[..., None],
        np.where(inside, x, 0),
        np.where(inside, y, 0),
    )[..., 0]
    return colour, inside & (coverage_sample > 0.999)


def oblique_plane(
    texture: np.ndarray,
    depth_m: float,
    px_per_m: float,
    incidence_degrees: float,
    width_m: float,
    height_m: float,
) -> Plane:
    angle = np.radians(incidence_degrees)
    normal = unit(np.array([-np.sin(angle), 0.0, np.cos(angle)]))
    tangent = unit(np.cross(np.array([0.0, 1.0, 0.0]), normal))
    bitangent = unit(np.cross(normal, tangent))
    return Plane(
        centre=np.array([0.0, 0.0, depth_m]),
        normal=normal,
        tangent=tangent,
        bitangent=bitangent,
        width_m=width_m,
        height_m=height_m,
        texture=texture,
        px_per_m=float(px_per_m),
    )


def block_shuffle(
    image: np.ndarray, block_px: int, rng: np.random.Generator
) -> np.ndarray:
    height, width = image.shape[:2]
    rows = int(np.ceil(height / block_px))
    columns = int(np.ceil(width / block_px))
    padded = np.zeros((rows * block_px, columns * block_px, image.shape[2]))
    padded[:height, :width] = image
    blocks = padded.reshape(rows, block_px, columns, block_px, -1).transpose(
        0, 2, 1, 3, 4
    )
    flat = blocks.reshape(rows * columns, block_px, block_px, -1).copy()
    order = rng.permutation(len(flat))
    shuffled = (
        flat[order]
        .reshape(rows, columns, block_px, block_px, -1)
        .transpose(0, 2, 1, 3, 4)
    )
    rebuilt = shuffled.reshape(rows * block_px, columns * block_px, -1)
    return rebuilt[:height, :width]


__all__ = [
    "Camera",
    "Plane",
    "bake_plane",
    "block_shuffle",
    "camera_looking_forward",
    "oblique_plane",
    "render_atlas",
    "render_plane",
    "sample_bilinear",
    "unit",
]
