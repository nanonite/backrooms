"""Tests for the library module -> acoustic table (#200)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import module_acoustics
from deterministic_json import ROOT
from gmap_library import load_library
from gmap_palette_registry import ACOUSTIC_TAGS
from module_acoustics import check, document_bytes, mapping_document

HISTORY_INDEX = (
    ROOT / "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.5.0.json"
)


def test_committed_module_acoustics_match_accepted_poetics():
    library = load_library(HISTORY_INDEX)
    assert check(library) == []
    document = mapping_document(library)
    expected = {f"{module.module_id}@{module.version}" for module in library.modules}
    assert set(document["modules"]) == expected
    for key, record in document["modules"].items():
        assert record["acoustic"] in (*ACOUSTIC_TAGS, "default"), key
        poetics = record["poetics"]
        assert (ROOT / poetics["path"]).is_file(), key
        assert poetics["sha256"]


def test_history_output_stays_byte_identical():
    library = load_library(HISTORY_INDEX)
    committed = (ROOT / module_acoustics.OUTPUT).read_bytes()
    assert document_bytes(library) == committed


def test_no_live_index_constant_remains():
    assert not hasattr(module_acoustics, "INDEX")
    assert "godot_psx_room_kit-0.5.0.json" not in Path(
        module_acoustics.__file__
    ).read_text(encoding="utf-8")


def test_legacy_generate_requires_an_explicit_index():
    with pytest.raises(SystemExit):
        module_acoustics.main(["generate"])


def test_legacy_check_reads_the_explicit_history_index():
    assert module_acoustics.main(["check", "--index", str(HISTORY_INDEX)]) == 0
