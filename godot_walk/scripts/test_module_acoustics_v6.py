"""Tests for the full-set chain-3 acoustic document (#318)."""

from __future__ import annotations

import json

import module_acoustics_v6 as acoustics
from deterministic_json import ROOT, sha256_file
from version_table import history_reader_index

HISTORY_INDEX = history_reader_index("godot_walk/scripts/module_acoustics_v6.py")


def _document() -> dict:
    return acoustics.load_v6(ROOT)


def test_document_is_clean_and_covers_all_thirteen_modules() -> None:
    assert acoustics.check(HISTORY_INDEX) == []
    document = _document()
    assert document["schema_version"] == 6
    assert len(document["modules"]) == 13
    assert document["source_index"]["path"].endswith("godot_psx_room_kit-0.14.0.json")


def test_every_measured_value_is_copied_forward_unchanged() -> None:
    document = _document()
    sources = {}
    for relative in acoustics.MEASUREMENT_SOURCES:
        frozen = json.loads((ROOT / relative).read_text(encoding="utf-8"))
        for key, record in frozen["modules"].items():
            sources[key] = record
    for key, record in document["modules"].items():
        if key == acoustics.WOODEN_KEY:
            continue
        carried = record["measurement_carry_forward"]
        assert carried["module_key"] == key
        assert carried["values_changed"] is False
        for field in acoustics.METRIC_FIELDS:
            assert record["probe"][field] == sources[key]["probe"][field]


def test_wooden_hall_copies_the_committed_probe_result() -> None:
    document = _document()
    record = document["modules"][acoustics.WOODEN_KEY]
    raw = json.loads((ROOT / acoustics.WOODEN_PROBE).read_text(encoding="utf-8"))
    metrics = raw["modules"][acoustics.WOODEN_KEY]["metrics"]
    for field in acoustics.METRIC_FIELDS:
        assert record["probe"][field] == metrics[field]
    assert record["probe"]["provenance"] == "measured"
    assert record["probe"]["evidence"] == [
        {
            "path": acoustics.WOODEN_PROBE.as_posix(),
            "sha256": sha256_file(ROOT / acoustics.WOODEN_PROBE),
        }
    ]
    carried = record["measurement_carry_forward"]
    assert carried["values_changed"] is False
    assert carried["source"] == acoustics.WOODEN_PROBE.as_posix()


def test_poetics_and_profile_references_point_at_chain_three() -> None:
    from backfill_module_profiles import CHAIN3_HISTORY_INDEX, expected_profiles_v3
    from library_index import load_verified_index

    snapshot = load_verified_index(ROOT / CHAIN3_HISTORY_INDEX, ROOT)["snapshot_sha256"]
    for module in expected_profiles_v3(ROOT):
        key = f"{module.module_id}@{module.version}"
        record = _document()["modules"][key]
        assert record["poetics"] == module.record["poetics_ref"]
        poetics = json.loads(
            (ROOT / record["poetics"]["path"]).read_text(encoding="utf-8")
        )
        assert poetics["catalog_snapshot_sha256"] == snapshot
        assert record["profile"]["path"] == module.path.resolve().relative_to(
            ROOT.resolve()
        ).as_posix()


def test_document_and_pin_match_their_bytes() -> None:
    target = ROOT / acoustics.OUTPUT
    pin = ROOT / f"{acoustics.OUTPUT.as_posix()}.sha256"
    assert pin.read_text(encoding="ascii") == f"{sha256_file(target)}  {target.name}\n"
