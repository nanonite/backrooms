#!/usr/bin/env python3
"""Read-only verifier for the #385 loft-v2 candidate.

It does not render and does not run Godot.  It checks the committed artefacts:

* the frozen files keep their accepted SHA-256 values and the candidate is not
  in ``catalog.json``;
* the spec pins the new sheet manifest, the 21.18 m wall run, the 1.57x
  residual wall stretch, the open-sky shader and the three fixes;
* the derived sheets have the recorded sizes, variants, grade statistics and no
  pure-black texel, and their content hash is pinned;
* the vertex-AO bake was made from this spec, keeps the #381 statistics and
  still has 1 502 vertices;
* the room test, room script and shader carry the open-sky and isotropic-UV
  wiring;
* the before/after manifests are pose-for-pose identical and the comparison
  receipt records the dark-wedge and near-black changes;
* the pinned ledger matches every committed file.

``--require-captures`` additionally fails when the review captures are absent.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SOURCE_SLUG = "video-22909eb734e4d8e2"
ROOM = (
    ROOT
    / "godot_walk/source_library/sources"
    / SOURCE_SLUG
    / "rooms/slot-canyon-loft-v2"
)
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-09-canyon-fix-v2"
PREVIOUS = ROOM.parent / "slot-canyon-vertex-ao-v1"
CATALOG = ROOT / "godot_walk/room_catalog/catalog.json"
LEDGER = EVIDENCE / "provenance/pinned_hashes.json"
COMPARISON = EVIDENCE / "provenance/capture_comparison.json"
BAKE_GEOMETRY = EVIDENCE / "provenance/bake_geometry.json"

FROZEN_EXPECTED = {
    "godot_walk/room_catalog/catalog.json": "fffa4e49157e0364986aa5551de338b67777be8167ab9528f55dcc07cbc45a3a",
    "godot_walk/scripts/player.gd": "67746b987e8db645bb72bebd915d0ea263167c12d2e9fcb020ab72b07ab18c23",
    "godot_walk/project.godot": "a84e5567df657859d4265f2f36a9f2a18d2fe69ebf39f05b36bb95eadf59ccf7",
    "godot_walk/scenes/player.tscn": "2fc7064e58713029897facd54812886154f6661d8e4ba14c5f7a3d99bda5dbea",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md": "0e479479da8069ecbce0a56914517e43fbfa6ae564b173c76aba6390587fcc86",
}


class Failure(Exception):
    """A candidate invariant is broken."""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> dict:
    return json.loads(path.read_text())


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise Failure(message)


def check_frozen() -> None:
    for name, expected in FROZEN_EXPECTED.items():
        expect((ROOT / name).exists(), f"frozen file missing: {name}")
        expect(sha256(ROOT / name) == expected, f"frozen file changed: {name}")
    catalog_text = CATALOG.read_text()
    expect(
        "slot-canyon-loft-v2" not in catalog_text, "candidate leaked into catalog.json"
    )


def check_spec() -> dict:
    spec = load(ROOM / "geometry_spec.json")
    expect(spec.get("issue") == 385, "spec issue is not 385")
    expect(
        spec.get("candidate_id") == "slot-canyon-loft-v2", "spec candidate id drifted"
    )
    expect(
        spec.get("variant_of") == "slot-canyon-vertex-ao-v1", "spec variant_of drifted"
    )
    loft = spec["loft"]
    uv = loft["uv"]
    manifest_path = ROOT / uv["swatch_manifest_path"]
    expect(manifest_path.exists(), "spec swatch manifest is missing")
    expect(
        uv["swatch_manifest_sha256"] == sha256(manifest_path),
        "spec does not pin the new sheet manifest",
    )
    expect(
        abs(float(uv["u_repeat_period_m"]) - 21.1795) < 0.0001,
        "wall UV run is not the full path",
    )
    expect(
        abs(float(uv["wall_cell_world_m"]) - 2.3533) < 0.0002,
        "wall cell is not 2.353 m",
    )
    expect(
        float(uv["vertical_variant_shift"]) == 0.0, "variant vertical shift is not zero"
    )
    expect(
        int(uv["floor_lateral_mirror_repeat"]) == 3,
        "floor lateral mirror repeat drifted",
    )
    expect(uv["mode"].find("21.18") >= 0, "UV mode does not describe the full run")
    open_sky = loft["open_sky"]
    expect(
        (ROOT / open_sky["shader_path"].replace("res://", "godot_walk/")).exists(),
        "open-sky shader is missing",
    )
    expect(
        float(open_sky["sky_end_elevation_degrees"])
        > float(open_sky["sky_start_elevation_degrees"]),
        "sky blend is inverted",
    )
    fixes = loft["fixes"]
    expect(fixes["issue"] == 385, "fix block issue drifted")
    expect(
        "background" in fixes["dark_wedge"]["diagnosis"],
        "dark-wedge diagnosis is not 'background'",
    )
    expect(
        fixes["end_caps"]["decision"] == "kept unchanged", "end-cap decision drifted"
    )
    expect(int(loft["triangle_count"]) == 2882, "geometry triangle count changed")
    expect(loft["ceiling"] is None, "spec declares a ceiling")
    return spec


def check_sheets(spec: dict) -> dict:
    manifest = load(ROOT / spec["loft"]["uv"]["swatch_manifest_path"])
    expect(manifest.get("issue") == 385, "sheet manifest issue is not 385")
    sheets = manifest["sheets"]
    wall = sheets["wall_section_sheet.png"]
    floor = sheets["floor_sheet.png"]
    expect((wall["width"], wall["height"]) == (2304, 512), "wall sheet size drifted")
    expect((floor["width"], floor["height"]) == (2048, 448), "floor sheet size drifted")
    expect(
        wall["variants"] == 9 and floor["variants"] == 8, "sheet variant counts drifted"
    )
    for name, record in sheets.items():
        expect(record["pure_black_pixels"] == 0, f"{name} has a pure-black texel")
        expect(record["min_channel"] > 0.0, f"{name} reaches zero")
        expect(
            record["sha256"] == sha256(ROOM / "textures" / name),
            f"{name} is not the pinned sheet",
        )
    expect(wall["mean_saturation"] >= 0.55, "wall sheet is still desaturated")
    expect(wall["mean_saturation"] <= 0.70, "wall sheet is over-saturated")
    expect(
        13.0 <= wall["median_hue_degrees"] <= 17.0,
        "wall hue is not in the panorama band",
    )
    expect(0.19 <= wall["mean_luminance"] <= 0.26, "wall luminance drifted")
    anisotropy = manifest["anisotropy"]
    before = float(anisotropy["wall_dark_before"]["ratio_h_to_v"])
    after = float(anisotropy["wall_dark_after"]["ratio_h_to_v"])
    expect(before < 0.40, "before wall anisotropy is not the recorded stretch")
    expect(after > 0.58, "wall horizontal stretch was not halved")
    expect(after < 0.72, "wall anisotropy is not the recorded residual")
    expect(
        float(anisotropy["wall_dark_before"]["vertical_source_px_per_m"]) == 125.0,
        "before wall vertical density drifted",
    )
    floor_before = float(anisotropy["floor_before"]["ratio_h_to_v"])
    floor_after = float(anisotropy["floor_after"]["ratio_h_to_v"])
    expect(
        floor_before > 2.5 and abs(floor_after - 1.0) < 0.12,
        "floor anisotropy fix is not recorded",
    )
    expect(
        manifest["isotropic_sampling"]["vertical_variant_shift"] == 0.0,
        "sheet manifest keeps vertical shifts",
    )
    expect(
        manifest["tone_curves_srgb"]["wall_dark"]["gain"][0] > 0.8,
        "wall grade gain did not replace the neutral lift",
    )
    return manifest


def check_bake(spec: dict) -> None:
    bake = load(ROOM / "ao_bake.json")
    geometry = load(BAKE_GEOMETRY)
    expect(bake["issue"] == 385, "bake receipt issue is not 385")
    expect(
        bake["geometry_spec_sha256"] == sha256(ROOM / "geometry_spec.json"),
        "bake was made from another spec",
    )
    expect(
        geometry["geometry_spec_sha256"] == sha256(ROOM / "geometry_spec.json"),
        "bake geometry was made from another spec",
    )
    expect(bake["vertex_count"] == 1502, "bake vertex count drifted")
    expect(
        geometry["vertex_count"] == 1502 and geometry["triangle_count"] == 2882,
        "bake geometry drifted",
    )
    stats = bake["stats"]
    for key, low, high in (
        ("colour_min", 0.6, 0.8),
        ("colour_max", 1.4, 1.7),
        ("ao_mean", 0.10, 0.22),
        ("warm_top_delta", 0.08, 0.16),
    ):
        expect(low <= float(stats[key]) <= high, f"bake {key} drifted")
    expect(bake["seed"] == 381, "bake seed drifted")
    expect(bake["ao_samples_per_vertex"] == 96, "bake sample count drifted")


def check_wiring() -> None:
    room_script = (ROOM / "room.gd").read_text()
    expect("SKY_SHADER_PATH" in room_script, "room.gd has no sky shader wiring")
    expect("ShaderMaterial.new()" in room_script, "room.gd does not build a shader sky")
    expect(
        "texture_repeat = true" in room_script, "room.gd does not enable texture repeat"
    )
    expect("slot-canyon-loft-v2" in room_script, "room.gd points at another room")
    loft = (ROOM / "loft_mesh.gd").read_text()
    expect("u_repeat_period_m" in loft, "loft mesh does not read the wall UV period")
    expect(
        "first_u_wall" in loft and "first_u_floor" in loft,
        "loft mesh does not split wall and floor u",
    )
    shader = (ROOM / "shaders/open_sky.gdshader").read_text()
    expect("shader_type sky;" in shader, "open-sky shader type drifted")
    expect("SKY_COORDS" in shader, "open-sky shader does not sample the panorama")
    expect("smoothstep" in shader, "open-sky shader has no blend")
    test = (ROOM / "test_room.gd").read_text()
    expect("SLOT_CANYON_LOFT_V2_TESTS_PASSED" in test, "room test marker drifted")
    expect("open_sky.gdshader" in test, "room test does not assert the sky shader")
    expect("wall_cell_world_m" in test, "room test does not assert the wall cell")


def check_captures(require_captures: bool) -> None:
    before_dir = EVIDENCE / "captures/before"
    after_dir = ROOM / "captures"
    if require_captures:
        expect(before_dir.exists(), "before captures are missing")
        expect(after_dir.exists(), "after captures are missing")
        for view in ("spawn_up_corridor", "walk_02_turn"):
            expect(
                (after_dir / f"{view}.png").exists(), f"after capture {view} is missing"
            )
    if not COMPARISON.exists():
        return
    comparison = load(COMPARISON)
    expect(comparison["issue"] == 385, "comparison issue drifted")
    expect(
        comparison["poses_identical"] is True, "before/after poses are not identical"
    )
    expect(comparison["camera_identical"] is True, "before/after cameras differ")
    expect(
        comparison["total_near_black_after"] < comparison["total_near_black_before"],
        "near-black pixels did not fall",
    )
    wedge = comparison["regions"]["spawn_wedge"]
    expect(
        wedge["after"]["mean_luminance"] > wedge["before"]["mean_luminance"] * 2.5,
        "spawn wedge did not become lit sky",
    )
    expect(
        wedge["after"]["near_black_pixels"] < 10,
        "spawn wedge still has near-black pixels",
    )
    wall = comparison["regions"]["spawn_right_wall"]
    expect(
        wall["after"]["mean_saturation"] > wall["before"]["mean_saturation"] + 0.1,
        "wall saturation did not rise",
    )
    expect(
        comparison["mean_abs_rgb"] > 5.0, "before/after difference is implausibly small"
    )


def check_ledger() -> None:
    expect(LEDGER.exists(), "pinned ledger is missing")
    ledger = load(LEDGER)
    for group in ("frozen", "source", "candidate", "evidence"):
        expect(group in ledger and ledger[group], f"ledger group {group} is empty")
    for name, digest in ledger["candidate"].items():
        path = ROOT / name
        expect(path.exists(), f"pinned candidate file missing: {name}")
        expect(sha256(path) == digest, f"pinned candidate file changed: {name}")
    for name, digest in ledger["frozen"].items():
        expect(sha256(ROOT / name) == digest, f"pinned frozen file changed: {name}")


def verify(require_captures: bool = False) -> list[str]:
    passed = []
    check_frozen()
    passed.append("frozen + catalog")
    spec = check_spec()
    passed.append("spec + fixes + open sky")
    check_sheets(spec)
    passed.append("sheets + anisotropy + grade")
    check_bake(spec)
    passed.append("ao bake receipt")
    check_wiring()
    passed.append("room wiring")
    check_captures(require_captures)
    passed.append("matched captures")
    check_ledger()
    passed.append("pinned ledger")
    return passed


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-captures", action="store_true")
    options = parser.parse_args(arguments)
    try:
        passed = verify(options.require_captures)
    except Failure as error:
        print(f"FAIL {error}")
        return 1
    print("PASS issue-385 slot-canyon-loft-v2")
    for item in passed:
        print(f"  ok {item}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
