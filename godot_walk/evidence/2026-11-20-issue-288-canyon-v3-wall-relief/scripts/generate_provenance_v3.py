"""Build the canyon-v3 baseline-vs-variant provenance record from real artifacts.

All hashes, view records and receipt summaries are read from the working tree;
nothing is authored by hand. The record is new and refuses to overwrite.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = SCRIPT_DIR.parent
ROOT = EVIDENCE_DIR.parents[2]

V2_ROOM = "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v2"
V3_ROOM = "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v3"
EVIDENCE = "godot_walk/evidence/2026-11-20-issue-288-canyon-v3-wall-relief"
HARNESS = "godot_walk/evidence/2026-11-17-issue-273-canyon-depth-cues/fixture/paired_capture.gd"
EYE_HARNESS = f"{EVIDENCE}/fixture/paired_eye_height_capture.gd"


def sha256_file(relative: str) -> str:
    digest = hashlib.sha256()
    with (ROOT / relative).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_json(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def receipt_summary(relative: str) -> dict:
    receipt = load_json(relative)
    return {
        "path": relative,
        "sha256": sha256_file(relative),
        "return_code": receipt["return_code"],
        "timed_out": receipt["timed_out"],
        "error": receipt["error"],
        "finished_at_utc": receipt["finished_at_utc"],
    }


def main() -> int:
    target = EVIDENCE_DIR / "provenance" / "baseline_v2_vs_variant_v3.json"
    if target.exists():
        raise SystemExit(f"Refusing to overwrite provenance record: {target}")
    v2_manifest = load_json(f"{V2_ROOM}/captures/capture_manifest.json")
    v3_manifest = load_json(f"{V3_ROOM}/captures/capture_manifest.json")
    v3_profile = load_json(f"{V3_ROOM}/wall_relief_profile_v3.json")
    record = {
        "schema_version": 1,
        "record_id": "canyon-v3-baseline-v2-variant",
        "operator_review": "pending",
        "registration_accepted": False,
        "scale_calibrated": False,
        "source_video": "godot_walk/source_library/sources/video-22909eb734e4d8e2/source_manifest-v3.json",
        "seed_frame": "frame_1363",
        "panorama_attempt": "attempt-001 (accepted previously, not rerun)",
        "baseline": {
            "room_id": "slot-canyon-courtyard-v2",
            "status": "operator-accepted standalone candidate; unchanged by this slice",
            "scene": f"{V2_ROOM}/room.tscn",
            "scene_sha256": sha256_file(f"{V2_ROOM}/room.tscn"),
            "script_sha256": sha256_file(f"{V2_ROOM}/room.gd"),
            "candidate_sha256": sha256_file(f"{V2_ROOM}/adaptation_candidate.json"),
            "capture_manifest": f"{V2_ROOM}/captures/capture_manifest.json",
            "capture_manifest_sha256": sha256_file(
                f"{V2_ROOM}/captures/capture_manifest.json"
            ),
            "guard_receipt": receipt_summary(f"{V2_ROOM}/capture_resource_run.json"),
        },
        "variant": {
            "room_id": "slot-canyon-courtyard-v3",
            "status": "experimental visual-only wall-relief variant; candidate_pending_review",
            "scene": f"{V3_ROOM}/room.tscn",
            "scene_sha256": sha256_file(f"{V3_ROOM}/room.tscn"),
            "script_sha256": sha256_file(f"{V3_ROOM}/room.gd"),
            "profile": {
                "path": f"{V3_ROOM}/wall_relief_profile_v3.json",
                "sha256": sha256_file(f"{V3_ROOM}/wall_relief_profile_v3.json"),
                "output_sha256": v3_profile["output_sha256"],
                "strip_count": len(v3_profile["strips"]),
                "displacement_bound_per_axis": v3_profile["parameters"][
                    "displacement_bound_per_axis"
                ],
            },
            "capture_manifest": f"{V3_ROOM}/captures/capture_manifest.json",
            "capture_manifest_sha256": sha256_file(
                f"{V3_ROOM}/captures/capture_manifest.json"
            ),
            "guard_receipt": receipt_summary(f"{V3_ROOM}/capture_resource_run.json"),
        },
        "matched_capture": {
            "harness": HARNESS,
            "harness_sha256": sha256_file(HARNESS),
            "same_harness_for_both_scenes": True,
            "camera_baseline": v2_manifest["camera"],
            "camera_variant": v3_manifest["camera"],
            "views_baseline": v2_manifest["views"],
            "views_variant": v3_manifest["views"],
            "walk_path_baseline": v2_manifest["walk_path"],
            "walk_path_variant": v3_manifest["walk_path"],
            "walk_path_is_deterministic_teleport_sequence": True,
        },
        "supplementary_eye_height_review": {
            "harness": EYE_HARNESS,
            "harness_sha256": sha256_file(EYE_HARNESS),
            "same_pose_set_for_both_scenes": True,
            "capture_ids": [
                "west_wall_eye_level",
                "west_wall_eye_slight_up",
                "west_wall_eye_grazing",
            ],
            "baseline": {
                "capture_dir": f"{EVIDENCE}/review_captures/v2",
                "manifest_sha256": sha256_file(
                    f"{EVIDENCE}/review_captures/v2/eye_height_capture_manifest.json"
                ),
                "guard_receipt": receipt_summary(
                    f"{EVIDENCE}/review_captures/v2_eye_height_resource.json"
                ),
            },
            "variant": {
                "capture_dir": f"{EVIDENCE}/review_captures/v3",
                "manifest_sha256": sha256_file(
                    f"{EVIDENCE}/review_captures/v3/eye_height_capture_manifest.json"
                ),
                "guard_receipt": receipt_summary(
                    f"{EVIDENCE}/review_captures/v3_eye_height_resource.json"
                ),
            },
            "note": (
                "Supplementary, not a replacement for the four matched issue-273 "
                "views: three eye-height west-wall poses taken from the same harness "
                "and identical camera settings in both scenes so relief can be judged "
                "from a walking pose. The v2 room files and its original captures were "
                "not edited; these baseline images live only under the v3 evidence."
            ),
        },
        "negative_control": {
            "kind": "boundary_check_reversal",
            "description": (
                "The v3 headless test disables the NorthWall collider and asserts the "
                "boundary ray misses, then disables all six walls and asserts the ray "
                "misses again, restoring colliders between checks; the floor collision "
                "layer is toggled as well to prove the floor comparator detects the "
                "loss. This demonstrates the boundary check can detect an escape or "
                "a missing boundary."
            ),
        },
        "no_new_collidable_obstacles": True,
        "invented_details": (
            "The 8 WestWall strips are authored visual-only displaced boxes with "
            "profile-derived offsets; invented, not measured from the source. They have "
            "no collider and may visually overlap the wall collider; their offsets are "
            "bounded by authored design units."
        ),
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {target.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
