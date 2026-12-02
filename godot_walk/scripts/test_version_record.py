"""Tests for the common version record pilot (issue #322)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import version_record as vr
import version_table as vt
from deterministic_json import ROOT, sha256_file

CATALOG = Path("godot_walk/room_catalog/catalog.json")
INDEX = vt.current_index()[0].relative_to(ROOT)
HISTORY_INDEX = Path(
    "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.14.0.json"
)
HISTORY_SNAPSHOT = Path(
    "godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-0.14.0.json"
)
ZERO_HASH = "0" * 64


def current_view() -> dict:
    return vr.export()


def test_current_pair_exports_one_catalog_and_one_index() -> None:
    view = current_view()
    assert view["table_version"] == vt.load_table()["table_version"]
    assert [record["artifact_id"] for record in view["records"]] == [
        CATALOG.as_posix(),
        INDEX.as_posix(),
    ]


def test_catalog_record_keeps_native_values_and_an_explicit_unknown() -> None:
    catalog = current_view()["records"][0]
    document = json.loads((ROOT / CATALOG).read_text(encoding="utf-8"))

    assert catalog["revision"] == vt.current_catalog_version()
    assert catalog["revision"] == document["catalog_version"]
    assert catalog["schema_version"] == document["schema_version"] == 1
    assert isinstance(catalog["schema_version"], int)
    assert catalog["producer_version"] == vr.UNKNOWN
    assert catalog["sha256"] == sha256_file(ROOT / CATALOG)
    assert catalog["inputs"] == []


def test_index_record_separates_format_revision_and_producer() -> None:
    index_record = current_view()["records"][1]
    index_path, document, digest = vt.current_index()

    assert index_record["artifact_id"] == index_path.relative_to(ROOT).as_posix()
    assert index_record["schema_version"] == document["schema_version"] == 1
    assert index_record["revision"] == document["catalog_version"]
    assert index_record["revision"] == vt.current_catalog_version()
    assert index_record["producer_version"] == document["index_generator_version"]
    assert index_record["sha256"] == digest
    assert index_record["inputs"] == [
        {
            "artifact_id": document["snapshot_path"],
            "revision": document["catalog_version"],
            "sha256": document["snapshot_sha256"],
        }
    ]


def test_current_pair_check_passes_against_the_stored_bytes() -> None:
    block = vr.check()

    assert block["exit_code"] == 0
    assert block["failures"] == []
    assert block["records_checked"] == 2
    assert block["table_version"] == vt.load_table()["table_version"]


def test_pinned_history_pair_reads_through_the_history_reader() -> None:
    view = vr.export(HISTORY_INDEX)
    catalog, index_record = view["records"]

    assert view["table_version"] == vt.load_table()["table_version"]
    assert catalog["artifact_id"] == HISTORY_SNAPSHOT.as_posix()
    assert catalog["revision"] == "0.14.0"
    assert catalog["producer_version"] == vr.UNKNOWN
    assert index_record["artifact_id"] == HISTORY_INDEX.as_posix()
    assert index_record["revision"] == "0.14.0"
    assert index_record["producer_version"] == "library-index-0.1.0"
    assert index_record["sha256"] == sha256_file(ROOT / HISTORY_INDEX)
    assert index_record["inputs"][0]["artifact_id"] == HISTORY_SNAPSHOT.as_posix()
    assert index_record["inputs"][0]["sha256"] == catalog["sha256"]

    block = vr.check(HISTORY_INDEX)
    assert block["exit_code"] == 0
    assert block["failures"] == []


def test_history_reader_rejects_a_pinned_snapshot_hash_mismatch(tmp_path: Path) -> None:
    document = json.loads((ROOT / HISTORY_INDEX).read_text(encoding="utf-8"))
    document["snapshot_sha256"] = ZERO_HASH
    tampered = tmp_path / HISTORY_INDEX.name
    tampered.write_text(json.dumps(document), encoding="utf-8")

    block = vr.check(tampered)

    assert block["exit_code"] == 1
    assert block["records_checked"] == 0
    assert [failure["code"] for failure in block["failures"]] == [
        "artifact_unavailable"
    ]
    assert "hash changed" in block["failures"][0]["found"]


def test_check_rejects_a_catalog_hash_mismatch() -> None:
    view = current_view()
    view["records"][0]["sha256"] = ZERO_HASH

    block = vr.check(record=view)

    assert block["exit_code"] == 1
    assert any(
        failure["code"] == "artifact_hash_mismatch"
        and failure["path"] == CATALOG.as_posix()
        for failure in block["failures"]
    )


def test_check_rejects_a_pinned_input_hash_mismatch() -> None:
    view = current_view()
    view["records"][1]["inputs"][0]["sha256"] = ZERO_HASH

    block = vr.check(record=view)

    assert block["exit_code"] == 1
    assert any(
        failure["code"] == "input_hash_mismatch" for failure in block["failures"]
    )


def test_check_rejects_a_record_without_the_common_fields() -> None:
    view = current_view()
    del view["records"][0]["producer_version"]

    block = vr.check(record=view)

    assert block["exit_code"] == 1
    assert any(
        failure["code"] == "record_field_missing" for failure in block["failures"]
    )


def test_export_and_check_write_no_file() -> None:
    catalog_before = (ROOT / CATALOG).read_bytes()
    index_before = (ROOT / INDEX).read_bytes()

    vr.export()
    vr.check()

    assert (ROOT / CATALOG).read_bytes() == catalog_before
    assert (ROOT / INDEX).read_bytes() == index_before


def test_cli_exports_and_checks_the_current_pair(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert vr.main(["export"]) == 0
    view = json.loads(capsys.readouterr().out)
    assert len(view["records"]) == 2

    assert vr.main(["check"]) == 0
    block = json.loads(capsys.readouterr().out)
    assert block["exit_code"] == 0
