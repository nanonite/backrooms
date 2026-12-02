"""Tests for the measured chevron v2 acoustic overlay (#308)."""

from __future__ import annotations

import json

import module_acoustics_v4 as overlay
from deterministic_json import ROOT, sha256_file
from version_table import history_reader_index

HISTORY_INDEX = history_reader_index("godot_walk/scripts/module_acoustics_v4.py")


def _document() -> dict:
    return overlay.load_v4(ROOT)


def test_overlay_is_clean_and_covers_only_chevron_v2() -> None:
    assert overlay.check(HISTORY_INDEX) == []
    document = _document()
    assert document["schema_version"] == 4
    assert set(document["modules"]) == {f"{overlay.MODULE_ID}@1"}
    assert document["probe_method"]["module_count"] == 1
    assert document["relationship_to_v0.2.0"].startswith(
        "additive measured overlay"
    )


def test_measured_values_match_the_committed_probe_output() -> None:
    key = f"{overlay.MODULE_ID}@1"
    record = _document()["modules"][key]
    raw = json.loads((ROOT / overlay.PROBE_RESULTS).read_text(encoding="utf-8"))
    assert record["probe"]["provenance"] == "measured"
    for field in overlay.METRIC_FIELDS:
        assert record["probe"][field] == raw["modules"][key]["metrics"][field]
    assert record["probe"]["evidence"][0]["sha256"] == sha256_file(
        ROOT / overlay.PROBE_RESULTS
    )


def test_overlay_does_not_duplicate_a_pinned_legacy_measurement() -> None:
    legacy = json.loads((ROOT / overlay.LEGACY).read_text(encoding="utf-8"))
    assert not set(legacy["modules"]) & set(_document()["modules"])


def test_every_overlay_and_probe_pin_matches_its_bytes() -> None:
    for relative in (overlay.OUTPUT, overlay.PROBE_RESULTS):
        target = ROOT / relative
        pin = ROOT / f"{relative.as_posix()}.sha256"
        assert pin.read_text(encoding="ascii") == (
            f"{sha256_file(target)}  {target.name}\n"
        )
