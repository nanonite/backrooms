#!/usr/bin/env python3
"""Tests for the Luanti pilot evidence scripts (#409).

Run: python3 -m pytest godot_walk/evidence/2026-12-14-luanti-pilot/scripts -q
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

import measure_mesh_collider as collider
import project_catalog as projection

SQUARE_MODULE = {
    "id": "test_square_room",
    "variant_status": "operator_accepted_standalone_room_cataloged",
    "placement_footprint_xz": [[0.0, 0.0], [8.0, 0.0], [8.0, 8.0], [0.0, 8.0]],
    "sockets": [],
}

SOCKET_MODULE = {
    "id": "test_socket_room",
    "variant_status": "operator_pair_tested_layout_eligible",
    "placement_footprint_xz": [[0.0, 0.0], [8.0, 0.0], [8.0, 20.0], [0.0, 20.0]],
    "sockets": [
        {
            "id": "north",
            "local_floor_center": [4.0, 0.0, 0.0],
            "outward_normal": [0.0, 0.0, -1.0],
            "clear_size_m": [2.0, 2.1],
            "test_status": "tested",
        }
    ],
}

HUGE_MODULE = {
    "id": "test_huge_room",
    "variant_status": "operator_accepted_standalone_room",
    "placement_footprint_xz": [[0.0, 0.0], [30.0, 0.0], [30.0, 10.0], [0.0, 10.0]],
    "sockets": [],
}

OFF_EDGE_SOCKET_MODULE = {
    "id": "test_off_edge_socket",
    "variant_status": "operator_pair_tested_layout_eligible",
    "placement_footprint_xz": [[0.0, 0.0], [8.0, 0.0], [8.0, 8.0], [0.0, 8.0]],
    "sockets": [
        {
            "id": "east",
            "local_floor_center": [4.0, 0.0, 4.0],
            "outward_normal": [1.0, 0.0, 0.0],
            "clear_size_m": [2.0, 2.1],
            "test_status": "untested",
        }
    ],
}

TRIANGLE_OBJ = """v 0 0 0
v 1 0 0
v 0 0 1
v 1 0 1
v 0 1 0
v 1 1 0
v 0 1 1
v 1 1 1
f 1 2 3
f 2 4 3
f 5 6 7
f 6 8 7
"""


def test_footprint_bbox_and_area():
    assert projection.footprint_bbox(SQUARE_MODULE["placement_footprint_xz"]) == (
        0.0,
        8.0,
        0.0,
        8.0,
    )
    assert projection.polygon_area(SQUARE_MODULE["placement_footprint_xz"]) == 64.0


def test_missing_socket_classification():
    record = projection.classify(SQUARE_MODULE, 20)
    assert record["status"] == "missing_socket"
    assert record["reason"] == "no_socket_declared"
    assert record["clearance_m"] == [12.0, 12.0]


def test_fit_classification_with_socket_on_edge():
    record = projection.classify(SOCKET_MODULE, 20)
    assert record["status"] == "fit"
    assert record["sockets_on_edge"] is True
    assert record["socket_clear_fits_cell"] is True


def test_overflow_overrides_a_valid_socket():
    module = dict(SOCKET_MODULE)
    module["placement_footprint_xz"] = [
        [0.0, 0.0],
        [8.0, 0.0],
        [8.0, 24.0],
        [0.0, 24.0],
    ]
    record = projection.classify(module, 20)
    assert record["status"] == "overflow"
    assert record["reason"] == "footprint_exceeds_cell"


def test_socket_off_the_footprint_edge_is_overflow():
    record = projection.classify(OFF_EDGE_SOCKET_MODULE, 20)
    assert record["status"] == "overflow"
    assert record["reason"] == "socket_not_on_footprint_edge"


def test_sixteen_metre_cell_reclassifies_a_twenty_metre_room():
    assert projection.classify(SOCKET_MODULE, 20)["status"] == "fit"
    sixteen = projection.classify(SOCKET_MODULE, 16)
    assert sixteen["status"] == "overflow"


def test_eligibility_labels():
    assert (
        projection.eligibility("operator_pair_tested_layout_eligible")
        == "layout_eligible"
    )
    assert (
        projection.eligibility("operator_accepted_standalone_room_cataloged")
        == "accepted_standalone"
    )
    assert (
        projection.eligibility("provisional_operator_review_pending")
        == "not_layout_eligible"
    )


def test_lattice_selection_is_deterministic_and_sorted():
    cells = [
        {"id": "b", "eligibility": "layout_eligible"},
        {"id": "a", "eligibility": "layout_eligible"},
        {"id": "c", "eligibility": "accepted_standalone"},
    ]
    first = [
        projection.choose_cell_module(cells, index, 409)["id"] for index in range(8)
    ]
    second = [
        projection.choose_cell_module(cells, index, 409)["id"] for index in range(8)
    ]
    assert first == second
    assert set(first) == {"a", "b"}


def test_pilot_map_counts_and_lattice_shape():
    pilot = projection.build_pilot_map(
        [SQUARE_MODULE, SOCKET_MODULE, HUGE_MODULE], 20, 409, 3
    )
    assert pilot["counts"] == {"fit": 1, "missing_socket": 1, "overflow": 1}
    assert len(pilot["lattice"]) == 9
    assert pilot["lattice"][4]["origin_node"] == [20, 0, 20]
    assert pilot["lattice"][8]["origin_node"] == [40, 0, 40]


def test_parse_obj_and_floor_measurement(tmp_path: Path):
    obj = tmp_path / "box.obj"
    obj.write_text(TRIANGLE_OBJ, encoding="utf-8")
    vertices, faces = collider.parse_obj(obj)
    assert len(vertices) == 8
    assert len(faces) == 4
    # The first two faces are the z = 0 plane facing -y, the last two the
    # y = 1 ceiling, so a downward ray at the centre hits nothing walkable.
    assert collider.ray_down(vertices, faces, 0.5, 0.5, 2.0) is None
    summary = collider.summarise([1.0, 2.0, 3.0, 4.0])
    assert summary["samples"] == 4
    assert summary["mean"] == 2.5
    assert summary["p50"] == 3.0
    assert summary["max"] == 4.0


def test_plane_slice_handles_vertices_on_the_plane():
    vertices, faces = collider.parse_obj_text(TRIANGLE_OBJ)
    points = collider.slice_plane(vertices, faces, 1.0)
    assert points, "a plane through a vertex ring must still return crossings"


def test_summarise_empty():
    assert collider.summarise([]) == {"samples": 0}


def test_projection_script_loads_as_module():
    spec = importlib.util.spec_from_file_location(
        "project_catalog_copy", SCRIPT_DIR / "project_catalog.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    assert module.PILOT_CELL_M == 20
    assert (
        json.dumps(module.CELL_SIZE_M, sort_keys=True)
        == '{"level_0": 20, "level_84_96_167": 16}'
    )
