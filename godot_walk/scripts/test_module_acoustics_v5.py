"""Tests for the full-set chain-2 acoustic document (#311)."""

from __future__ import annotations

import json

import module_acoustics_v5 as acoustics
from deterministic_json import ROOT, sha256_file
from version_table import history_reader_index

HISTORY_INDEX = history_reader_index("godot_walk/scripts/module_acoustics_v5.py")


def _document() -> dict:
    return acoustics.load_v5(ROOT)


def test_document_is_clean_and_covers_all_twelve_modules() -> None:
    assert acoustics.check(HISTORY_INDEX) == []
    document = _document()
    assert document["schema_version"] == 5
    expected = {
        f"{module.module_id}@{module.version}"
        for module in acoustics.chain2_profiles(HISTORY_INDEX)
    }
    assert set(document["modules"]) == expected
    assert len(document["modules"]) == 12
    assert document["source_index"]["path"].endswith("godot_psx_room_kit-0.12.0.json")


def test_every_measured_value_is_copied_forward_unchanged() -> None:
    document = _document()
    sources = {}
    for relative in acoustics.MEASUREMENT_SOURCES:
        frozen = json.loads((ROOT / relative).read_text(encoding="utf-8"))
        for key, record in frozen["modules"].items():
            sources[key] = record
    for key, record in document["modules"].items():
        carried = record["measurement_carry_forward"]
        assert carried["module_key"] == key
        assert carried["values_changed"] is False
        for field in acoustics.METRIC_FIELDS:
            assert record["probe"][field] == sources[key]["probe"][field]


def test_poetics_and_profile_references_point_at_chain_two() -> None:
    for module in acoustics.chain2_profiles(HISTORY_INDEX):
        key = f"{module.module_id}@{module.version}"
        record = _document()["modules"][key]
        assert record["poetics"] == module.record["poetics_ref"]
        assert "0.12.0" in record["poetics"]["path"]
        assert record["profile"]["path"] == module.path.resolve().relative_to(
            ROOT.resolve()
        ).as_posix()


def test_chevron_v2_now_resolves_the_carpet_acoustic() -> None:
    previous = json.loads(
        (ROOT / acoustics.EXTENSION).read_text(encoding="utf-8")
    )
    key = "video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1@1"
    assert previous["modules"][key]["acoustic"] == "default"
    record = _document()["modules"][key]
    assert record["acoustic"] == "carpet"
    assert record["evidence"] == ["carpet_floor"]
    for field in acoustics.METRIC_FIELDS:
        assert record["probe"][field] == previous["modules"][key]["probe"][field]


def test_document_and_pin_match_their_bytes() -> None:
    target = ROOT / acoustics.OUTPUT
    pin = ROOT / f"{acoustics.OUTPUT.as_posix()}.sha256"
    assert pin.read_text(encoding="ascii") == f"{sha256_file(target)}  {target.name}\n"
