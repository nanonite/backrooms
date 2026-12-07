#!/usr/bin/env python3
"""Write a PlayCanvas sparse voxel octree (``.voxel.json`` + ``.voxel.bin``).

The reader in :mod:`voxel_octree` exists because occupancy is the only thing the
acceptance checks can be scored against.  This writer is the other half that the
authored collision shell needs: its mesh and its occupancy have to describe the
*same* solid, so the occupancy is exported from the array the mesh was
extracted from rather than from a second, independently derived model.

Only format 1.1 is written, matching the reader: coordinates are the PlayCanvas
engine frame.  The tree is the published layout -- nodes breadth-first with a
parent immediately followed by its children ascending by octant, ``firstChild``
in the low 24 bits, and a solid subtree as :data:`SOLID_LEAF_WORD`.

Block ordering is the part that silently goes wrong: a leaf's mask bit for local
cell ``(lx, ly, lz)`` is ``lx + 4*ly + 16*lz``, while ``reshape(-1)`` orders the
cells in C order.  Those are different permutations of the same 64 cells, and a
writer that confuses them round-trips through this repository's own reader while
producing a permuted room.  :func:`write_voxel_dataset` keeps the two explicit
and ``tests/test_voxel_writer.py`` checks it against an asymmetric solid.
"""

from __future__ import annotations

import json
from itertools import count
from pathlib import Path

import numpy as np

from voxel_octree import LEAF_SIZE, SOLID_LEAF_WORD

#: Unique tags for tree nodes.  Python interns equal tuples, so two solid leaves
#: would otherwise share an ``id()`` and the index map would collapse them.
_UIDS = count()

#: ``(lx, ly, lz)`` for entries 0..63.  Entry *i* is the cell that
#: ``cells.reshape(-1)[i]`` names, which is not the cell whose mask bit is *i*.
_LOCAL_CELLS = np.stack(
    np.unravel_index(np.arange(LEAF_SIZE ** 3), (LEAF_SIZE,) * 3), axis=1
).astype(np.int64)

#: Mask bit for each local cell, in the order :data:`_LOCAL_CELLS` lists them.
_MASK_BITS = _LOCAL_CELLS[:, 0] + (_LOCAL_CELLS[:, 1] << 2) + (_LOCAL_CELLS[:, 2] << 4)


class VoxelWriteError(ValueError):
    """Raised when a solid array cannot be written as a valid dataset."""


def write_voxel_dataset(
    path: str | Path,
    solid: np.ndarray,
    resolution: float,
    origin,
    generator: str = "authored-collision-shell",
) -> Path:
    """Write ``solid`` as a ``.voxel.json`` / ``.voxel.bin`` pair.

    ``solid`` is indexed ``[vx, vy, vz]`` from the corner ``origin`` (engine
    frame).  Each axis is trimmed to a multiple of ``LEAF_SIZE`` because the
    format addresses whole leaf blocks; the caller is responsible for keeping
    the solid inside the trimmed box, which it does by sizing the grid to a
    multiple of four voxels.
    """
    grid = np.ascontiguousarray(solid, dtype=bool)
    if grid.ndim != 3:
        raise VoxelWriteError("expected a 3-D solid array, got %r" % (grid.shape,))
    if resolution <= 0.0:
        raise VoxelWriteError("resolution must be positive")
    origin = np.asarray(origin, dtype=np.float64)
    if origin.shape != (3,):
        raise VoxelWriteError("expected a 3-component origin, got %r" % (origin.shape,))

    shape = [int(count // LEAF_SIZE) * LEAF_SIZE for count in grid.shape]
    if min(shape) == 0:
        raise VoxelWriteError("grid shape %r has no whole leaf block" % (grid.shape,))
    grid = grid[: shape[0], : shape[1], : shape[2]]
    blocks = tuple(count // LEAF_SIZE for count in shape)

    words, leaves, depth = _build_tree(grid, blocks)
    header = {
        "version": "1.1",
        "asset": {"generator": generator},
        "gridBounds": {
            "min": [float(origin[axis]) for axis in range(3)],
            "max": [float(origin[axis] + shape[axis] * resolution) for axis in range(3)],
        },
        "sceneBounds": {
            "min": [float(origin[axis] - resolution) for axis in range(3)],
            "max": [float(origin[axis] + (shape[axis] + 1) * resolution) for axis in range(3)],
        },
        "voxelResolution": float(resolution),
        "leafSize": LEAF_SIZE,
        "treeDepth": depth,
        "numInteriorNodes": sum(1 for word in words if (word >> 24) != 0 and word != SOLID_LEAF_WORD),
        "numMixedLeaves": sum(1 for word in words if (word >> 24) == 0),
        "nodeCount": len(words),
        "leafDataCount": len(leaves),
    }
    target = Path(path)
    if not target.name.endswith(".voxel.json"):
        raise VoxelWriteError("%s: expected a *.voxel.json target" % target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8") as handle:
        json.dump(header, handle, indent=2)
        handle.write("\n")
    binary = target.with_name(target.name[: -len(".voxel.json")] + ".voxel.bin")
    np.concatenate(
        [np.asarray(words, dtype="<u4"), np.asarray(leaves, dtype="<u4")]
    ).tofile(binary)
    return target


def _build_tree(grid: np.ndarray, blocks: tuple[int, int, int]):
    """Return ``(node_words, leaf_words, tree_depth)`` for a dense solid grid."""
    depth = int(np.ceil(np.log2(max(max(blocks), 2))))
    root = _node_tree((0, 0, 0), 0, depth, blocks, grid)
    if root is None:
        raise VoxelWriteError("the solid array is empty; there is no tree to write")
    words, leaves = _emit(root)
    return words, leaves, depth


def _emit(root):
    """Flatten a nested tree into node words and leaf words.

    Indices are assigned breadth-first and the words filled afterwards, because
    the reader requires a parent's children to be contiguous, immediately after
    it.  Assigning indices during the recursive build would interleave a child's
    subtree with its siblings.
    """
    indices: dict[int, int] = {}
    order = []
    queue = [root]
    while queue:
        node = queue.pop(0)
        indices[node["uid"]] = len(order)
        order.append(node)
        if node["kind"] == "interior":
            queue.extend(node["children"][octant] for octant in sorted(node["children"]))
    words: list[int] = [0] * len(order)
    leaves: list[int] = []
    for node in order:
        index = indices[node["uid"]]
        if node["kind"] == "solid":
            words[index] = SOLID_LEAF_WORD
        elif node["kind"] == "mixed":
            leaves.extend(node["words"])
            words[index] = len(leaves) // 2 - 1
        else:
            octants = sorted(node["children"])
            mask = sum(1 << octant for octant in octants)
            words[index] = (mask << 24) | indices[node["children"][octants[0]]["uid"]]
    return words, leaves


def _node_tree(block, level, depth, blocks, grid, uid=None):
    """Return the nested tree for one node, or ``None`` when it is empty."""
    tag = next(_UIDS) if uid is None else uid
    span = 1 << (depth - level)
    if span == 1:
        leaf = _classify_block(block, blocks, grid)
        return None if leaf is None else {"uid": tag, "kind": leaf[0], "words": leaf[1] or ()}
    children = {}
    for octant in range(8):
        child = tuple(block[axis] + ((octant >> axis) & 1) * (span // 2) for axis in range(3))
        if any(child[axis] >= blocks[axis] for axis in range(3)):
            continue
        node = _node_tree(child, level + 1, depth, blocks, grid)
        if node is not None:
            children[octant] = node
    if not children:
        return None
    return {"uid": tag, "kind": "interior", "children": children}


def _classify_block(block, blocks, grid):
    """Return the leaf a block encodes, or ``None`` for an entirely empty block."""
    if any(block[axis] >= blocks[axis] for axis in range(3)):
        return None
    cells = grid[
        block[0] * LEAF_SIZE : (block[0] + 1) * LEAF_SIZE,
        block[1] * LEAF_SIZE : (block[1] + 1) * LEAF_SIZE,
        block[2] * LEAF_SIZE : (block[2] + 1) * LEAF_SIZE,
    ]
    filled = int(cells.sum())
    if filled == 0:
        return None
    if filled == cells.size:
        return ("solid", None)
    values = cells.reshape(-1)
    low = sum(int(values[index]) << int(_MASK_BITS[index]) for index in range(len(_MASK_BITS)) if _MASK_BITS[index] < 32)
    high = sum(
        int(values[index]) << int(_MASK_BITS[index] - 32)
        for index in range(len(_MASK_BITS))
        if _MASK_BITS[index] >= 32
    )
    return ("mixed", (low, high))
