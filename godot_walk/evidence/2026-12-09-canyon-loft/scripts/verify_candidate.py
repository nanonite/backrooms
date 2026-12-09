#!/usr/bin/env python3
"""Read-only verifier for the #378 lofted slot-canyon candidate.

It proves the generated loft keeps the #376/#377 station profile, the mesh
receipt reports a single continuous mesh with a PSX-scale triangle count and
the same mesh as the collider, every pinned file is unchanged, the candidate is
absent from the frozen catalog, and the loft / measured / courtyard capture
manifests are pose-for-pose matched. It does not run Godot and does not judge
appearance.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CANDIDATE = (
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v1"
)
EVIDENCE = "godot_walk/evidence/2026-12-09-canyon-loft"
MEASURED = (
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/"
    "slot-canyon-measured-v1"
)
SPEC_PATH = f"{CANDIDATE}/geometry_spec.json"
MEASURED_SPEC_PATH = f"{MEASURED}/geometry_spec.json"
LEDGER_PATH = f"{EVIDENCE}/provenance/pinned_hashes.json"
MESH_METRICS_PATH = f"{EVIDENCE}/provenance/mesh_metrics.json"
CANDIDATE_MANIFEST = f"{CANDIDATE}/captures/capture_manifest.json"
MEASURED_MANIFEST = f"{MEASURED}/captures/capture_manifest.json"
COURTYARD_MANIFEST = (
    "godot_walk/evidence/2026-12-09-measured-canyon-room/provenance/"
    "courtyard_capture_manifest.json"
)
RENDER_RECEIPT = f"{EVIDENCE}/provenance/render_matched.json"
CATALOG = "godot_walk/room_catalog/catalog.json"
FORBIDDEN_NAMES = (
    "adaptation_candidate.json",
    "operator_review.json",
    "catalog_admission_decision.json",
)
MAX_TRIANGLES = 3000
MAX_WALL_DIHEDRAL = 70.0
MAX_LONGITUDINAL_DIHEDRAL = 26.0


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def expected_triangle_count(spec: dict) -> int:
    loft = spec.get("loft") or {}
    rings = int(loft.get("ring_count", 0))
    vertices = int(loft.get("ring_vertex_count", 0))
    ring_segments = vertices - 1
    return (rings - 1) * ring_segments * 2 + 2 * (ring_segments + 1)


def check_spec(spec: dict, measured_spec: dict) -> list[str]:
    errors: list[str] = []
    loft = spec.get("loft") or {}
    summary = spec.get("summary") or {}
    path = spec.get("authored_path") or {}
    stations = spec.get("stations") or []
    if spec.get("candidate_id") != "slot-canyon-loft-v1":
        errors.append("candidate id is not slot-canyon-loft-v1")
    if len(stations) != 20:
        errors.append(f"station count is {len(stations)}, expected 20")
    if stations != measured_spec.get("stations"):
        errors.append("stations are not byte-identical to the #377 measured spec")
    if spec.get("matched_poses") != measured_spec.get("matched_poses"):
        errors.append("matched poses are not identical to the #377 measured spec")
    measured_path = measured_spec.get("authored_path") or {}
    for key in (
        "length_m",
        "sinuosity",
        "net_turn_degrees",
        "minimum_nonadjacent_centre_distance_m",
    ):
        if path.get(key) != measured_path.get(key):
            errors.append(f"authored path field {key} drifted from the measured spec")
    if abs(float(summary.get("waist_median_m", 0.0)) - 3.50) > 0.05:
        errors.append("waist median is outside 3.50 +/- 0.05 m")
    if abs(float(summary.get("upper_median_m", 0.0)) - 1.40) > 0.05:
        errors.append("upper median is outside 1.40 +/- 0.05 m")
    if float(summary.get("authored_wall_height_min_m", 0.0)) < 3.6:
        errors.append("authored wall height is below the 3.6 m visible lower bound")
    vertices = int(loft.get("ring_vertex_count", 0))
    if vertices < 8 or vertices > 16:
        errors.append(f"ring vertex count {vertices} is outside 8-16")
    if int(loft.get("ring_count", 0)) <= len(stations):
        errors.append("stations were not interpolated into more rings")
    triangles = int(loft.get("triangle_count", 0))
    if triangles != expected_triangle_count(spec):
        errors.append(
            f"triangle count {triangles} does not match the ring arithmetic "
            f"{expected_triangle_count(spec)}"
        )
    if triangles > MAX_TRIANGLES:
        errors.append(f"triangle count {triangles} exceeds the PSX budget")
    if loft.get("ceiling") is not None:
        errors.append("spec declares a ceiling")
    if not loft.get("cap_start") or not loft.get("cap_end"):
        errors.append("the loft is not closed at both ends")
    if "same loft mesh" not in str(loft.get("collision", "")):
        errors.append("spec collision is not declared as the same loft mesh")
    if not loft.get("floor_band_simplification"):
        errors.append("the measured floor band simplification is not documented")
    for station in stations:
        if float(station["upper_width_m"]) >= float(station["waist_width_m"]):
            errors.append(
                f"station {station['index']} upper band is not narrower than the waist"
            )
    for pose in spec.get("matched_poses") or []:
        if not pose.get("inside_courtyard_footprint"):
            errors.append(f"matched pose {pose.get('id')} is outside the courtyard")
        if abs(float(pose.get("eye_height_m", 0.0)) - 1.10) > 0.0001:
            errors.append(
                f"matched pose {pose.get('id')} does not use the 1.10 m eye height"
            )
    return errors


def check_mesh_metrics(metrics: dict, spec: dict) -> list[str]:
    errors: list[str] = []
    loft = spec.get("loft") or {}
    room_meta = metrics.get("room_meta") or {}
    collision = metrics.get("collision") or {}
    triangles = int(metrics.get("triangle_count", 0))
    if triangles != int(loft.get("triangle_count", -1)):
        errors.append("mesh receipt triangle count disagrees with the spec")
    if triangles <= 0 or triangles > MAX_TRIANGLES:
        errors.append("mesh receipt triangle count is outside the PSX budget")
    if metrics.get("mesh_class") != "ArrayMesh":
        errors.append("the loft is not a single ArrayMesh")
    if int(metrics.get("surface_count", 0)) != 4:
        errors.append("the loft mesh does not have floor/lower/upper/cap surfaces")
    reported = float(room_meta.get("mesh_max_dihedral_degrees", 999.0))
    if reported > 90.001:
        errors.append("mesh reports a dihedral above the 90 degree junction")
    wall = float(room_meta.get("mesh_max_wall_dihedral_degrees", 999.0))
    if wall > MAX_WALL_DIHEDRAL:
        errors.append(f"wall dihedral {wall:.2f} exceeds the smooth-wall bound")
    longitudinal = float(room_meta.get("mesh_max_longitudinal_dihedral_degrees", 999.0))
    if longitudinal > MAX_LONGITUDINAL_DIHEDRAL:
        errors.append(
            f"longitudinal dihedral {longitudinal:.2f} exceeds the smooth-wall bound"
        )
    cross_section = float(
        room_meta.get("mesh_max_cross_section_dihedral_degrees", 999.0)
    )
    if cross_section > MAX_WALL_DIHEDRAL:
        errors.append(
            f"cross-section dihedral {cross_section:.2f} exceeds the smooth-wall bound"
        )
    floor_wall = float(room_meta.get("mesh_max_floor_wall_dihedral_degrees", 0.0))
    if floor_wall < 85.0 or floor_wall > 95.0:
        errors.append("floor-wall junction is not the intentional right angle")
    if int(room_meta.get("mesh_triangle_count", -1)) != triangles:
        errors.append("room metadata triangle count disagrees with the receipt")
    if int(room_meta.get("loft_ring_vertices", 0)) != int(
        loft.get("ring_vertex_count", -1)
    ):
        errors.append("room metadata ring vertex count disagrees with the spec")
    if room_meta.get("loft_ring_count") != loft.get("ring_count"):
        errors.append("room metadata ring count disagrees with the spec")
    if collision.get("shape_class") != "ConcavePolygonShape3D":
        errors.append("collision is not a ConcavePolygonShape3D")
    if collision.get("triangle_count") != triangles:
        errors.append("collision triangles are not the visual triangles")
    if collision.get("face_count") != triangles * 3:
        errors.append("collision face count is not three vertices per triangle")
    if collision.get("backface_collision") is not True:
        errors.append("collision is not double-sided")
    for surface in metrics.get("surfaces") or []:
        if surface.get("albedo_texture_present") is not True:
            errors.append(f"surface {surface.get('name')} has no swatch texture")
        if surface.get("texture_filter_nearest") is not True:
            errors.append(f"surface {surface.get('name')} is not nearest-filtered")
        if int(surface.get("uv_vertex_count", 0)) == 0:
            errors.append(f"surface {surface.get('name')} has no UVs")
    return errors


def check_ledger(ledger: dict, root: Path) -> list[str]:
    errors: list[str] = []
    for group_name in (
        "candidate",
        "evidence",
        "measurement_inputs",
        "frozen_read_only",
    ):
        group = ledger.get(group_name)
        if not isinstance(group, dict) or not group:
            errors.append(f"ledger group {group_name} is missing or empty")
            continue
        for relative, expected in group.items():
            path = root / relative
            if not path.is_file():
                errors.append(f"pinned file is missing: {relative}")
            elif sha256(path) != expected:
                errors.append(f"pinned file changed: {relative}")
    if not any(name.endswith("/room.gd") for name in (ledger.get("candidate") or {})):
        errors.append("ledger does not pin the loft room.gd")
    if not any(
        name.endswith("/loft_mesh.gd") for name in (ledger.get("candidate") or {})
    ):
        errors.append("ledger does not pin the loft mesh builder")
    return errors


def check_frozen(catalog_text: str, candidate_files: set[str]) -> list[str]:
    errors: list[str] = []
    if "slot-canyon-loft" in catalog_text or "slot_canyon_loft" in catalog_text:
        errors.append("frozen catalog mentions the loft candidate")
    for relative in candidate_files:
        for forbidden in FORBIDDEN_NAMES:
            if Path(relative).name == forbidden:
                errors.append(
                    f"candidate directory contains a forbidden decision file: {relative}"
                )
        if Path(relative).name.startswith("adaptation_") and Path(
            relative
        ).name.endswith("_accepted.json"):
            errors.append(
                f"candidate directory contains an accepted adaptation record: {relative}"
            )
    return errors


def poses(entries: list[dict]) -> list[tuple]:
    return [
        (entry.get("id"), entry.get("position"), entry.get("target"))
        for entry in entries
    ]


def check_manifest_trio(loft: dict, measured: dict, courtyard: dict) -> list[str]:
    errors: list[str] = []
    for name, other in (("measured", measured), ("courtyard", courtyard)):
        if loft.get("camera") != other.get("camera"):
            errors.append(f"loft and {name} manifests disagree on the camera")
        if poses(loft.get("views") or []) != poses(other.get("views") or []):
            errors.append(f"loft and {name} manifests disagree on the matched views")
        if poses(loft.get("walk_path") or []) != poses(other.get("walk_path") or []):
            errors.append(f"loft and {name} manifests disagree on the walk poses")
    camera = loft.get("camera") or {}
    if abs(float(camera.get("eye_height_m", 0.0)) - 1.10) > 0.0001:
        errors.append("capture camera does not record the 1.10 m eye height")
    if abs(float(camera.get("fov_degrees", 0.0)) - 75.0) > 0.0001:
        errors.append("capture camera fov is not the pinned 75 degrees")
    if loft.get("registration_accepted") or loft.get("scale_calibrated"):
        errors.append("loft capture manifest claims registration or calibration")
    if len(loft.get("views") or []) < 4:
        errors.append("fewer than four matched views were captured")
    if len(loft.get("walk_path") or []) < 3:
        errors.append("fewer than three matched walk steps were captured")
    return errors


def png_size(path: Path) -> tuple[int, int] | None:
    if not path.is_file():
        return None
    with path.open("rb") as stream:
        header = stream.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    width, height = struct.unpack(">II", header[16:24])
    return width, height


def check_render_receipt(receipt: dict) -> list[str]:
    errors: list[str] = []
    if receipt.get("guard", {}).get("status") != "blocked":
        errors.append("render receipt does not record the shared guard block")
    if receipt.get("unguarded_fallback") is not True:
        errors.append("render receipt does not declare the unguarded fallback")
    runs = receipt.get("runs") or []
    if len(runs) != 3:
        errors.append("render receipt does not hold the loft/measured/courtyard runs")
    labels = {run.get("label") for run in runs}
    if labels != {"loft", "measured", "courtyard"}:
        errors.append("render receipt is missing a scene run")
    for run in runs:
        if run.get("return_code") != 0:
            errors.append(f"render run {run.get('label')} did not exit 0")
        if run.get("timed_out"):
            errors.append(f"render run {run.get('label')} timed out")
        gpu = run.get("gpu_after") or {}
        if not gpu.get("memory_total_mib"):
            errors.append(f"render run {run.get('label')} has no GPU snapshot")
    return errors


def verify(root: Path, require_captures: bool = False) -> dict:
    errors: list[str] = []
    evidence: dict = {}
    spec = load_json(root / SPEC_PATH)
    measured_spec = load_json(root / MEASURED_SPEC_PATH)
    ledger = load_json(root / LEDGER_PATH)
    errors.extend(check_spec(spec, measured_spec))
    if (root / MESH_METRICS_PATH).is_file():
        errors.extend(check_mesh_metrics(load_json(root / MESH_METRICS_PATH), spec))
    else:
        errors.append("mesh metrics receipt is missing")
    errors.extend(check_ledger(ledger, root))
    catalog_text = (root / CATALOG).read_text(encoding="utf-8")
    errors.extend(check_frozen(catalog_text, set(ledger.get("candidate") or {})))
    manifest_paths = [
        root / CANDIDATE_MANIFEST,
        root / MEASURED_MANIFEST,
        root / COURTYARD_MANIFEST,
    ]
    if all(path.is_file() for path in manifest_paths):
        loft_manifest, measured_manifest, courtyard_manifest = (
            load_json(path) for path in manifest_paths
        )
        errors.extend(
            check_manifest_trio(loft_manifest, measured_manifest, courtyard_manifest)
        )
        evidence["captures_present"] = True
        sizes = []
        capture_dir = root / CANDIDATE / "captures"
        for view in loft_manifest.get("views") or []:
            size = png_size(capture_dir / f"{view['id']}.png")
            if size is not None:
                sizes.append(size)
        for view in loft_manifest.get("walk_path") or []:
            size = png_size(capture_dir / f"{view['id']}.png")
            if size is not None:
                sizes.append(size)
        if not sizes:
            errors.append("no loft capture PNGs were found")
        elif any(size != (1152, 648) for size in sizes):
            errors.append("loft capture PNGs are not 1152x648")
        evidence["capture_sizes"] = sorted(set(sizes))
    else:
        evidence["captures_present"] = False
        if require_captures:
            errors.append("matched capture manifests are missing")
    if (root / RENDER_RECEIPT).is_file():
        errors.extend(check_render_receipt(load_json(root / RENDER_RECEIPT)))
    else:
        errors.append("render receipt is missing")
    resource_path = root / CANDIDATE / "capture_resource_run.json"
    if resource_path.is_file():
        resource = load_json(resource_path)
        if resource.get("guard", {}).get("status") != "blocked":
            errors.append("candidate resource record does not record the guard block")
    else:
        errors.append("candidate capture resource record is missing")
    metrics = (
        load_json(root / MESH_METRICS_PATH)
        if (root / MESH_METRICS_PATH).is_file()
        else {}
    )
    loft = spec.get("loft") or {}
    evidence["triangle_count"] = metrics.get("triangle_count")
    evidence["ring_count"] = loft.get("ring_count")
    evidence["ring_vertices"] = loft.get("ring_vertex_count")
    evidence["max_wall_dihedral_degrees"] = (metrics.get("room_meta") or {}).get(
        "mesh_max_wall_dihedral_degrees"
    )
    evidence["max_longitudinal_dihedral_degrees"] = (
        metrics.get("room_meta") or {}
    ).get("mesh_max_longitudinal_dihedral_degrees")
    return {"errors": errors, "evidence": evidence}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--require-captures", action="store_true")
    arguments = parser.parse_args()
    result = verify(arguments.root, arguments.require_captures)
    for error in result["errors"]:
        print(f"FAIL {error}")
    if result["errors"]:
        return 1
    evidence = result["evidence"]
    print(
        "PASS issue-378 canyon loft: "
        f"rings={evidence['ring_count']} "
        f"ring_vertices={evidence['ring_vertices']} "
        f"triangles={evidence['triangle_count']} "
        f"wall_dihedral={evidence['max_wall_dihedral_degrees']:.2f} deg "
        f"longitudinal_dihedral={evidence['max_longitudinal_dihedral_degrees']:.2f} deg "
        f"captures_present={evidence['captures_present']} "
        "frozen files unchanged, no catalog entry, matched capture poses"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
