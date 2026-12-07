#!/usr/bin/env python3
"""Tests for the authored collision shell.

The fixtures are three authored plans -- a straight corridor with an end
doorway, a cross, and an L with a post and a doorway -- carried through the real
voxelisation, mesh extraction, GLB/octet-stream writers and acceptance checks.
Each one has to pass the same ten Python checks the route gate uses, with no GPU,
no pinned tool and no splat.

What these tests prove is the property the shell exists for: the occupancy and
the mesh describe one solid, that solid has the authored floor and ceiling, the
doorway is walkable, and the post and walls stop a player.  What they cannot
prove is that the FreeView plan is right; that is what the candidate run and its
traversal battery are for.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import numpy as np
import pytest

import generate_collision
import shell_fixtures as fixtures
from collision_params import (
    contract_from_path,
    engine_frame_to_world,
    settings_from_contract,
    world_to_engine_frame,
)
from glb_mesh import read_glb, write_glb
from shell_author import author_shell
from shell_geometry import SHELL_VOXEL_SIZE_M, build_shell_grid, footprint_coverage
from shell_spec import ObstacleBox, Opening, PlanRect, ShellSpec, ShellSpecError
from traversability import validate
from voxel_octree import VoxelOctree
from voxel_writer import write_voxel_dataset

FIXTURE_NAMES = ("straight", "cross", "l_shaped_post_doorway")


def _build_fixture(name: str, tmp_path: Path):
    """Build one fixture and return its spec, contract, voxel, mesh and verdict."""
    from build_collision_shell import build, geometry_record

    spec = fixtures.load_spec(name)
    contract = fixtures.fixture_contract(spec)
    columns = fixtures.fixture_columns(spec, contract)
    cameras = fixtures.fixture_route(name, spec, contract)
    result = build(contract, spec, tmp_path / "collision", resolution=SHELL_VOXEL_SIZE_M)
    voxel = VoxelOctree.load(result.voxel_path())
    mesh = read_glb(str(tmp_path / "collision.collision.glb"))
    record = geometry_record(
        contract=contract,
        spec=spec,
        spec_path=str(tmp_path / "spec.json"),
        build_result=result,
        columns=columns,
        evidence=None,
    )
    settings = settings_from_contract(contract, voxel_size_m=SHELL_VOXEL_SIZE_M)
    verdict = validate(contract, settings, voxel, mesh, result.run_record(), columns, cameras)
    return spec, contract, columns, result, voxel, mesh, record, verdict


# --------------------------------------------------------------- voxel writer


def test_voxel_writer_round_trips_an_asymmetric_solid(tmp_path):
    """A permuted leaf mask would still round-trip through the reader alone.

    The solid below is asymmetric on every axis, so a writer that confused the
    C-order cell index with the format's ``lx + 4*ly + 16*lz`` bit position would
    produce a different array here even though the reader accepted the file.
    """
    solid = np.zeros((8, 8, 8), dtype=bool)
    solid[0, 0, 0] = True
    solid[1, 2, 3] = True
    solid[3, 3, 3] = True
    solid[7, 1, 2] = True
    solid[2, 6, 5] = True
    path = write_voxel_dataset(tmp_path / "solid.voxel.json", solid, 0.1, (-0.4, -0.4, -0.4))
    loaded = VoxelOctree.load(path)
    assert np.array_equal(loaded.occupancy(loaded.header.grid_min, loaded.header.grid_max), solid)


def test_glb_writer_round_trips_positions_and_indices(tmp_path):
    positions = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], dtype=np.float64)
    indices = np.array([0, 1, 2], dtype=np.int64)
    path = write_glb(tmp_path / "tri.glb", positions, indices)
    mesh = read_glb(path)
    assert mesh.triangle_count == 1
    assert np.allclose(mesh.positions, positions)


# ------------------------------------------------------------------- fixtures


@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_fixture_passes_every_python_check(name, tmp_path):
    spec, contract, columns, result, voxel, mesh, record, verdict = _build_fixture(name, tmp_path)
    failures = [check.name + ": " + check.detail for check in verdict.failures]
    assert verdict.passed, "\n".join(failures)
    assert record["stages"]["exterior_fill_equivalent"]["ran"]
    assert record["stages"]["carve_equivalent"]["seed_in_cavity"]


@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_fixture_mesh_is_closed_and_faces_the_room(name, tmp_path):
    _, _, _, _, _, mesh, record, _ = _build_fixture(name, tmp_path)
    edges = mesh.edge_manifoldness()
    assert edges["boundary"] == 0
    assert edges["non_manifold"] == 0
    assert mesh.signed_volume() > 0.0
    assert mesh.triangle_count + 1 < 200_000


@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_fixture_floor_probe_is_solid_under_every_station(name, tmp_path):
    _, contract, _, _, voxel, _, _, _ = _build_fixture(name, tmp_path)
    stations = fixtures.fixture_route(name, fixtures.load_spec(name), contract)
    for station in stations:
        point = np.array([station[0], contract.collider.floor_height + 0.05, station[2]])
        assert voxel.is_solid(world_to_engine_frame(point, contract)), station


def test_straight_fixture_doorway_is_the_only_way_into_the_vestibule(tmp_path):
    spec, contract, _, _, voxel, _, _, _ = _build_fixture("straight", tmp_path)
    doorway = spec.openings[0]
    centre = np.array(
        [0.5 * (doorway.x0 + doorway.x1), 0.5 * (doorway.z0 + doorway.z1)]
    )
    for height in (0.10, 1.0, 1.8):
        point = np.array([centre[0], spec.floor_surface_m + height, centre[1]])
        assert not voxel.is_solid(world_to_engine_frame(point, contract)), height
    # The wall either side of the doorway is solid at chest height.
    chest = np.array(
        [
            0.5 * (doorway.x0 + doorway.x1),
            contract.collider.floor_height + 1.0,
            doorway.z1 + 0.2,
        ]
    )
    assert voxel.is_solid(world_to_engine_frame(chest, contract))


def test_l_fixture_post_blocks_at_chest_height(tmp_path):
    spec, contract, _, _, voxel, _, _, _ = _build_fixture("l_shaped_post_doorway", tmp_path)
    post = spec.obstacles[0]
    point = np.array(
        [
            0.5 * (post.x0 + post.x1),
            contract.collider.floor_height + 1.0,
            0.5 * (post.z0 + post.z1),
        ]
    )
    assert voxel.is_solid(world_to_engine_frame(point, contract))


def test_occupancy_and_mesh_describe_the_same_solid(tmp_path):
    """Almost every triangle must have solid behind and free ahead.

    This is the agreement the two artefacts exist to provide; the acceptance
    check samples all triangles, and this checks the same property directly
    against the loaded voxel dataset rather than the in-memory grid.  The grid
    box's twelve exterior triangles are the expected exceptions: outside the grid
    reads as solid, so both sides of those faces read solid.
    """
    _, contract, _, _, voxel, mesh, _, _ = _build_fixture("l_shaped_post_doorway", tmp_path)
    corners = mesh.triangles()
    centroids = corners.mean(axis=1)
    offset = 0.75 * SHELL_VOXEL_SIZE_M
    violations = 0
    for centroid, normal in zip(centroids, mesh.face_normals()):
        ahead = engine_frame_to_world(centroid + normal * offset, contract)
        behind = engine_frame_to_world(centroid - normal * offset, contract)
        if voxel.is_solid(world_to_engine_frame(ahead, contract)):
            violations += 1
        elif not voxel.is_solid(world_to_engine_frame(behind, contract)):
            violations += 1
    assert violations <= 12, "the only inverted faces should be the grid box's exterior"


# ---------------------------------------------------------------- spec checks


def test_an_opening_overlapping_an_obstacle_is_refused():
    spec = ShellSpec(
        scene_id="x",
        floor_surface_m=0.0,
        ceiling_surface_m=2.4,
        footprint=(PlanRect(-2.0, 2.0, -1.0, 1.0),),
        obstacles=(ObstacleBox(0.0, 0.4, -0.5, 0.5),),
        openings=(Opening(-0.5, 0.5, -0.2, 0.2, name="door"),),
    )
    with pytest.raises(ShellSpecError, match="overlaps obstacle"):
        spec.validate()


def test_an_opening_outside_the_footprint_is_refused():
    spec = ShellSpec(
        scene_id="x",
        floor_surface_m=0.0,
        ceiling_surface_m=2.4,
        footprint=(PlanRect(-2.0, 0.0, -1.0, 1.0),),
        openings=(Opening(1.0, 1.4, -0.2, 0.2, name="door"),),
    )
    with pytest.raises(ShellSpecError, match="not inside the footprint"):
        spec.validate()


def test_a_spec_from_a_different_scene_is_refused():
    from shell_geometry import ShellGeometryError

    spec = fixtures.load_spec("straight")
    contract = fixtures.fixture_contract(spec)
    moved = dataclasses.replace(
        spec,
        floor_surface_m=spec.floor_surface_m + 0.5,
    )
    with pytest.raises(ShellGeometryError, match="does not belong to this scene"):
        build_shell_grid(moved, contract, SHELL_VOXEL_SIZE_M)


# ------------------------------------------------------------------- authoring


def _authoring_cameras(contract, path):
    stations = fixtures.stations_along(path)
    eye = contract.collider.floor_height + fixtures.EYE_HEIGHT_M
    return stations, np.column_stack(
        [stations[:, 0], np.full(len(stations), eye), stations[:, 1]]
    )


def _cell_of(columns, point) -> tuple[int, int]:
    return columns.column_at(np.asarray([point[0], columns.floor_level_m, point[1]]))


def test_authoring_covers_the_walked_route_and_bridges_floor_dropout():
    spec = ShellSpec(
        scene_id="author",
        floor_surface_m=-0.780473,
        ceiling_surface_m=1.559527,
        footprint=(PlanRect(-3.4, 3.4, -1.0, 1.0),),
    )
    contract = fixtures.fixture_contract(spec)
    columns = fixtures.fixture_columns(spec, contract)
    stations, cameras = _authoring_cameras(contract, [(-3.1, 0.0), (3.1, 0.0)])
    # Knock a hole in the floor evidence under a station on the walked line.
    hole = _cell_of(columns, stations[2])
    columns.floor_splats[hole] = 0
    columns.has_floor[hole] = False
    authored = author_shell(contract, columns, cameras)
    coverage = authored.evidence.details["station_coverage"]
    assert all(entry["state"] != "missing" for entry in coverage)
    hole_station = next(
        entry
        for entry in coverage
        if entry["x_m"] == round(float(stations[2][0]), 4)
        and entry["z_m"] == round(float(stations[2][1]), 4)
    )
    assert hole_station["inside_observed_bounds"]
    assert not hole_station["splat_floor_evidence"], (
        "the camera band bridged the hole, but the splat shows no floor there"
    )
    assert (
        authored.evidence.details["stations_covered_by_route_band_only"] >= 1
    )
    plan = _plan_mask(authored.spec, columns)
    assert plan[hole], "the camera-path band must bridge the floor evidence's hole"
    assert authored.evidence.details["route_band_columns_added"] > 0
    authored.spec.validate()


def test_authoring_flags_stations_outside_the_observed_bounds():
    spec = fixtures.load_spec("straight")
    contract = fixtures.fixture_contract(spec)
    columns = fixtures.fixture_columns(spec, contract)
    # A reconstruction that measured no floor here at all: every footprint cell
    # then comes from the camera band.  This is the #352 COLMAP case in the
    # extreme -- the cameras are outside the voxel grid, so the shell can only
    # follow the path it is later scored against.
    columns.has_floor[:] = False
    columns.obstructed[:] = False
    columns.floor_splats[:] = 0
    stations, cameras = _authoring_cameras(contract, [(6.0, 0.0), (9.0, 0.0)])
    authored = author_shell(contract, columns, cameras)
    coverage = authored.evidence.details["station_coverage"]
    outside = [entry for entry in coverage if not entry["inside_observed_bounds"]]
    assert outside, "a station past the column grid must be recorded as outside it"
    assert all(not entry["splat_floor_evidence"] for entry in outside)
    assert all(entry["state"] == "covered" for entry in outside)
    details = authored.evidence.details
    assert details["stations_outside_observed_bounds"] == len(outside)
    assert details["stations_without_floor_evidence"] >= len(outside)
    assert details["stations_covered_by_route_band_only"] >= len(outside)


def test_authoring_keeps_splat_obstructed_columns_solid():
    spec = ShellSpec(
        scene_id="author",
        floor_surface_m=-0.780473,
        ceiling_surface_m=1.559527,
        footprint=(PlanRect(-3.4, 3.4, -1.0, 1.0),),
    )
    contract = fixtures.fixture_contract(spec)
    columns = fixtures.fixture_columns(spec, contract)
    stations, cameras = _authoring_cameras(contract, [(-3.1, 0.0), (3.1, 0.0)])
    blocked = _cell_of(columns, (0.0, 0.0))
    # Without the obstruction the cell is on the walked line, so it is planned.
    unobstructed = author_shell(contract, columns, cameras)
    assert _plan_mask(unobstructed.spec, columns)[blocked]
    # Marking it obstructed must make it solid, not merely reported.
    columns.has_floor[blocked] = True
    columns.obstructed[blocked] = True
    authored = author_shell(contract, columns, cameras)
    plan = _plan_mask(authored.spec, columns)
    assert not plan[blocked], "a splat-obstructed column must stay solid"
    assert (
        authored.evidence.details["obstructed_columns_kept_solid"]
        == unobstructed.evidence.details["obstructed_columns_kept_solid"] + 1
    )


def _plan_mask(spec: ShellSpec, columns) -> np.ndarray:
    rows, cols = np.meshgrid(
        np.arange(columns.shape[0]), np.arange(columns.shape[1]), indexing="ij"
    )
    points = np.stack(
        [
            columns.origin[0] + (rows + 0.5) * columns.size_m,
            columns.origin[1] + (cols + 0.5) * columns.size_m,
        ],
        axis=-1,
    ).reshape(-1, 2)
    return footprint_coverage(points, spec).reshape(columns.shape)


# ------------------------------------------------------------------------ CLI


def test_collision_cli_builds_and_scores_an_authored_shell(tmp_path, monkeypatch):
    """The wiring: --author-shell writes a spec and a record, then passes."""
    spec = fixtures.load_spec("straight")
    contract = fixtures.fixture_contract(spec)
    columns = fixtures.fixture_columns(spec, contract)
    cameras = fixtures.fixture_route("straight", spec, contract)
    monkeypatch.setattr(generate_collision, "classify_columns", lambda *_a, **_k: columns)
    monkeypatch.setattr(generate_collision, "camera_positions", lambda _c: cameras)
    monkeypatch.setattr(generate_collision, "contract_from_path", lambda _p: contract)

    ply = tmp_path / "splat.ply"
    ply.write_bytes(b"ply\nformat binary_little_endian 1.0\nelement vertex 0\nend_header\n")
    report = tmp_path / "benchmark.json"
    out = tmp_path / "collision"
    status = generate_collision.main(
        [
            "--manifest", str(fixtures.BASE_MANIFEST),
            "--ply", str(ply),
            "--out", str(out),
            "--report", str(report),
            "--author-shell",
        ]
    )
    assert status == 0
    payload = json.loads(report.read_text())
    assert payload["verdict"]["passed"]
    assert payload["shell"]["backend"] == "authored-shell/1"
    assert payload["shell"]["stages"]["carve_equivalent"]["seed_in_cavity"]
    assert (tmp_path / "collision.shell.json").is_file()
    assert (tmp_path / "collision.shell_geometry.json").is_file()
    assert payload["determinism"]["tested"]
    assert payload["determinism"]["byte_identical"]

    # The same spec, built again without authoring, must score identically.
    second = tmp_path / "second"
    status = generate_collision.main(
        [
            "--manifest", str(fixtures.BASE_MANIFEST),
            "--ply", str(ply),
            "--out", str(second),
            "--report", str(tmp_path / "second.json"),
            "--shell-spec", str(tmp_path / "collision.shell.json"),
            "--repeat", "1",
        ]
    )
    assert status == 0
    again = json.loads((tmp_path / "second.json").read_text())
    assert again["collision_mesh"]["triangles"] == payload["collision_mesh"]["triangles"]


def test_build_cli_writes_the_geometry_record(tmp_path):
    """The standalone builder: spec + manifest in, files + record out."""
    import build_collision_shell

    spec = fixtures.load_spec("straight")
    contract = fixtures.fixture_contract(spec)
    manifest = contract.save(tmp_path / "alignment_manifest.json")
    spec_path = spec.save(tmp_path / "straight.shell.json")
    record = tmp_path / "collision.shell_geometry.json"
    status = build_collision_shell.main(
        [
            "build",
            "--manifest", str(manifest),
            "--spec", str(spec_path),
            "--out", str(tmp_path / "collision"),
            "--record", str(record),
        ]
    )
    assert status == 0
    payload = json.loads(record.read_text())
    assert payload["backend"] == "authored-shell/1"
    assert payload["mesh"]["triangles"] > 0
    assert payload["stages"]["carve_equivalent"]["seed_in_cavity"]
    assert payload["spec"]["scene_id"] == spec.scene_id
    assert (tmp_path / "collision.collision.glb").is_file()
    assert (tmp_path / "collision.voxel.json").is_file()


def test_cli_refuses_a_shell_with_a_missing_spec(tmp_path, monkeypatch):
    real = contract_from_path(fixtures.BASE_MANIFEST)
    monkeypatch.setattr(generate_collision, "contract_from_path", lambda _p: real)
    ply = tmp_path / "splat.ply"
    ply.write_bytes(b"ply\nformat binary_little_endian 1.0\nelement vertex 0\nend_header\n")
    status = generate_collision.main(
        [
            "--manifest", str(fixtures.BASE_MANIFEST),
            "--ply", str(ply),
            "--out", str(tmp_path / "collision"),
            "--shell-spec", str(tmp_path / "absent.json"),
        ]
    )
    assert status == generate_collision.EXIT_INPUT_MISSING
