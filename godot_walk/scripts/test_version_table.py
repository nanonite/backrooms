"""Tests for the global version table loader and adoption preview (issue #295)."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import version_table as vt
from deterministic_json import ROOT

ZERO_HASH = "0" * 64


def live_entry(**overrides: object) -> dict:
    entry = {
        "id": "catalog",
        "class": "live_catalog",
        "path": "godot_walk/room_catalog/catalog.json",
        "version_field": "catalog_version",
        "version": "0.15.0",
        "sha256": ZERO_HASH,
        "owner": "operator",
        "bump": "operator",
        "newest_only": True,
        "history_only": False,
    }
    entry.update(overrides)
    return entry


def valid_table() -> dict:
    return {
        "schema_version": 1,
        "table_version": 1,
        "catalog_id": "godot_psx_room_kit",
        "approved_by": "operator",
        "issue": 295,
        "comment_id": 0,
        "date": "2026-11-30",
        "entries": [live_entry()],
        "chain_releases": [],
        "known_versions": {"live_catalog": ["0.14.0", "0.15.0"]},
        "frozen": [],
        "exceptions": [],
        "excluded_classes": [],
    }


def write_table(path: Path, document: dict) -> Path:
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def test_live_table_loads() -> None:
    table = vt.load_table()
    assert table["catalog_id"] == "godot_psx_room_kit"
    assert table["table_version"] == 1
    assert table["entries"] == []


def test_load_a_valid_table(tmp_path: Path) -> None:
    target = write_table(tmp_path / "table.json", valid_table())
    table = vt.load_table(target, root=ROOT)
    assert table["entries"][0]["id"] == "catalog"
    assert vt.table_sha256(target) is not None


def test_reject_duplicate_id(tmp_path: Path) -> None:
    document = valid_table()
    document["entries"].append(copy.deepcopy(document["entries"][0]))
    target = write_table(tmp_path / "table.json", document)
    with pytest.raises(vt.VersionTableError, match="Duplicate entry id"):
        vt.load_table(target, root=ROOT)


def test_reject_unknown_class(tmp_path: Path) -> None:
    document = valid_table()
    document["entries"][0]["class"] = "mystery_class"
    target = write_table(tmp_path / "table.json", document)
    with pytest.raises(vt.VersionTableError, match="Unknown class"):
        vt.load_table(target, root=ROOT)


def test_reject_malformed_hash(tmp_path: Path) -> None:
    document = valid_table()
    document["entries"][0]["sha256"] = "not-a-hash"
    target = write_table(tmp_path / "table.json", document)
    with pytest.raises(vt.VersionTableError, match="sha256"):
        vt.load_table(target, root=ROOT)


def test_adopt_dry_run_is_idempotent_and_writes_nothing(capsys: pytest.CaptureFixture[str]) -> None:
    table_path = ROOT / vt.TABLE_PATH
    catalog_dir = ROOT / "godot_walk/room_catalog"
    table_before = table_path.read_bytes() if table_path.is_file() else None
    tree_before = {path.relative_to(ROOT) for path in catalog_dir.rglob("*")}

    assert vt.main(["adopt", "--dry-run"]) == 0
    first = capsys.readouterr().out
    assert vt.main(["adopt", "--dry-run"]) == 0
    second = capsys.readouterr().out

    assert first == second
    proposal = json.loads(first)
    assert proposal["table_version"] == 1
    assert proposal["entries"]

    tree_after = {path.relative_to(ROOT) for path in catalog_dir.rglob("*")}
    assert tree_after == tree_before
    assert (table_path.read_bytes() if table_path.is_file() else None) == table_before


def test_adopt_apply_is_refused(capsys: pytest.CaptureFixture[str]) -> None:
    assert vt.main(["adopt", "--apply"]) == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["valid"] is False
    assert "phase 2" in payload["error"]
