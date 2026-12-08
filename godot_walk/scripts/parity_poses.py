"""Matched room poses for #373's splat-versus-library A/B captures.

The library room that supplied the synthetic footage is authored in room
coordinates: ``x`` across the corridor, ``z`` along it, ``y`` up, floor at
``y = 0``. A trained splat reconstructs the same walk in its own world frame.
This module recovers the similarity transform between the two from the twenty
registered cameras and their known source frames, then maps the chosen room
poses into each saved pass's world.

The transform is fitted, not assumed: the camera centres give the scale and
translation along the walk, and the cameras' own mapped axes give the rotation.
The residual is reported so a reviewer can see how well the reconstruction
agrees with the footage it was trained on. The vertical axis is **not** used to
place the capture eye: the task asks for the same floor-relative eye height
(1.10 m, the production player's eye) in both scenes, so each pose's ``y`` is
the scene's own floor plus that height. That is why a reconstruction with a
chosen clear height still yields a comparable viewpoint.

No file is written here. ``build_parity_walk.py`` assembles the JSON document
this module returns.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
PIPELINE_DIR = REPO_ROOT / "scripts" / "splat_pipeline"
if str(PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(PIPELINE_DIR))

from colmap_model import read_images  # noqa: E402
from measure_splat_frame import cameras_in_ply_frame, load_dataparser  # noqa: E402
from splat_frame import PlyToWorld  # noqa: E402

EYE_HEIGHT_M = 1.10
LOOK_AHEAD_M = 4.0
SOURCE_CAPTURE = (
    REPO_ROOT
    / "godot_walk/evidence/2026-12-07-vggt-full/capture-chevron_cross_corridor_z.json"
)
FRAME_INDEX = re.compile(r"idx(\d+)")


@dataclass(frozen=True)
class RoomPose:
    """A viewpoint expressed in the library room's authored coordinates."""

    name: str
    x_m: float
    z_m: float
    heading: tuple[float, float]
    description: str


#: The five matched poses. ``heading`` is a horizontal unit vector in room
#: coordinates; north (toward the far doorway) is ``-z``.
ROOM_POSES: tuple[RoomPose, ...] = (
    RoomPose(
        "spawn",
        0.0,
        8.4,
        (0.0, -1.0),
        "authored spawn position at eye height, facing the north opening",
    ),
    RoomPose(
        "reverse",
        0.0,
        8.4,
        (0.0, 1.0),
        "the same spawn position, looking back toward the south doorway",
    ),
    RoomPose(
        "lateral_wall_approach",
        3.0,
        1.5,
        (1.0, 0.0),
        "1.5 m from the east partition, facing it across the lane",
    ),
    RoomPose(
        "corner",
        5.5,
        -8.0,
        (0.780869, -0.624695),
        "facing the north-east room corner at (8.0, -10.0)",
    ),
    RoomPose(
        "doorway",
        0.0,
        -7.0,
        (0.0, -1.0),
        "3.15 m from the north doorway, facing through it",
    ),
)


@dataclass(frozen=True)
class LaneMapping:
    """Similarity transform from room coordinates to a splat world."""

    rotation: np.ndarray
    scale: float
    translation: np.ndarray
    residual_m: np.ndarray
    camera_count: int

    @property
    def residual_rms_m(self) -> float:
        return float(np.sqrt(np.mean(np.square(self.residual_m))))

    @property
    def residual_max_m(self) -> float:
        return float(np.max(np.abs(self.residual_m)))

    @property
    def source_floor_world_m(self) -> float:
        """Where room floor ``y=0`` lands under the full 3-axis fit."""
        return float(self.translation[1])

    def map_ground(self, x_m: float, z_m: float) -> tuple[float, float]:
        point = self.rotation @ np.array([x_m, 0.0, z_m], dtype=np.float64)
        world = self.scale * point + self.translation
        return float(world[0]), float(world[2])

    def map_heading(self, dx: float, dz: float) -> tuple[float, float]:
        vector = self.rotation @ np.array([dx, 0.0, dz], dtype=np.float64)
        vector[1] = 0.0
        length = float(np.linalg.norm(vector))
        if length <= 0.0:
            raise ValueError("heading has no horizontal component")
        return float(vector[0] / length), float(vector[2] / length)


def load_source_frame_positions(path: Path = SOURCE_CAPTURE) -> dict[int, np.ndarray]:
    payload = json.loads(Path(path).read_text())
    return {
        int(frame["index"]): np.asarray(frame["position"], dtype=np.float64)
        for frame in payload["frames_detail"]
    }


def _frame_index(image_name: str) -> int:
    match = FRAME_INDEX.search(image_name)
    if match is None:
        raise ValueError(f"registered image has no source frame index: {image_name}")
    return int(match.group(1))


def load_world_cameras(alignment_path: Path) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Return world camera centres, mapped forward and up axes, and image names."""
    alignment = json.loads(Path(alignment_path).read_text())
    mapping = alignment["ply_to_world"]
    ply_to_world = PlyToWorld(
        basis_columns=tuple(tuple(float(v) for v in column) for column in mapping["basis_columns"]),
        metres_per_unit=float(mapping["metres_per_unit"]),
        origin_ply_units=tuple(float(v) for v in mapping["origin_ply_units"]),
        frame_name=str(mapping["frame_name"]),
        up_axis=str(mapping["up_axis"]),
        up_sign=int(mapping["up_sign"]),
        handedness=str(mapping["handedness"]),
    )
    capture = alignment["capture"]
    images = read_images(capture["colmap_model"])
    dataparser = load_dataparser(capture["nerfstudio_dataparser_transforms"])
    rotation = np.asarray(dataparser["rotation"], dtype=np.float64)

    def direction(local: np.ndarray) -> np.ndarray:
        world = ply_to_world.world_vector(rotation @ local)
        return world / float(np.linalg.norm(world))

    centres = [ply_to_world.world_point(centre) for centre in cameras_in_ply_frame(images, dataparser)]
    forwards = [direction(image.view_direction) for image in images]
    ups = [direction(image.up_direction) for image in images]
    return np.asarray(centres), np.asarray(forwards), np.asarray(ups), [image.name for image in images]


def fit_lane_mapping(
    world_centres: np.ndarray,
    forwards: np.ndarray,
    ups: np.ndarray,
    source_points: np.ndarray,
) -> LaneMapping:
    """Fit ``world = scale * R * source + t`` from camera correspondences.

    ``R`` is built from the cameras' mean forward and up axes: room ``+x`` maps
    to camera right, room ``+y`` to up and room ``+z`` to backwards, because the
    source cameras look along room ``-z``. With that basis fixed, scale and
    translation are a linear least-squares fit to the camera centres.
    """
    forward = np.mean(forwards, axis=0)
    forward /= np.linalg.norm(forward)
    up = np.mean(ups, axis=0)
    up -= forward * float(np.dot(up, forward))
    up /= np.linalg.norm(up)
    right = np.cross(forward, up)
    rotation = np.column_stack([right, up, -forward])
    if float(np.linalg.det(rotation)) < 0.999:
        raise ValueError("camera axes do not form a proper rotation")

    source_axis = rotation.T @ forward
    projected_source = source_points @ source_axis
    projected_world = world_centres @ forward
    design = np.column_stack([projected_source, np.ones_like(projected_source)])
    scale, _ = np.linalg.lstsq(design, projected_world, rcond=None)[0]
    if scale <= 0.0:
        raise ValueError(f"fitted scale must be positive, got {scale}")

    rotated = (rotation @ source_points.T).T
    translation = np.mean(world_centres - scale * rotated, axis=0)
    mapped = scale * rotated + translation
    residual = world_centres - mapped
    horizontal = np.linalg.norm(residual[:, [0, 2]], axis=1)
    return LaneMapping(
        rotation=rotation,
        scale=float(scale),
        translation=translation,
        residual_m=horizontal,
        camera_count=len(world_centres),
    )


def fit_route(alignment_path: Path, frame_positions: dict[int, np.ndarray]) -> LaneMapping:
    world, forwards, ups, names = load_world_cameras(alignment_path)
    if len(names) != 20:
        raise ValueError(f"expected 20 registered cameras, got {len(names)}")
    source = np.asarray([frame_positions[_frame_index(name)] for name in names])
    return fit_lane_mapping(world, forwards, ups, source)


def _pose_entry(pose: RoomPose, eye: tuple[float, float, float], heading: tuple[float, float]) -> dict:
    look_at = (
        eye[0] + heading[0] * LOOK_AHEAD_M,
        eye[1],
        eye[2] + heading[1] * LOOK_AHEAD_M,
    )
    return {
        "name": pose.name,
        "eye": [round(eye[0], 6), round(eye[1], 6), round(eye[2], 6)],
        "look_at": [round(look_at[0], 6), round(look_at[1], 6), round(look_at[2], 6)],
        "description": pose.description,
    }


def library_pose_document() -> dict:
    """The five matched poses in room coordinates, floor at ``y = 0``."""
    poses = [
        _pose_entry(pose, (pose.x_m, EYE_HEIGHT_M, pose.z_m), pose.heading)
        for pose in ROOM_POSES
    ]
    return {
        "layout": "room",
        "floor_m": 0.0,
        "eye_height_m": EYE_HEIGHT_M,
        "poses": poses,
    }


def matched_pose_document(mapping: LaneMapping, floor_m: float) -> dict:
    """The same five poses mapped into a splat world at the route's floor."""
    poses = []
    for pose in ROOM_POSES:
        world_x, world_z = mapping.map_ground(pose.x_m, pose.z_m)
        heading = mapping.map_heading(*pose.heading)
        eye = (world_x, float(floor_m) + EYE_HEIGHT_M, world_z)
        poses.append(_pose_entry(pose, eye, heading))
    return {
        "layout": "splat",
        "floor_m": floor_m,
        "eye_height_m": EYE_HEIGHT_M,
        "poses": poses,
    }


def source_pose_for_world(mapping: LaneMapping, world_x: float, world_z: float) -> tuple[float, float]:
    """Invert the horizontal mapping for a pose supplied in splat coordinates."""
    inverse = np.linalg.inv(mapping.rotation)
    point = (np.array([world_x, 0.0, world_z]) - mapping.translation) / mapping.scale
    local = inverse @ point
    return float(local[0]), float(local[2])


def mapping_summary(mapping: LaneMapping) -> dict:
    """Small, reviewable record of what the fitted transform did."""
    return {
        "camera_count": mapping.camera_count,
        "scale_m_per_room_m": round(mapping.scale, 6),
        "rotation_columns": [
            [round(float(value), 6) for value in column] for column in mapping.rotation.T
        ],
        "translation_m": [round(float(value), 6) for value in mapping.translation],
        "horizontal_residual_rms_m": round(mapping.residual_rms_m, 4),
        "horizontal_residual_max_m": round(mapping.residual_max_m, 4),
        "source_floor_world_m": round(mapping.source_floor_world_m, 6),
        "note": (
            "rotation columns are the world images of room x, y, z; source floor "
            "is where y=0 lands under the full fit, not the floor used for the eye"
        ),
    }


def all_room_poses() -> Iterable[RoomPose]:
    return ROOM_POSES
