#!/usr/bin/env python3
"""Read-only verifier for the #381 vertex-AO canyon candidate.

It proves the generated spec keeps the #376/#377 station profile, the #379 UV
run and the #380 geometry, the baked ambient occlusion is present in every
surface colour channel with a soft non-black range and a warm top falloff, the
bake matches the committed geometry, the mesh receipt shows the same-mesh
collision, a capsule passes every corridor ring, the pinned files are unchanged,
the candidate is absent from the frozen catalog, and the before/after capture
manifests are pose-for-pose matched. It does not run Godot and does not judge
appearance.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CANDIDATE = (
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/"
    "slot-canyon-vertex-ao-v1"
)
PREVIOUS = (
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/"
    "slot-canyon-displace-v1"
)
MEASURED = (
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/"
    "slot-canyon-measured-v1"
)
SOURCE_TEXTURES = (
    "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/"
    "slot-canyon-courtyard-v1/textures"
)
EVIDENCE = "godot_walk/evidence/2026-12-09-canyon-vertex-ao"
SPEC_PATH = f"{CANDIDATE}/geometry_spec.json"
BAKE_PATH = f"{CANDIDATE}/ao_bake.json"
BAKE_GEOMETRY_PATH = f"{EVIDENCE}/provenance/bake_geometry.json"
PREVIOUS_SPEC_PATH = f"{PREVIOUS}/geometry_spec.json"
MEASURED_SPEC_PATH = f"{MEASURED}/geometry_spec.json"
SWATCH_MANIFEST_PATH = f"{CANDIDATE}/textures/swatch_atlas_manifest.json"
LEDGER_PATH = f"{EVIDENCE}/provenance/pinned_hashes.json"
MESH_METRICS_PATH = f"{EVIDENCE}/provenance/mesh_metrics.json"
COMPARISON_PATH = f"{EVIDENCE}/provenance/capture_comparison.json"
RENDER_RECEIPT = f"{EVIDENCE}/provenance/render_before_after.json"
BEFORE_MANIFEST = f"{EVIDENCE}/captures/before/capture_manifest.json"
AFTER_MANIFEST = f"{CANDIDATE}/captures/capture_manifest.json"
BEFORE_DIR = f"{EVIDENCE}/captures/before"
AFTER_DIR = f"{CANDIDATE}/captures"
CATALOG = "godot_walk/room_catalog/catalog.json"
FORBIDDEN_NAMES = (
    "adaptation_candidate.json",
    "operator_review.json",
    "catalog_admission_decision.json",
)
MAX_TRIANGLES = 3000
EXPECTED_TRIANGLES = 2882
EXPECTED_RING_VERTICES = 25
EXPECTED_RINGS = 60
EXPECTED_CORRIDOR_RINGS = 58
MAX_WALL_DIHEDRAL = 70.0
MAX_LONGITUDINAL_DIHEDRAL = 26.0
SCALE_BAND_FRACTION = 0.13
EXPECTED_CAPTURE_SIZE = (1152, 648)
EXPECTED_SURFACE_TRIANGLES = {"floor": 472, "lower": 1180, "upper": 1180, "cap": 50}
EXPECTED_AO_SEED = 381
EXPECTED_AO_SAMPLES = 96
EXPECTED_SKY_SAMPLES = 24
EXPECTED_SUN_SAMPLES = 5
MIN_AO_STDDEV = 0.08
MIN_WARM_TOP_DELTA = 0.03
MIN_VERTEX_COLOUR = 0.40
MAX_VERTEX_COLOUR = 2.00
MIN_VERTEX_LUMINANCE = 0.40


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


def check_spec(spec: dict, previous: dict, measured: dict, manifest: dict) -> list[str]:
    errors: list[str] = []
    loft = spec.get("loft") or {}
    summary = spec.get("summary") or {}
    path = spec.get("authored_path") or {}
    stations = spec.get("stations") or []
    subdivision = loft.get("subdivision") or {}
    strata = loft.get("strata") or {}
    if spec.get("candidate_id") != "slot-canyon-vertex-ao-v1":
        errors.append("candidate id is not slot-canyon-vertex-ao-v1")
    if previous.get("candidate_id") != "slot-canyon-displace-v1":
        errors.append("the previous spec is not the #380 displaced spec")
    if len(stations) != 20:
        errors.append(f"station count is {len(stations)}, expected 20")
    if stations != measured.get("stations"):
        errors.append("stations are not byte-identical to the #377 measured spec")
    if stations != previous.get("stations"):
        errors.append("stations are not byte-identical to the #380 spec")
    if spec.get("matched_poses") != measured.get("matched_poses"):
        errors.append("matched poses are not identical to the #377 measured spec")
    if spec.get("matched_poses") != previous.get("matched_poses"):
        errors.append("matched poses are not identical to the #380 spec")
    measured_path = measured.get("authored_path") or {}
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
    if int(loft.get("ring_vertex_count", 0)) != EXPECTED_RING_VERTICES:
        errors.append("ring vertex count is not the subdivided 25")
    if int(loft.get("ring_count", 0)) != EXPECTED_RINGS:
        errors.append("ring count is not the bounded 60")
    if int(loft.get("triangle_count", 0)) != EXPECTED_TRIANGLES:
        errors.append("triangle count is not the deterministic 2882")
    if int(loft.get("triangle_count", 0)) != expected_triangle_count(spec):
        errors.append(
            f"triangle count {loft.get('triangle_count')} does not match the ring "
            f"arithmetic {expected_triangle_count(spec)}"
        )
    if int(loft.get("triangle_count", 0)) > MAX_TRIANGLES:
        errors.append("triangle count exceeds the PSX budget")
    if subdivision.get("mode") != "bounded vertical subdivision of the wall polyline":
        errors.append("subdivision mode is not recorded")
    if int(subdivision.get("base_ring_vertex_count", 0)) != 15:
        errors.append("subdivision does not start from the #379 15-vertex ring")
    if int(subdivision.get("wall_vertices_per_side", 0)) != 11:
        errors.append("wall subdivision is not 11 vertices per side")
    for key, expected in (
        ("lower_segments", 5),
        ("waist_to_shoulder_segments", 2),
        ("shoulder_to_rim_segments", 3),
    ):
        if int(subdivision.get(key, 0)) != expected:
            errors.append(f"subdivision {key} drifted")
    if int(subdivision.get("triangle_budget", 0)) != MAX_TRIANGLES:
        errors.append("subdivision budget is not the PSX budget")
    if int(subdivision.get("triangle_count", 0)) != EXPECTED_TRIANGLES:
        errors.append("subdivision triangle count disagrees with the spec")
    if "lower-wall" not in str(subdivision.get("surface_rule", "")):
        errors.append("subdivision surface rule is not recorded")
    if strata.get("mode") is None or "horizontal-layer" not in str(strata.get("mode")):
        errors.append("strata mode is not recorded")
    if int(strata.get("seed", 0)) != 380:
        errors.append("strata seed drifted")
    if abs(float(strata.get("layer_spacing_m", 0.0)) - 0.90) > 0.000001:
        errors.append("strata layer spacing drifted")
    bound = float(strata.get("applied_offset_bound_m", 0.0))
    total = float(strata.get("layer_amplitude_total_m", 0.0))
    if not 0.02 < bound <= 0.20:
        errors.append("strata offset bound is outside the reviewed amplitude range")
    if abs(bound - total) > 0.000001:
        errors.append("strata offset bound is not the component amplitude sum")
    if float(strata.get("scale_band_fraction", 0.0)) != SCALE_BAND_FRACTION:
        errors.append("spec does not declare the 13 % scale band")
    if float(strata.get("width_scale_fraction", 0.0)) >= SCALE_BAND_FRACTION:
        errors.append("width-scaled displacement can exceed the 13 % band")
    if float(strata.get("horizontal_gradient_ratio", 0.0)) < 1.4:
        errors.append("strata field is not measurably horizontal")
    if int(strata.get("probe_count", 0)) != 25:
        errors.append("strata probe table does not hold 25 probes")
    if len(strata.get("probes") or []) != 25:
        errors.append("strata probe list disagrees with the probe count")
    for probe in strata.get("probes") or []:
        if abs(float(probe.get("offset_m", 99.0))) > bound + 0.000001:
            errors.append("a strata probe exceeds the declared offset bound")
            break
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
    errors.extend(check_uv_block(spec, manifest))
    errors.extend(check_vertex_ao_block(spec))
    if loft.get("materials") != {
        "floor": "floor_sheet.png",
        "lower_wall": "wall_section_sheet.png",
        "upper_wall": "wall_section_sheet.png",
    }:
        errors.append("loft materials do not point at the two derived sheets")
    return errors


def check_uv_block(spec: dict, manifest: dict) -> list[str]:
    errors: list[str] = []
    loft = spec.get("loft") or {}
    uv = loft.get("uv") or {}
    treatment = manifest.get("variant_treatment") or {}
    sheets = manifest.get("sheets") or {}
    if not str(uv.get("mode", "")).startswith("u = path arc length"):
        errors.append("UV mode is not the path-arc-length / ring-section run")
    if float(uv.get("wall_section_height_m", 0.0)) != 4.8:
        errors.append("wall section height is not 4.8 m")
    if float(uv.get("floor_cross_section_m", 0.0)) != 5.0:
        errors.append("floor cross-section is not 5.0 m")
    if int(uv.get("wall_variants", 0)) != int(treatment.get("wall_variants", -1)):
        errors.append("wall variant count disagrees with the manifest")
    if int(uv.get("floor_variants", 0)) != int(treatment.get("floor_variants", -1)):
        errors.append("floor variant count disagrees with the manifest")
    if list(uv.get("wall_variant_px") or []) != list(
        treatment.get("wall_variant_px") or []
    ):
        errors.append("wall variant pixel size disagrees with the manifest")
    if list(uv.get("floor_variant_px") or []) != list(
        treatment.get("floor_variant_px") or []
    ):
        errors.append("floor variant pixel size disagrees with the manifest")
    if uv.get("texture_filter") != "nearest":
        errors.append("UV block does not keep nearest filtering")
    if int(uv.get("wall_variants", 0)) < 4:
        errors.append("wall sheet has fewer than four variants")
    if int(uv.get("floor_variants", 0)) < 4:
        errors.append("floor sheet has fewer than four variants")
    for name, record in sheets.items():
        path = Path(record["path"])
        if not path.is_file():
            errors.append(f"derived swatch sheet is missing: {name}")
            continue
        if sha256(path) != record["sha256"]:
            errors.append(f"derived swatch sheet hash drifted: {name}")
        if int(record.get("pure_black_pixels", 1)) != 0:
            errors.append(f"derived swatch sheet still has pure-black pixels: {name}")
        if int(record.get("min_channel", 0)) <= 0:
            errors.append(f"derived swatch sheet black point is not lifted: {name}")
    wall = sheets.get("wall_section_sheet.png") or {}
    floor = sheets.get("floor_sheet.png") or {}
    if wall.get("width") != int(uv.get("wall_variants", 0)) * int(
        (uv.get("wall_variant_px") or [0])[0]
    ):
        errors.append("wall sheet width is not variants x variant width")
    if floor.get("width") != int(uv.get("floor_variants", 0)) * int(
        (uv.get("floor_variant_px") or [0])[0]
    ):
        errors.append("floor sheet width is not variants x variant width")
    if manifest.get("no_new_source_frames") is not True:
        errors.append("swatch manifest does not declare unchanged source frames")
    if manifest.get("no_synthetic_rock_detail") is not True:
        errors.append("swatch manifest does not declare no synthetic rock detail")
    return errors


def check_swatch_sources(manifest: dict, root: Path) -> list[str]:
    errors: list[str] = []
    crop_manifest_path = root / SOURCE_TEXTURES / "crop_manifest.json"
    if not crop_manifest_path.is_file():
        return ["courtyard crop manifest is missing"]
    crop_manifest = load_json(crop_manifest_path)
    crops = {crop["name"]: crop for crop in crop_manifest.get("crops") or []}
    for record in manifest.get("sources") or []:
        name = record.get("name")
        path = root / str(record.get("path"))
        if not path.is_file():
            errors.append(f"source swatch is missing: {name}")
            continue
        if sha256(path) != record.get("sha256"):
            errors.append(f"source swatch hash drifted: {name}")
        if name in crops and crops[name]["sha256"] != record.get("sha256"):
            errors.append(
                f"source swatch disagrees with the courtyard crop manifest: {name}"
            )
    if len(manifest.get("sources") or []) != 3:
        errors.append("swatch manifest does not record all three source crops")
    return errors


def check_mesh_metrics(metrics: dict, spec: dict) -> list[str]:
    errors: list[str] = []
    loft = spec.get("loft") or {}
    uv = loft.get("uv") or {}
    strata = loft.get("strata") or {}
    room_meta = metrics.get("room_meta") or {}
    collision = metrics.get("collision") or {}
    triangles = int(metrics.get("triangle_count", 0))
    if triangles != int(loft.get("triangle_count", -1)):
        errors.append("mesh receipt triangle count disagrees with the spec")
    if triangles != EXPECTED_TRIANGLES:
        errors.append("mesh receipt triangle count is not the deterministic 2882")
    if triangles <= 0 or triangles > MAX_TRIANGLES:
        errors.append("mesh receipt triangle count is outside the PSX budget")
    if metrics.get("mesh_class") != "ArrayMesh":
        errors.append("the loft is not a single ArrayMesh")
    if int(metrics.get("surface_count", 0)) != 4:
        errors.append("the loft mesh does not have floor/lower/upper/cap surfaces")
    if metrics.get("vertex_hash_sha256") != metrics.get("mesh_vertex_hash_sha256"):
        errors.append("the independently recomputed vertex hash disagrees")
    if not metrics.get("vertex_hash_sha256"):
        errors.append("the mesh receipt has no vertex hash")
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
    if room_meta.get("uv_mode") != uv.get("mode"):
        errors.append("room metadata UV mode disagrees with the spec")
    if int(room_meta.get("uv_wall_variants", -1)) != int(uv.get("wall_variants", -2)):
        errors.append("room metadata wall variant count disagrees with the spec")
    if int(room_meta.get("uv_floor_variants", -1)) != int(uv.get("floor_variants", -2)):
        errors.append("room metadata floor variant count disagrees with the spec")
    if int(room_meta.get("subdivision_wall_vertices_per_side", 0)) != 11:
        errors.append("room metadata subdivision does not match the spec")
    if int(room_meta.get("subdivision_triangle_budget", 0)) != MAX_TRIANGLES:
        errors.append("room metadata budget does not match the spec")
    if "horizontal-layer" not in str(room_meta.get("strata_mode", "")):
        errors.append("room metadata strata mode is missing")
    if int(room_meta.get("strata_seed", 0)) != int(strata.get("seed", -1)):
        errors.append("room metadata strata seed disagrees with the spec")
    if (
        abs(
            float(room_meta.get("strata_applied_offset_bound_m", 0.0))
            - float(strata.get("applied_offset_bound_m", -1.0))
        )
        > 0.000001
    ):
        errors.append("room metadata strata bound disagrees with the spec")
    outward = float(room_meta.get("mesh_strata_max_outward_m", 0.0))
    inward = float(room_meta.get("mesh_strata_max_inward_m", 0.0))
    bound = float(strata.get("applied_offset_bound_m", 0.0)) + 0.0005
    if outward > bound or inward > bound:
        errors.append("a measured strata offset exceeds the declared bound")
    if outward < 0.02 or inward < 0.02:
        errors.append("the mesh has no measurable two-sided strata relief")
    if float(room_meta.get("mesh_strata_rms_offset_m", 0.0)) <= 0.005:
        errors.append("the mesh strata relief is nearly flat")
    if int(room_meta.get("mesh_strata_displaced_points", 0)) < 100:
        errors.append("too few wall vertices were displaced")
    if int(room_meta.get("vertex_ao_seed", 0)) != EXPECTED_AO_SEED:
        errors.append("room metadata AO seed drifted")
    if int(room_meta.get("vertex_ao_samples_per_vertex", 0)) != EXPECTED_AO_SAMPLES:
        errors.append("room metadata AO sample count drifted")
    if (
        int(room_meta.get("vertex_ao_sky_samples_per_vertex", 0))
        != EXPECTED_SKY_SAMPLES
    ):
        errors.append("room metadata sky sample count drifted")
    if "Monte Carlo" not in str(room_meta.get("vertex_ao_method", "")):
        errors.append("room metadata does not name the Monte Carlo bake")
    if float(room_meta.get("vertex_ao_ao_stddev", 0.0)) < MIN_AO_STDDEV:
        errors.append("room metadata AO has almost no variation")
    if float(room_meta.get("vertex_ao_warm_top_delta", 0.0)) < MIN_WARM_TOP_DELTA:
        errors.append("room metadata has no warm top-light falloff")
    if float(room_meta.get("vertex_ao_colour_min", 0.0)) < MIN_VERTEX_COLOUR:
        errors.append("room metadata vertex colour floor is too dark")
    if int(room_meta.get("mesh_vertex_colour_count", 0)) <= 0:
        errors.append("room metadata has no vertex colour count")
    collision_classes = collision.get("shape_class")
    if collision_classes != "ConcavePolygonShape3D":
        errors.append("collision is not a ConcavePolygonShape3D")
    if collision.get("triangle_count") != triangles:
        errors.append("collision triangles are not the visual triangles")
    if collision.get("face_count") != triangles * 3:
        errors.append("collision face count is not three vertices per triangle")
    if collision.get("backface_collision") is not True:
        errors.append("collision is not double-sided")
    surfaces = {
        surface.get("name"): surface for surface in metrics.get("surfaces") or []
    }
    if set(surfaces) != {"floor", "lower", "upper", "cap"}:
        errors.append("mesh receipt surface names are not floor/lower/upper/cap")
    for name, surface in surfaces.items():
        if surface.get("albedo_texture_present") is not True:
            errors.append(f"surface {name} has no swatch texture")
        if surface.get("texture_filter_nearest") is not True:
            errors.append(f"surface {name} is not nearest-filtered")
        if surface.get("vertex_colour_use_as_albedo") is not True:
            errors.append(f"surface {name} does not use vertex colour as albedo")
        if int(surface.get("shading_mode", -1)) != 0:
            errors.append(f"surface {name} is not unshaded")
        colour = surface.get("colour") or {}
        if int(colour.get("count", 0)) <= 0:
            errors.append(f"surface {name} has no vertex colours")
        if float(colour.get("min_channel", 0.0)) < MIN_VERTEX_COLOUR:
            errors.append(f"surface {name} has a vertex colour below the soft floor")
        if float(colour.get("max_channel", 99.0)) > MAX_VERTEX_COLOUR:
            errors.append(f"surface {name} has a vertex colour above the swatch range")
        if float(colour.get("min_luminance", 0.0)) < MIN_VERTEX_LUMINANCE:
            errors.append(f"surface {name} has a near-black vertex luminance")
        stats = surface.get("uv") or {}
        if (
            int(surface.get("uv_vertex_count", 0)) == 0
            or int(stats.get("count", 0)) == 0
        ):
            errors.append(f"surface {name} has no UVs")
        if name != "cap" and int(stats.get("distinct_u", 0)) < 40:
            errors.append(f"surface {name} has too few distinct u values")
        if (
            float(stats.get("min_u", 9.0)) < -0.001
            or float(stats.get("max_u", -1.0)) > 1.001
        ):
            errors.append(f"surface {name} u leaves the 0-1 run")
        if int(surface.get("albedo_texture_min_channel", 0)) <= 0:
            errors.append(f"surface {name} contains pure-black texels")
        if int(surface.get("triangle_count", 0)) != EXPECTED_SURFACE_TRIANGLES.get(
            name, -1
        ):
            errors.append(f"surface {name} triangle count drifted")
    waist_v = 1.5 / float(uv.get("wall_section_height_m", 4.8))
    floor_surface = surfaces.get("floor") or {}
    lower_surface = surfaces.get("lower") or {}
    upper_surface = surfaces.get("upper") or {}
    if float((floor_surface.get("uv") or {}).get("min_v", 9.0)) >= 0.2:
        errors.append("floor v does not reach the near floor edge")
    if float((floor_surface.get("uv") or {}).get("max_v", -1.0)) <= 0.8:
        errors.append("floor v does not reach the far floor edge")
    if abs(float((lower_surface.get("uv") or {}).get("max_v", 9.0)) - waist_v) > 0.0001:
        errors.append("lower wall v does not end exactly at the measured waist")
    if (
        abs(float((upper_surface.get("uv") or {}).get("min_v", -1.0)) - waist_v)
        > 0.0001
    ):
        errors.append("upper wall v does not start exactly at the measured waist")
    if float((upper_surface.get("uv") or {}).get("max_v", -1.0)) <= 0.85:
        errors.append("upper wall v does not reach the rim")
    if int(lower_surface.get("albedo_texture_width", 0)) != 2304:
        errors.append("lower wall does not use the nine-variant wall sheet")
    if int(upper_surface.get("albedo_texture_width", 0)) != 2304:
        errors.append("upper wall does not use the nine-variant wall sheet")
    if int(floor_surface.get("albedo_texture_width", 0)) != 2048:
        errors.append("floor does not use the eight-variant floor sheet")
    widths = metrics.get("width_probes") or {}
    if int(widths.get("probe_count", 0)) != 40:
        errors.append("width receipt does not cover 20 stations x 2 sides")
    if float(widths.get("max_deviation_fraction", 9.0)) > SCALE_BAND_FRACTION:
        errors.append("a measured width moved beyond the declared 13 % band")
    capsule = metrics.get("capsule_sweep") or {}
    if int(capsule.get("ring_count", 0)) != EXPECTED_CORRIDOR_RINGS:
        errors.append("capsule sweep does not cover every corridor ring")
    if int(capsule.get("blocked", 1)) != 0:
        errors.append("the player capsule is blocked somewhere on the corridor")
    return errors


def check_vertex_ao_block(spec: dict) -> list[str]:
    errors: list[str] = []
    loft = spec.get("loft") or {}
    block = loft.get("vertex_ao") or {}
    if not block:
        return ["the loft has no vertex_ao block"]
    if "ambient occlusion" not in str(block.get("mode", "")).lower():
        errors.append("vertex_ao mode does not name ambient occlusion")
    if block.get("bake_file") != "ao_bake.json":
        errors.append("vertex_ao does not name the ao_bake.json file")
    if "Monte Carlo" not in str(block.get("bake_method", "")):
        errors.append("vertex_ao does not name the Monte Carlo bake")
    if "Physically Based Rendering" not in str(block.get("reference", "")):
        errors.append("vertex_ao does not record the PBR reference")
    if int(block.get("seed", 0)) != EXPECTED_AO_SEED:
        errors.append("vertex_ao seed drifted")
    if int(block.get("ao_samples_per_vertex", 0)) != EXPECTED_AO_SAMPLES:
        errors.append("vertex_ao AO sample count drifted")
    if int(block.get("sky_samples_per_vertex", 0)) != EXPECTED_SKY_SAMPLES:
        errors.append("vertex_ao sky sample count drifted")
    if not 0.0 < float(block.get("occlusion_floor", 0.0)) < 0.5:
        errors.append("vertex_ao occlusion floor is outside the soft range")
    if float(block.get("ambient_floor", 0.0)) < 0.5:
        errors.append("vertex_ao ambient floor would read as black")
    if float(block.get("ambient_gain", 0.0)) <= 0.0:
        errors.append("vertex_ao has no ambient gain")
    if float(block.get("sun_gain", 0.0)) <= 0.0:
        errors.append("vertex_ao has no warm sun term")
    if float(block.get("warm_top", 0.0)) <= 0.0:
        errors.append("vertex_ao has no warm top falloff")
    if len(block.get("sun_direction_toward_light") or []) != 3:
        errors.append("vertex_ao sun direction is not a 3-vector")
    if int(loft.get("triangle_count", 0)) != EXPECTED_TRIANGLES:
        errors.append("vertex_ao changed the 2 882-triangle geometry")
    return errors


def check_bake(spec: dict, bake: dict, geometry: dict, root: Path) -> list[str]:
    errors: list[str] = []
    if not bake:
        return ["the vertex AO bake receipt is missing"]
    if not geometry:
        return ["the bake geometry receipt is missing"]
    loft = spec.get("loft") or {}
    block = loft.get("vertex_ao") or {}
    vertices = bake.get("vertices") or []
    count = int(bake.get("vertex_count", 0))
    expected_count = (
        int(loft.get("ring_count", 0)) * int(loft.get("ring_vertex_count", 0)) + 2
    )
    if bake.get("issue") != 381:
        errors.append("the bake receipt is not the #381 receipt")
    if count != expected_count:
        errors.append("the bake vertex count is not the ring grid plus two cap centres")
    if len(vertices) != count:
        errors.append("the bake vertex records disagree with the vertex count")
    if not vertices:
        errors.append("the bake has no vertex records")
        return errors
    if int(geometry.get("vertex_count", 0)) != count:
        errors.append("the bake geometry vertex count disagrees with the bake")
    if int(geometry.get("triangle_count", 0)) != EXPECTED_TRIANGLES:
        errors.append("the bake geometry is not the 2 882-triangle loft")
    if bake.get("geometry_sha256") != sha256(root / BAKE_GEOMETRY_PATH):
        errors.append("the bake geometry hash does not match the committed dump")
    if bake.get("geometry_spec_sha256") != sha256(root / SPEC_PATH):
        errors.append("the bake spec hash does not match the committed spec")
    if int(bake.get("seed", 0)) != int(block.get("seed", -1)):
        errors.append("the bake seed disagrees with the spec")
    if int(bake.get("ao_samples_per_vertex", 0)) != int(
        block.get("ao_samples_per_vertex", -1)
    ):
        errors.append("the bake AO sample count disagrees with the spec")
    if int(bake.get("sky_samples_per_vertex", 0)) != int(
        block.get("sky_samples_per_vertex", -1)
    ):
        errors.append("the bake sky sample count disagrees with the spec")
    if int(bake.get("sun_samples_per_vertex", 0)) != EXPECTED_SUN_SAMPLES:
        errors.append("the bake sun sample count drifted")
    if "Monte Carlo" not in str(bake.get("method", "")):
        errors.append("the bake does not record the Monte Carlo method")
    geometry_vertices = geometry.get("vertices") or []
    if len(geometry_vertices) != count:
        errors.append("the bake geometry vertices disagree with the bake count")
    for index, record in enumerate(vertices):
        if int(record.get("id", -1)) != index:
            errors.append("the bake vertex ids are not dense")
            break
        colour = record.get("colour") or []
        if len(colour) != 3:
            errors.append("a bake vertex has no RGB colour")
            break
        if any(float(channel) < MIN_VERTEX_COLOUR for channel in colour):
            errors.append("a bake vertex colour is below the soft floor")
            break
        if any(float(channel) > MAX_VERTEX_COLOUR for channel in colour):
            errors.append("a bake vertex colour exceeds the swatch range")
            break
    errors.extend(check_bake_colour_formula(spec, bake, geometry))
    stats = bake.get("stats") or {}
    if not stats:
        errors.append("the bake has no statistics block")
        return errors
    if float(stats.get("ao_min", 1.0)) >= 0.10:
        errors.append("the bake has no strongly occluded vertices")
    if float(stats.get("ao_max", 0.0)) <= 0.90:
        errors.append("the bake has no open-sky vertices")
    if float(stats.get("ao_stddev", 0.0)) < MIN_AO_STDDEV:
        errors.append("the bake AO has almost no spatial variation")
    if float(stats.get("colour_min", 0.0)) < MIN_VERTEX_COLOUR:
        errors.append("the bake colour floor is not soft")
    if float(stats.get("colour_max", 99.0)) > MAX_VERTEX_COLOUR:
        errors.append("the bake colour maximum exceeds the swatch range")
    if float(stats.get("luminance_min", 0.0)) < MIN_VERTEX_LUMINANCE:
        errors.append("the bake has a near-black luminance")
    if float(stats.get("warm_top_delta", 0.0)) < MIN_WARM_TOP_DELTA:
        errors.append("the bake has no warm top-light falloff")
    recomputed = recompute_stats(vertices)
    for key in (
        "ao_min",
        "ao_max",
        "ao_mean",
        "ao_stddev",
        "colour_min",
        "colour_max",
        "colour_mean",
        "luminance_min",
        "warm_top_delta",
    ):
        if abs(float(stats.get(key, 0.0)) - float(recomputed[key])) > 0.0001:
            errors.append(f"bake statistic {key} does not match the vertex records")
    return errors


def recompute_stats(vertices: list[dict]) -> dict:
    ao = [float(record["ao"]) for record in vertices]
    colours = [[float(channel) for channel in record["colour"]] for record in vertices]
    luminances = [
        0.2126 * colour[0] + 0.7152 * colour[1] + 0.0722 * colour[2]
        for colour in colours
    ]
    channels = [channel for colour in colours for channel in colour]
    mean = sum(ao) / len(ao)
    variance = sum((value - mean) ** 2 for value in ao) / len(ao)
    warm = [colour[0] - colour[2] for colour in colours]
    order = sorted(
        range(len(vertices)), key=lambda index: float(vertices[index]["topness"])
    )
    low_count = max(1, len(order) // 10)
    low = order[:low_count]
    high = order[-low_count:]
    return {
        "ao_min": min(ao),
        "ao_max": max(ao),
        "ao_mean": mean,
        "ao_stddev": math.sqrt(variance),
        "colour_min": min(channels),
        "colour_max": max(channels),
        "colour_mean": sum(channels) / len(channels),
        "luminance_min": min(luminances),
        "warm_top_delta": sum(warm[index] for index in high) / len(high)
        - sum(warm[index] for index in low) / len(low),
    }


def check_bake_colour_formula(spec: dict, bake: dict, geometry: dict) -> list[str]:
    errors: list[str] = []
    block = (spec.get("loft") or {}).get("vertex_ao") or {}
    geometry_vertices = {
        int(vertex["id"]): vertex for vertex in geometry.get("vertices") or []
    }
    sun = [
        float(value) for value in block.get("sun_direction_toward_light") or [0, 1, 0]
    ]
    sun_length = math.sqrt(sum(value * value for value in sun))
    if sun_length == 0.0:
        return ["the bake sun direction is zero"]
    sun = [value / sun_length for value in sun]
    sun_colour = [float(value) for value in block.get("sun_colour") or [1, 1, 1]]
    ambient_floor = float(block.get("ambient_floor", 0.0))
    ambient_gain = float(block.get("ambient_gain", 0.0))
    sun_gain = float(block.get("sun_gain", 0.0))
    exponent = float(block.get("sun_exponent", 1.0))
    warm_base = float(block.get("warm_base", 0.0))
    warm_top = float(block.get("warm_top", 0.0))
    for record in bake.get("vertices") or []:
        vertex = geometry_vertices.get(int(record["id"]))
        if vertex is None:
            errors.append("a bake vertex has no matching geometry vertex")
            break
        normal = [float(value) for value in vertex["normal"]]
        facing = max(sum(normal[axis] * sun[axis] for axis in range(3)), 0.0)
        sun_term = [
            sun_gain * (facing * float(record["sun"])) ** exponent * sun_colour[axis]
            for axis in range(3)
        ]
        topness = float(record["topness"])
        warm = warm_base + warm_top * topness
        tint = [1.0 + 0.55 * warm, 1.0 + 0.10 * warm, 1.0 - 0.75 * warm]
        light = (
            0.60 * float(record["ao"]) + 0.25 * float(record["sky"]) + 0.15 * topness
        )
        gain = ambient_floor + ambient_gain * light
        predicted = [gain * tint[axis] + sun_term[axis] for axis in range(3)]
        for axis in range(3):
            if abs(predicted[axis] - float(record["colour"][axis])) > 0.0002:
                errors.append(
                    "a baked vertex colour does not match the documented formula"
                )
                return errors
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
    candidate = ledger.get("candidate") or {}
    for suffix in (
        "/room.gd",
        "/loft_mesh.gd",
        "/geometry_spec.json",
        "/test_room.gd",
        "/textures/wall_section_sheet.png",
    ):
        if not any(name.endswith(suffix) for name in candidate):
            errors.append(f"ledger does not pin the candidate {suffix}")
    return errors


def check_frozen(catalog_text: str, candidate_files: set[str]) -> list[str]:
    errors: list[str] = []
    for token in ("slot-canyon-vertex-ao", "slot_canyon_vertex_ao"):
        if token in catalog_text:
            errors.append("frozen catalog mentions the vertex-AO canyon candidate")
    for relative in candidate_files:
        for forbidden in FORBIDDEN_NAMES:
            if Path(relative).name == forbidden:
                errors.append(
                    f"candidate contains a forbidden decision file: {relative}"
                )
        if Path(relative).name.startswith("adaptation_") and Path(
            relative
        ).name.endswith("_accepted.json"):
            errors.append(f"candidate contains an accepted adaptation: {relative}")
    return errors


def poses(entries: list[dict]) -> list[tuple]:
    return [
        (entry.get("id"), entry.get("position"), entry.get("target"))
        for entry in entries
    ]


def check_manifest_pair(before: dict, after: dict) -> list[str]:
    errors: list[str] = []
    if before.get("camera") != after.get("camera"):
        errors.append("before/after manifests disagree on the camera")
    if poses(before.get("views") or []) != poses(after.get("views") or []):
        errors.append("before/after manifests disagree on the matched views")
    if poses(before.get("walk_path") or []) != poses(after.get("walk_path") or []):
        errors.append("before/after manifests disagree on the walk poses")
    if before.get("geometry_spec_sha256") != after.get("geometry_spec_sha256"):
        errors.append("before/after manifests disagree on the geometry spec hash")
    camera = after.get("camera") or {}
    if abs(float(camera.get("eye_height_m", 0.0)) - 1.10) > 0.0001:
        errors.append("capture camera does not record the 1.10 m eye height")
    if abs(float(camera.get("fov_degrees", 0.0)) - 75.0) > 0.0001:
        errors.append("capture camera fov is not the pinned 75 degrees")
    if after.get("registration_accepted") or after.get("scale_calibrated"):
        errors.append("after capture manifest claims registration or calibration")
    if len(after.get("views") or []) < 4:
        errors.append("fewer than four matched views were captured")
    if len(after.get("walk_path") or []) < 3:
        errors.append("fewer than three matched walk steps were captured")
    if not str(after.get("scene", "")).endswith("slot-canyon-vertex-ao-v1/room.tscn"):
        errors.append("after manifest does not name the vertex-AO scene")
    if not str(before.get("scene", "")).endswith("slot-canyon-displace-v1/room.tscn"):
        errors.append("before manifest does not name the #380 displaced scene")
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


def check_captures(before: dict, after: dict, root: Path) -> list[str]:
    errors: list[str] = []
    for manifest, directory in ((before, root / BEFORE_DIR), (after, root / AFTER_DIR)):
        for view in (manifest.get("views") or []) + (manifest.get("walk_path") or []):
            size = png_size(directory / f"{view['id']}.png")
            if size is None:
                errors.append(f"capture PNG is missing: {view['id']}")
            elif size != EXPECTED_CAPTURE_SIZE:
                errors.append(f"capture PNG is not 1152x648: {view['id']}")
    return errors


def check_comparison(receipt: dict, root: Path) -> list[str]:
    errors: list[str] = []
    if receipt.get("issue") != 381:
        errors.append("capture comparison is not the #381 receipt")
    match = receipt.get("pose_match") or {}
    if match.get("matched") is not True:
        errors.append("capture comparison did not match the before/after poses")
    summary = receipt.get("summary") or {}
    if int(summary.get("pose_count", 0)) != 9:
        errors.append("capture comparison does not cover nine poses")
    if float(summary.get("mean_absolute_difference") or 0.0) <= 0.5:
        errors.append("before/after captures are barely different")
    if int(summary.get("near_black_pixels_reference_377") or 0) <= int(
        summary.get("near_black_pixels_after") or 0
    ):
        errors.append("the vertex bake did not reduce near-black pixels versus #377")
    if summary.get("detail_energy_ratio") is None:
        errors.append("capture comparison has no detail-energy ratio")
    for row in receipt.get("poses") or []:
        if not (row.get("difference") or {}).get("available"):
            errors.append(f"pose {row.get('id')} has no image difference")
        if (row.get("detail_energy") or {}).get("before") is None:
            errors.append(f"pose {row.get('id')} has no detail energy")
        for side in ("before", "after"):
            path = root / str(row.get(side, ""))
            expected = row.get(f"{side}_sha256")
            if expected is None or not path.is_file() or sha256(path) != expected:
                errors.append(
                    f"pose {row.get('id')} {side} capture hash is missing or drifted"
                )
    return errors


def check_render_receipt(receipt: dict) -> list[str]:
    errors: list[str] = []
    if receipt.get("issue") != 381:
        errors.append("render receipt is not the #381 receipt")
    if (receipt.get("guard") or {}).get("status") != "blocked":
        errors.append("render receipt does not record the shared guard block")
    if receipt.get("unguarded_fallback") is not True:
        errors.append("render receipt does not declare the unguarded fallback")
    runs = receipt.get("runs") or []
    if len(runs) != 2:
        errors.append("render receipt does not hold the before/after runs")
    labels = {run.get("label") for run in runs}
    if labels != {"before_displace_380", "after_vertex_ao_381"}:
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
    previous = load_json(root / PREVIOUS_SPEC_PATH)
    measured_spec = load_json(root / MEASURED_SPEC_PATH)
    manifest = load_json(root / SWATCH_MANIFEST_PATH)
    ledger = load_json(root / LEDGER_PATH)
    bake = load_json(root / BAKE_PATH) if (root / BAKE_PATH).is_file() else {}
    bake_geometry = (
        load_json(root / BAKE_GEOMETRY_PATH)
        if (root / BAKE_GEOMETRY_PATH).is_file()
        else {}
    )
    errors.extend(check_spec(spec, previous, measured_spec, manifest))
    errors.extend(check_bake(spec, bake, bake_geometry, root))
    uv = (spec.get("loft") or {}).get("uv") or {}
    if uv.get("swatch_manifest_sha256") != sha256(root / SWATCH_MANIFEST_PATH):
        errors.append("spec swatch manifest hash does not match the committed manifest")
    derived = spec.get("derived_from") or {}
    if derived.get("previous_spec_sha256") != sha256(root / PREVIOUS_SPEC_PATH):
        errors.append("spec previous-spec hash does not match the committed #380 spec")
    if derived.get("measured_spec_sha256") != sha256(root / MEASURED_SPEC_PATH):
        errors.append("spec measured-spec hash does not match the #377 spec")
    errors.extend(check_swatch_sources(manifest, root))
    if (root / MESH_METRICS_PATH).is_file():
        metrics = load_json(root / MESH_METRICS_PATH)
        errors.extend(check_mesh_metrics(metrics, spec))
    else:
        metrics = {}
        errors.append("mesh metrics receipt is missing")
    errors.extend(check_ledger(ledger, root))
    catalog_text = (root / CATALOG).read_text(encoding="utf-8")
    errors.extend(check_frozen(catalog_text, set(ledger.get("candidate") or {})))
    before_path = root / BEFORE_MANIFEST
    after_path = root / AFTER_MANIFEST
    if before_path.is_file() and after_path.is_file():
        before = load_json(before_path)
        after = load_json(after_path)
        errors.extend(check_manifest_pair(before, after))
        errors.extend(check_captures(before, after, root))
        evidence["captures_present"] = True
    else:
        evidence["captures_present"] = False
        if require_captures:
            errors.append("before/after capture manifests are missing")
    if (root / COMPARISON_PATH).is_file():
        comparison = load_json(root / COMPARISON_PATH)
        errors.extend(check_comparison(comparison, root))
    else:
        comparison = {}
        errors.append("capture comparison receipt is missing")
    if (root / RENDER_RECEIPT).is_file():
        errors.extend(check_render_receipt(load_json(root / RENDER_RECEIPT)))
    else:
        errors.append("render receipt is missing")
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
    evidence["strata_max_outward_m"] = (metrics.get("room_meta") or {}).get(
        "mesh_strata_max_outward_m"
    )
    evidence["width_max_deviation_fraction"] = (metrics.get("width_probes") or {}).get(
        "max_deviation_fraction"
    )
    evidence["capsule_blocked"] = (metrics.get("capsule_sweep") or {}).get("blocked")
    evidence["ao_stddev"] = (bake.get("stats") or {}).get("ao_stddev")
    evidence["warm_top_delta"] = (bake.get("stats") or {}).get("warm_top_delta")
    evidence["colour_min"] = (bake.get("stats") or {}).get("colour_min")
    evidence["near_black_reference_377"] = (comparison.get("summary") or {}).get(
        "near_black_pixels_reference_377"
    )
    evidence["near_black_after"] = (comparison.get("summary") or {}).get(
        "near_black_pixels_after"
    )
    evidence["mean_absolute_difference"] = (comparison.get("summary") or {}).get(
        "mean_absolute_difference"
    )
    evidence["detail_energy_ratio"] = (comparison.get("summary") or {}).get(
        "detail_energy_ratio"
    )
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
        "PASS issue-381 canyon vertex AO: "
        f"rings={evidence['ring_count']} "
        f"ring_vertices={evidence['ring_vertices']} "
        f"triangles={evidence['triangle_count']} "
        f"wall_dihedral={evidence['max_wall_dihedral_degrees']:.2f} deg "
        f"longitudinal_dihedral={evidence['max_longitudinal_dihedral_degrees']:.2f} deg "
        f"ao_stddev={evidence['ao_stddev']:.4f} "
        f"warm_top_delta={evidence['warm_top_delta']:.4f} "
        f"colour_min={evidence['colour_min']:.4f} "
        f"near_black_377={evidence['near_black_reference_377']} "
        f"near_black_381={evidence['near_black_after']} "
        f"width_deviation={evidence['width_max_deviation_fraction']:.4f} "
        f"capsule_blocked={evidence['capsule_blocked']} "
        f"mean_MAD={evidence['mean_absolute_difference']} "
        f"detail_ratio={evidence['detail_energy_ratio']} "
        f"captures_present={evidence['captures_present']} "
        "frozen files unchanged, no catalog entry, matched before/after poses"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
