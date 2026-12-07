#!/usr/bin/env python3
"""Build the collision-replay fixtures pinned by #357.

The fixtures are the *saved* artifacts -- a voxel octree and the reconstruction
camera path in world metres -- for the five routes #356 replayed:

===== =========================================
#352  COLMAP sequential and exhaustive
#91   ``corridor_splat`` (the admitted production route)
#355  plain VGGT and FreeView on the cross-corridor
===== =========================================

Their expected free / solid / outside counts come from the research record (the
#356 proposals table and the #84/#352/#355 receipts), **not** from this module.
The builder replays each route with :mod:`probe_replay` and refuses to write a
fixture whose replay does not reproduce the published numbers, so regenerating
the fixtures cannot quietly rewrite the history they exist to pin.

Camera positions are not stored in the alignment manifests (they record only the
bounding box and the source paths).  They are re-derived read-only from the
runtime COLMAP model and nerfstudio dataparser transform those manifests name;
this needs ``/mnt/sharedOs/backrooms-track-a-runtime``, which is why the
fixtures are committed rather than built on every test run.

Usage::

    python3 scripts/splat_pipeline/fixtures/collision_replay/make_fixtures.py
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

FIXTURE_DIR = Path(__file__).resolve().parent
# collision_replay -> fixtures -> splat_pipeline -> scripts -> repository root
ROOT = FIXTURE_DIR.parents[3]
PIPELINE = FIXTURE_DIR.parents[1]
sys.path.insert(0, str(PIPELINE))

from collision_params import contract_from_path  # noqa: E402
from colmap_model import read_images  # noqa: E402
from measure_splat_frame import load_dataparser  # noqa: E402
from probe_replay import replay_route  # noqa: E402
from view_support import camera_centres_world  # noqa: E402
from voxel_octree import VoxelOctree  # noqa: E402

DEFAULT_RUNTIME_ROOT = Path("/mnt/sharedOs/backrooms-track-a-runtime")


@dataclass(frozen=True)
class RouteFixture:
    """One replayed route and the counts the research record published."""

    fixture_id: str
    issue: str
    label: str
    manifest: str
    voxel_source: str
    chest: tuple[int, int, int]
    floor: tuple[int, int, int]
    copy_voxel: bool = True


#: Published counts are ``(free, in-grid solid, outside)`` at chest height and at
#: the floor probe.  The chest row is #356's table; the floor row is the same
#: replay at ``FLOOR_PROBE_HEIGHT_M`` and matches the #84 receipts once outside
#: is separated from in-grid solid (hence the reported 100/55/75 percentages).
ROUTES = (
    RouteFixture(
        "352-colmap-sequential",
        "352",
        "COLMAP sequential, corridor_x",
        "godot_walk/evidence/2026-12-06-splat-godot/routes/splat_route_corridor_x_colmap_sequential/alignment_manifest.json",
        "splat-godot/work/splat_route_corridor_x_colmap_sequential/collision.voxel.json",
        (0, 0, 20),
        (0, 0, 20),
    ),
    RouteFixture(
        "352-colmap-exhaustive",
        "352",
        "COLMAP exhaustive, corridor_x",
        "godot_walk/evidence/2026-12-06-splat-godot/routes/splat_route_corridor_x_colmap_exhaustive/alignment_manifest.json",
        "splat-godot/work/splat_route_corridor_x_colmap_exhaustive/collision.voxel.json",
        (0, 0, 20),
        (0, 0, 20),
    ),
    RouteFixture(
        "91-corridor-splat",
        "91",
        "corridor_splat (admitted production route)",
        "godot_walk/assets/corridor_splat/alignment_manifest.json",
        "godot_walk/assets/corridor_splat/collision/corridor_splat.voxel.json",
        (39, 107, 46),
        (0, 146, 46),
        copy_voxel=False,
    ),
    RouteFixture(
        "355-vggt-cross",
        "355",
        "plain VGGT, chevron cross corridor",
        "godot_walk/evidence/2026-12-07-vggt-full/routes/splat_route_chevron_cross_corridor_z_vggt/alignment_manifest.json",
        "splat-godot-full/work/splat_route_chevron_cross_corridor_z_vggt/collision.voxel.json",
        (16, 1, 3),
        (5, 12, 3),
    ),
    RouteFixture(
        "355-freeview-cross",
        "355",
        "FreeView VGGT, chevron cross corridor",
        "godot_walk/evidence/2026-12-07-vggt-full/routes/splat_route_chevron_cross_corridor_z_vggt_freeview/alignment_manifest.json",
        "splat-godot-full/work/splat_route_chevron_cross_corridor_z_vggt_freeview/collision.voxel.json",
        (17, 0, 3),
        (9, 8, 3),
    ),
)

#: The admitted #91 scene is the known-good asymmetric reference: its collision
#: GLB spans 13 x 9 x 3 m, so a transposed basis cannot reproduce its world
#: bounds or its spawn floor by accident.
KNOWN_GOOD = {
    "id": "91-known-good-asymmetric",
    "manifest": "godot_walk/assets/corridor_splat/alignment_manifest.json",
    "scene": "godot_walk/scenes/corridor.tscn",
    "glb": "godot_walk/assets/corridor_splat/collision/corridor_splat.collision.glb",
    "expect_passed": True,
}


def sha256(path: Path) -> str:
    """Return the file's SHA-256, empty when the file is absent."""
    if not path.is_file():
        return ""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def camera_positions(contract, runtime_root: Path):
    """Re-derive the contract's camera path from the runtime model it names."""
    capture = contract.capture
    model = runtime_source(capture.get("colmap_model", ""), runtime_root)
    dataparser = runtime_source(capture.get("nerfstudio_dataparser_transforms", ""), runtime_root)
    centres = camera_centres_world(
        read_images(model), load_dataparser(dataparser), contract.ply_to_world
    )
    if len(centres) != contract.cameras.count:
        raise SystemExit(
            "ERROR: %s reproduced %d cameras, the contract records %d"
            % (contract.scene_id, len(centres), contract.cameras.count)
        )
    return centres


def runtime_source(path_text: str, runtime_root: Path) -> Path:
    """Return a runtime path, optionally remapped under ``runtime_root``."""
    path = Path(path_text)
    if path.exists():
        return path
    marker = "backrooms-track-a-runtime"
    parts = path.parts
    if marker in parts:
        remapped = runtime_root.joinpath(*parts[parts.index(marker) + 1 :])
        if remapped.exists():
            return remapped
    raise SystemExit("ERROR: no runtime artifact at %s" % path_text)


def expected_counts(pair: tuple[int, int, int]) -> dict:
    """Expand a published ``(free, solid, outside)`` triple into a record."""
    free, solid, outside = pair
    return {
        "free": free,
        "solid": solid,
        "outside": outside,
        "total": free + solid + outside,
        "reported_support": solid + outside,
    }


def build_route(route: RouteFixture, runtime_root: Path) -> dict:
    """Replay one route, assert the published counts, and return its index entry."""
    manifest = ROOT / route.manifest
    contract = contract_from_path(manifest)
    cameras = camera_positions(contract, runtime_root)
    voxel_path = stage_voxel(route, runtime_root)
    replay = replay_route(contract, VoxelOctree.load(voxel_path), cameras)
    expected = {"chest": expected_counts(route.chest), "floor": expected_counts(route.floor)}
    for height in ("chest", "floor"):
        for field in ("free", "solid", "outside", "reported_support"):
            if replay[height][field] != expected[height][field]:
                raise SystemExit(
                    "ERROR: %s %s %s replayed %d, the research record says %d"
                    % (route.fixture_id, height, field, replay[height][field], expected[height][field])
                )
    camera_path = FIXTURE_DIR / "cameras" / ("%s.json" % route.fixture_id)
    write_cameras(camera_path, cameras, contract, manifest)
    return {
        "id": route.fixture_id,
        "issue": route.issue,
        "label": route.label,
        "manifest": route.manifest,
        "manifest_sha256": sha256(manifest),
        "voxel": relative(voxel_path),
        "voxel_sha256": sha256(voxel_path),
        "cameras": relative(camera_path),
        "expected": expected,
    }


def stage_voxel(route: RouteFixture, runtime_root: Path) -> Path:
    """Return the fixture voxel path, copying a runtime dataset when needed."""
    if not route.copy_voxel:
        return ROOT / route.voxel_source
    source = runtime_source(str(runtime_root / route.voxel_source), runtime_root)
    target = FIXTURE_DIR / "voxels" / ("%s.voxel.json" % route.fixture_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    shutil.copy2(
        source.with_name(source.name[: -len(".voxel.json")] + ".voxel.bin"),
        target.with_name(target.name[: -len(".voxel.json")] + ".voxel.bin"),
    )
    return target


def write_cameras(path: Path, centres, contract, manifest: Path) -> None:
    """Write the derived world positions with their provenance."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "source_manifest": relative(manifest),
        "source_manifest_sha256": sha256(manifest),
        "camera_count": int(len(centres)),
        "height_min_m": float(centres[:, 1].min()),
        "height_max_m": float(centres[:, 1].max()),
        "derivation": "COLMAP registered camera centres mapped through the nerfstudio "
        "dataparser transform and then the contract's ply_to_world",
        "positions_world_m": [[round(float(value), 6) for value in row] for row in centres],
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def relative(path: Path) -> str:
    """Return a repo-root-relative POSIX path."""
    return path.resolve().relative_to(ROOT).as_posix()


def build_index(runtime_root: Path) -> dict:
    """Build every route and return the fixture index."""
    routes = [build_route(route, runtime_root) for route in ROUTES]
    return {
        "schema_version": 1,
        "issue": "357",
        "source": "godot_walk/evidence/2026-12-07-collision-proposals/PROPOSALS.md",
        "probe_heights_m": {"chest": 1.0, "floor": 0.05},
        "counts_note": "free / in-grid solid / outside-grid; reported_support is the "
        "historic solid+outside count the #84 benchmark prints",
        "routes": routes,
        "parity": [KNOWN_GOOD],
    }


def main() -> int:
    """Write the camera fixtures and the index, verifying the published counts."""
    runtime_root = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_RUNTIME_ROOT
    index = build_index(runtime_root)
    (FIXTURE_DIR / "index.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    print("wrote %s (%d routes)" % (FIXTURE_DIR / "index.json", len(index["routes"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
