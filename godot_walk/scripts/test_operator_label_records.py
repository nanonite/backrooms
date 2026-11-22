"""Tests for versioned operator room label and preference records (issue 290)."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import operator_label_records as records
from deterministic_json import ROOT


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


def _evidence_file(root: Path, name: str = "operator_review.json") -> tuple[str, str]:
    path = root / "receipts" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"decision": "accepted"}\n', encoding="utf-8")
    return path.relative_to(root).as_posix(), hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def _label(root: Path, module_id: str, verdict: str, source: str = "operator") -> dict:
    reference = records.module_ref(module_id)
    path, digest = _evidence_file(root, f"{module_id}.json")
    return {
        "label_version": records.LABEL_VERSION,
        "module_id": reference.module_id,
        "module_version": reference.module_version,
        "room_family": reference.room_family,
        "verdict": verdict,
        "date": "2026-11-22",
        "recorded_at_utc": "2026-11-22T12:00:00+00:00",
        "source": source,
        "evidence": [{"kind": "operator_review", "path": path, "sha256": digest}],
    }


@pytest.mark.parametrize(
    ("name", "family", "version"),
    [
        ("slot-canyon-courtyard-v2", "slot-canyon-courtyard", "v2"),
        ("chevron-corridor-v2-north-south-socket", "chevron-corridor", "v2"),
        (
            "godot_source_textured_large_room_v1",
            "godot_source_textured_large_room",
            "v1",
        ),
        (
            "godot_early_pocket_pass_through_v1-v1",
            "godot_early_pocket_pass_through",
            "v1",
        ),
    ],
)
def test_family_and_version_are_read_from_the_name(
    name: str, family: str, version: str
) -> None:
    assert records.room_family_of(name) == family
    assert records.version_of(name) == version


def test_room_directory_resolves_to_source_module_id(tmp_path: Path) -> None:
    root = _root(tmp_path)
    room_dir = _room(root, "video-abc123", "slot-canyon-courtyard-v2")
    reference = records.resolve_module(str(room_dir), root)
    assert reference.module_id == "video-abc123__slot-canyon-courtyard-v2"
    assert reference.module_version == "v2"
    assert reference.room_family == "slot-canyon-courtyard"


def test_bare_room_name_resolves_when_unique(tmp_path: Path) -> None:
    root = _root(tmp_path)
    _room(root, "video-abc123", "slot-canyon-courtyard-v2")
    reference = records.resolve_module("slot-canyon-courtyard-v2", root)
    assert reference.module_id == "video-abc123__slot-canyon-courtyard-v2"


def test_ambiguous_room_name_asks_for_the_module_id(tmp_path: Path) -> None:
    root = _root(tmp_path)
    _room(root, "video-aaa111", "chevron-corridor-v1")
    _room(root, "video-bbb222", "chevron-corridor-v1")
    with pytest.raises(records.LabelError, match="ambiguous"):
        records.resolve_module("chevron-corridor-v1", root)


def test_library_module_version_comes_from_the_module_id(tmp_path: Path) -> None:
    root = _root(tmp_path)
    metadata = root / records.MODULE_METADATA_DIR / "godot_room_v1-v1.json"
    metadata.parent.mkdir(parents=True)
    metadata.write_text(
        json.dumps(
            {
                "module_id": "godot_room_v1",
                "origin": "authored_kit",
                "profile": {"version": 1},
            }
        ),
        encoding="utf-8",
    )
    reference = records.resolve_module("godot_room_v1", root)
    assert reference.module_version == "v1"
    assert reference.origin == "authored_kit"
    assert records.known_modules(root)["godot_room_v1"].origin == "authored_kit"


def test_label_round_trip_and_validation(tmp_path: Path) -> None:
    root = _root(tmp_path)
    label = _label(root, "video-abc123__room-name-v1", "accepted")
    assert records.validate_label(label, root) == []
    assert records.write_label(label, root) == "created"
    assert records.load_labels(root)["video-abc123__room-name-v1"] == label
    assert records.write_label(label, root) == "unchanged"


def test_unknown_verdict_is_rejected(tmp_path: Path) -> None:
    root = _root(tmp_path)
    label = _label(root, "video-abc123__room-name-v1", "pending")
    assert any("pending" in error for error in records.validate_label(label, root))
    with pytest.raises(records.LabelError):
        records.write_label(label, root)


def test_tabled_is_not_rejected(tmp_path: Path) -> None:
    root = _root(tmp_path)
    records.write_label(_label(root, "video-abc__canyon-v3", "tabled"), root)
    records.write_label(_label(root, "video-abc__room-v1", "rejected"), root)
    labels = records.load_labels(root)
    assert labels["video-abc__canyon-v3"]["verdict"] == "tabled"
    assert labels["video-abc__room-v1"]["verdict"] == "rejected"


def test_version_or_family_must_match_the_module_id(tmp_path: Path) -> None:
    root = _root(tmp_path)
    label = _label(root, "video-abc123__canyon-v3", "accepted")
    label["module_version"] = "v2"
    assert any(
        "module_version" in error for error in records.validate_label(label, root)
    )
    label["module_version"] = "v3"
    label["room_family"] = "somewhere-else"
    assert any("room_family" in error for error in records.validate_label(label, root))


def test_evidence_hash_mismatch_is_reported(tmp_path: Path) -> None:
    root = _root(tmp_path)
    label = _label(root, "video-abc123__room-name-v1", "accepted")
    label["evidence"][0]["sha256"] = "0" * 64
    assert any(
        "sha256 mismatch" in error for error in records.validate_label(label, root)
    )


def test_operator_record_is_not_overwritten_by_backfill(tmp_path: Path) -> None:
    root = _root(tmp_path)
    records.write_label(_label(root, "video-abc123__room-name-v1", "accepted"), root)
    derived = _label(
        root, "video-abc123__room-name-v1", "accepted", source="receipt_backfill"
    )
    derived["note"] = "different evidence"
    with pytest.raises(records.LabelError, match="operator record"):
        records.write_label(derived, root, replace=True)


def test_pairwise_preference_round_trip(tmp_path: Path) -> None:
    root = _root(tmp_path)
    identifier = records.preference_id(
        "video-a__canyon-v3", "video-a__canyon-v2", "spawn_up_corridor"
    )
    preference = {
        "preference_version": records.PREFERENCE_VERSION,
        "preference_id": identifier,
        "winner_module_id": "video-a__canyon-v3",
        "winner_module_version": "v3",
        "loser_module_id": "video-a__canyon-v2",
        "loser_module_version": "v2",
        "pose": "spawn_up_corridor",
        "view_kind": "pose",
        "criterion": "overall",
        "date": "2026-11-22",
        "recorded_at_utc": "2026-11-22T12:00:00+00:00",
        "source": "operator",
    }
    assert records.validate_preference(preference, root) == []
    assert records.write_preference(preference, root) == "created"
    assert records.load_preferences(root) == [preference]
    assert records.write_preference(preference, root) == "unchanged"


def test_pairwise_preference_needs_two_modules_and_a_safe_pose() -> None:
    with pytest.raises(records.LabelError):
        records.preference_id("video-a__canyon-v2", "video-a__canyon-v2", "spawn")
    with pytest.raises(records.LabelError):
        records.preference_id(
            "video-a__canyon-v3", "video-a__canyon-v2", "catches/[oops]"
        )


def test_cli_recording_line_writes_a_label(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    import operator_labels

    root = _root(tmp_path)
    room_dir = _room(root, "video-abc123", "slot-canyon-courtyard-v2")
    code = operator_labels.main(
        [
            "--root",
            str(root),
            "accept",
            str(room_dir),
            "--tag",
            "depth_cues",
            "--note",
            "eye-level depth reads well",
            "--date",
            "2026-11-22",
        ]
    )
    assert code == 0
    label = records.load_labels(root)["video-abc123__slot-canyon-courtyard-v2"]
    assert label["verdict"] == "accepted"
    assert label["reason_tags"] == ["depth_cues"]
    assert label["evidence"] == [{"kind": "operator_attestation"}]
    assert label["date"] == "2026-11-22"
    assert "created" in capsys.readouterr().out
    assert operator_labels.main(["--root", str(root), "reject", str(room_dir)]) == 1


def test_cli_pairwise_preference(tmp_path: Path) -> None:
    import operator_labels

    root = _root(tmp_path)
    winner = _room(root, "video-abc123", "canyon-v3")
    loser = _room(root, "video-abc123", "canyon-v2")
    code = operator_labels.main(
        [
            "--root",
            str(root),
            "prefer",
            str(winner),
            str(loser),
            "--at",
            "spawn_up_corridor",
            "--criterion",
            "depth_cues",
        ]
    )
    assert code == 0
    preferences = records.load_preferences(root)
    assert len(preferences) == 1
    assert preferences[0]["winner_module_id"] == "video-abc123__canyon-v3"
    assert preferences[0]["criterion"] == "depth_cues"
