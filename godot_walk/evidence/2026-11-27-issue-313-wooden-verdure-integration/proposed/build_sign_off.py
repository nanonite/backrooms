#!/usr/bin/env python3
"""Build the operator sign-off sheet for the issue-313 module metadata (D5).

Read-only. It reads the admitted catalog, the derived mechanical draft, the
accepted metadata request and the pin candidates, proves the hashes, and writes
two review artefacts:

  proposed/sign_off_sheet.json   machine-readable form with empty values
  METADATA_SIGN_OFF.md           the #185-style review page

No poetics value is chosen. Every field the operator must set stays null or
empty. The generator refuses to run when the draft is stale for the current
library index, so the page can never describe an obsolete record.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "godot_walk" / "scripts"))

from deterministic_json import sha256_file  # noqa: E402
from gmap_library import load_library  # noqa: E402
from library_index import load_json  # noqa: E402

EVIDENCE = "godot_walk/evidence/2026-11-27-issue-313-wooden-verdure-integration"
ROOM_DIR = (
    "godot_walk/source_library/sources/video-c9115d943f6c3fe4/rooms/"
    "wooden-verdure-hall-v2-north-south-socket"
)
FRAMES_PREFIX = "godot_walk/source_library/sources/video-c9115d943f6c3fe4/frames/"
SOURCE_ID = "video-c9115d943f6c3fe4"
MODULE_ID = (
    "video_c9115d943f6c3fe4_wooden_verdure_hall_v2_north_south_socket_v1"
)


def read_json(relative: str) -> dict:
    return load_json(ROOT / relative)


def candidate_frames() -> list[str]:
    """Every committed direct-source frame, repo-relative and timestamp ordered."""
    frames = []
    for path in sorted((ROOT / FRAMES_PREFIX).rglob("*.png")):
        frames.append(path.relative_to(ROOT).as_posix())
    return frames


def machine_facts() -> dict:
    draft_path = f"{ROOM_DIR}/module_poetics_v1.json"
    draft = read_json(draft_path)
    index_path = draft["library_index"]["path"]
    index_sha = sha256_file(ROOT / index_path)
    if draft["library_index"]["sha256"] != index_sha:
        raise SystemExit("draft is stale: library index hash mismatch")
    snapshot_path = (
        "godot_walk/room_catalog/catalog_snapshots/"
        f"godot_psx_room_kit-{index_path.rsplit('-', 1)[-1].removesuffix('.json')}.json"
    )
    snapshot_sha = sha256_file(ROOT / snapshot_path)
    if draft["catalog_snapshot_sha256"] != snapshot_sha:
        raise SystemExit("draft is stale: catalog snapshot hash mismatch")

    catalog = read_json("godot_walk/room_catalog/catalog.json")
    modules = [m for m in catalog["modules"] if m["id"] == MODULE_ID]
    if len(modules) != 1:
        raise SystemExit(f"expected exactly one catalog entry for {MODULE_ID}")
    entry = modules[0]
    pairs = [
        pair
        for pair in catalog["tested_connector_pairs"]
        if MODULE_ID in pair["from"] or MODULE_ID in pair["to"]
    ]

    library = load_library(ROOT / index_path)
    usable = [m.module_id for m in library.modules if m.layout_usable]
    pins = read_json(f"{EVIDENCE}/proposed/library_index_pin_candidates.json")

    return {
        "catalog_version": catalog["catalog_version"],
        "catalog_flags": {
            "registration_accepted": catalog["registration_accepted"],
            "scale_calibrated": catalog["scale_calibrated"],
        },
        "snapshot": {"path": snapshot_path, "sha256": snapshot_sha},
        "library_index": {"path": index_path, "sha256": index_sha},
        "draft": {"path": draft_path, "sha256": sha256_file(ROOT / draft_path)},
        "module": {
            "module_id": MODULE_ID,
            "room_id": ROOM_DIR.rsplit("/", 1)[-1],
            "source_id": SOURCE_ID,
            "catalog_version_int": entry["version"],
            "variant_status": entry["variant_status"],
            "sockets": entry["sockets"],
            "floor_elevation_m": entry["floor_elevation_m"],
            "ceiling_elevation_m": entry["ceiling_elevation_m"],
            "placement_footprint_xz": entry["placement_footprint_xz"],
        },
        "shape": draft["shape"],
        "ports": draft["ports"],
        "voids": draft["voids"],
        "features": draft["features"],
        "translation_chain": draft["translation_chain"],
        "tested_pairs": [
            {
                "id": pair["id"],
                "status": pair["status"],
                "operator_approval": pair.get("operator_approval"),
                "scope": pair["scope"],
            }
            for pair in pairs
        ],
        "blockers": {
            "layout_usable_modules_on_current_index": usable,
            "module_count_on_current_index": len(library.modules),
            "stale_artifact_candidates": pins["candidate_count"],
            "pin_candidates_path": (
                f"{EVIDENCE}/proposed/library_index_pin_candidates.json"
            ),
        },
    }


def sheet(facts: dict) -> dict:
    tested = [s for s in facts["module"]["sockets"] if s["test_status"] == "tested"]
    untested = [s for s in facts["module"]["sockets"] if s["test_status"] != "tested"]
    return {
        "schema_version": 1,
        "issue": 313,
        "status": "awaiting_operator_signature",
        "note": (
            "Request only. No poetics value is asserted. The operator fills the "
            "fields and runs the guarded script, or amends the request first."
        ),
        "module_id": facts["module"]["module_id"],
        "room_id": facts["module"]["room_id"],
        "source_id": facts["module"]["source_id"],
        "catalog": {
            "catalog_version": facts["catalog_version"],
            "snapshot_path": facts["snapshot"]["path"],
            "snapshot_sha256": facts["snapshot"]["sha256"],
            "library_index_path": facts["library_index"]["path"],
            "library_index_sha256": facts["library_index"]["sha256"],
        },
        "draft": facts["draft"],
        "mechanical_facts": {
            "shape": facts["shape"],
            "tested_sockets": [
                {"socket_id": s["id"], "pairs": facts["tested_pairs"]} for s in tested
            ],
            "untested_sockets": [s["id"] for s in untested],
            "ports": facts["ports"]["port_slots"],
            "voids": facts["voids"],
            "not_measured": [
                "metric scale",
                "lighting continuity",
                "audio",
                "jumping",
            ],
        },
        "operator_fields": {
            "form_role": {"allowed": ["ground", "figure"], "value": None},
            "rarity_tier": {"allowed": [0, 1, 2, 3], "value": None},
            "apollonian": {"range": "0..1", "value": None},
            "dionysian": {"range": "0..1", "value": None},
            "style_tags": {"value": [], "note": "unique, non-empty strings"},
            "surface_salience": {"value": None},
            "unique_details": {
                "value": [],
                "note": "each entry is '<frame path>::<text>'; a figure needs one",
            },
            "reason": {"value": None},
        },
        "candidate_unique_detail_frames": candidate_frames(),
        "accept_script": f"{EVIDENCE}/proposed/accept_module_metadata.sh",
        "effect_if_accepted": {
            "writes": (
                "module_poetics_v2.<catalog>.json in the room folder plus one "
                "module_metadata_accepted ledger event"
            ),
            "layout_eligible_derived": True,
            "why": "one tested socket (north) exists and metadata becomes operator_accepted",
        },
        "still_blocked_after_acceptance": {
            "seeded_map": (
                "no module is layout-usable on the current index because no "
                "accepted metadata record is bound to it; the operator must "
                "approve pins or re-accept metadata for the new index (#291)"
            ),
            "stale_artifacts": facts["blockers"],
        },
        "not_approved_here": [
            "metric scale",
            "registration acceptance",
            "audio and acoustics (#211/#266)",
            "jumping",
            "source-video connectivity",
            "arbitrary socket interchangeability",
        ],
    }


def field_guide() -> str:
    return (
        "| Field | Meaning | Range / type |\n"
        "|---|---|---|\n"
        "| `form_role` | `figure`: a rare, individual landmark. `ground`: "
        "repeatable background that fills most cells. | `ground` or `figure` |\n"
        "| `rarity_tier` | How rare the room should read; the map samples tiers "
        "from a biased curve. Rough guide: figure ~ 2-3, ground ~ 0-1. | 0-3 |\n"
        "| `apollonian` | Order: lattice regularity, symmetry, repetition. | "
        "0-1, scored independently |\n"
        "| `dionysian` | Noise: debris, occlusion, off-grid obstacles, "
        "unresolved gaps. | 0-1, scored independently |\n"
        "| apollonian vs dionysian | Not opposites; a room can be high in both. "
        "Never sum them. | |\n"
        "| `style_tags` | Keeps the room on-brief. Reuse "
        "`room_catalog/MATERIAL_LANGUAGE.md` roles where possible. | unique, "
        "non-empty strings |\n"
        "| `surface_salience` | What the player notices first. | non-empty text |\n"
        "| `unique_details[]` | Details that survive from the direct source "
        "frame rather than the panorama, as `<frame path>::<text>`. A `figure` "
        "needs at least one. | list |\n"
        "| `reason` | Why the operator chose these values. | non-empty text |\n"
    )


def render_markdown(facts: dict, data: dict) -> str:
    module = facts["module"]
    shape = facts["shape"]
    snapshot = facts["snapshot"]
    index = facts["library_index"]
    draft = facts["draft"]
    blockers = facts["blockers"]
    module_id = module["module_id"]
    room_id = module["room_id"]
    source_id = module["source_id"]
    module_version = module["catalog_version_int"]
    variant_status = module["variant_status"]
    floor = module["floor_elevation_m"]
    ceiling = shape["ceiling_height_m"]
    width = shape["bbox_xz"]["max"][0] - shape["bbox_xz"]["min"][0]
    depth = shape["bbox_xz"]["max"][1] - shape["bbox_xz"]["min"][1]
    area = shape["area_m2"]
    catalog_version = facts["catalog_version"]
    registration = str(facts["catalog_flags"]["registration_accepted"]).lower()
    scale = str(facts["catalog_flags"]["scale_calibrated"]).lower()
    usable_count = len(blockers["layout_usable_modules_on_current_index"])
    module_count = blockers["module_count_on_current_index"]
    pin_count = blockers["stale_artifact_candidates"]
    pin_path = blockers["pin_candidates_path"]
    seed_frame = f"{FRAMES_PREFIX}issue171-16s-a/frame_3357.png"
    seed_sha = "b1846b7aff1252e93130d388f75e7fd3b017b8d141d70fb5936763137e96b2b8"
    base_room_dir = ROOM_DIR.rsplit("/", 1)[0]

    socket_lines = []
    for socket in module["sockets"]:
        centre = socket["local_floor_center"]
        normal = socket["outward_normal"]
        clear = socket["clear_size_m"]
        socket_lines.append(
            f"| `{socket['id']}` | ({centre[0]}, {centre[2]}) | "
            f"({normal[0]}, {normal[2]}) | {clear[0]} x {clear[1]} | "
            f"{socket['approach_clearance_m']} | {socket['compatibility_type']} | "
            f"**{socket['test_status']}** |"
        )
    pair_lines = [
        f"- `{pair['id']}`: `{pair['status']}`; operator approval issue "
        f"{pair['operator_approval']['issue']} comment "
        f"{pair['operator_approval']['comment_id']} "
        f"({pair['operator_approval']['date']}). Scope: {pair['scope']}"
        for pair in facts["tested_pairs"]
    ]
    sign_counts: dict[str, int] = {}
    kind_counts: dict[str, int] = {}
    for feature in facts["features"]:
        sign_counts[feature["sign"]] = sign_counts.get(feature["sign"], 0) + 1
        kind_counts[feature["kind"]] = kind_counts.get(feature["kind"], 0) + 1
    frames = data["candidate_unique_detail_frames"]
    frame_lines = [
        f"- `{frame}`" + ("  (the selected seed frame)" if "frame_3357" in frame else "")
        for frame in frames
    ]
    ports = facts["ports"]["port_slots"]
    port_centres = ", ".join(str(port["midpoint_xz"]) for port in ports)
    return f"""# Issue #313 metadata sign-off: wooden-verdure hall socket variant

Prepared for the operator on 2026-11-27. This page is the D5 request in the
#185 style. **No poetics value is chosen here.** Mechanical fields, file paths
and the exact command template only.

- Catalog: `{catalog_version}`, snapshot `{snapshot['path']}`
  (`{snapshot['sha256']}`), library index `{index['path']}` (`{index['sha256']}`).
- `registration_accepted` = `{registration}`, `scale_calibrated` = `{scale}`.
- Machine form: `{EVIDENCE}/proposed/sign_off_sheet.json`.
- Earlier request (unchanged): `{EVIDENCE}/proposed/metadata_acceptance_request.json`.
- Regenerate this page: `python3 {EVIDENCE}/proposed/build_sign_off.py`.

## 1. What is being accepted

| Item | Value |
|---|---|
| module_id | `{module_id}` |
| catalog module version | `{module_version}` |
| variant_status | `{variant_status}` |
| room dir | `{ROOM_DIR}` |
| source video | `{source_id}` (Backrooms - Found Footage #55, Hills of Synthetic Verdure) |
| derived draft | `{draft['path']}` (`{draft['sha256']}`, `draft_mechanical`) |
| accepted v1 room (unchanged) | `{base_room_dir}/wooden-verdure-hall-v1` |

Acceptance writes `module_poetics_v2.{catalog_version}.json` plus one
`module_metadata_accepted` ledger event, and sets `layout_eligible_derived`
to `true` because the `north` socket is tested.

It does **not** accept: metric scale, registration, audio or acoustics
(#211/#266), jumping, source-video connectivity, or general socket
interchangeability.

## 2. Field guide (condensed from `docs/GENERATIVE_MAP_METADATA_PROPOSAL.md` §3-§4)

{field_guide()}
Other terms: only `symbol` features (sockets, collision) may be traversable
connectors; `index` features come from direct frames, `icon` features are
resemblance only, `voids` are observed openings that are not connectors.

## 3. Mechanical facts (from the derived draft)

| Item | Value |
|---|---|
| primitive | `{shape['primitive']}`, shape stage {shape['shape_stage']}, rectilinear {str(shape['rectilinear']).lower()} |
| footprint | {width:.1f} m x {depth:.1f} m, area {area:.1f} m2 |
| ceiling height | {ceiling:.2f} m (authored; the chevron partner ceiling is lower) |
| symmetry / convexity | {shape['symmetry']} / {shape['convexity']:.2f}, {shape['vertex_count']} vertices |
| floor elevation | {floor:.2f} m |
| tested sockets | north (pair below) |
| untested sockets | south |
| port slots | {len(ports)} ({port_centres}), proposal only |
| void openings | {len(facts['voids'])} |
| features | {len(facts['features'])} ({", ".join(f"{k} {v}" for k, v in sorted(kind_counts.items()))}) |
| signs | {", ".join(f"{k} {v}" for k, v in sorted(sign_counts.items()))} |
| translation chain | the draft records direct frame -> godot room; the accepted v1 lineage used the Hunyuan attempt-002 panorama (512x256) as a broad layout reference only, and fine appearance uses direct crops |

Sockets:

| Socket | Floor centre (x,z) | Outward normal (x,z) | Clear (m) | Approach (m) | Compatibility | Test status |
|---|---|---|---|---|---|---|
{chr(10).join(socket_lines)}

Tested pairs:

{chr(10).join(pair_lines) if pair_lines else "- none"}

## 4. Evidence to look at

- Selected seed frame (direct source): `{seed_frame}` (`{seed_sha}`)
- Hunyuan panorama: `godot_walk/source_library/sources/{source_id}/hunyuan/attempt-002/panorama/panorama.png`
- Accepted v1 room captures: `{base_room_dir}/wooden-verdure-hall-v1/captures/`
  (`spawn_toward_far_wall.png`, `window_wall.png`, `chairs_corner.png`,
  `slat_ceiling.png`)
- Admitted variant scene: `res://source_library/sources/{source_id}/rooms/{room_id}/room.tscn`
- Reviewed pair scene: `{EVIDENCE}/pair/pair_scene.tscn`
- Render evidence for the variant is **absent**: the shared GPU guard refused
  the capture while `llama-server` (pid 567267) held the GPU. The operator
  walked both scenes in person instead.

## 5. Candidate unique-detail frames ({len(frames)})

All are committed direct-source frames under `{FRAMES_PREFIX}`. Paths are
repo-relative, which is what `--unique-detail` requires. A `figure` needs at
least one.

{chr(10).join(frame_lines)}

## 6. Sign-off fields (operator only)

| Field | Value (operator) |
|---|---|
| `form_role` | |
| `rarity_tier` | |
| `apollonian` | |
| `dionysian` | |
| `style_tags` | |
| `surface_salience` | |
| `unique_details` | |
| `reason` | |

## 7. Exact command

The script refuses to run until every value is supplied and `APPLY=1` is set.
It prints the command and exits otherwise.

```bash
cd /mnt/sharedOs/backrooms-workspace
FORM_ROLE=... RARITY_TIER=... APOLLONIAN=... DIONYSIAN=... \\
STYLE_TAGS='tag_one,tag_two' SURFACE_SALIENCE='...' \\
UNIQUE_DETAILS='{seed_frame}::detail text' REASON='...' APPLY=1 \\
  bash {EVIDENCE}/proposed/accept_module_metadata.sh
```

Raw command template:

```bash
python3 godot_walk/scripts/source_ingestion_runner.py accept-module-metadata {source_id} \\
  --room-id {room_id} --form-role <ground|figure> --rarity-tier <0..3> \\
  --apollonian <0..1> --dionysian <0..1> --style-tag <tag> [--style-tag <tag>] \\
  --surface-salience '<text>' --unique-detail '<frame path>::<text>' \\
  --reason '<operator reason>'
```

## 8. What still blocks a seeded map

Acceptance alone cannot produce a map. On the current `{index['path']}` index,
**{usable_count} of {module_count} modules are layout-usable** because no
accepted metadata record is bound to this catalog version. The generator
(`gmap_library.load_library` -> `gmap_modules.usable_modules`) therefore finds
no placeable module, including the chevron v2 partner.

Two independent operator decisions are needed after (or with) the poetics:

1. Poetics acceptance on this page (D5).
2. Library-index bump handling (#291): approve the {pin_count} candidate pins in
   `{pin_path}` (`approved_by: operator`), or run the accept-metadata cycle for
   the new index. A worker may not approve a pin, and per #291 decision (c) a
   refresh is one issue per bump, not per room.

When both are done, the map steps are in `{EVIDENCE}/COMMANDS.md` §4 step 12
and `{EVIDENCE}/SOCKET_AND_PAIR_PROPOSAL.md` §6, on the `{catalog_version}`
index.
"""


def main() -> None:
    facts = machine_facts()
    data = sheet(facts)
    out_dir = ROOT / EVIDENCE
    (out_dir / "proposed" / "sign_off_sheet.json").write_text(
        json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (out_dir / "METADATA_SIGN_OFF.md").write_text(
        render_markdown(facts, data), encoding="utf-8"
    )
    print(
        "SIGN_OFF_BUILT "
        f"module={data['module_id']} "
        f"frames={len(data['candidate_unique_detail_frames'])} "
        f"usable_modules={len(facts['blockers']['layout_usable_modules_on_current_index'])} "
        f"pins={facts['blockers']['stale_artifact_candidates']}"
    )


if __name__ == "__main__":
    main()
