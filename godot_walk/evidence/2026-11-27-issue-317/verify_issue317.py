"""Read-only verification for issue 317 (version-aware validate and chevron variants).

Proves, on the committed tree:

1. The current and older indexes resolve their own versioned drafts and validate.
2. Both chevron socket variants have an operator-accepted record bound to the
   current index.
3. Each accepted poetics block is the evidence-based carry-forward of the
   operator-accepted base room's poetics, byte for byte.
4. Both variants keep their untested sockets untested and stay ineligible for
   layout; catalog eligibility stays false.

Run: python3 godot_walk/evidence/2026-11-27-issue-317/verify_issue317.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "godot_walk/scripts"))

import module_poetics as mp
from deterministic_json import repo_relative, sha256_file
from library_index import load_json, load_verified_index
from module_metadata_lookup import resolve_accepted_metadata
from module_poetics_paths import versioned_accepted_path, versioned_draft_path

INDEX_DIR = ROOT / "godot_walk/room_catalog/library_index"
CURRENT_INDEX = INDEX_DIR / "godot_psx_room_kit-0.14.0.json"
OLDER_VERSIONS = ("0.11.0", "0.12.0")
PENDING_POETICS_FIELDS = ("poetics", "metadata_status", "supersedes", "eligibility")

VARIANT_PAIRS = (
    {
        "issue": 278,
        "variant": "video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1",
        "base": "video_2671b32f256a4ee7_chevron_corridor_v1",
        "sockets": ["north", "south"],
    },
    {
        "issue": 279,
        "variant": "video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1",
        "base": "video_61b91dbeb9026dc7_chevron_cross_corridor_v1",
        "sockets": ["north", "south"],
    },
)


def indexed(index: dict, module_id: str) -> dict:
    entries = [entry for entry in index["modules"] if entry["module_id"] == module_id]
    if len(entries) != 1:
        raise SystemExit(f"{module_id}: resolves to {len(entries)} indexed modules")
    return entries[0]


def accepted(entry: dict, index: dict, index_sha: str) -> dict:
    resolved = resolve_accepted_metadata(entry, index["catalog_version"], index_sha, ROOT)
    if not resolved.found:
        raise SystemExit(f"{entry['module_id']}: {resolved.reason}")
    return resolved.record


def mechanical(record: dict) -> dict:
    return {key: value for key, value in record.items() if key not in PENDING_POETICS_FIELDS}


def check_variant(index: dict, index_sha: str, pair: dict) -> dict:
    variant_entry = indexed(index, pair["variant"])
    base_entry = indexed(index, pair["base"])
    variant_draft = load_json(versioned_draft_path(variant_entry, index["catalog_version"], ROOT))
    variant_accepted = accepted(variant_entry, index, index_sha)
    base_accepted = accepted(base_entry, index, index_sha)

    problems: list[str] = []
    if variant_accepted["poetics"] != base_accepted["poetics"]:
        problems.append("poetics differ from the accepted base room")
    if mechanical(variant_accepted) != mechanical(variant_draft):
        changed = sorted(
            key
            for key in mechanical(variant_draft)
            if mechanical(variant_draft)[key] != mechanical(variant_accepted).get(key)
        )
        problems.append(f"accepted mechanical fields differ from the draft: {changed}")
    if variant_accepted["library_index"]["sha256"] != index_sha:
        problems.append("accepted record is not bound to the current index")
    if variant_accepted["ports"]["tested_sockets"]:
        problems.append("an untested socket was recorded as tested")
    if variant_accepted["ports"]["untested_sockets"] != pair["sockets"]:
        problems.append("untested socket list changed")
    eligibility = variant_accepted["eligibility"]
    if eligibility["layout_eligible_derived"] or eligibility["catalog_layout_eligible"]:
        problems.append("variant became layout eligible without a tested pair")
    expected_draft = repo_relative(
        versioned_draft_path(variant_entry, index["catalog_version"], ROOT), ROOT
    )
    if variant_accepted["supersedes"]["path"] != expected_draft:
        problems.append("accepted record does not supersede the versioned draft")
    draft_sha = sha256_file(versioned_draft_path(variant_entry, index["catalog_version"], ROOT))
    if variant_accepted["supersedes"]["sha256"] != draft_sha:
        problems.append("accepted record cites a different draft hash")

    return {
        "issue": pair["issue"],
        "variant": pair["variant"],
        "base": pair["base"],
        "accepted_path": repo_relative(
            versioned_accepted_path(variant_entry, index["catalog_version"], ROOT), ROOT
        ),
        "poetics": variant_accepted["poetics"],
        "tested_sockets": variant_accepted["ports"]["tested_sockets"],
        "untested_sockets": variant_accepted["ports"]["untested_sockets"],
        "layout_eligible_derived": eligibility["layout_eligible_derived"],
        "catalog_layout_eligible": eligibility["catalog_layout_eligible"],
        "problems": problems,
    }


def main() -> int:
    index = load_verified_index(CURRENT_INDEX, ROOT)
    index_sha = sha256_file(CURRENT_INDEX)
    versions = {}
    for version in (*OLDER_VERSIONS, index["catalog_version"]):
        path = INDEX_DIR / f"godot_psx_room_kit-{version}.json"
        result = mp.validate_drafts(path, ROOT)
        versions[version] = {
            "index": repo_relative(path, ROOT),
            "valid": result["valid"],
            "draft_count": result["draft_count"],
            "errors": result["errors"],
        }

    variants = [check_variant(index, index_sha, pair) for pair in VARIANT_PAIRS]
    problems = [
        f"{variant['variant']}: {problem}"
        for variant in variants
        for problem in variant["problems"]
    ]
    problems += [
        f"validate {version} failed: {result['errors']}"
        for version, result in versions.items()
        if not result["valid"]
    ]
    report = {
        "valid": not problems,
        "catalog_version": index["catalog_version"],
        "library_index_sha256": index_sha,
        "validate": versions,
        "variants": variants,
        "problems": problems,
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
