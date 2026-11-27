#!/usr/bin/env python3
"""Check the PROPOSED #313 wooden-verdure catalog/metadata/layout path.

Read-only with respect to the repository: it reads the proposal JSON, runs the
same pure functions the sanctioned deriver and generator use, and writes one
preview/report under this evidence folder. It does not touch the catalog, any
index, any snapshot, any source ledger event or any accepted record.

Run from the repository root:
  python3 godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration/proposed/check_proposed_integration.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "godot_walk/scripts"))

from doorway_sizes import port_margin_m  # noqa: E402
from gmap_library import LibraryModule, Socket  # noqa: E402
from gmap_modules import LANDING_CLEARANCE_M, landing, layout_for  # noqa: E402
from gmap_transform import rotate_vector  # noqa: E402
from module_poetics import (  # noqa: E402
    build_features,
    build_layers,
    build_ports,
    build_shape,
    build_voids,
)

HERE = Path(__file__).resolve().parent
PROPOSAL_PATH = HERE / "proposed_catalog_module.json"
PREVIEW_PATH = HERE / "derived_metadata_fields.preview.json"
REPORT_PATH = HERE / "integration_check.json"
SCHEMA_PATH = ROOT / "godot_walk/room_catalog/module_poetics.schema.json"
SOURCE_ID = "video-c9115d943f6c3fe4"
ROOM_DIR = (
    "godot_walk/source_library/sources/video-c9115d943f6c3fe4/rooms/"
    "wooden-verdure-hall-v2-north-south-socket"
)


def check_layout(module: dict) -> dict:
    footprint = tuple(tuple(point) for point in module["placement_footprint_xz"])
    sockets = tuple(
        Socket(
            socket_id=socket["id"],
            pos=(socket["local_floor_center"][0], socket["local_floor_center"][2]),
            normal=(socket["outward_normal"][0], socket["outward_normal"][2]),
            compatibility_type=socket["compatibility_type"],
            tested=True,
        )
        for socket in module["sockets"]
    )
    library_module = LibraryModule(
        module_id=module["id"],
        version=module["version"],
        source_id=SOURCE_ID,
        footprint=footprint,
        sockets=sockets,
        layout_usable=True,
        form_role="ground",
        rarity_tier=1,
        ceiling_height_m=module["ceiling_elevation_m"],
    )
    rotations = {}
    for turns in range(4):
        layout = layout_for(library_module, turns)
        rotations[turns] = (
            None
            if layout is None
            else {
                "cell_size": list(layout.size),
                "bbox_size": list(layout.bbox_size),
                "bbox_min": list(layout.bbox_min),
                "socket_rel": list(layout.socket_rel),
                "outward": list(layout.outward),
            }
        )
    if any(value is None for value in rotations.values()):
        raise SystemExit(f"PROPOSED LAYOUT REFUSED: {rotations}")
    margin = port_margin_m(module["sockets"][0]["compatibility_type"])
    half_width = (max(p[0] for p in footprint) - min(p[0] for p in footprint)) / 2.0
    offset_from_edge = abs(
        module["sockets"][0]["local_floor_center"][0] - min(p[0] for p in footprint)
    )
    if offset_from_edge < margin:
        raise SystemExit(
            f"socket is {offset_from_edge:.3f} m from the envelope end; "
            f"the generator needs at least {margin:.3f} m"
        )
    parent = (0.0, 0.0, 12.0, 14.0)
    port, translation = landing(
        layout_for(library_module, 0), parent, 6.0
    )
    return {
        "rotations": rotations,
        "port_margin_m": margin,
        "socket_offset_from_envelope_end_m": offset_from_edge,
        "synthetic_parent_rect": list(parent),
        "landing_port_xz": list(port),
        "landing_translation_xz": list(translation),
        "landing_clearance_m": LANDING_CLEARANCE_M,
        "module_half_width_m": half_width,
    }


def check_pair(module: dict) -> dict:
    wooden = module["sockets"][0]
    chevron_local_center = (0.0, -10.0)
    chevron_local_normal = (0.0, -1.0)
    yaw = 180
    rotated_center = rotate_vector(chevron_local_center, yaw // 90)
    rotated_normal = rotate_vector(chevron_local_normal, yaw // 90)
    wooden_center = (wooden["local_floor_center"][0], wooden["local_floor_center"][2])
    wooden_normal = (wooden["outward_normal"][0], wooden["outward_normal"][2])
    origin = (wooden_center[0] - rotated_center[0], wooden_center[1] - rotated_center[1])
    dot = wooden_normal[0] * rotated_normal[0] + wooden_normal[1] * rotated_normal[1]
    if dot != -1.0:
        raise SystemExit(f"pair normals do not oppose (dot={dot})")
    if origin != (-3.5, -19.0):
        raise SystemExit(f"unexpected chevron origin {origin}")
    return {
        "pair_id": "wooden_verdure_north__chevron_v2_north_v1",
        "wooden_socket_id": wooden["id"],
        "wooden_socket_world_xz": list(wooden_center),
        "chevron_module_id": "video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1",
        "chevron_socket_id": "north",
        "chevron_yaw_degrees": yaw,
        "chevron_origin_xz": list(origin),
        "normal_dot": dot,
        "chevron_tested_socket": True,
        "note": "Matches the headless pair evidence in ../pair/mechanics/traversal.json.",
    }


def derived_fields(module: dict) -> dict:
    entry = {
        "module_id": module["id"],
        "version": module["version"],
        "source_id": SOURCE_ID,
        "room_dir": ROOM_DIR,
        "sockets": module["sockets"],
        "catalog_layout_eligible": module["layout_eligible"],
    }
    snapshot_module = dict(module)
    snapshot_module["collision_footprint_xz"] = module["collision_footprint_xz"]
    return {
        "shape": build_shape(snapshot_module),
        "ports": build_ports(entry, snapshot_module, []),
        "features": build_features(snapshot_module),
        "voids": build_voids(snapshot_module),
        "layers": build_layers(snapshot_module),
    }


def validate_fields(fields: dict, schema: dict) -> list[str]:
    errors: list[str] = []
    for name, value in fields.items():
        wrapper = {
            "$schema": schema["$schema"],
            "$defs": schema["$defs"],
            "type": "object",
            "properties": {name: schema["properties"][name]},
            "required": [name],
        }
        errors += [
            f"{name}: {'/'.join(str(part) for part in error.absolute_path) or '<root>'}: {error.message}"
            for error in Draft202012Validator(wrapper).iter_errors({name: value})
        ]
    return errors


def main() -> int:
    proposal = json.loads(PROPOSAL_PATH.read_text(encoding="utf-8"))
    module = proposal["module"]
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    fields = derived_fields(module)
    errors = validate_fields(fields, schema)
    layout = check_layout(module)
    pair = check_pair(module)
    preview = {
        "schema_version": 1,
        "issue": 313,
        "status": "preview_not_admitted",
        "note": (
            "Geometry-derived fields produced by the same pure functions as "
            "module_poetics.derive_record. This is NOT a sanctioned draft: "
            "after admission run `python3 godot_walk/scripts/source_ingestion_runner.py "
            "derive-module-metadata video-c9115d943f6c3fe4 --room-id "
            "wooden-verdure-hall-v2-north-south-socket`, which adds the catalog "
            "snapshot, index and room_dir references."
        ),
        "proposed_catalog_version": proposal["proposed_catalog_version"],
        "module_id": module["id"],
        "derived_fields": fields,
        "schema_errors": errors,
    }
    PREVIEW_PATH.write_text(json.dumps(preview, indent=2) + "\n", encoding="utf-8")
    report = {
        "issue": 313,
        "status": "proposal_checked_not_admitted",
        "module_id": module["id"],
        "layout": layout,
        "pair": pair,
        "schema_valid": not errors,
        "schema_errors": errors,
        "registration_accepted": False,
        "scale_calibrated": False,
        "layout_eligible_recorded": False,
        "operator_approved": False,
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if errors:
        print("PROPOSED_METADATA_SCHEMA_FAILED", errors)
        return 1
    print("PROPOSED_LAYOUT_ROTATIONS", json.dumps(layout["rotations"], sort_keys=True))
    print(
        "PROPOSED_PAIR_ORIGIN",
        pair["chevron_origin_xz"],
        "NORMAL_DOT",
        pair["normal_dot"],
    )
    print("PROPOSED_METADATA_SCHEMA_VALID true")
    print("ISSUE313_PROPOSAL_CHECKS_PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
