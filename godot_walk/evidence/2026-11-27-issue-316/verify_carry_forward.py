"""Read-only proof of the #316 carry-forward onto catalog 0.14.0.

Checks, for every module in the current library index:

1. The newest derived draft is bound to the 0.14.0 index and snapshot.
2. Every mechanical field except the binding fields is unchanged from the
   0.12.0 draft, except the change the 0.14.0 tested pair explains.
3. Every accepted record is bound to the 0.14.0 index and its 0.14.0 draft.
4. Every carried poetics block is byte-for-byte the operator-approved 0.12.0
   poetics block.
5. The source ledger or kit ledger records `supersedes_accepted` and the same
   `content_changed` list that this script recomputes.
6. `gmap_library.load_library()` resolves all 22 modules through the current
   index and the generation path reads the 0.14.0 accepted records.

The script writes nothing and exits 1 when a check fails.
"""

from __future__ import annotations

import glob
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import gmap_library
from deterministic_json import sha256_file
from kit_metadata_ledger import load_kit_events
from library_index import load_json
from module_metadata_diff import ACCEPTED_IGNORED_ROOTS, content_changes

ROOT = Path(__file__).resolve().parents[3]
INDEX = "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.14.0.json"
PRIOR_INDEX_SUFFIX = "godot_psx_room_kit-0.12.0.json"
PENDING = (
    "video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1",
    "video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1",
    "video_c9115d943f6c3fe4_wooden_verdure_hall_v2_north_south_socket_v1",
)


def _records(pattern: str) -> list[Path]:
    return [Path(path) for path in glob.glob(str(ROOT / pattern))]


def _matching(pattern: str, module_id: str) -> list[Path]:
    found = []
    for path in _records(pattern):
        if load_json(path).get("module_id") == module_id:
            found.append(path)
    return found


def _bound_to(path: Path, suffix: str) -> bool:
    return load_json(path)["library_index"]["path"].endswith(suffix)


def _record_for(entry: dict[str, Any], version_suffix: str, accepted: bool) -> Path | None:
    if entry["source_id"]:
        kind = "module_poetics_v2" if accepted else "module_poetics_v1"
        paths = _matching(
            f"godot_walk/source_library/sources/{entry['source_id']}/rooms/*/{kind}{version_suffix}.json",
            entry["module_id"],
        )
    elif accepted:
        paths = _records(f"godot_walk/room_catalog/module_poetics/{entry['module_id']}-v1{version_suffix}.accepted.json")
    else:
        paths = _records(f"godot_walk/room_catalog/module_poetics/{entry['module_id']}-v1{version_suffix}.json")
    return paths[0] if len(paths) == 1 else None


def _events(entry: dict[str, Any]) -> list[dict[str, Any]]:
    if entry["source_id"]:
        path = ROOT / f"godot_walk/source_library/sources/{entry['source_id']}/events.jsonl"
        return [
            {**(json.loads(line).get("payload") or {}), "event_type": json.loads(line).get("event_type")}
            for line in path.read_text().splitlines()
        ]
    return load_kit_events(ROOT)


def _ledger_event(entry: dict[str, Any], event_type: str) -> dict[str, Any] | None:
    found = [
        event for event in _events(entry)
        if event.get("module_id") == entry["module_id"]
        and event.get("version") == entry["version"]
        and event.get("event_type", "module_metadata_accepted") == event_type
    ]
    return found[-1] if found else None


def _check_module(entry: dict[str, Any], index: dict[str, Any], problems: list[str]) -> dict[str, Any]:
    module_id = entry["module_id"]
    result: dict[str, Any] = {"module_id": module_id, "source": entry["source_id"] is not None}

    draft = _record_for(entry, ".0.14.0", accepted=False) or _record_for(entry, "", accepted=False)
    prior_draft = _record_for(entry, ".0.12.0", accepted=False)
    if draft is None:
        problems.append(f"{module_id}: newest draft is missing or ambiguous")
        return result
    draft_record = load_json(draft)
    result["draft_path"] = draft.relative_to(ROOT).as_posix()
    result["draft_sha256"] = sha256_file(draft)
    if draft_record["library_index"]["path"] != INDEX:
        problems.append(f"{module_id}: draft cites {draft_record['library_index']['path']}")
    if draft_record["library_index"]["sha256"] != sha256_file(ROOT / INDEX):
        problems.append(f"{module_id}: draft index hash is not the current index")
    if draft_record["catalog_snapshot_sha256"] != index["snapshot_sha256"]:
        problems.append(f"{module_id}: draft snapshot hash is not the current snapshot")
    changes: list[str] = []
    if prior_draft is not None:
        changes = content_changes(load_json(prior_draft), draft_record)
    result["draft_content_changed"] = changes
    derived = _ledger_event(entry, "module_metadata_derived")
    if derived is None or derived.get("draft_path") != result["draft_path"]:
        problems.append(f"{module_id}: no derived event cites the newest draft")
    elif sorted(derived.get("content_changed", [])) != sorted(changes):
        problems.append(f"{module_id}: derived event content_changed differs from the recomputed list")

    accepted = _record_for(entry, ".0.14.0", accepted=True)
    if accepted is None:
        result["accepted"] = "pending operator poetics"
        if module_id not in PENDING:
            problems.append(f"{module_id}: accepted record is missing and the module is not listed as pending")
        return result
    accepted_record = load_json(accepted)
    prior_accepted = _record_for(entry, ".0.12.0", accepted=True)
    result["accepted_path"] = accepted.relative_to(ROOT).as_posix()
    result["accepted_sha256"] = sha256_file(accepted)
    if accepted_record["library_index"]["path"] != INDEX:
        problems.append(f"{module_id}: accepted record cites an older index")
    if accepted_record["supersedes"]["path"] != result["draft_path"]:
        problems.append(f"{module_id}: accepted record does not supersede the 0.14.0 draft")
    if prior_accepted is None:
        problems.append(f"{module_id}: accepted record has no 0.12.0 provenance")
        return result
    prior_record = load_json(prior_accepted)
    result["poetics_carried_unchanged"] = accepted_record["poetics"] == prior_record["poetics"]
    if not result["poetics_carried_unchanged"]:
        problems.append(f"{module_id}: poetics block differs from the 0.12.0 approval")
    accepted_changes = content_changes(prior_record, accepted_record, ACCEPTED_IGNORED_ROOTS)
    result["accepted_content_changed"] = accepted_changes
    event = _ledger_event(entry, "module_metadata_accepted")
    if event is None:
        problems.append(f"{module_id}: no accepted event")
    else:
        expected = prior_accepted.relative_to(ROOT).as_posix()
        if event.get("supersedes_accepted", {}).get("path") != expected:
            problems.append(f"{module_id}: accepted event does not cite {expected}")
        if sorted(event.get("content_changed", [])) != sorted(accepted_changes):
            problems.append(f"{module_id}: accepted event content_changed differs from the recomputed list")
    return result


def main() -> int:
    index = load_json(ROOT / INDEX)
    problems: list[str] = []
    library = gmap_library.load_library(ROOT / INDEX, ROOT)
    modules = [_check_module(entry, index, problems) for entry in index["modules"]]
    resolved = {
        module.module_id: (module.metadata_record or {}).get("path")
        for module in library.modules
    }
    expected = {
        item["module_id"]: item["accepted_path"]
        for item in modules if "accepted_path" in item
    }
    if len(library.modules) != len(index["modules"]):
        problems.append("gmap_library resolved a different module count")
    for module in library.modules:
        if module.module_id in PENDING:
            continue
        if resolved.get(module.module_id) != expected.get(module.module_id):
            problems.append(
                f"{module.module_id}: generation path resolved "
                f"{resolved.get(module.module_id) or '<none>'}"
            )
    report = {
        "index": INDEX,
        "index_sha256": sha256_file(ROOT / INDEX),
        "snapshot_sha256": index["snapshot_sha256"],
        "module_count": len(index["modules"]),
        "resolved_module_count": len(library.modules),
        "accepted_modules": sum(1 for item in modules if "accepted_path" in item),
        "pending_modules": [item["module_id"] for item in modules if "accepted_path" not in item],
        "modules": modules,
        "problems": problems,
        "valid": not problems,
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
