#!/usr/bin/env python3
"""Compare a staged collision node with the transform its contract demands.

The staging step writes the collision GLB's node transform as a ``Transform3D``
literal in a Godot scene.  Two things can go wrong there and both still load,
render and collide:

* the basis can be transposed (a valid rotation, so the room arrives on its
  side), and
* the translation can be permuted with it.

Neither shows up in a triangle count, a shape check, or a scene that merely
instantiates.  They show up as a floor at the wrong height.  This module checks
the serialised basis and origin against
:func:`collision_params.collision_node_transform`, then maps the mesh through
the *staged* transform and casts the same downward ray the Godot verifier casts,
so the reported height is the one the player would actually stand on.

It also reports which body carries the mesh, because a ray that lands on a
safety net or a stray collider is a different failure from one that lands on
:class:`GeneratedCollision`.

Read-only: it parses a scene file, reads a GLB and computes; it writes nothing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from collision_mesh_world import WorldCollisionMesh
from collision_params import collision_node_transform
from glb_mesh import TriangleMesh, read_glb
from splat_frame import FrameContract

#: Basis and origin drift allowed between the scene and the contract.  Godot
#: stores transforms as float32, which costs about seven digits at a few metres;
#: 1 mm is far below anything that changes where a floor is.
BASIS_TOLERANCE = 1e-3
ORIGIN_TOLERANCE = 1e-3

#: Floor agreement the #85 verifier demands between the spawn ray and the
#: contract floor, in metres.
FLOOR_TOLERANCE_M = 0.25

#: Node the acceptance gate requires the spawn ray to land on.
EXPECTED_BODY = "GeneratedCollision"

_NODE = re.compile(r'^\[node name="(?P<name>[^"]+)"(?P<rest>[^\]]*)\]')
_TYPE = re.compile(r'type="(?P<type>[^"]+)"')
_TRANSFORM = re.compile(r"^transform = Transform3D\((?P<values>[^)]*)\)")
_MESH_PATH = re.compile(r'^mesh_path = "(?P<path>[^"]*)"')


@dataclass(frozen=True)
class SceneCollider:
    """The collider a staged scene actually carries."""

    body: str
    mesh_path: str
    transform: np.ndarray


def parse_transform3d(text: str) -> np.ndarray:
    """Return the 3x4 matrix a ``Transform3D(...)`` literal serialises.

    Godot writes the nine basis numbers **row by row**, then the origin, which
    is not the column order a naive reader assumes.  ``test_collider_parity``
    compares this parser against the scene Godot itself accepted, so the row
    convention is pinned rather than guessed.
    """
    cleaned = re.sub(r"^\s*Transform3D", "", text.strip()).strip("() ")
    values = [float(value) for value in cleaned.split(",")]
    if len(values) != 12:
        raise ValueError("Transform3D carries %d values, expected 12" % len(values))
    matrix = np.zeros((3, 4), dtype=np.float64)
    matrix[:, :3] = np.asarray(values[:9], dtype=np.float64).reshape(3, 3)
    matrix[:, 3] = np.asarray(values[9:], dtype=np.float64)
    return matrix


def transform3d_literal(matrix: np.ndarray) -> str:
    """Serialise a 3x4 matrix in the order :func:`parse_transform3d` reads."""
    array = np.asarray(matrix, dtype=np.float64)
    if array.shape != (3, 4):
        raise ValueError("expected a 3x4 matrix, got %r" % (array.shape,))
    values = [float(value) for row in array for value in row[:3]] + [
        float(value) for value in array[:, 3]
    ]
    return "Transform3D(%s)" % ", ".join("%.7g" % value for value in values)


def read_scene_collider(scene_path, glb_path) -> SceneCollider | None:
    """Return the static body a scene attaches ``glb_path`` to, if any."""
    mesh_name = Path(glb_path).name
    blocks = list(_node_blocks(Path(scene_path).read_text(encoding="utf-8")))
    for name, node_type, body in blocks:
        if node_type != "StaticBody3D" or not body["mesh_path"]:
            continue
        if Path(body["mesh_path"]).name == mesh_name:
            return SceneCollider(name, body["mesh_path"], body["transform"])
    # ``corridor.tscn`` predates per-scene ``mesh_path``: its GeneratedCollision
    # uses the script's MESH_PATH_FALLBACK, which is the same GLB.  Accept that
    # body only when it is the node the gate names, so a scene with a stray
    # collider is not silently treated as the collision.
    for name, node_type, body in blocks:
        if name == EXPECTED_BODY and node_type == "StaticBody3D":
            return SceneCollider(name, mesh_name, body["transform"])
    return None


def world_triangles(mesh: TriangleMesh, transform: np.ndarray) -> np.ndarray:
    """Apply a 3x4 node transform to every triangle corner."""
    matrix = np.asarray(transform, dtype=np.float64)
    corners = mesh.positions[mesh.indices.reshape(-1, 3)]
    return corners @ matrix[:, :3].T + matrix[:, 3]


def downward_floor_height(triangles: np.ndarray, x: float, z: float, from_y: float) -> float | None:
    """Return the highest collision surface below ``from_y`` at ``(x, z)``.

    This is the same query shape as the Godot verifier's vertical ray: the
    player starts at ``from_y`` and falls until a face stops them.
    """
    plan = triangles[:, :, [0, 2]]
    bounds = np.column_stack([
        plan[:, :, 0].min(axis=1),
        plan[:, :, 0].max(axis=1),
        plan[:, :, 1].min(axis=1),
        plan[:, :, 1].max(axis=1),
    ])
    mesh = WorldCollisionMesh(triangles=triangles, plan=plan, bounds_xy=bounds)
    surfaces = mesh.surfaces_under(x, z)
    below = surfaces[surfaces < from_y]
    return None if below.size == 0 else float(below.max())


def compare_staged_collider(
    contract: FrameContract,
    glb_path,
    scene_path,
    spawn_world=None,
    player_origin_y: float | None = None,
) -> dict:
    """Compare a staged scene's collider against the contract and the mesh.

    ``spawn_world`` defaults to the contract spawn.  ``player_origin_y`` is the
    ray's start height; the contract's spawn plus half the production capsule is
    used when it is omitted, matching the verifier's player placement.
    """
    mesh = read_glb(str(glb_path))
    expected = collision_node_transform(contract)
    staged = read_scene_collider(scene_path, glb_path)
    spawn = np.asarray(spawn_world if spawn_world is not None else contract.spawn, dtype=np.float64)
    start_y = float(player_origin_y) if player_origin_y is not None else (
        float(contract.collider.floor_height) + 0.6
    )
    contract_floor = float(contract.collider.floor_height)

    record = {
        "scene": str(scene_path),
        "glb": str(glb_path),
        "expected_node_3x4": expected.round(6).tolist(),
        "body": None,
        "staged_node_3x4": None,
        "basis_delta": None,
        "origin_delta_m": None,
        "world_bounds_min_m": None,
        "world_bounds_max_m": None,
        "floor_hit_m": None,
        "contract_floor_m": contract_floor,
        "floor_delta_m": None,
        "hit_body": False,
        "passed": False,
    }
    if staged is None:
        record["detail"] = "no static body in the scene attaches %s" % Path(glb_path).name
        return record

    basis_delta = float(np.abs(staged.transform[:, :3] - expected[:, :3]).max())
    origin_delta = float(np.linalg.norm(staged.transform[:, 3] - expected[:, 3]))
    triangles = world_triangles(mesh, staged.transform)
    flat = triangles.reshape(-1, 3)
    floor_hit = downward_floor_height(triangles, spawn[0], spawn[2], start_y)
    floor_delta = None if floor_hit is None else float(floor_hit - contract_floor)
    record.update({
        "body": staged.body,
        "staged_node_3x4": staged.transform.round(6).tolist(),
        "basis_delta": round(basis_delta, 6),
        "origin_delta_m": round(origin_delta, 6),
        "world_bounds_min_m": [round(float(value), 4) for value in flat.min(axis=0)],
        "world_bounds_max_m": [round(float(value), 4) for value in flat.max(axis=0)],
        "floor_hit_m": None if floor_hit is None else round(floor_hit, 4),
        "floor_delta_m": None if floor_delta is None else round(floor_delta, 4),
        "hit_body": staged.body == EXPECTED_BODY,
    })
    record["passed"] = bool(
        basis_delta <= BASIS_TOLERANCE
        and origin_delta <= ORIGIN_TOLERANCE
        and floor_delta is not None
        and abs(floor_delta) <= FLOOR_TOLERANCE_M
        and staged.body == EXPECTED_BODY
    )
    record["detail"] = _detail(record)
    return record


def _detail(record: dict) -> str:
    """One line a reviewer can act on, naming the check that failed."""
    if record["body"] != EXPECTED_BODY:
        return "the mesh is carried by %r, not %s" % (record["body"], EXPECTED_BODY)
    if record["basis_delta"] > BASIS_TOLERANCE or record["origin_delta_m"] > ORIGIN_TOLERANCE:
        return (
            "staged transform differs from the contract (basis %.4f, origin %.4f m)"
            % (record["basis_delta"], record["origin_delta_m"])
        )
    if record["floor_hit_m"] is None:
        return "the downward ray at the spawn hits no collision surface"
    if abs(record["floor_delta_m"]) > FLOOR_TOLERANCE_M:
        return (
            "the floor under the spawn is %.4f m from the contract floor"
            % record["floor_delta_m"]
        )
    return "staged transform, body and floor height all agree with the contract"


def _node_blocks(text: str):
    """Yield ``(name, type, extra)`` for each node block in a ``.tscn``.

    ``extra`` holds the block's transform and mesh path, because those are the
    two properties staging gets wrong and they are both node-local.
    """
    name = node_type = ""
    transform = None
    mesh_path = ""
    saw_transform = False
    for line in text.splitlines():
        node_match = _NODE.match(line)
        if node_match:
            if name:
                yield name, node_type, {
                    "transform": transform if saw_transform else np.zeros((3, 4)),
                    "mesh_path": mesh_path,
                }
            name = node_match.group("name")
            type_match = _TYPE.search(node_match.group("rest"))
            node_type = type_match.group("type") if type_match else ""
            transform, mesh_path, saw_transform = None, "", False
            continue
        transform_match = _TRANSFORM.match(line.strip())
        if transform_match:
            transform = parse_transform3d(transform_match.group("values"))
            saw_transform = True
            continue
        mesh_match = _MESH_PATH.match(line.strip())
        if mesh_match:
            mesh_path = mesh_match.group("path")
    if name:
        yield name, node_type, {
            "transform": transform if saw_transform else np.zeros((3, 4)),
            "mesh_path": mesh_path,
        }
