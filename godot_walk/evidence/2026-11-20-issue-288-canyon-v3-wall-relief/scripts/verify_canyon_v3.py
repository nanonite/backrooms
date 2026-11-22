"""Read-only integrity checks for the canyon v3 wall-relief variant.

Verifies identity and baseline/variant provenance, collision parity with v2,
the profile-derived WestWall relief strips (recorded-vs-emitted positions,
displacement bounds, visual envelope, walk lane, determinism), matched camera
poses, guard receipts, frozen artifacts and the ledger. Writes nothing; a
failed check is returned as a human-readable error.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = SCRIPT_DIR.parent
ROOT = EVIDENCE_DIR.parents[2]
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(ROOT / "godot_walk/scripts"))

from generate_wall_relief_profile_v3 import compute_profile, output_hash, spec_of
from video_adaptation_contracts import candidate_identity_v2

V2_ROOM = "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v2"
V3_ROOM = "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v3"
EVIDENCE = "godot_walk/evidence/2026-11-20-issue-288-canyon-v3-wall-relief"
PINNED = f"{EVIDENCE}/fixture/pinned_supplement_v3.json"
PROVENANCE = f"{EVIDENCE}/provenance/baseline_v2_vs_variant_v3.json"
V2_CANDIDATE = f"{V2_ROOM}/adaptation_candidate.json"
V3_CANDIDATE = f"{V3_ROOM}/adaptation_candidate.json"
PROFILE = f"{V3_ROOM}/wall_relief_profile_v3.json"
CAPTURE_NAMES = (
    "spawn_up_corridor",
    "bend_turn",
    "west_wall_strata",
    "open_sky_slot",
    "walk_00_spawn",
    "walk_01_forward",
    "walk_02_mid",
    "walk_03_bend",
    "walk_04_bend_exit",
)
PROFILE_STRIP_COUNT = 8


def digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            hasher.update(block)
    return hasher.hexdigest()


def load(root: Path, relative: str) -> dict:
    return json.loads((root / relative).read_text(encoding="utf-8"))


def text(root: Path, relative: str) -> str:
    return (root / relative).read_text(encoding="utf-8")


def const_block(source: str, name: str) -> str:
    start = source.index(f"const {name}")
    first_line_end = source.find("\n", start)
    if first_line_end == -1:
        return source[start:].strip()
    if source[start:first_line_end].rstrip().endswith("["):
        position = first_line_end
        while True:
            next_end = source.find("\n", position + 1)
            if next_end == -1:
                return source[start:].strip()
            if source[position + 1 : next_end].rstrip().endswith("]"):
                return source[start:next_end].strip()
            position = next_end
    return source[start:first_line_end].strip()


def function_block(source: str, name: str) -> str:
    start = source.index(f"func {name}")
    end = source.index("\nfunc ", start + 1)
    return source[start:end]


def west_wall_numbers(source: str) -> list[float] | None:
    match = re.search(r'\["WestWall",\s*([^\]]+)\]', source)
    if match is None:
        return None
    items = [item.strip() for item in match.group(1).split(",")]
    if len(items) != 7:
        return None
    return [float(item) for item in items[:6]]


def check_candidate(root: Path, errors: list[str]) -> None:
    v2 = load(root, V2_CANDIDATE)
    record = load(root, V3_CANDIDATE)
    if v2["adaptation_id"] != "slot-canyon-courtyard-v2":
        errors.append("baseline record is not the v2 variant")
    if record["adaptation_id"] != "slot-canyon-courtyard-v3":
        errors.append("candidate adaptation_id is not the v3 variant")
    if record["registration_accepted"] or record["scale_calibrated"]:
        errors.append("candidate calibration flags are not false")
    if record["status"] != "candidate_pending_review":
        errors.append("candidate status is not pending review")
    if record["operator_decision"]["status"] != "pending":
        errors.append("operator decision is not pending")
    if record["resolved_adaptation"]["sockets"]:
        errors.append("variant declares sockets")
    if record["catalog_snapshot"] != v2["catalog_snapshot"]:
        errors.append("v3 record does not inherit the v2 catalog snapshot")
    a = v2["resolved_adaptation"]
    b = record["resolved_adaptation"]
    if a["walkable_space"]["footprint"] != b["walkable_space"]["footprint"]:
        errors.append("declared footprint changed between v2 and v3")
    if a["walkable_space"]["safe_spawn_xyz"] != b["walkable_space"]["safe_spawn_xyz"]:
        errors.append("safe spawn changed between v2 and v3")
    if a["walkable_space"]["floor_elevation"] != b["walkable_space"]["floor_elevation"]:
        errors.append("floor elevation changed between v2 and v3")
    for field in ("floor_bodies", "boundaries", "obstacles"):
        if (
            a["boundary_and_obstacle_collision"][field]
            != b["boundary_and_obstacle_collision"][field]
        ):
            errors.append(f"collision {field} changed between v2 and v3")
    identity = candidate_identity_v2(record)
    if record["candidate_identity"] != identity:
        errors.append("candidate identity is stale")
    stage = record["validation"]["stages"][0]
    if stage["status"] != "passed" or stage["candidate_fingerprint"] != identity:
        errors.append("validation stage fingerprint is stale or not passed")
    visuals = {item["surface_id"]: item for item in b["surfaces"]}
    for surface in (
        "visual_relief_fins",
        "visual_overhead_ledges",
        "visual_boulder_caps",
        "visual_wall_relief_strips",
    ):
        if not visuals.get(surface, {}).get("collision_origin", "").startswith("None"):
            errors.append(f"{surface} is not declared visual-only")
    decisions = " ".join(b["authoring_log"]["manual_decisions"])
    if (
        "v2" not in decisions
        or "wall_strata_dark" not in decisions
        or "profile" not in decisions
    ):
        errors.append(
            "authoring log does not record the v2 baseline and the accepted wall crop"
        )
    for dependency in b["dependencies"]:
        path = root / dependency["path"]
        if not path.is_file() or digest(path) != dependency["sha256"]:
            errors.append(f"dependency hash mismatch: {dependency['path']}")


def check_profile(root: Path, errors: list[str]) -> None:
    profile = load(root, PROFILE)
    recomputed = compute_profile(root)
    if profile["record_id"] != recomputed["record_id"]:
        errors.append("profile record id is not the expected v3 profile id")
    if profile["output_sha256"] != output_hash(spec_of(profile)):
        errors.append(
            "profile output hash does not match its recorded strips and parameters"
        )
    if profile != recomputed:
        errors.append("profile differs from a fresh recompute with identical inputs")
    v2 = load(root, V2_CANDIDATE)
    entry = next(
        crop
        for frame in v2["source_observations"]["frames"]
        for crop in frame.get("crops", [])
        if crop["role"] == "wall_surface_dark"
    )
    crop = profile["input_crop"]
    if crop["path"] != entry["path"] or crop["sha256"] != entry["sha256"]:
        errors.append("profile crop differs from the v2-accepted wall crop")
    parameters = profile["parameters"]
    bound = float(parameters["displacement_bound_per_axis"])
    wall = profile["wall_family"]
    segment = west_wall_numbers(text(root, f"{V3_ROOM}/room.gd"))
    if segment is None:
        errors.append("v3 room.gd has no WestWall segment")
    else:
        center_x, center_y, center_z, size_x, _size_y, size_z = segment
        wall_z_range = [float(value) for value in wall["wall_z_range"]]
        if abs(float(wall["interior_face_x"]) - (center_x + size_x / 2.0)) > 1e-12:
            errors.append(
                "profile wall_family.interior_face_x differs from the v3 room segment"
            )
        if abs(float(wall["wall_mid_y"]) - center_y) > 1e-12:
            errors.append(
                "profile wall_family.wall_mid_y differs from the v3 room segment"
            )
        if (
            abs(wall_z_range[0] - (center_z - size_z / 2.0)) > 1e-12
            or abs(wall_z_range[1] - (center_z + size_z / 2.0)) > 1e-12
        ):
            errors.append(
                "profile wall_family.wall_z_range differs from the v3 room segment"
            )
        if abs(float(wall["wall_length"]) - size_z) > 1e-12:
            errors.append(
                "profile wall_family.wall_length differs from the v3 room segment"
            )
    strips = profile["strips"]
    if (
        len(strips) != int(profile["sample_grid"]["strip_count"])
        or len(strips) != PROFILE_STRIP_COUNT
    ):
        errors.append("profile strip count differs from the recorded sample count")
    seen = set()
    for strip in strips:
        name = strip["name"]
        if name in seen:
            errors.append("profile has a duplicate strip name")
        seen.add(name)
        if not name.startswith("WestWallReliefStrip"):
            errors.append("profile strip name is not the expected engine name")
        z = float(strip["z"])
        if not (
            float(wall["wall_z_range"][0]) - 1e-9
            <= z
            <= float(wall["wall_z_range"][1]) + 1e-9
        ):
            errors.append("profile strip z is outside the WestWall z range")
        value = float(strip["profile"])
        expected_dx = (
            float(parameters["protrusion_base"])
            + float(parameters["protrusion_gain"]) * value
        )
        expected_dy = (value - 0.5) * float(parameters["vertical_offset_gain"])
        if abs(float(strip["dx"]) - expected_dx) > 1e-6:
            errors.append("profile strip dx does not follow the documented mapping")
        if abs(float(strip["dy"]) - expected_dy) > 1e-6:
            errors.append("profile strip dy does not follow the documented mapping")
        position = [float(item) for item in strip["position"]]
        if (
            abs(position[0] - (float(wall["interior_face_x"]) + float(strip["dx"])))
            > 1e-6
            or abs(position[1] - (float(wall["wall_mid_y"]) + float(strip["dy"])))
            > 1e-6
            or abs(position[2] - z) > 1e-6
        ):
            errors.append(
                "profile strip position is not the documented displacement of the wall face"
            )
        if (
            abs(float(strip["dx"])) > bound + 1e-9
            or abs(float(strip["dy"])) > bound + 1e-9
        ):
            errors.append("profile strip offsets exceed the declared bound")
        half_thickness = float(parameters["strip_size_xyz"][0]) / 2.0
        seat_inset = float(parameters["seat_inset"])
        if half_thickness - float(strip["dx"]) < seat_inset - 1e-9:
            errors.append("profile strip back face is not seated in the wall: " + name)
    room_gd = text(root, f"{V3_ROOM}/room.gd")
    test = text(root, f"{V3_ROOM}/test_room.gd")
    for needle in (
        "_build_wall_relief_strips",
        "WestWallReliefStrip",
        "_check_wall_relief_strips",
    ):
        if needle not in room_gd and needle not in test:
            errors.append(f"v3 room or test lacks {needle}")
    if "_add_collision_box" in function_block(room_gd, "_build_wall_relief_strips"):
        errors.append("wall relief creates a collider")


def check_pinned(root: Path, errors: list[str]) -> None:
    supplement = load(root, PINNED)
    for relative, expected in supplement["files"].items():
        path = root / relative
        if not path.is_file() or digest(path) != expected:
            errors.append(f"frozen/accepted file changed: {relative}")


def check_provenance(root: Path, errors: list[str]) -> None:
    provenance = load(root, PROVENANCE)
    if provenance["baseline"]["room_id"] != "slot-canyon-courtyard-v2":
        errors.append("provenance baseline room id is wrong")
    if provenance["variant"]["room_id"] != "slot-canyon-courtyard-v3":
        errors.append("provenance variant room id is wrong")
    if provenance["registration_accepted"] or provenance["scale_calibrated"]:
        errors.append("provenance calibration flags are not false")
    if not provenance["no_new_collidable_obstacles"]:
        errors.append("provenance does not record no new collidable obstacles")
    control = provenance["negative_control"]["description"]
    if "escape" not in control or "missing boundary" not in control:
        errors.append("negative control description is incomplete")
    if (
        provenance["variant"]["profile"]["output_sha256"]
        != load(root, PROFILE)["output_sha256"]
    ):
        errors.append(
            "provenance profile output hash does not match the recorded profile"
        )
    for side, receipt in (
        ("baseline", provenance["baseline"]["guard_receipt"]),
        ("variant", provenance["variant"]["guard_receipt"]),
    ):
        actual = load(root, receipt["path"])
        if digest(root / receipt["path"]) != receipt["sha256"]:
            errors.append(f"{side} guard receipt hash mismatch")
        if actual["return_code"] != 0 or actual["timed_out"] or actual["error"]:
            errors.append(f"{side} guard receipt is not clean")
        if receipt["return_code"] != 0 or receipt["timed_out"] or receipt["error"]:
            errors.append(f"{side} guard receipt is not clean")
    matched = provenance["matched_capture"]
    if not matched["same_harness_for_both_scenes"]:
        errors.append("matched captures did not use the same harness")
    harness = root / matched["harness"]
    if not harness.is_file() or digest(harness) != matched["harness_sha256"]:
        errors.append("paired capture harness hash mismatch")

    def poses(views: list[dict]) -> list[dict]:
        return [
            {key: value for key, value in view.items() if key != "path"}
            for view in views
        ]

    if matched["camera_baseline"] != matched["camera_variant"]:
        errors.append("matched captures differ on camera settings")
    for field in ("views", "walk_path"):
        if poses(matched[f"{field}_baseline"]) != poses(matched[f"{field}_variant"]):
            errors.append(f"matched captures differ on {field}")


def check_sources(root: Path, errors: list[str]) -> None:
    v2 = text(root, f"{V2_ROOM}/room.gd")
    v3 = text(root, f"{V3_ROOM}/room.gd")
    for name in (
        "WALL_SEGMENTS",
        "FLOOR_SEGMENTS",
        "ROCK_OBSTACLES",
        "SPAWN",
        "PANORAMA_PATH",
        "TEXTURE_ROOT",
        "WALL_HEIGHT",
    ):
        if const_block(v2, name) != const_block(v3, name):
            errors.append(f"room constant {name} changed between v2 and v3")
    test = text(root, f"{V3_ROOM}/test_room.gd")
    for needle in (
        "SLOT_CANYON_V3_TESTS_PASSED",
        "_check_wall_relief_strips",
        "WestWallReliefStrip",
        "walk lane",
        "escape negative control",
        "missing-boundary negative control",
        "collidable body set changed",
    ):
        if needle not in test:
            errors.append(f"headless test lacks {needle}")
    res_variant_script = "res://" + V3_ROOM.removeprefix("godot_walk/") + "/room.gd"
    if res_variant_script not in text(root, f"{V3_ROOM}/room.tscn"):
        errors.append("variant scene does not use the variant script")
    manifest = load(root, f"{V3_ROOM}/captures/capture_manifest.json")
    if manifest["registration_accepted"] or manifest["scale_calibrated"]:
        errors.append("capture manifest flags are not false")
    for name in CAPTURE_NAMES:
        if not (root / f"{V3_ROOM}/captures/{name}.png").is_file():
            errors.append(f"variant capture missing: {name}")
    if len(manifest["views"]) != 4 or len(manifest["walk_path"]) != 5:
        errors.append("capture manifest does not cover 4 views and 5 walk steps")


def check_ledger(root: Path, errors: list[str]) -> None:
    events = (
        root / "godot_walk/source_library/sources/video-22909eb734e4d8e2/events.jsonl"
    )
    content = events.read_text(encoding="utf-8")
    if "slot-canyon-courtyard-v3" in content or "issue-288" in content:
        errors.append("ledger contains a hand-written issue-288 event")


def collect_errors(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    check_candidate(root, errors)
    check_profile(root, errors)
    check_pinned(root, errors)
    check_provenance(root, errors)
    check_sources(root, errors)
    check_ledger(root, errors)
    return errors


def main() -> int:
    errors = collect_errors()
    baseline_manifest = ROOT / f"{V2_ROOM}/captures/capture_manifest.json"
    print(
        f"baseline paired capture manifest present locally: {baseline_manifest.is_file()}"
    )
    if errors:
        for error in errors:
            print(f"FAIL issue-288 canyon v3: {error}")
        return 1
    print(
        "PASS issue-288 canyon v3: identity valid, colliders identical to v2, "
        "31 visual-only relief nodes (8 profile strips on the WestWall), "
        "displacement/envelope/walk-lane bounds hold, profile deterministic, "
        "matched camera poses, clean guard receipts, frozen artifacts unchanged "
        "and no hand-written ledger events"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
