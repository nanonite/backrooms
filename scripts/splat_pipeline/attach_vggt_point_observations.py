#!/usr/bin/env python3
"""Attach VGGT point observations to a COLMAP model so MVS has depth priors.

VGGT's sparse export writes cameras and 3D points but no 2D tracks: the
``points3D.bin`` carries 150k XYZ points with zero observations, and COLMAP's
PatchMatch stereo then refuses to run ("no sparse model is provided in the
workspace"). The VGGT export sidecar does record every point's source frame and
pixel, so the observations can be recovered exactly.

Pixel convention (verified against the exported cameras): VGGT writes pixel
coordinates in a centred 518x518 square that is scaled by ``width / 518``; the
image row is ``(py - (518 - 1) / 2) * width / 518 + height / 2``.

Usage::

    python3 attach_vggt_point_observations.py \
        --model dense/sparse \
        --vggt-geometry run/datasets/vggt/vggt_geometry.npz \
        --output dense/sparse_with_tracks
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

import numpy as np

VGGT_SIDE = 518
MAX_REPROJECTION_PX = 1.0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    parser.add_argument("--vggt-geometry", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--max-reprojection-px", type=float, default=MAX_REPROJECTION_PX)
    return parser.parse_args()


def read_images(model_dir: Path) -> dict[str, int]:
    """Map image name to image id using COLMAP's binary reader."""
    import pycolmap

    reconstruction = pycolmap.Reconstruction(str(model_dir))
    return {image.name: image_id for image_id, image in reconstruction.images.items()}


def image_size(model_dir: Path, image_id: int) -> tuple[int, int]:
    import pycolmap

    reconstruction = pycolmap.Reconstruction(str(model_dir))
    camera = reconstruction.cameras[reconstruction.images[image_id].camera_id]
    return int(camera.width), int(camera.height)


def project_point(camera, image, xyz: np.ndarray) -> tuple[float, float] | None:
    camera_point = image.cam_from_world * xyz
    if camera_point[2] <= 1e-6:
        return None
    uv = camera.img_from_cam(camera_point.reshape(1, 3))[0]
    return float(uv[0]), float(uv[1])


def validate_mapping(model_dir: Path, geometry: dict) -> None:
    """Reject a sidecar whose pixel convention does not match the cameras."""
    import pycolmap

    reconstruction = pycolmap.Reconstruction(str(model_dir))
    images_by_name = {image.name: image for image in reconstruction.images.values()}
    names = geometry["names"]
    frame_index = geometry["frame_index"]
    points = geometry["points"]
    pixels = geometry["pixel_xy"]
    errors = []
    for index in range(0, len(points), 997):
        image = images_by_name.get(str(names[frame_index[index]]))
        if image is None:
            continue
        camera = reconstruction.cameras[image.camera_id]
        projected = project_point(camera, image, points[index])
        if projected is None:
            continue
        expected = vggt_pixel_to_image(pixels[index], camera.width, camera.height)
        errors.append(np.hypot(projected[0] - expected[0], projected[1] - expected[1]))
    if not errors:
        raise ValueError("no VGGT point projects into its own frame")
    median = float(np.median(errors))
    if median > MAX_REPROJECTION_PX:
        raise ValueError(
            f"VGGT pixel convention does not match the cameras (median {median:.3f} px)"
        )


def vggt_pixel_to_image(pixel: np.ndarray, width: int, height: int) -> tuple[float, float]:
    scale = width / VGGT_SIDE
    center = VGGT_SIDE / 2.0
    return float(pixel[0] * scale), float((pixel[1] - center) * scale + height / 2.0)


def collect_observations(
    model_dir: Path, geometry: dict
) -> dict[int, list[tuple[float, float, int]]]:
    """Return image id -> [(x, y, point index)] for points inside the frame."""
    import pycolmap

    reconstruction = pycolmap.Reconstruction(str(model_dir))
    images_by_name = {image.name: image for image in reconstruction.images.values()}
    names = geometry["names"]
    frame_index = geometry["frame_index"]
    points = geometry["points"]
    pixels = geometry["pixel_xy"]
    observations: dict[int, list[tuple[float, float, int]]] = {}
    for point_index in range(len(points)):
        image = images_by_name.get(str(names[frame_index[point_index]]))
        if image is None:
            continue
        camera = reconstruction.cameras[image.camera_id]
        x, y = vggt_pixel_to_image(pixels[point_index], camera.width, camera.height)
        if not (0.0 <= x < camera.width and 0.0 <= y < camera.height):
            continue
        observations.setdefault(image.image_id, []).append((x, y, point_index))
    return observations


def write_text_model(
    model_dir: Path,
    output_dir: Path,
    geometry: dict,
    observations: dict[int, list[tuple[float, float, int]]],
) -> dict:
    import pycolmap

    reconstruction = pycolmap.Reconstruction(str(model_dir))
    image_ids = {image.image_id: image for image in reconstruction.images.values()}

    output_dir.mkdir(parents=True, exist_ok=True)
    cameras_lines = ["# Camera list\n"]
    for camera in reconstruction.cameras.values():
        params = " ".join(f"{float(value):.10g}" for value in camera.params)
        cameras_lines.append(
            f"{camera.camera_id} {camera.model.name} "
            f"{camera.width} {camera.height} {params}\n"
        )
    (output_dir / "cameras.txt").write_text("".join(cameras_lines), encoding="utf-8")

    images_lines = ["# Image list\n"]
    for image_id in sorted(image_ids):
        image = image_ids[image_id]
        quaternion = image.cam_from_world.rotation.quat
        translation = image.cam_from_world.translation
        images_lines.append(
            f"{image_id} {quaternion[3]:.12g} {quaternion[0]:.12g} "
            f"{quaternion[1]:.12g} {quaternion[2]:.12g} {translation[0]:.12g} "
            f"{translation[1]:.12g} {translation[2]:.12g} "
            f"{image.camera_id} {image.name}\n"
        )
        entries = []
        for point2d_index, (x, y, point_index) in enumerate(observations.get(image_id, [])):
            entries.append(f"{x:.4f} {y:.4f} {point_index + 1}")
        images_lines.append((" ".join(entries) + "\n") if entries else "\n")
    (output_dir / "images.txt").write_text("".join(images_lines), encoding="utf-8")

    colors = geometry["colors"]
    points = geometry["points"]
    point_image = {}
    for image_id, entries in observations.items():
        for point2d_index, (_, _, point_index) in enumerate(entries):
            point_image[point_index] = (image_id, point2d_index)
    points_lines = ["# 3D point list\n"]
    for point_index in range(len(points)):
        observation = point_image.get(point_index)
        if observation is None:
            continue
        xyz = points[point_index]
        color = colors[point_index]
        point_id = point_index + 1
        points_lines.append(
            f"{point_id} {xyz[0]:.9g} {xyz[1]:.9g} {xyz[2]:.9g} "
            f"{int(color[0])} {int(color[1])} {int(color[2])} 0.0 "
            f"{observation[0]} {observation[1]}\n"
        )
    (output_dir / "points3D.txt").write_text("".join(points_lines), encoding="utf-8")
    return {
        "images": len(image_ids),
        "points_with_observations": len(point_image),
        "points_total": len(points),
        "observations": sum(len(entries) for entries in observations.values()),
    }


def convert_to_binary(text_dir: Path, output_dir: Path) -> None:
    import pycolmap

    reconstruction = pycolmap.Reconstruction(str(text_dir))
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True)
    reconstruction.write(str(output_dir))


def main() -> int:
    args = parse_args()
    geometry = dict(np.load(args.vggt_geometry, allow_pickle=False))
    validate_mapping(args.model, geometry)
    observations = collect_observations(args.model, geometry)
    text_dir = args.output.with_name(args.output.name + "_txt")
    stats = write_text_model(args.model, text_dir, geometry, observations)
    convert_to_binary(text_dir, args.output)
    print(
        f"attached {stats['observations']} observations to "
        f"{stats['points_with_observations']} of {stats['points_total']} VGGT "
        f"points across {stats['images']} images"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
