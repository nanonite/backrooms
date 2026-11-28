"""Tests for the one accepted-metadata lookup used by map readers (issue 304)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from deterministic_json import ROOT, sha256_file
from gmap_library import load_library
from library_index import load_verified_index
from module_metadata_lookup import resolve_accepted_metadata
from module_poetics_paths import SOURCE_ROOM_PREFIX

INDEX_011 = (
    ROOT / "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json"
)
INDEX_SHA = "a" * 64
OTHER_SHA = "b" * 64
ROOM_DIR = SOURCE_ROOM_PREFIX + "video-0123456789abcdef/rooms/lookup-room-v1"
ENTRY = {
    "module_id": "video_0123456789abcdef_lookup_room_v1",
    "version": 1,
    "room_dir": ROOM_DIR,
}


def write_record(path: Path, sha256: str, status: str = "operator_accepted") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "module_id": ENTRY["module_id"],
                "version": 1,
                "metadata_status": status,
                "library_index": {
                    "path": "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.11.0.json",
                    "sha256": sha256,
                },
            }
        ),
        encoding="utf-8",
    )


def test_versioned_accepted_record_for_the_index_is_read(tmp_path):
    path = tmp_path / ROOM_DIR / "module_poetics_v2.0.11.0.json"
    write_record(path, INDEX_SHA)
    resolved = resolve_accepted_metadata(ENTRY, "0.11.0", INDEX_SHA, tmp_path)
    assert resolved.found and resolved.path == path
    assert resolved.record["metadata_status"] == "operator_accepted"
    assert resolved.reason == ""


def test_missing_accepted_record_means_not_usable(tmp_path):
    draft = tmp_path / ROOM_DIR / "module_poetics_v1.json"
    draft.parent.mkdir(parents=True)
    draft.write_text("{}", encoding="utf-8")
    resolved = resolve_accepted_metadata(ENTRY, "0.11.0", INDEX_SHA, tmp_path)
    assert not resolved.found and resolved.path is None and resolved.record is None
    assert "no accepted metadata record for catalog version 0.11.0" in resolved.reason
    assert "v1 draft" in resolved.reason


def test_an_older_version_is_never_read(tmp_path):
    older = tmp_path / ROOM_DIR / "module_poetics_v2.0.10.0.json"
    older.parent.mkdir(parents=True)
    older.write_text("not json: an older record must never be opened", encoding="utf-8")
    draft = tmp_path / ROOM_DIR / "module_poetics_v1.json"
    draft.write_text("{}", encoding="utf-8")
    resolved = resolve_accepted_metadata(ENTRY, "0.11.0", INDEX_SHA, tmp_path)
    assert not resolved.found and resolved.path is None
    assert "catalog version 0.11.0" in resolved.reason


def test_a_fixed_name_bound_to_another_index_is_not_usable(tmp_path):
    first = tmp_path / ROOM_DIR / "module_poetics_v2.json"
    write_record(first, OTHER_SHA)
    resolved = resolve_accepted_metadata(ENTRY, "0.11.0", INDEX_SHA, tmp_path)
    assert not resolved.found and resolved.path == first
    assert "is bound to" in resolved.reason and "0.11.0" in resolved.reason


def test_the_first_accepted_record_is_read_when_it_is_bound_to_this_index(tmp_path):
    first = tmp_path / ROOM_DIR / "module_poetics_v2.json"
    write_record(first, INDEX_SHA)
    resolved = resolve_accepted_metadata(ENTRY, "0.5.0", INDEX_SHA, tmp_path)
    assert resolved.found and resolved.path == first and resolved.reason == ""


def test_an_unusable_versioned_record_never_falls_back_to_the_fixed_name(tmp_path):
    versioned = tmp_path / ROOM_DIR / "module_poetics_v2.0.11.0.json"
    write_record(versioned, INDEX_SHA, status="draft_mechanical")
    fixed = tmp_path / ROOM_DIR / "module_poetics_v2.json"
    write_record(fixed, INDEX_SHA)
    resolved = resolve_accepted_metadata(ENTRY, "0.11.0", INDEX_SHA, tmp_path)
    assert not resolved.found and resolved.path == versioned
    assert "is not operator_accepted" in resolved.reason


def is_versioned_011_record(path: str) -> bool:
    """A source or kit record written for catalog 0.11.0 (issue 309 adds kit names)."""
    return path.endswith(("module_poetics_v2.0.11.0.json", "-v1.0.11.0.accepted.json"))


def test_catalog_011_reads_the_versioned_record_and_rejects_older_bindings():
    lib = load_library(INDEX_011)
    chevron = next(
        m
        for m in lib.modules
        if m.module_id
        == "video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1"
    )
    assert chevron.layout_usable and chevron.usability_reason == ""
    assert chevron.metadata_record["path"].endswith("module_poetics_v2.0.11.0.json")
    for module in lib.modules:
        if module.module_id == chevron.module_id:
            continue
        assert module.metadata_record is None or is_versioned_011_record(
            module.metadata_record["path"]
        )
    missing = next(
        m
        for m in lib.modules
        if m.module_id
        == "video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1"
    )
    assert not missing.layout_usable and missing.metadata_record is None
    assert "no accepted metadata record for catalog version 0.11.0" in (
        missing.usability_reason
    )


INDEX_014 = (
    ROOT / "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.14.0.json"
)
INDEX_015 = (
    ROOT / "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.15.0.json"
)


def test_chevron_socket_variants_are_accepted_but_stay_untested_and_ineligible():
    """#317 classifies both variants without promoting their untested sockets."""
    index = load_verified_index(INDEX_014, ROOT)
    index_sha = sha256_file(INDEX_014)
    variants = (
        "video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1",
        "video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1",
    )
    for module_id in variants:
        entry = next(m for m in index["modules"] if m["module_id"] == module_id)
        resolved = resolve_accepted_metadata(entry, "0.14.0", index_sha, ROOT)
        assert resolved.found, resolved.reason
        record = resolved.record
        assert record["ports"]["tested_sockets"] == []
        assert record["ports"]["untested_sockets"] == ["north", "south"]
        assert record["eligibility"] == {
            "catalog_layout_eligible": False,
            "layout_eligible_derived": False,
        }


def test_chevron_variants_are_layout_usable_only_through_the_tested_pair():
    library = load_library(INDEX_015)
    variants = {
        "video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1": {
            "tested": {"north"},
            "untested": {"south"},
        },
        "video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1": {
            "tested": {"south"},
            "untested": {"north"},
        },
    }
    modules = {module.module_id: module for module in library.modules}
    pairs = set(variants)
    for module_id, expected in variants.items():
        module = modules[module_id]
        assert module.layout_usable and module.usability_reason == ""
        assert module.tested_socket_count == 1
        assert {socket.socket_id for socket in module.sockets if socket.tested} == expected["tested"]
        assert {socket.socket_id for socket in module.sockets if not socket.tested} == expected["untested"]
        assert module.metadata_record is not None
        entry = next(item for item in load_verified_index(INDEX_015, ROOT)["modules"] if item["module_id"] == module_id)
        resolved = resolve_accepted_metadata(entry, "0.15.0", sha256_file(INDEX_015), ROOT)
        assert resolved.found, resolved.reason
        assert resolved.record["eligibility"]["layout_eligible_derived"] is True
        assert resolved.record["eligibility"]["catalog_layout_eligible"] is True
    index = load_verified_index(INDEX_015, ROOT)
    pair = next(item for item in index["connector_pairs"] if item["id"] == "chevron_corridor_v2_north__chevron_cross_v2_south_v1")
    assert {endpoint[0] for endpoint in (pair["from"], pair["to"])} == pairs
