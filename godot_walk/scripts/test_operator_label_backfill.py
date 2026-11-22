"""Tests for the issue 290 label backfill and status report."""

from __future__ import annotations

import json
import shutil
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import operator_label_backfill as backfill
import operator_label_records as records
import operator_label_status as status_report
from deterministic_json import ROOT

ACCEPTED_REVIEW = {
    "schema_version": 1,
    "adaptation_id": "alpha-v1",
    "decision": "accepted",
    "reviewed_at_utc": "2026-11-17T18:29:36.549459+00:00",
}
REJECTED_REVIEW = {
    "schema_version": 1,
    "adaptation_id": "beta-v1",
    "decision": "rejected",
    "reviewed_at_utc": "2026-11-18T09:00:00+00:00",
}
TABLED_COMMENT = (
    "Operator review 2026-11-22: walked canyon-v3 in Godot and tabled the experiment. "
    "It reads as regularly spaced slats."
)


def _root(tmp_path: Path) -> Path:
    for schema in (records.LABEL_SCHEMA, records.PREFERENCE_SCHEMA):
        target = tmp_path / schema
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / schema, target)
    return tmp_path


def _room(root: Path, source: str, room: str) -> Path:
    path = root / "godot_walk/source_library/sources" / source / "rooms" / room
    path.mkdir(parents=True, exist_ok=True)
    return path


def _write(path: Path, document: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document), encoding="utf-8")


def _repository(tmp_path: Path) -> Path:
    root = _root(tmp_path)
    _write(
        _room(root, "video-aaa", "alpha-v1") / "operator_review.json", ACCEPTED_REVIEW
    )
    _room(root, "video-aaa", "gamma-v1")
    _write(
        _room(root, "video-bbb", "beta-v1") / "operator_review.json", REJECTED_REVIEW
    )
    receipt = root / "godot_walk/room_catalog/operator_approval_receipts/issue-216.json"
    _write(receipt, {"issue_id": 216, "date": "2026-11-11"})
    metadata = root / records.MODULE_METADATA_DIR / "godot_room_v1-v1.json"
    _write(
        metadata,
        {
            "module_id": "godot_room_v1",
            "origin": "authored_kit",
            "profile": {"version": 1},
            "approval_refs": {
                "acoustics": {"path": receipt.relative_to(root).as_posix()}
            },
        },
    )
    poetics = (
        root / "godot_walk/room_catalog/module_poetics/godot_room_v1-v1.accepted.json"
    )
    _write(
        poetics, {"module_id": "godot_room_v1", "metadata_status": "operator_accepted"}
    )
    links = root / backfill.ISSUE_HISTORY_LINKS
    _write(
        links,
        {
            "links_version": "operator-issue-history-links-1.0.0",
            "links": [
                {
                    "module_id": "video-ccc__canyon-v3",
                    "verdict": "tabled",
                    "issue_id": 288,
                    "comment_id": 696,
                    "quote": "walked canyon-v3 in Godot and tabled the experiment",
                    "reason_tags": ["low_signal"],
                }
            ],
        },
    )
    database = root / backfill.ISSUE_DB
    database.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database)
    connection.execute(
        "create table comments (id integer primary key, issue_id integer, "
        "content text, created_at text)"
    )
    connection.execute(
        "insert into comments values (?, ?, ?, ?)",
        (696, 288, TABLED_COMMENT, "2026-11-22T19:55:52.572540550+00:00"),
    )
    connection.commit()
    connection.close()
    return root


def test_backfill_transcribes_receipts_and_verified_issue_history(
    tmp_path: Path,
) -> None:
    root = _repository(tmp_path)
    summary = backfill.backfill(root)
    assert summary["warnings"] == []
    assert summary["modules"] == 4
    labels = records.load_labels(root)
    assert labels["video-aaa__alpha-v1"]["verdict"] == "accepted"
    assert labels["video-bbb__beta-v1"]["verdict"] == "rejected"
    assert labels["godot_room_v1"]["verdict"] == "accepted"
    assert labels["video-ccc__canyon-v3"]["verdict"] == "tabled"
    assert labels["video-ccc__canyon-v3"]["reason_tags"] == ["low_signal"]
    assert "video-aaa__gamma-v1" not in labels


def test_backfill_is_idempotent(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    backfill.backfill(root)
    before = {
        path.name: path.read_bytes()
        for path in (root / records.LABEL_DIR).glob("*.json")
    }
    summary = backfill.backfill(root)
    assert summary["statuses"]["created"] == 0
    assert summary["statuses"]["unchanged"] == 4
    assert before == {
        path.name: path.read_bytes()
        for path in (root / records.LABEL_DIR).glob("*.json")
    }


def test_unverified_issue_quote_writes_no_label(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    links = json.loads(
        (root / backfill.ISSUE_HISTORY_LINKS).read_text(encoding="utf-8")
    )
    links["links"][0]["quote"] = "the relief is convincing at eye level"
    _write(root / backfill.ISSUE_HISTORY_LINKS, links)
    summary = backfill.backfill(root)
    assert "video-ccc__canyon-v3" not in records.load_labels(root)
    assert any("quote not found" in warning for warning in summary["warnings"])


def test_missing_issue_database_warns_instead_of_guessing(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    (root / backfill.ISSUE_DB).unlink()
    summary = backfill.backfill(root)
    assert "video-ccc__canyon-v3" not in records.load_labels(root)
    assert any(
        "issue-history labels cannot be verified" in warning
        for warning in summary["warnings"]
    )


def test_status_counts_verdicts_families_and_targets(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    backfill.backfill(root)
    report = status_report.build_status(root, generated_on="2026-11-22")
    totals = report["totals"]
    assert totals["modules"] == 5
    assert totals["labeled"] == 4
    assert totals["unlabeled"] == 1
    assert totals["by_verdict"] == {
        "accepted": 2,
        "rejected": 1,
        "needs-work": 0,
        "tabled": 1,
    }
    assert report["unlabeled_modules"] == ["video-aaa__gamma-v1"]
    assert report["targets"] == {"room_level_labels": 200, "rejected_rooms": 20}
    assert report["progress"]["rejected_rooms"]["current"] == 1
    families = {row["room_family"]: row for row in report["families"]}
    assert families["alpha"]["accepted"] == 1
    assert families["gamma"]["unlabeled"] == 1
    assert families["canyon"]["tabled"] == 1
    assert families["canyon"]["rejected"] == 0
    assert any("operator-rejected rooms" in blocker for blocker in report["blockers"])


def test_status_markdown_lists_unlabeled_and_is_deterministic(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    backfill.backfill(root)
    report = status_report.build_status(root, generated_on="2026-11-22")
    markdown = status_report.render_markdown(report)
    assert "video-aaa__gamma-v1" in markdown
    assert "| tabled | 1 |" in markdown
    paths = status_report.write_status(report, root)
    first = [path.read_bytes() for path in paths]
    status_report.write_status(status_report.build_status(root, "2026-11-22"), root)
    assert first == [path.read_bytes() for path in paths]
