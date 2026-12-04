"""Tests for the global version table loader, baseline and check (issue #295)."""

from __future__ import annotations

import copy
import datetime
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import library_index_pins as pins_module
import version_table as vt
from deterministic_json import ROOT, sha256_file

ZERO_HASH = "0" * 64
COMMENT_ID = 755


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
        "comment_id": COMMENT_ID,
        "date": "2026-11-30",
        "entries": [live_entry()],
        "chain_releases": [],
        "known_versions": {"live_catalog": ["0.14.0", "0.15.0"]},
        "frozen": [],
        "exceptions": [],
        "history_readers": [],
        "excluded_classes": [],
        "approval_issues": [295],
    }


def baseline_table() -> dict:
    """The adopted table, deep-copied so a test cannot change the file."""
    return copy.deepcopy(vt.load_table())


def write_table(path: Path, document: dict) -> Path:
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def write_pin(table: Path, digest: str) -> Path:
    pin = table.with_name(table.name + vt.PIN_SUFFIX)
    pin.write_text(f"{digest}  {table.name}\n", encoding="utf-8")
    return pin


def pin_for(relative: str) -> dict:
    return {
        "path": relative,
        "sha256": sha256_file(ROOT / relative),
        "library_index_sha256": ZERO_HASH,
        "reason": "fixture pin",
        "issue": 336,
        "approved_by": "operator",
        "date": "2026-12-03",
    }


def write_pins(path: Path, pins: list[dict]) -> Path:
    path.write_text(
        json.dumps({"schema_version": 1, "pins": pins}), encoding="utf-8"
    )
    return path


# --- loader ------------------------------------------------------------------------


def test_live_table_loads() -> None:
    table = vt.load_table()
    assert table["catalog_id"] == "godot_psx_room_kit"
    assert isinstance(table["table_version"], int)
    assert table["table_version"] >= 1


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


# --- adoption ----------------------------------------------------------------------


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


def test_adopt_apply_requires_a_comment_id(capsys: pytest.CaptureFixture[str]) -> None:
    assert vt.main(["adopt", "--apply"]) == 2
    payload = json.loads(capsys.readouterr().out)
    assert payload["valid"] is False
    assert "comment id" in payload["error"]
    assert vt.main(["adopt", "--apply", "--comment-id", "0"]) == 2
    assert json.loads(capsys.readouterr().out)["valid"] is False


def test_adopt_apply_writes_a_baseline_that_passes_the_check(tmp_path: Path) -> None:
    target = tmp_path / "table.json"
    document = vt.apply_baseline(COMMENT_ID, table_path=target)

    assert document["table_version"] == 1
    assert document["comment_id"] == COMMENT_ID
    assert document["entries"]
    assert vt.load_table(target, root=ROOT) == document
    assert (tmp_path / "table.json.sha256").is_file()
    block = vt.check(table_path=target)
    assert block["exit_code"] == 0, block["failures"]


def test_adopt_apply_refuses_to_replace_a_baseline(tmp_path: Path) -> None:
    target = write_table(tmp_path / "table.json", baseline_table())
    with pytest.raises(vt.VersionTableError, match="already holds a baseline"):
        vt.apply_baseline(COMMENT_ID, table_path=target)


# --- the adopted baseline ----------------------------------------------------------


def test_baseline_derives_catalog_version_instead_of_storing_it() -> None:
    table = vt.load_table()
    assert table["comment_id"] >= 1
    assert table["frozen"]
    assert table["entries"]
    assert not [
        entry for entry in table["entries"] if entry["version_field"] == "catalog_version"
    ]
    assert vt.current_catalog_version() in table["known_versions"]["live_catalog"]
    assert "library_index" not in table["known_versions"]
    index_path, index, digest = vt.current_index()
    assert index_path.name == f"{table['catalog_id']}-{vt.current_catalog_version()}.json"
    assert index["catalog_version"] == vt.current_catalog_version()
    assert len(digest) == 64


def test_index_entry_is_derived_from_the_current_catalog() -> None:
    table = vt.load_table()
    raw = {entry["id"]: entry for entry in table["entries"]}["library_index_generator"]
    index_path, index, _ = vt.current_index()
    generator = vt.resolve_entry(raw)

    assert "path" not in raw and "path_glob" not in raw and "path_globs" not in raw
    assert "sha256" not in raw
    assert raw["version"] == index["index_generator_version"]
    assert generator["path"] == index_path.relative_to(ROOT).as_posix()
    assert generator["version"] == index["index_generator_version"]


def test_index_entry_follows_a_simulated_catalog_version_change(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    catalog = tmp_path / "catalog.json"
    catalog.write_text(
        json.dumps({"catalog_id": "godot_psx_room_kit", "catalog_version": "0.16.0"}),
        encoding="utf-8",
    )
    index_dir = tmp_path / "library_index"
    index_dir.mkdir()
    bumped = index_dir / "godot_psx_room_kit-0.16.0.json"
    bumped.write_text(
        json.dumps({"index_generator_version": "library-index-0.1.0"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(vt, "CATALOG_PATH", catalog)
    monkeypatch.setattr(vt, "INDEX_DIR", index_dir)
    # This test isolates the index derivation; the chain guard needs the real
    # repository and is covered by the chain tests.
    monkeypatch.setattr(vt, "_chain_failures", lambda root, table: [])

    table = vt.load_table()
    raw = {entry["id"]: entry for entry in table["entries"]}["library_index_generator"]
    generator = vt.resolve_entry(raw)

    assert generator["path"] == bumped.as_posix()
    assert generator["version"] == "library-index-0.1.0"
    block = vt.check()
    assert block["exit_code"] == 0, block["failures"]


def test_check_fails_closed_when_the_derived_index_is_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    catalog = tmp_path / "catalog.json"
    catalog.write_text(
        json.dumps({"catalog_id": "godot_psx_room_kit", "catalog_version": "0.17.0"}),
        encoding="utf-8",
    )
    index_dir = tmp_path / "library_index"
    index_dir.mkdir()
    monkeypatch.setattr(vt, "CATALOG_PATH", catalog)
    monkeypatch.setattr(vt, "INDEX_DIR", index_dir)

    block = vt.check()

    assert block["exit_code"] == 2
    assert [failure["code"] for failure in block["failures"]] == ["table_invalid"]
    assert "0.17.0" in block["failures"][0]["found"]


# --- the check ---------------------------------------------------------------------


def test_check_passes_on_the_live_baseline() -> None:
    block = vt.check()
    assert block["failures"] == []
    assert block["exit_code"] == 0
    assert block["table_version"] == vt.load_table()["table_version"]
    assert block["entries_checked"] == len(vt.load_table()["entries"])


def test_check_reports_a_wrong_version(tmp_path: Path) -> None:
    document = baseline_table()
    entry = next(item for item in document["entries"] if item["id"] == "layout_schema")
    entry["version"] = "7"
    target = write_table(tmp_path / "table.json", document)

    block = vt.check(table_path=target)

    assert block["exit_code"] == 1
    assert any(
        failure["code"] == "version_mismatch"
        and failure["path"] == entry["path"]
        and failure["found"] == "1"
        for failure in block["failures"]
    )


def test_check_reports_a_changed_frozen_file(tmp_path: Path) -> None:
    document = baseline_table()
    document["frozen"][0]["sha256"] = ZERO_HASH
    target = write_table(tmp_path / "table.json", document)

    block = vt.check(table_path=target)

    assert block["exit_code"] == 1
    assert any(
        failure["code"] == "frozen_changed"
        and failure["path"] == document["frozen"][0]["path"]
        for failure in block["failures"]
    )


def test_check_reports_a_changed_table_hash(tmp_path: Path) -> None:
    document = baseline_table()
    target = write_table(tmp_path / "table.json", document)
    write_pin(target, ZERO_HASH)

    block = vt.check(table_path=target)

    assert block["exit_code"] == 1
    assert any(failure["code"] == "table_hash_changed" for failure in block["failures"])


def test_check_reports_a_placeholder_comment_id(tmp_path: Path) -> None:
    document = baseline_table()
    document["comment_id"] = 0
    target = write_table(tmp_path / "table.json", document)

    block = vt.check(table_path=target)

    assert block["exit_code"] == 1
    assert any(failure["code"] == "comment_missing" for failure in block["failures"])


def test_check_fails_a_pin_on_a_live_artifact(tmp_path: Path) -> None:
    document = baseline_table()
    target = write_table(tmp_path / "table.json", document)
    pins = write_pins(
        tmp_path / "pins.json",
        [pin_for("godot_walk/room_catalog/catalog.json")],
    )

    block = vt.check(table_path=target, pins_path=pins)

    assert block["exit_code"] == 1
    assert any(
        failure["code"] == "pin_on_live_artifact"
        and failure["path"] == "godot_walk/room_catalog/catalog.json"
        for failure in block["failures"]
    )


def test_check_passes_a_pin_on_a_frozen_artifact(tmp_path: Path) -> None:
    document = baseline_table()
    frozen = document["frozen"][0]
    target = write_table(tmp_path / "table.json", document)
    pin = pin_for(frozen["path"])
    pin["sha256"] = frozen["sha256"]
    pins = write_pins(tmp_path / "pins.json", [pin])

    block = vt.check(table_path=target, pins_path=pins)

    assert block["exit_code"] == 0, block["failures"]
    assert not [failure for failure in block["failures"] if failure["code"].startswith("pin_")]


def test_check_fails_a_malformed_pin_register(tmp_path: Path) -> None:
    document = baseline_table()
    target = write_table(tmp_path / "table.json", document)
    pins = tmp_path / "pins.json"
    pins.write_text("{not json", encoding="utf-8")

    block = vt.check(table_path=target, pins_path=pins)

    assert block["exit_code"] == 1
    assert [failure["code"] for failure in block["failures"]] == ["pin_register_invalid"]


def test_frozen_records_moves_a_valid_pin_to_frozen(tmp_path: Path) -> None:
    document = baseline_table()
    frozen = document["frozen"][0]
    pin = pin_for(frozen["path"])
    pin["sha256"] = frozen["sha256"]
    pins = write_pins(tmp_path / "pins.json", [pin])

    records = pins_module.frozen_records(document, 4, ROOT, pins)

    assert records == [{
        "path": frozen["path"],
        "sha256": frozen["sha256"],
        "reason": "fixture pin",
        "since_table_version": 4,
        "issue": 336,
        "approved_by": "operator",
    }]


def test_the_pin_register_is_frozen_and_not_a_live_entry() -> None:
    table = vt.load_table()
    assert not [entry for entry in table["entries"] if entry["id"] == "library_index_pins"]
    frozen = {record["path"]: record for record in table["frozen"]}
    record = frozen["godot_walk/room_catalog/library_index_pins.json"]
    assert record["reason"].strip()
    assert record["sha256"] == sha256_file(ROOT / record["path"])
    block = vt.check()
    assert block["exit_code"] == 0, block["failures"]


def test_check_fails_closed_on_a_missing_table(tmp_path: Path) -> None:
    block = vt.check(table_path=tmp_path / "absent.json")
    assert block["exit_code"] == 2
    assert block["table_version"] is None
    assert [failure["code"] for failure in block["failures"]] == ["table_invalid"]


# --- exceptions --------------------------------------------------------------------


def exception_row(**overrides: object) -> dict:
    row = {
        "path": "godot_walk/source_library/batches/issue-195.json",
        "retired_literal": "godot_psx_room_kit-0.5.0.json",
        "reason": "The issue-195 batch is a historical replay.",
        "issue": 321,
        "approved_by": "operator",
        "expires": "never",
    }
    row.update(overrides)
    return row


def test_check_accepts_an_exception_that_names_its_phase_issue(tmp_path: Path) -> None:
    document = baseline_table()
    document["exceptions"] = [*document["exceptions"], exception_row()]
    target = write_table(tmp_path / "table.json", document)

    block = vt.check(table_path=target)

    assert block["exit_code"] == 0, block["failures"]


def test_check_fails_an_expired_exception(tmp_path: Path) -> None:
    document = baseline_table()
    document["exceptions"] = [
        *document["exceptions"],
        exception_row(expires="2020-01-01"),
    ]
    target = write_table(tmp_path / "table.json", document)

    block = vt.check(table_path=target)

    assert block["exit_code"] == 1
    assert any(failure["code"] == "exception_expired" for failure in block["failures"])


def test_check_fails_closed_when_an_exception_has_no_phase_issue(tmp_path: Path) -> None:
    document = baseline_table()
    document["exceptions"] = [exception_row(issue=0)]
    target = write_table(tmp_path / "table.json", document)

    block = vt.check(table_path=target)

    assert block["exit_code"] == 2
    assert [failure["code"] for failure in block["failures"]] == ["table_invalid"]
    assert "issue" in block["failures"][0]["found"]


def test_check_accepts_a_phase_label_expiry(tmp_path: Path) -> None:
    document = baseline_table()
    document["exceptions"] = [
        *document["exceptions"],
        exception_row(expires="phase-3a"),
    ]
    target = write_table(tmp_path / "table.json", document)

    block = vt.check(table_path=target)

    assert block["exit_code"] == 0, block["failures"]


def test_check_fails_an_unreadable_expiry(tmp_path: Path) -> None:
    document = baseline_table()
    document["exceptions"] = [
        *document["exceptions"],
        exception_row(expires="when phase 3a lands"),
    ]
    target = write_table(tmp_path / "table.json", document)

    block = vt.check(table_path=target)

    assert block["exit_code"] == 1
    assert [failure["code"] for failure in block["failures"]] == ["exception_expires_invalid"]


def test_live_baseline_has_no_exception_rows() -> None:
    table = vt.load_table()

    assert not [row for row in table["exceptions"] if row["issue"] == 311]
    assert table["exceptions"] == []
    assert table["approval_issues"] == [216, 217, 218, 219, 311]
    assert vt.check()["exit_code"] == 0


def test_phase_3b_exception_rows_are_gone() -> None:
    table = vt.load_table()
    retired = {row["path"] for row in table["exceptions"]}
    assert "godot_walk/scripts/template_batch_ingest.py" not in retired
    assert "godot_walk/scripts/module_acoustics.py" not in retired
    assert "godot_walk/scripts/module_acoustics_v2.py" not in retired
    assert vt.check()["exit_code"] == 0


def test_phase_3a_exception_rows_are_gone() -> None:
    table = vt.load_table()
    retired = {row["path"] for row in table["exceptions"]}
    assert "godot_walk/scripts/module_poetics.py" not in retired
    assert "godot_walk/scripts/backfill_module_profiles.py" not in retired
    assert "DEFAULT_INDEX" not in (
        ROOT / "godot_walk/scripts/module_poetics.py"
    ).read_text(encoding="utf-8")
    backfill = (ROOT / "godot_walk/scripts/backfill_module_profiles.py").read_text(
        encoding="utf-8"
    )
    assert vt.current_index()[0].name not in backfill
    assert "CATALOG_VERSION = " not in backfill


# --- phase 9 history readers --------------------------------------------------------

INDEX_LITERAL = re.compile(r"godot_psx_room_kit-[0-9]+\.[0-9]+\.[0-9]+\.json")


def test_history_readers_name_only_historical_indexes() -> None:
    table = vt.load_table()
    rows = table["history_readers"]
    assert rows
    current = vt.current_catalog_version()
    for row in rows:
        assert row["catalog_version"] != current
        assert (ROOT / row["path"]).is_file()
        artifact = ROOT / row["artifact"]
        assert artifact.is_file()
        document = json.loads(artifact.read_text(encoding="utf-8"))
        assert document["catalog_version"] == row["catalog_version"]
    assert vt.check()["exit_code"] == 0


def test_no_live_script_names_a_hardcoded_library_index() -> None:
    table = vt.load_table()
    allowed = {row["path"] for row in table["history_readers"]}
    offenders: dict[str, list[str]] = {}
    for path in sorted((ROOT / "godot_walk/scripts").glob("*.py")):
        relative = path.relative_to(ROOT).as_posix()
        if relative in allowed or path.name.startswith("test_"):
            continue
        matches = INDEX_LITERAL.findall(path.read_text(encoding="utf-8"))
        if matches:
            offenders[relative] = matches
    assert offenders == {}


def live_script(root: Path, name: str, text: str) -> str:
    directory = root / vt.SCRIPT_DIR
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(text, encoding="utf-8")
    return (vt.SCRIPT_DIR / name).as_posix()


def test_the_live_tree_has_no_retired_literal() -> None:
    assert vt.literal_failures() == []


def test_retired_literal_scan_finds_an_unlisted_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(vt, "load_table", lambda root=ROOT: valid_table())
    relative = live_script(
        tmp_path, "live_builder.py", "INDEX = 'godot_psx_room_kit-0.5.0.json'\n"
    )

    failures = vt.literal_failures(root=tmp_path)

    assert failures == [
        {
            "code": "retired_literal",
            "path": relative,
            "expected": "a version table read",
            "found": "godot_psx_room_kit-0.5.0.json",
        }
    ]


def test_retired_literal_scan_finds_a_catalog_version_literal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(vt, "load_table", lambda root=ROOT: valid_table())
    relative = live_script(
        tmp_path, "live_builder.py", 'CATALOG = {"catalog_version": "0.15.0"}\n'
    )

    failures = vt.literal_failures(root=tmp_path)

    assert [failure["code"] for failure in failures] == ["retired_catalog_version"]
    assert failures[0]["path"] == relative
    assert failures[0]["found"] == "0.15.0"


def test_retired_literal_scan_admits_a_history_reader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    table = valid_table()
    table["history_readers"] = [{
        "path": "godot_walk/scripts/old_builder.py",
        "artifact": "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.5.0.json",
        "catalog_version": "0.5.0",
        "issue": 329,
        "reason": "A history builder reads this index explicitly.",
    }]
    monkeypatch.setattr(vt, "load_table", lambda root=ROOT: table)
    live_script(
        tmp_path,
        "old_builder.py",
        "INDEX = 'godot_psx_room_kit-0.5.0.json'\n"
        'CATALOG = {"catalog_version": "0.5.0"}\n',
    )

    assert vt.literal_failures(root=tmp_path) == []


def test_retired_literal_scan_still_flags_an_unlisted_literal_in_a_history_reader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    table = valid_table()
    table["history_readers"] = [{
        "path": "godot_walk/scripts/old_builder.py",
        "artifact": "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.5.0.json",
        "catalog_version": "0.5.0",
        "issue": 329,
        "reason": "A history builder reads this index explicitly.",
    }]
    monkeypatch.setattr(vt, "load_table", lambda root=ROOT: table)
    live_script(
        tmp_path, "old_builder.py", "INDEX = 'godot_psx_room_kit-0.16.0.json'\n"
    )

    failures = vt.literal_failures(root=tmp_path)

    assert [failure["found"] for failure in failures] == [
        "godot_psx_room_kit-0.16.0.json"
    ]


def versioned_table() -> dict:
    document = valid_table()
    document["table_version"] = 2
    document["entries"] = [
        live_entry(path="godot_walk/room_catalog/catalog.json", version="0.16.0")
    ]
    return document


CATALOG_RELATIVE = "godot_walk/room_catalog/catalog.json"


def test_staged_guard_flags_a_versioned_edit_without_a_bump(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(vt, "load_table", lambda root=ROOT: versioned_table())
    monkeypatch.setattr(vt, "_receipt_rows", lambda root: [])

    failures = vt.staged_failures(root=tmp_path, staged={CATALOG_RELATIVE: ZERO_HASH})

    assert [failure["code"] for failure in failures] == ["in_place_edit"]
    assert failures[0]["path"] == CATALOG_RELATIVE


def test_staged_guard_admits_a_pending_bump(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(vt, "load_table", lambda root=ROOT: versioned_table())
    receipt = {"state": "pending", "table_version": 2, "pending": [CATALOG_RELATIVE]}
    monkeypatch.setattr(vt, "_receipt_rows", lambda root: [receipt])

    assert vt.staged_failures(root=tmp_path, staged={CATALOG_RELATIVE: ZERO_HASH}) == []


def test_staged_guard_admits_the_recorded_bump_content(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(vt, "load_table", lambda root=ROOT: versioned_table())
    receipt = {
        "state": "complete",
        "table_version": 2,
        "files": [{"path": CATALOG_RELATIVE, "sha256": ZERO_HASH}],
    }
    monkeypatch.setattr(vt, "_receipt_rows", lambda root: [receipt])

    assert vt.staged_failures(root=tmp_path, staged={CATALOG_RELATIVE: ZERO_HASH}) == []


def test_staged_guard_rejects_an_edit_after_a_complete_bump(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(vt, "load_table", lambda root=ROOT: versioned_table())
    receipt = {
        "state": "complete",
        "table_version": 2,
        "files": [{"path": CATALOG_RELATIVE, "sha256": "1" * 64}],
    }
    monkeypatch.setattr(vt, "_receipt_rows", lambda root: [receipt])

    failures = vt.staged_failures(root=tmp_path, staged={CATALOG_RELATIVE: ZERO_HASH})

    assert [failure["code"] for failure in failures] == ["in_place_edit"]


def test_staged_guard_flags_a_deleted_versioned_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(vt, "load_table", lambda root=ROOT: versioned_table())
    monkeypatch.setattr(vt, "_receipt_rows", lambda root: [])

    failures = vt.staged_failures(
        root=tmp_path, staged={CATALOG_RELATIVE: vt.STAGED_DELETED}
    )

    assert failures[0]["found"] == vt.STAGED_DELETED


def test_staged_guard_ignores_an_unversioned_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(vt, "load_table", lambda root=ROOT: versioned_table())
    monkeypatch.setattr(vt, "_receipt_rows", lambda root: [])

    assert vt.staged_failures(
        root=tmp_path, staged={"godot_walk/scripts/notes.py": ZERO_HASH}
    ) == []


def test_v4_to_v6_builders_resolve_their_history_index_from_the_table() -> None:
    current, _, _ = vt.current_index()
    for script in (
        "godot_walk/scripts/module_acoustics_v4.py",
        "godot_walk/scripts/module_acoustics_v5.py",
        "godot_walk/scripts/module_acoustics_v6.py",
    ):
        index_path = vt.history_reader_index(script)
        assert index_path.is_file()
        assert index_path != current


def test_history_reader_lookup_refuses_an_unrecorded_script() -> None:
    with pytest.raises(vt.VersionTableError, match="exactly one table row"):
        vt.history_reader_index("godot_walk/scripts/module_acoustics_v7.py")


# --- canonical schemas and generated aliases ---------------------------------------


def schema_entries() -> list[dict]:
    return [entry for entry in vt.load_table()["entries"] if "canonical_path" in entry]


def schema_test_repository(tmp_path: Path, entry: dict) -> tuple[Path, Path, Path]:
    """A minimal repository that holds one canonical schema and its alias."""
    table_schema = tmp_path / vt.SCHEMA_PATH
    table_schema.parent.mkdir(parents=True, exist_ok=True)
    table_schema.write_bytes((ROOT / vt.SCHEMA_PATH).read_bytes())
    canonical = tmp_path / entry["canonical_path"]
    canonical.parent.mkdir(parents=True, exist_ok=True)
    canonical.write_bytes((ROOT / entry["canonical_path"]).read_bytes())
    alias = tmp_path / entry["alias_path"]
    alias.parent.mkdir(parents=True, exist_ok=True)
    alias.write_bytes((ROOT / entry["alias_path"]).read_bytes())
    target = tmp_path / vt.TABLE_PATH
    document = {
        "schema_version": 1,
        "table_version": 1,
        "catalog_id": "godot_psx_room_kit",
        "approved_by": "operator",
        "issue": 295,
        "comment_id": COMMENT_ID,
        "date": "2026-12-01",
        "entries": [copy.deepcopy(entry)],
        "chain_releases": [],
        "known_versions": {},
        "frozen": [],
        "exceptions": [],
        "history_readers": [],
        "excluded_classes": [],
        "approval_issues": [216, 217, 218, 219, 311],
    }
    write_table(target, document)
    return tmp_path, target, canonical


def test_schema_aliases_are_byte_identical_to_their_canonical_files() -> None:
    entries = schema_entries()
    assert {entry["id"] for entry in entries} == {
        "metadata_schema",
        "t6_schema",
        "descriptor_schema",
        "receipt_schema",
    }
    for entry in entries:
        canonical = ROOT / entry["canonical_path"]
        alias = ROOT / entry["alias_path"]
        assert canonical.is_file()
        assert alias.is_file()
        assert canonical.read_bytes() == alias.read_bytes()
        assert vt.sha256_file(canonical) == entry["sha256"]
        assert vt.sha256_file(alias) == entry["alias_sha256"]


def test_schema_generation_is_byte_identical() -> None:
    for entry in schema_entries():
        assert vt.schema_alias_bytes(entry) == (ROOT / entry["alias_path"]).read_bytes()


def test_edited_alias_fails_schema_alias_drift(tmp_path: Path) -> None:
    entry = next(item for item in schema_entries() if item["id"] == "metadata_schema")
    root, target, _canonical = schema_test_repository(tmp_path, entry)
    alias = root / entry["alias_path"]
    alias.write_bytes(alias.read_bytes() + b" ")

    block = vt.check(table_path=target, root=root)

    assert block["exit_code"] == 1
    assert any(
        failure["code"] == "schema_alias_drift"
        and failure["path"] == entry["alias_path"]
        for failure in block["failures"]
    )


def test_edited_canonical_fails_schema_canonical_changed(tmp_path: Path) -> None:
    entry = next(item for item in schema_entries() if item["id"] == "metadata_schema")
    root, target, canonical = schema_test_repository(tmp_path, entry)
    canonical.write_bytes(canonical.read_bytes() + b" ")

    block = vt.check(table_path=target, root=root)

    assert block["exit_code"] == 1
    assert any(
        failure["code"] == "schema_canonical_changed"
        and failure["path"] == entry["canonical_path"]
        for failure in block["failures"]
    )


def test_receipt_enum_matches_the_receipt_files() -> None:
    entry = next(item for item in schema_entries() if item["id"] == "receipt_schema")
    schema = json.loads((ROOT / entry["alias_path"]).read_text(encoding="utf-8"))
    expected = list(vt.receipt_issue_ids())
    assert expected == [216, 217, 218, 219, 311]
    assert schema["properties"]["issue_id"]["enum"] == expected
    assert schema["properties"]["source"]["properties"]["issue_id"]["enum"] == expected


# --- the check CLI -----------------------------------------------------------------


def test_check_cli_passes_on_the_live_baseline(capsys: pytest.CaptureFixture[str]) -> None:
    assert vt.main(["check"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["exit_code"] == 0
    assert payload["failures"] == []


def test_check_cli_writes_an_optional_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    report = tmp_path / "version_table_report.json"

    assert vt.main(["check", "--report", str(report)]) == 0
    assert json.loads(report.read_text(encoding="utf-8")) == json.loads(capsys.readouterr().out)


@pytest.mark.parametrize(
    ("exit_code", "code"),
    [(1, "version_mismatch"), (2, "table_invalid")],
)
def test_check_cli_returns_the_check_exit_code(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    exit_code: int,
    code: str,
) -> None:
    block = {
        "table_version": None,
        "entries_checked": 0,
        "failures": [{"code": code, "path": "x", "expected": "a", "found": "b"}],
        "exit_code": exit_code,
    }
    monkeypatch.setattr(vt, "check", lambda: block)

    assert vt.main(["check"]) == exit_code
    assert json.loads(capsys.readouterr().out)["exit_code"] == exit_code


# --- chain rows and the coverage field version -------------------------------------

COVERAGE_PATH = next(
    item["path"] for item in vt.load_table()["entries"] if item["id"] == "surface_coverage"
)
COVERAGE_VERSION = next(
    item["version"] for item in vt.load_table()["entries"] if item["id"] == "surface_coverage"
)
COVERAGE_FILE_VERSION = next(
    item["file_version"]
    for item in vt.load_table()["entries"]
    if item["id"] == "surface_coverage"
)


def _next_patch(version: str) -> str:
    match = re.search(r"(\d+)\.(\d+)\.(\d+)$", version)
    assert match is not None
    major, minor, patch = (int(part) for part in match.groups())
    return f"{version[: match.start()]}{major}.{minor}.{patch + 1}"


# A synthetic contract value the live artifact does not carry. A table row that
# expects it exercises the version-field check without editing the committed
# coverage file.
STALE_COVERAGE_VERSION = _next_patch(COVERAGE_VERSION)


def coverage_entry(document: dict) -> dict:
    return next(
        item for item in document["entries"] if item["id"] == "surface_coverage"
    )


def coverage_exception(**overrides: object) -> dict:
    row = {
        "path": COVERAGE_PATH,
        "retired_literal": STALE_COVERAGE_VERSION,
        "reason": "Fixture exception for the coverage version-field check.",
        "issue": 327,
        "approved_by": "operator",
        "expires": "phase-9",
    }
    row.update(overrides)
    return row


def test_the_live_table_records_one_current_chain_row() -> None:
    table = vt.load_table()
    rows = table["chain_releases"]
    current = [row for row in rows if row["current"]]
    by_id = {row["chain_id"]: row for row in rows}

    assert len(current) == 1
    assert current[0]["catalog_version"] == vt.current_catalog_version()
    # Chain 4 is history: the rebuild that moved to chain 5 must keep it.
    history = by_id["chain-4"]
    assert history["current"] is False
    assert history["catalog_version"] == "0.15.0"
    assert history["profile_file_version"] == "v4"
    assert history["profile_version"] == "module-profile-0.3.0"
    assert history["t6_file_version"] == "v4"
    assert history["t6_version"] == "module-profile-t6-0.3.0"
    assert history["descriptor_file_version"] == "v4"
    assert history["descriptor_version"] == "module-surface-palette-0.3.0"
    assert history["acoustics_file_version"] == "v0.7.0"
    assert history["acoustics_version"] == "module-acoustics-0.7.0"
    assert history["metadata_file_version"] == "v4"
    assert history["metadata_version"] == "module-metadata-1.2.0"
    assert history["coverage_file_version"] == "v0.6.0"
    assert history["mapping_file_version"] == "v0.6.0"
    assert [by_id[f"chain-{number}"]["current"] for number in (1, 2, 3, 4)] == [
        False,
        False,
        False,
        False,
    ]

    token = current[0]
    acoustics = token["acoustics_file_version"].removeprefix("v")
    coverage = token["coverage_file_version"].removeprefix("v")
    mapping = token["mapping_file_version"].removeprefix("v")
    assert (ROOT / "godot_walk/room_catalog" / f"module_acoustics_v{acoustics}.json").is_file()
    assert (ROOT / "godot_walk/room_catalog" / f"module_surface_palette_coverage_v{coverage}.json").is_file()
    assert (ROOT / "godot_walk/room_catalog" / f"module_surface_palette_mapping_v{mapping}.md").is_file()


def test_the_coverage_entry_records_the_file_and_field_versions() -> None:
    table = vt.load_table()
    entry = coverage_entry(table)
    current = next(row for row in table["chain_releases"] if row["current"])

    assert entry["file_version"] == COVERAGE_FILE_VERSION
    assert current["coverage_file_version"] == entry["file_version"]
    assert entry["version"] == COVERAGE_VERSION
    assert not [
        failure
        for failure in vt.check()["failures"]
        if failure["path"] == COVERAGE_PATH
    ]


def test_a_file_version_that_disagrees_with_the_file_name_fails(
    tmp_path: Path,
) -> None:
    document = baseline_table()
    wrong = _next_patch(COVERAGE_FILE_VERSION.removeprefix("v"))
    coverage_entry(document)["file_version"] = f"v{wrong}"
    target = write_table(tmp_path / "table.json", document)

    block = vt.check(table_path=target)

    assert block["exit_code"] == 1
    assert any(
        failure["code"] == "file_version_mismatch"
        and failure["path"] == COVERAGE_PATH
        and failure["expected"] == f"v{wrong}"
        and failure["found"] == COVERAGE_FILE_VERSION.removeprefix("v")
        for failure in block["failures"]
    )


def test_the_table_check_fails_a_coverage_report_version_mismatch(
    tmp_path: Path,
) -> None:
    document = baseline_table()
    coverage_entry(document)["version"] = STALE_COVERAGE_VERSION
    target = write_table(tmp_path / "table.json", document)

    block = vt.check(table_path=target)

    assert block["exit_code"] == 1
    assert any(
        failure["code"] == "version_mismatch"
        and failure["path"] == COVERAGE_PATH
        and failure["expected"] == STALE_COVERAGE_VERSION
        and failure["found"] == COVERAGE_VERSION
        for failure in block["failures"]
    )


def test_the_exception_row_suppresses_only_its_literal(tmp_path: Path) -> None:
    document = baseline_table()
    coverage_entry(document)["version"] = STALE_COVERAGE_VERSION
    document["exceptions"] = [coverage_exception()]
    target = write_table(tmp_path / "table.json", document)
    assert vt.check(table_path=target)["exit_code"] == 0

    document["exceptions"] = [
        coverage_exception(retired_literal="module-surface-palette-coverage-0.3.0")
    ]
    target = write_table(tmp_path / "table-second.json", document)

    block = vt.check(table_path=target)

    assert block["exit_code"] == 1
    assert any(failure["path"] == COVERAGE_PATH for failure in block["failures"])


def test_an_expired_exception_stops_suppressing(tmp_path: Path) -> None:
    document = baseline_table()
    coverage_entry(document)["version"] = STALE_COVERAGE_VERSION
    document["exceptions"] = [coverage_exception(expires="2020-01-01")]
    target = write_table(tmp_path / "table.json", document)

    block = vt.check(table_path=target)

    codes = {failure["code"] for failure in block["failures"]}
    assert block["exit_code"] == 1
    assert "exception_expired" in codes
    assert any(failure["path"] == COVERAGE_PATH for failure in block["failures"])


# --- the pending bump state (Amendment 1, A1.2) -------------------------------------


def today() -> str:
    return datetime.datetime.now(tz=datetime.timezone.utc).date().isoformat()


LIVE_TABLE_VERSION = vt.load_table()["table_version"]
NEXT_TABLE_VERSION = LIVE_TABLE_VERSION + 1


def bump_receipt(**overrides: object) -> dict:
    receipt = {
        "table_version": NEXT_TABLE_VERSION,
        "state": "pending",
        "date": today(),
        "issue": 327,
        "operator_comment": COMMENT_ID,
        "reason": "fixture bump",
        "pending": [],
    }
    receipt.update(overrides)
    return receipt


def write_receipts(directory: Path, *receipts: dict) -> Path:
    directory = directory / "receipts"
    directory.mkdir(exist_ok=True)
    for index, receipt in enumerate(receipts):
        (directory / f"{receipt['table_version']}-{index}.json").write_text(
            json.dumps(receipt), encoding="utf-8"
        )
    return directory


def bumped_table(version: int | None = None) -> dict:
    document = baseline_table()
    document["table_version"] = NEXT_TABLE_VERSION if version is None else version
    return document


def test_a_fresh_pending_bump_is_tolerated(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(vt, "BUMP_RECEIPT_DIR", write_receipts(tmp_path, bump_receipt()))
    target = write_table(tmp_path / "table.json", bumped_table())

    block = vt.check(table_path=target)

    assert block["exit_code"] == 0, block["failures"]
    assert block["failures"] == []


def test_a_pending_bump_reports_its_unfinished_files_with_the_bump_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    receipt = bump_receipt(pending=[COVERAGE_PATH])
    monkeypatch.setattr(vt, "BUMP_RECEIPT_DIR", write_receipts(tmp_path, receipt))
    document = bumped_table()
    document["exceptions"] = []
    coverage_entry(document)["version"] = STALE_COVERAGE_VERSION
    target = write_table(tmp_path / "table.json", document)

    block = vt.check(table_path=target)

    assert block["exit_code"] == 0, block["failures"]
    assert block["failures"] == [
        {
            "code": "pending",
            "path": COVERAGE_PATH,
            "expected": STALE_COVERAGE_VERSION,
            "found": f"pending bump {NEXT_TABLE_VERSION}: {COVERAGE_VERSION}",
        }
    ]


def test_a_pending_bump_older_than_seven_days_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old = (
        datetime.datetime.now(tz=datetime.timezone.utc).date()
        - datetime.timedelta(days=8)
    ).isoformat()
    monkeypatch.setattr(
        vt, "BUMP_RECEIPT_DIR", write_receipts(tmp_path, bump_receipt(date=old))
    )
    target = write_table(tmp_path / "table.json", bumped_table())

    block = vt.check(table_path=target)

    assert block["exit_code"] == 1
    assert any(failure["code"] == "pending_bump_expired" for failure in block["failures"])


def test_a_second_bump_cannot_start_while_one_is_pending(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        vt,
        "BUMP_RECEIPT_DIR",
        write_receipts(
            tmp_path,
            bump_receipt(table_version=NEXT_TABLE_VERSION),
            bump_receipt(table_version=NEXT_TABLE_VERSION + 1, state="complete"),
        ),
    )
    target = write_table(tmp_path / "table.json", bumped_table(version=NEXT_TABLE_VERSION + 1))

    block = vt.check(table_path=target)

    assert block["exit_code"] == 1
    assert any(
        failure["code"] == "bump_started_while_pending" for failure in block["failures"]
    )


def test_an_unknown_bump_state_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        vt,
        "BUMP_RECEIPT_DIR",
        write_receipts(tmp_path, bump_receipt(state="started")),
    )
    target = write_table(tmp_path / "table.json", bumped_table())

    block = vt.check(table_path=target)

    assert block["exit_code"] == 1
    assert any(failure["code"] == "bump_receipt_invalid" for failure in block["failures"])


def test_a_completed_bump_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        vt,
        "BUMP_RECEIPT_DIR",
        write_receipts(tmp_path, bump_receipt(state="complete")),
    )
    target = write_table(tmp_path / "table.json", bumped_table())

    block = vt.check(table_path=target)

    assert block["exit_code"] == 0, block["failures"]
    assert block["failures"] == []


def test_a_bumped_table_without_a_receipt_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(vt, "BUMP_RECEIPT_DIR", write_receipts(tmp_path))
    target = write_table(tmp_path / "table.json", bumped_table())

    block = vt.check(table_path=target)

    assert block["exit_code"] == 1
    assert any(failure["code"] == "bump_receipt_missing" for failure in block["failures"])


# --- phase 10 runtime layers, process contracts and the const guard -----------------


RUNTIME_LAYERS = {
    "runtime_maze_doors": ("godot_walk/scripts/maze_doors.py", "LAYER_VERSION", "maze-door-0.1.0"),
    "runtime_maze_exit": ("godot_walk/scripts/maze_exit.py", "EXIT_LAYER_VERSION", "exit:gmap-0.13.0"),
    "runtime_maze_follower_light": ("godot_walk/scripts/maze_follower.py", "LIGHT_LAYER_VERSION", "maze-light-0.1.0"),
    "runtime_maze_follower_reverb": ("godot_walk/scripts/maze_follower.py", "REVERB_LAYER_VERSION", "maze-reverb-0.1.0"),
    "runtime_maze_reroll": ("godot_walk/scripts/maze_reroll.py", "ALGORITHM_VERSION", "rewire-1"),
    "runtime_maze_rewire": ("godot_walk/scripts/maze_rewire.py", "RUNTIME_LAYER_VERSION", "maze-rewire-runtime-0.1.0"),
    "runtime_maze_run_save": ("godot_walk/scripts/maze_run_save.py", "SAVE_VERSION", "maze-run-save-0.1.0"),
    "runtime_maze_run_save_cache": ("godot_walk/scripts/maze_run_save.py", "CACHE_KEY_VERSION", "maze-room-cache-0.1.0"),
    "runtime_maze_surface": ("godot_walk/scripts/maze_surface.py", "SURFACE_LAYER_VERSION", "maze-surface-0.1.0"),
}

PROCESS_CONTRACTS = {
    "process_open_scene_coverage": ("godot_walk/scripts/open_scene_contract_v1.py", "CONTRACT_VERSION", "1.0.0"),
    "process_operator_label": ("godot_walk/scripts/operator_label_records.py", "LABEL_VERSION", "operator-label-1.0.0"),
    "process_operator_label_status": ("godot_walk/scripts/operator_label_status.py", "REPORT_VERSION", "operator-label-status-1.0.0"),
    "process_operator_preference": ("godot_walk/scripts/operator_label_records.py", "PREFERENCE_VERSION", "operator-preference-1.0.0"),
    "process_picture_seed_review": ("godot_walk/scripts/picture_seed_review_contract_v1.py", "REVIEW_SPEC_VERSION", "1.0.0"),
    "process_scene_category": ("godot_walk/scripts/scene_category_v1.py", "CONTRACT_VERSION", "1.0.0"),
    "process_seed_review_receipts": ("godot_walk/scripts/seed_review_receipts.py", "INDEX_SCHEMA_VERSION", "1"),
    "process_seed_review_workflow": ("godot_walk/scripts/seed_review_workflow.py", "WORKFLOW_SPEC_VERSION", "1.0.0"),
}


def test_live_table_lists_every_runtime_layer_and_process_contract() -> None:
    table = vt.load_table()
    runtime = {entry["id"]: entry for entry in table["entries"] if entry["class"] == "runtime_layer"}
    process = {entry["id"]: entry for entry in table["entries"] if entry["class"] == "process_contract"}

    assert set(runtime) == set(RUNTIME_LAYERS)
    assert set(process) == set(PROCESS_CONTRACTS)
    for entry_id, (path, field, version) in RUNTIME_LAYERS.items():
        entry = runtime[entry_id]
        assert (entry["path"], entry["version_field"], entry["version"]) == (path, field, version)
        assert entry["newest_only"] is True
        assert entry["history_only"] is False
    for entry_id, (path, field, version) in PROCESS_CONTRACTS.items():
        entry = process[entry_id]
        assert (entry["path"], entry["version_field"], entry["version"]) == (path, field, version)
        assert entry["owner"] == "operator"

    block = vt.check()
    assert {row["id"] for row in block["runtime_layers"]} == set(RUNTIME_LAYERS)
    assert {row["id"] for row in block["process_contracts"]} == set(PROCESS_CONTRACTS)


def test_runtime_layer_rows_equal_the_module_consts() -> None:
    table = vt.load_table()
    for entry in table["entries"]:
        if entry["class"] not in {"runtime_layer", "process_contract"}:
            continue
        text = (ROOT / entry["path"]).read_text(encoding="utf-8")
        found = vt.python_const_assignments(text).get(entry["version_field"])
        assert found == entry["version"], entry["id"]


def test_live_excluded_classes_have_reasons_and_members() -> None:
    table = vt.load_table()
    rows = {row["class"]: row for row in table["excluded_classes"]}
    assert set(rows) == {"policy", "tool_provenance"}
    for row in rows.values():
        assert row["reason"].strip()
        assert row["members"]
        for member in row["members"]:
            text = (ROOT / member["path"]).read_text(encoding="utf-8")
            assert member["const"] in vt.python_const_assignments(text)


def test_runtime_layer_drift_fails(tmp_path: Path) -> None:
    document = baseline_table()
    entry = next(item for item in document["entries"] if item["id"] == "runtime_maze_doors")
    entry["version"] = "maze-door-0.2.0"
    target = write_table(tmp_path / "table.json", document)

    block = vt.check(table_path=target)

    assert block["exit_code"] == 1
    assert any(
        failure["code"] == "version_mismatch"
        and failure["path"] == entry["path"]
        and failure["found"] == "maze-door-0.1.0"
        for failure in block["failures"]
    )


def minimal_check_root(tmp_path: Path) -> Path:
    schema = tmp_path / vt.SCHEMA_PATH
    schema.parent.mkdir(parents=True)
    schema.write_bytes((ROOT / vt.SCHEMA_PATH).read_bytes())
    document = valid_table()
    document["entries"] = []
    write_table(tmp_path / vt.TABLE_PATH, document)
    return tmp_path


def test_check_fails_an_unclassified_version_const(tmp_path: Path) -> None:
    root = minimal_check_root(tmp_path)
    live_script(root, "live_builder.py", 'PORTAL_LAYER_VERSION = "maze-portal-0.1.0"\n')

    block = vt.check(table_path=root / vt.TABLE_PATH, root=root)

    assert block["exit_code"] == 1
    assert [failure["code"] for failure in block["failures"]] == [
        "unclassified_version_const"
    ]
    assert block["failures"][0]["found"] == "PORTAL_LAYER_VERSION=maze-portal-0.1.0"


def test_check_admits_an_excluded_version_const_with_a_reason(tmp_path: Path) -> None:
    root = minimal_check_root(tmp_path)
    relative = live_script(root, "tool_builder.py", 'TOOL_VERSION = "9.9.9"\n')
    document = json.loads((root / vt.TABLE_PATH).read_text(encoding="utf-8"))
    document["excluded_classes"] = [
        {
            "class": "tool_provenance",
            "reason": "The version describes a tool run, not a committed artifact.",
            "issue": 335,
            "approved_by": "operator",
            "date": "2026-12-03",
            "members": [{"path": relative, "const": "TOOL_VERSION"}],
        }
    ]
    write_table(root / vt.TABLE_PATH, document)

    block = vt.check(table_path=root / vt.TABLE_PATH, root=root)

    assert block["exit_code"] == 0, block["failures"]
    assert vt.unclassified_const_failures(document, root=root) == []


def test_adopt_proposal_agrees_with_the_live_const_rows() -> None:
    def rows(table: dict) -> dict[str, tuple]:
        return {
            entry["id"]: (
                entry["class"],
                entry["path"],
                entry["version_field"],
                entry["version"],
                entry["owner"],
                entry["bump"],
                entry["newest_only"],
                entry["history_only"],
            )
            for entry in table["entries"]
            if entry["class"] in {"runtime_layer", "process_contract"}
            or entry["id"] == "module_acoustics_history"
        }

    def exclusions(table: dict) -> dict[str, tuple]:
        return {
            row["class"]: (
                row["reason"],
                tuple(
                    (member["path"], member["const"]) for member in row["members"]
                ),
            )
            for row in table["excluded_classes"]
        }

    proposal = vt.proposed_table()
    live = vt.load_table()

    assert rows(proposal) == rows(live)
    assert exclusions(proposal) == exclusions(live)


def test_table_bump_moves_version_pin_and_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    schema = tmp_path / vt.SCHEMA_PATH
    schema.parent.mkdir(parents=True)
    schema.write_bytes((ROOT / vt.SCHEMA_PATH).read_bytes())
    document = json.loads((ROOT / vt.TABLE_PATH).read_text(encoding="utf-8"))
    document["entries"] = [
        entry for entry in document["entries"] if entry["class"] != "library_index_generator"
    ]
    table = tmp_path / vt.TABLE_PATH
    table.write_bytes(vt.canonical_bytes(document))
    before = vt.load_table(table, root=tmp_path)["table_version"]
    monkeypatch.setattr(
        vt, "check", lambda root=ROOT, table_path=None: {"exit_code": 0, "failures": []}
    )

    plan = vt.table_bump(335, "phase 10 table rows", 755, root=tmp_path)
    assert plan["table_version_after"] == before + 1
    assert not (tmp_path / table.name).with_name(table.name + vt.PIN_SUFFIX).exists()

    result = vt.table_bump(335, "phase 10 table rows", 755, root=tmp_path, apply=True)

    assert result["exit_code"] == 0
    assert vt.load_table(table, root=tmp_path)["table_version"] == before + 1
    pin = table.with_name(table.name + vt.PIN_SUFFIX)
    assert pin.read_text(encoding="utf-8").split()[0] == vt.sha256_file(table)
    receipt = json.loads(
        (tmp_path / vt.BUMP_RECEIPT_DIR / f"{before + 1}.json").read_text(encoding="utf-8")
    )
    assert receipt["state"] == "complete"
    assert receipt["entry"]["id"] == "version_table"
    assert receipt["files"][0]["sha256"] == vt.sha256_file(table)
