"""Tests for the fifteen-module chain-4 acoustic sidecar (#317)."""

from __future__ import annotations

import json

import module_acoustics_v7 as acoustics
from deterministic_json import ROOT, sha256_file

CORRIDOR_KEY = "video_2671b32f256a4ee7_chevron_corridor_v2_north_south_socket_v1@1"
CROSS_KEY = "video_61b91dbeb9026dc7_chevron_cross_corridor_v2_north_south_socket_v1@1"


def test_document_is_clean_and_covers_fifteen_current_chain_modules() -> None:
    assert acoustics.check(ROOT) == []
    target = acoustics.output_path(ROOT)
    document = json.loads(target.read_text(encoding="utf-8"))
    assert document["schema_version"] == 7
    from version_table import current_index

    current_index_path, _, _ = current_index()
    assert (
        document["source_index"]["path"]
        == current_index_path.relative_to(ROOT).as_posix()
    )
    assert len(document["modules"]) == 15
    assert document["operator_listening"] == "pending"


def test_source_index_is_derived_from_the_current_catalog() -> None:
    from version_table import current_index

    index_path, _, _ = current_index()
    document = acoustics.build_document()
    assert document["source_index"]["path"] == index_path.relative_to(ROOT).as_posix()


def test_thirteen_prior_probe_records_are_carried_forward_unchanged() -> None:
    previous_path = ROOT / acoustics.PREDECESSOR
    previous = json.loads(previous_path.read_text(encoding="utf-8"))
    current = json.loads(acoustics.output_path(ROOT).read_text(encoding="utf-8"))
    for key, prior in previous["modules"].items():
        record = current["modules"][key]
        assert record["probe"] == prior["probe"]
        assert record["measurement_carry_forward"]["values_changed"] is False


def test_chevron_probe_results_are_copied_unchanged_and_not_called_listening() -> None:
    current = json.loads(acoustics.output_path(ROOT).read_text(encoding="utf-8"))
    for key, path in zip((CORRIDOR_KEY, CROSS_KEY), acoustics.PROBE_RESULTS):
        source = json.loads((ROOT / path).read_text(encoding="utf-8"))
        raw = source["modules"][key]
        record = current["modules"][key]
        for field in acoustics.METRIC_FIELDS:
            assert record["probe"][field] == raw["metrics"][field]
        assert record["probe"]["provenance"] == "measured"
        assert record["probe"]["evidence"] == [
            {"path": path.as_posix(), "sha256": sha256_file(ROOT / path)}
        ]
        assert record["measurement_carry_forward"]["values_changed"] is False


def test_document_and_detached_pin_match_their_bytes() -> None:
    target = acoustics.output_path(ROOT)
    pin = ROOT / f"{target.relative_to(ROOT).as_posix()}.sha256"
    assert pin.read_text(encoding="ascii") == f"{sha256_file(target)}  {target.name}\n"
