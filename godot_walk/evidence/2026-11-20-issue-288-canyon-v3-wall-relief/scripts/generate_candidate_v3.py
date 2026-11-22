"""Derive the slot-canyon-courtyard-v3 candidate record from the v2 record.

Every path hash and the candidate identity are computed from the working tree
with the repository's own contract helpers. No hash or fingerprint is authored
by hand. The v2 record is never edited; the v3 record is a new file.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = SCRIPT_DIR.parent
ROOT = EVIDENCE_DIR.parents[2]
sys.path.insert(0, str(ROOT / "godot_walk/scripts"))

from video_adaptation_contracts import candidate_identity_v2, sha256_file

V2 = "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v2"
V3 = "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v3"
EVIDENCE = "godot_walk/evidence/2026-11-20-issue-288-canyon-v3-wall-relief"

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


def artifact(relative: str, role: str) -> dict[str, str]:
    return {
        "path": relative,
        "sha256": sha256_file(ROOT / relative),
        "role": role,
    }


def main() -> int:
    target = ROOT / f"{V3}/adaptation_candidate.json"
    if target.exists():
        raise SystemExit(f"Refusing to overwrite candidate record: {target}")
    record = json.loads(
        (ROOT / f"{V2}/adaptation_candidate.json").read_text(encoding="utf-8")
    )

    record["adaptation_id"] = "slot-canyon-courtyard-v3"
    record["source_observations"]["suitability"]["rationale"] += [
        "Issue 288 authors the bounded canyon v3 wall-relief experiment from the operator-accepted v2 variant; the seed frame, accepted panorama attempt and source identity are unchanged.",
        "The baseline candidate and its five direct source crops are re-used byte-for-byte; the v3 profile samples the accepted wall_strata_dark crop, not a new crop.",
        "All 8 WestWall strips are invented visual-only displaced boxes; their offsets are derived from the luminance height profile and bounded by authored design-unit limits.",
    ]
    record["source_observations"]["unknowns"] += [
        "The luminance profile has not been reviewed by the operator as indicating real wall shape; bright or dark regions may be lighting or watermark rather than geometry.",
        "The 8 WestWall strips are authored wavy-band displaced boxes on the west wall; whether they improve perceived depth and wall character or read as flat slabs up close is decided only by the operator.",
        "The displaced strips protrude into the courtyard; whether they intrude on operator-visible walk lanes is asserted by the automated checks (the asserted walk lane contains no relief node) but is not a visual judgment.",
        "Generalisation to other canyon walls, other rooms (brick, rough plaster, ruins) and the performance cost of any renderer change are untested.",
    ]

    resolved = record["resolved_adaptation"]
    resolved["candidate_version"] = "slot-canyon-courtyard-v3"
    resolved["scene_path"] = f"{V3}/room.tscn"
    resolved["surfaces"] += [
        {
            "surface_id": "visual_wall_relief_strips",
            "geometry_origin": "8 authored thin non-colliding boxes protruding from the WestWall inner face along the recorded profile sample grid.",
            "appearance_origin": "Luminance height profile sampled from the accepted wall_strata_dark crop of frame_1363; no new crop.",
            "placement_basis": "Displaced strips on the authored inner west wall within the unchanged collidable footprint; per-node offsets derived from the profile are bounded by 0.2 design units per axis.",
            "collision_origin": "None; visual only.",
            "evidence_refs": [
                "frame_1363",
                f"{V2}/textures/wall_strata_dark.png",
                f"{V3}/wall_relief_profile_v3.json",
                f"{EVIDENCE}/provenance/baseline_v2_vs_variant_v3.json",
            ],
        },
    ]
    resolved["boundary_and_obstacle_collision"]["exposed_boundary_policy"] += (
        " In v3 the WestWall relief is visual-only; the complete floor, six perimeter walls "
        "and three rock obstacle colliders are identical to v2; the 8 profile strips are "
        "visual-only MeshInstance3D nodes with no collider."
    )
    resolved["authoring_log"]["manual_decisions"] += [
        "Create v3 as a new folder; v2 and all frozen contracts stay byte-identical.",
        "Sample a low-resolution 1-D luminance height profile from the accepted wall_strata_dark crop of frame_1363 at 8 sample points along the WestWall inner face; the profile records the input crop hash, sample grid, seed and parameters.",
        "Emit 8 displaced visual-only strips on the WestWall with per-node offsets derived from the profile; every offset is bounded by 0.2 authored design units per axis, all strips are inside the existing visual envelope and outside the asserted walk lane. No collider, no new crop, no model, no download, no GPU, no shader change and no contract change.",
        "Leave operator appearance and collision-mismatch acceptance pending; registration_accepted and scale_calibrated stay false.",
    ]
    resolved["dependencies"].extend(
        [
            artifact(
                f"{V3}/room.gd",
                "visual-only wall-relief variant authored geometry and gameplay script",
            ),
            artifact(f"{V3}/room.tscn", "playable v3 candidate scene"),
            artifact(
                f"{V3}/test_room.gd",
                "standalone runtime, parity and negative-control harness",
            ),
            artifact(
                f"{V3}/run_capture_guarded.py",
                "shared GPU lock and resource guard wrapper",
            ),
            artifact(
                f"{V3}/capture_resource_run.json", "guarded capture resource receipt"
            ),
            artifact(
                f"{V3}/captures/capture_manifest.json",
                "matched guarded capture manifest",
            ),
            *(
                artifact(f"{V3}/captures/{name}.png", "matched guarded render capture")
                for name in CAPTURE_NAMES
            ),
            artifact(
                f"{V3}/wall_relief_profile_v3.json",
                "computed wall-relief profile with crop hash, sample grid and output hash",
            ),
            artifact(
                f"{EVIDENCE}/provenance/baseline_v2_vs_variant_v3.json",
                "generated baseline/variant provenance record",
            ),
        ]
    )
    record["validation"]["mechanical_status"] = "passed"
    record["validation"]["stages"] = [
        {
            "stage_id": "standalone_spawn_floor_boundary_reset_v3",
            "status": "passed",
            "candidate_fingerprint": "",
            "artifacts": [
                artifact(f"{V3}/test_room.gd", "standalone runtime test harness"),
                artifact(f"{V3}/room.tscn", "playable v3 candidate scene"),
                artifact(
                    f"{V3}/capture_resource_run.json",
                    "guarded capture resource receipt",
                ),
            ],
            "notes": [
                "Godot headless: spawn floor support, floor/rock/boundary rays, walk-and-backtrack, full collider-set parity with v2, 31 visual-only relief nodes (23 inherited + 8 profile strips), no new collidable obstacle, floor negative control, boundary escape negative control, all-walls-missing negative control, WestWall profile-vs-engine position and displacement-bound asserts, visual-envelope containment, walk-lane non-intrusion and R reset.",
                "Matched guarded captures for v2 and v3 from identical camera poses; appearance decision pending the operator.",
            ],
        }
    ]

    identity = candidate_identity_v2(record)
    record["candidate_identity"] = identity
    record["validation"]["stages"][0]["candidate_fingerprint"] = identity
    target.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {target.relative_to(ROOT)}; candidate_identity={identity}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
