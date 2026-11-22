"""Compute (never invent) hashes for the v3 slice's frozen and accepted files.

Reads the working tree: everything v2 froze (re-read from v2's pinned
supplement, so the v3 record can assert that it is still byte-identical) plus
the v3 slice files. Nothing is authored by hand.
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
V2_SUPPLEMENT = "godot_walk/evidence/2026-11-17-issue-273-canyon-depth-cues/fixture/pinned_supplement_v1.json"

V3_FILES = (
    f"{V3_ROOM}/room.gd",
    f"{V3_ROOM}/room.tscn",
    f"{V3_ROOM}/test_room.gd",
    f"{V3_ROOM}/run_capture_guarded.py",
    f"{V3_ROOM}/capture_resource_run.json",
    f"{V3_ROOM}/wall_relief_profile_v3.json",
    f"{V3_ROOM}/captures/capture_manifest.json",
    f"{EVIDENCE}/provenance/baseline_v2_vs_variant_v3.json",
)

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


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    target = EVIDENCE_DIR / "fixture" / "pinned_supplement_v3.json"
    if target.exists():
        raise SystemExit(f"Refusing to overwrite pinned supplement: {target}")
    supplement = json.loads((ROOT / V2_SUPPLEMENT).read_text(encoding="utf-8"))
    files = {relative: sha256_file(ROOT / relative) for relative in supplement["files"]}
    for relative in V3_FILES:
        files[relative] = sha256_file(ROOT / relative)
    for name in CAPTURE_NAMES:
        files[f"{V3_ROOM}/captures/{name}.png"] = sha256_file(
            ROOT / f"{V3_ROOM}/captures/{name}.png"
        )
    record = {
        "schema_version": 1,
        "record_id": "issue-288-canyon-v3-pinned-supplement-v3",
        "note": (
            "Hashes computed from the working tree by generate_pinned_supplement_v3.py, "
            "not authored by hand. The v2 frozen/accepted set is re-read from the v2 "
            "supplement; the v3 slice must not edit any of these files."
        ),
        "files": files,
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {target.relative_to(ROOT)} with {len(record['files'])} computed hashes"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
