"""Tests for the #291 library-index upgrade process (slice 2, issue #292).

The fixture is a tmp-dir source library with two admitted rooms, a kit module,
one catalog version, and a bump helper. Every test reads or writes only that
tmp tree.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import generative_map as gm
import kit_metadata_ledger as kit_ledger
import kit_metadata_refresh as kit_stage
import library_index as li
import library_upgrade as lu
import module_metadata_accept as accept
import module_poetics as mp
import module_poetics_paths as mp_paths
import source_ingestion_runner as runner
from deterministic_json import ROOT, DeterministicWriteError, sha256_file
from integration_preconditions import current_index, room_entry, verified_draft
from library_index_pins import PinRegisterError, load_pins
from library_upgrade_inventory import CLASS_LABELS, MAP_DIR
from register_video_sources import append_event, register_video
from source_event_reconciliation import validate_decision_event_coverage
from source_ingestion_policy import WorkflowGateError
from video_source_library import LIBRARY, SourceLibraryError

CATALOG_DIR = ROOT / "godot_walk/room_catalog"
RECT = [[0, 0], [6, 0], [6, 4], [0, 4]]
COMPAT = "level_doorway_2m_v1"
ROOM = "r1"
ROOM2 = "r2"
MODULE = "src_room_v1"
MODULE2 = "src_room2_v1"
KIT = "kit_room_v1"
VERSION = "9.9.9"
BUMPED = "10.0.0"
REASON = "Refresh for the test bump. The socket pair became tested."
PAIR_ID = "pair_ab"


def fake_probe(_path: Path) -> dict[str, object]:
    return {"width": 1920, "height": 1080, "fps": 24.0, "frame_count": 96, "duration_seconds": 4.0}


def socket(socket_id: str, x: float, z: float, normal_z: float) -> dict:
    return {
        "id": socket_id, "local_floor_center": [x, 0.0, z],
        "outward_normal": [0.0, 0.0, normal_z], "compatibility_type": COMPAT,
        "approach_clearance_m": 1.2,
    }


def module_document(module_id: str, scene: str, sockets: list[dict]) -> dict:
    return {
        "id": module_id, "version": 1, "scene": scene, "kind": "authored_room",
        "variant_status": "test", "sockets": sockets, "source_provenance": [],
        "visual_assets": [], "collision_provenance": "Authored.",
        "placement_footprint_xz": RECT, "collision_footprint_xz": RECT,
        "floor_elevation_m": 0.0, "ceiling_elevation_m": 3.0,
        "observed_openings": [], "obstacles": [],
    }


def port(port_id: str, pos: list, normal: list, kind: str = COMPAT) -> dict:
    return {"port_id": port_id, "pos_xz": pos, "normal": normal, "compatibility_type": kind}


def cell(cell_id: str, envelope: list, ports: list, role: str = "ground") -> dict:
    return {
        "cell_id": cell_id, "envelope_xz": envelope, "ceiling_range_m": [2.6, 4.8],
        "allowed_primitives": ["box"], "required_ports": ports, "role": role, "rarity_tier": 0,
    }


STANDARD = [
    cell("c01", RECT, [port("c01:n", [3, 0], [0, -1])]),
    cell("c02", [[0, 0], [6, 0], [6, 4], [0, 4]], [port("c02:s", [3, 4], [0, 1])]),
    cell("c03", [[0, 0], [3, 0], [3, 3], [0, 3]], [port("c03:n", [1, 0], [0, -1])]),
]


class Upgrade:
    """A small source library plus a catalog with two versions."""

    def __init__(self, root: Path, pair: bool = False) -> None:
        self.root = root
        (root / "data/videos").mkdir(parents=True)
        video = root / "data/videos/room.mp4"
        video.write_bytes(b"video bytes")
        self.source_id = register_video(video, root, fake_probe)
        self.rooms = {
            ROOM: root / LIBRARY / "sources" / self.source_id / "rooms" / ROOM,
            ROOM2: root / LIBRARY / "sources" / self.source_id / "rooms" / ROOM2,
        }
        for folder in self.rooms.values():
            folder.mkdir(parents=True)
        frame = root / LIBRARY / "sources" / self.source_id / "frames/seed/frame_0001.png"
        frame.parent.mkdir(parents=True)
        frame.write_bytes(b"frame")
        self.frame = frame.relative_to(root).as_posix()
        catalog_dir = root / "godot_walk/room_catalog"
        catalog_dir.mkdir(parents=True, exist_ok=True)
        for name in (
            "module_poetics",
            "integration_proposal",
            "generative_map_v2",
            "library_index_pins",
            "version_table",
        ):
            shutil.copy(CATALOG_DIR / f"{name}.schema.json", catalog_dir / f"{name}.schema.json")
        self.write_version_table(catalog_dir)
        self.maps_dir = root / MAP_DIR
        self.maps_dir.mkdir(parents=True, exist_ok=True)
        self.write_catalog(VERSION, pair)
        self.sequences = {"derived": 0, "accepted": 0, "refreshed": 0}

    def write_version_table(self, catalog_dir: Path) -> None:
        """A minimal valid table, so the blocking postcheck has a clean input."""
        document = {
            "schema_version": 1,
            "table_version": 1,
            "catalog_id": "test_kit",
            "approved_by": "operator",
            "issue": 295,
            "comment_id": 1,
            "date": "2026-12-02",
            "entries": [],
            "chain_releases": [],
            "known_versions": {},
            "frozen": [],
            "exceptions": [],
            "history_readers": [],
            "excluded_classes": [],
            "approval_issues": [295],
        }
        (catalog_dir / "version_table.json").write_text(
            json.dumps(document), encoding="utf-8"
        )

    def scene(self, room: str) -> str:
        return f"res://source_library/sources/{self.source_id}/rooms/{room}/room.tscn"

    def catalog_document(self, version: str, pair: bool) -> dict:
        pairs = []
        if pair:
            pairs.append({
                "id": PAIR_ID, "status": "operator_accepted_first_pass_pair",
                "from": [KIT, "south"], "to": [MODULE, "north"],
                "scope": "This pair only.", "evidence": [],
            })
        return {
            "catalog_id": "test_kit", "catalog_version": version,
            "modules": [
                module_document(KIT, "res://scenes/k.tscn", [socket("south", 3.0, 4.0, 1.0)]),
                module_document(MODULE, self.scene(ROOM), [
                    socket("north", 3.0, 0.0, -1.0), socket("south", 3.0, 4.0, 1.0),
                ]),
                module_document(MODULE2, self.scene(ROOM2), [
                    socket("north", 3.0, 0.0, -1.0),
                ]),
            ],
            "tested_connector_pairs": pairs,
            "source_video_adaptations": [],
        }

    def write_catalog(
        self, version: str, pair: bool, modules: list[str] | None = None
    ) -> None:
        document = self.catalog_document(version, pair)
        if modules is not None:
            document["modules"] = [
                module for module in document["modules"] if module["id"] in modules
            ]
        catalog_dir = self.root / "godot_walk/room_catalog"
        (catalog_dir / "catalog.json").write_text(json.dumps(document), encoding="utf-8")
        snapshot = catalog_dir / "catalog_snapshots" / f"test_kit-{version}.json"
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        snapshot.write_text(json.dumps(document), encoding="utf-8")
        self.snapshot = snapshot
        self.index_path = self.root / li.build_index(snapshot, root=self.root)["index"]
        self.version = version

    def bump(
        self, version: str = BUMPED, pair: bool = True, modules: list[str] | None = None
    ) -> None:
        self.write_catalog(version, pair, modules)

    def candidate(self, version: str, pair: bool = True, modules: list[str] | None = None) -> Path:
        document = self.catalog_document(version, pair)
        if modules is not None:
            document["modules"] = [
                module for module in document["modules"] if module["id"] in modules
            ]
        target = self.root / "candidates" / f"catalog-{version}.json"
        target.parent.mkdir(exist_ok=True)
        target.write_text(json.dumps(document), encoding="utf-8")
        return target

    def admit(self, room: str = ROOM, module: str = MODULE) -> None:
        append_event(self.source_id, "catalog_admission_accepted",
                     {"module_id": module, "module_version": 1}, self.root)

    def events(self) -> list[dict]:
        return runner.load_source(self.source_id, self.root)[1]

    def derive(self, room: str = ROOM) -> int | None:
        return runner.derive_module_metadata(self.source_id, room, self.root)

    def refresh(self, room: str = ROOM, reason: str = REASON) -> int | None:
        return runner.refresh_module_metadata(self.source_id, room, reason, self.root)

    def accept(self, room: str = ROOM, **overrides) -> int:
        values = {
            "form_role": "ground", "rarity_tier": 1, "apollonian": 0.4, "dionysian": 0.6,
            "style_tags": ("flat",), "unique_details": (f"{self.frame}::scuffed floor",),
            "surface_salience": "the scuffed floor", "reason": "Looks right.",
        }
        values.update(overrides)
        return runner.accept_module_metadata(
            self.source_id, room, accept.AcceptFlags(**values), self.root
        )

    def draft(self, room: str = ROOM) -> Path:
        return self.rooms[room] / "module_poetics_v1.json"

    def accepted(self, room: str = ROOM) -> Path:
        return self.rooms[room] / "module_poetics_v2.json"

    def relative(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()

    def make_map(self, cells: list[dict], map_id: str = "gmap-1-test", **changes) -> Path:
        document = {
            "schema_version": 2, "map_id": map_id, "generator_version": "gmap-test", "seed": 1,
            "catalog_snapshot": {"path": self.relative(self.snapshot),
                                 "sha256": sha256_file(self.snapshot)},
            "library_index": {"path": self.relative(self.index_path),
                              "sha256": sha256_file(self.index_path)},
            "lattice": {"kind": "square", "unit_m": 1.0, "port_unit": COMPAT},
            "shape_stage_max": 0, "cells": cells, "edges": [],
            "distribution": {"tier_curve": "flat",
                             "repetition_budget": {"max_same_module_adjacent": 0, "max_same_primitive_run": 3}},
            "void_budget": {"min": 0, "max": 1}, "rules": [],
            "registration_accepted": False, "scale_calibrated": False,
        }
        document.update(changes)
        path = self.maps_dir / f"{map_id}.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        return path

    def propose(self, *maps: Path, room: str = ROOM) -> list[int]:
        return runner.propose_integrations(self.source_id, room, list(maps), self.root)

    def index_sha(self) -> str:
        return sha256_file(self.index_path)

    def write_pins(self, pins: list[dict]) -> Path:
        target = self.root / "godot_walk/room_catalog/library_index_pins.json"
        target.write_text(json.dumps({"schema_version": 1, "pins": pins}), encoding="utf-8")
        return target

    def pin(self, path: str, digest: str | None = None, **changes) -> dict:
        pin = {
            "path": path, "sha256": digest or sha256_file(self.root / path),
            "library_index_sha256": self.index_sha(),
            "reason": "The operator decided this room stays standalone (#291).",
            "issue": 291, "approved_by": "operator", "date": "2026-11-23",
        }
        pin.update(changes)
        return pin

    def kit_draft(self, module: str = KIT, catalog_version: str = VERSION) -> Path:
        kit_dir = self.root / mp_paths.KIT_DRAFT_DIR
        if catalog_version == VERSION:
            return kit_dir / f"{module}-v1.json"
        return kit_dir / f"{module}-v1.{catalog_version}.json"

    def kit_refresh(self, module: str = KIT, reason: str = REASON) -> int | None:
        return kit_stage.refresh_kit(self.index_path, module, reason, self.root)

    def kit_accept(self, module: str = KIT) -> dict[str, str]:
        flags = accept.AcceptFlags(
            "ground", 0, 0.5, 0.5, ("kit",), (), "the plain walls", "Kit baseline."
        )
        return accept.accept_kit(self.index_path, module, flags, mp.draft_path, self.root)

    def kit_events(self) -> list[dict]:
        return kit_ledger.load_kit_events(self.root)


@pytest.fixture
def upgrade(tmp_path: Path) -> Upgrade:
    return Upgrade(tmp_path)


def tree_hash(root: Path, excluded: set[str] | None = None) -> tuple[tuple[str, str], ...]:
    skip = excluded or set()
    entries = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(root).as_posix()
        if relative in skip:
            continue
        entries.append((relative, sha256_file(path)))
    return tuple(entries)


def refresh_ready(upgrade: Upgrade, pair: bool = True) -> tuple[Path, Path]:
    """Room r1 derived at the first version, accepted, then bumped to the second."""
    upgrade.admit()
    upgrade.derive()
    upgrade.accept()
    old_draft = upgrade.draft()
    old_accepted = upgrade.accepted()
    upgrade.bump(pair=pair)
    return old_draft, old_accepted


def generation_ready(upgrade: Upgrade) -> None:
    """Accepted source and kit modules so the map generator has usable modules."""
    upgrade.admit()
    upgrade.derive()
    upgrade.accept()
    mp.derive_all(upgrade.index_path, upgrade.root)
    flags = accept.AcceptFlags("ground", 0, 0.5, 0.5, ("kit",), (), "the plain walls", "Kit baseline.")
    accept.accept_kit(upgrade.index_path, KIT, flags, mp.draft_path, upgrade.root)


def bind_new_index(upgrade: Upgrade) -> None:
    """Follow bump -> refresh -> accept so source and kit records name the new index."""
    upgrade.refresh()
    upgrade.accept()
    upgrade.kit_refresh()
    upgrade.kit_accept()


# --- preflight ---------------------------------------------------------------------


def test_preflight_lists_will_become_stale_and_already_stale(upgrade: Upgrade) -> None:
    upgrade.admit()
    upgrade.derive()
    upgrade.bump()
    upgrade.admit(ROOM2, MODULE2)
    upgrade.derive(ROOM2)
    report, code = lu.preflight(
        upgrade.candidate("11.0.0"), root=upgrade.root, issue=292, date="2026-11-22",
        report_path=upgrade.root / "PREFLIGHT.json",
    )
    assert code == 0
    stale = {entry["path"] for entry in report["groups"]["already_stale"]}
    future = {entry["path"] for entry in report["groups"]["will_become_stale"]}
    assert upgrade.relative(upgrade.draft()) in stale
    assert upgrade.relative(upgrade.draft(ROOM2)) in future
    assert set(report["classes"]) == set(CLASS_LABELS)


def test_preflight_computes_the_future_index_hash(upgrade: Upgrade) -> None:
    candidate = upgrade.candidate("11.0.0")
    report, code = lu.preflight(
        candidate, root=upgrade.root, issue=292, date="2026-11-22",
        report_path=upgrade.root / "PREFLIGHT.json",
    )
    assert code == 0
    snapshot = upgrade.root / "godot_walk/room_catalog/catalog_snapshots/test_kit-11.0.0.json"
    snapshot.write_bytes(candidate.read_bytes())
    built = li.build_index(snapshot, root=upgrade.root, out_dir=upgrade.root / "built-index")
    written = upgrade.root / "built-index" / Path(built["index"]).name
    assert report["candidate"]["index_sha256"] == sha256_file(written)


def test_preflight_writes_no_repository_file(upgrade: Upgrade) -> None:
    upgrade.admit()
    upgrade.derive()
    candidate = upgrade.candidate("11.0.0")
    report_path = upgrade.root / "godot_walk/evidence/PREFLIGHT.json"
    before = tree_hash(upgrade.root)
    lu.preflight(
        candidate, root=upgrade.root, issue=292, date="2026-11-22", report_path=report_path
    )
    assert report_path.is_file()
    assert tree_hash(upgrade.root, {upgrade.relative(report_path)}) == before


def test_preflight_fails_when_the_candidate_version_is_already_used(upgrade: Upgrade) -> None:
    report, code = lu.preflight(
        upgrade.candidate(VERSION), root=upgrade.root, issue=292, date="2026-11-22",
        report_path=upgrade.root / "PREFLIGHT.json",
    )
    assert code == 1
    assert any(
        hazard["code"] == "candidate_version_already_used" and VERSION in hazard["message"]
        for hazard in report["hazards"]
    )


def test_preflight_fails_when_a_pin_hash_changed(upgrade: Upgrade) -> None:
    upgrade.admit()
    upgrade.derive()
    relative = upgrade.relative(upgrade.draft())
    upgrade.write_pins([upgrade.pin(relative, digest="0" * 64)])
    report, code = lu.preflight(
        upgrade.candidate("11.0.0"), root=upgrade.root, issue=292, date="2026-11-22",
        report_path=upgrade.root / "PREFLIGHT.json",
    )
    assert code == 1
    assert any(
        hazard["code"] == "pin_register_broken" and relative in hazard["message"]
        for hazard in report["hazards"]
    )


def test_preflight_reports_a_removed_connector_pair(tmp_path: Path) -> None:
    upgrade = Upgrade(tmp_path, pair=True)
    decision = upgrade.root / "godot_walk/room_catalog/catalog_pair_admission_decision.json"
    decision.write_text(json.dumps({"tested_connector_pair": {"id": PAIR_ID}}), encoding="utf-8")
    report, code = lu.preflight(
        upgrade.candidate("10.0.0", pair=False), root=upgrade.root, issue=292,
        date="2026-11-22", report_path=upgrade.root / "PREFLIGHT.json",
    )
    assert code == 1
    assert PAIR_ID in json.dumps(report["hazards"])


# --- postcheck ---------------------------------------------------------------------


def test_postcheck_passes_when_every_artifact_is_current_or_pinned(upgrade: Upgrade) -> None:
    upgrade.admit()
    upgrade.derive()
    upgrade.accept()
    report, code = lu.postcheck(root=upgrade.root)
    assert code == 0, report["failures"]
    assert report["failures"] == [] and report["decision_event_coverage"] is True


def test_postcheck_fails_on_one_unpinned_stale_draft(upgrade: Upgrade) -> None:
    upgrade.admit()
    upgrade.derive()
    relative = upgrade.relative(upgrade.draft())
    upgrade.bump()
    report, code = lu.postcheck(root=upgrade.root)
    assert code == 1
    assert any(failure.get("path") == relative for failure in report["failures"])


def test_postcheck_carries_a_version_table_block(upgrade: Upgrade) -> None:
    upgrade.admit()
    upgrade.derive()
    upgrade.accept()
    report, code = lu.postcheck(root=upgrade.root)
    assert code == 0, report["failures"]
    block = report["version_table"]
    assert set(block) == {
        "table_version",
        "entries_checked",
        "failures",
        "exit_code",
        "runtime_layers",
        "process_contracts",
    }
    assert block["exit_code"] == 0
    assert block["failures"] == []


@pytest.mark.parametrize("table_exit", [1, 2])
def test_postcheck_fails_on_any_version_table_check_failure(
    upgrade: Upgrade, monkeypatch: pytest.MonkeyPatch, table_exit: int
) -> None:
    upgrade.admit()
    upgrade.derive()
    upgrade.accept()
    block = {
        "table_version": 1,
        "entries_checked": 0,
        "failures": [
            {"code": "drift", "path": "table.json", "expected": "a", "found": "b"}
        ],
        "exit_code": table_exit,
    }
    monkeypatch.setattr(lu, "version_table_check", lambda root=None: block)
    report, code = lu.postcheck(root=upgrade.root)
    assert code == 1
    assert any(
        failure.get("kind") == "version_table" for failure in report["failures"]
    )


def test_postcheck_reports_an_old_map_as_for_older_index(upgrade: Upgrade) -> None:
    old_map = upgrade.make_map(STANDARD)
    upgrade.bump()
    report, code = lu.postcheck(root=upgrade.root)
    assert code == 0, report["failures"]
    assert upgrade.relative(old_map) in {entry["path"] for entry in report["groups"]["for_older_index"]}


def proposed_proposal(upgrade: Upgrade) -> str:
    """Make a map, propose the room against it, and return the proposal path."""
    map_path = upgrade.make_map(STANDARD, map_id="gmap-5-test")
    assert upgrade.propose(map_path)
    return upgrade.events()[-1]["payload"]["proposals"][0]["path"]


def proposal_ready(upgrade: Upgrade) -> None:
    """Accepted source metadata so `propose_integrations` can fit the room."""
    upgrade.admit()
    upgrade.derive()
    upgrade.accept()


def test_postcheck_reports_an_old_integration_proposal_as_for_older_index(
    upgrade: Upgrade,
) -> None:
    proposal_ready(upgrade)
    proposal = proposed_proposal(upgrade)
    upgrade.bump()
    upgrade.refresh()
    upgrade.accept()
    report, code = lu.postcheck(root=upgrade.root)
    assert code == 0, report["failures"]
    assert proposal in {entry["path"] for entry in report["groups"]["for_older_index"]}


def test_postcheck_fails_a_proposal_bound_to_an_unknown_index(upgrade: Upgrade) -> None:
    proposal_ready(upgrade)
    proposal = proposed_proposal(upgrade)
    document = json.loads((upgrade.root / proposal).read_text(encoding="utf-8"))
    document["library_index_sha256"] = "0" * 64
    (upgrade.root / proposal).write_text(json.dumps(document), encoding="utf-8")
    report, code = lu.postcheck(root=upgrade.root)
    assert code == 1
    assert proposal in {failure.get("path") for failure in report["failures"]}


def test_postcheck_fails_a_proposal_when_the_old_index_changed(upgrade: Upgrade) -> None:
    proposal_ready(upgrade)
    proposal = proposed_proposal(upgrade)
    old_index = upgrade.index_path
    upgrade.bump()
    upgrade.refresh()
    upgrade.accept()
    old_index.write_text(old_index.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    report, code = lu.postcheck(root=upgrade.root)
    assert code == 1
    failure = next(f for f in report["failures"] if f.get("path") == proposal)
    assert "missing or changed" in failure["reason"]


def test_postcheck_still_fails_a_current_index_proposal_with_a_bad_map(
    upgrade: Upgrade,
) -> None:
    proposal_ready(upgrade)
    proposal = proposed_proposal(upgrade)
    (upgrade.maps_dir / "gmap-5-test.json").unlink()
    report, code = lu.postcheck(root=upgrade.root)
    assert code == 1
    failure = next(f for f in report["failures"] if f.get("path") == proposal)
    assert "missing" in failure["reason"]


def test_postcheck_reports_a_superseded_draft_as_superseded(upgrade: Upgrade) -> None:
    """A refreshed draft stays on disk; a newer derived event supersedes it.

    Plan section 9.1 lists four states and has no `superseded` state, but a
    refresh never deletes the old file (section 5.1), so a literal reading can
    never reach exit 0 after a refresh. The old file is reported as history and
    is not a failure; the newest logged file is checked as `current`.
    """
    upgrade.admit()
    upgrade.derive()
    old = upgrade.relative(upgrade.draft())
    upgrade.bump()
    upgrade.refresh()
    report, code = lu.postcheck(root=upgrade.root)
    assert code == 0, report["failures"]
    entries = {entry["path"]: entry for entry in report["groups"]["superseded"]}
    assert old in entries
    assert entries[old]["superseded_by"].endswith(f"module_poetics_v1.{BUMPED}.json")


def test_postcheck_fails_when_a_sha256_pin_file_disagrees(upgrade: Upgrade) -> None:
    seal = upgrade.root / "godot_walk/room_catalog/contract_freeze_v1.sha256"
    (upgrade.root / "godot_walk/room_catalog/contract_freeze_v1.json").write_text("{}\n", encoding="utf-8")
    seal.write_text(f"{'0' * 64}  contract_freeze_v1.json\n", encoding="utf-8")
    report, code = lu.postcheck(root=upgrade.root)
    assert code == 1
    assert any("contract_freeze_v1.sha256" in failure.get("path", "") for failure in report["failures"])


def test_postcheck_fails_when_an_approval_receipt_scope_hash_changed(upgrade: Upgrade) -> None:
    note = upgrade.root / "godot_walk/evidence/note.txt"
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text("approved bytes\n", encoding="utf-8")
    receipt = upgrade.root / "godot_walk/room_catalog/operator_approval_receipts/issue-1.json"
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps({
        "schema_version": "operator-approval-receipt-1.0.0", "issue_id": 1,
        "approved_by": "operator", "date": "2026-11-23",
        "scope": [{"path": "godot_walk/evidence/note.txt", "sha256": sha256_file(note), "fields": []}],
    }), encoding="utf-8")
    note.write_text("changed bytes\n", encoding="utf-8")
    report, code = lu.postcheck(root=upgrade.root)
    assert code == 1
    assert any("issue-1.json" in failure.get("path", "") for failure in report["failures"])


# --- pin register ------------------------------------------------------------------


def test_pin_register_rejects_a_pin_without_a_reason(upgrade: Upgrade) -> None:
    pin = upgrade.pin("godot_walk/room_catalog/catalog.json")
    pin.pop("reason")
    upgrade.write_pins([pin])
    with pytest.raises(PinRegisterError, match="reason"):
        load_pins(root=upgrade.root)


def test_pin_register_rejects_a_pin_without_an_issue(upgrade: Upgrade) -> None:
    pin = upgrade.pin("godot_walk/room_catalog/catalog.json")
    pin.pop("issue")
    upgrade.write_pins([pin])
    with pytest.raises(PinRegisterError, match="issue"):
        load_pins(root=upgrade.root)


def test_pin_register_rejects_a_pin_with_a_wrong_sha256(upgrade: Upgrade) -> None:
    upgrade.write_pins([upgrade.pin("godot_walk/room_catalog/catalog.json", digest="0" * 64)])
    with pytest.raises(PinRegisterError, match="hash"):
        load_pins(root=upgrade.root)


# --- refresh -----------------------------------------------------------------------


def test_refresh_writes_a_versioned_draft(upgrade: Upgrade) -> None:
    upgrade.admit()
    upgrade.derive()
    upgrade.bump()
    assert upgrade.refresh() == 4
    target = upgrade.rooms[ROOM] / f"module_poetics_v1.{BUMPED}.json"
    assert target.is_file() and BUMPED in target.name


def test_refresh_keeps_the_old_draft_bytes(upgrade: Upgrade) -> None:
    upgrade.admit()
    upgrade.derive()
    old = upgrade.draft().read_bytes()
    upgrade.bump()
    upgrade.refresh()
    assert upgrade.draft().read_bytes() == old


def test_refresh_logs_one_supersession_record_with_both_hashes_and_both_indices(upgrade: Upgrade) -> None:
    upgrade.admit()
    upgrade.derive()
    old_sha = sha256_file(upgrade.draft())
    old_index_sha = upgrade.index_sha()
    upgrade.bump()
    upgrade.refresh()
    payload = upgrade.events()[-1]["payload"]
    new = upgrade.rooms[ROOM] / f"module_poetics_v1.{BUMPED}.json"
    assert payload["draft_path"] == upgrade.relative(new)
    assert payload["draft_sha256"] == sha256_file(new)
    assert payload["supersedes"]["draft_sha256"] == old_sha
    assert payload["library_index_sha256"] == upgrade.index_sha()
    assert payload["supersedes"]["library_index_sha256"] == old_index_sha
    assert payload["library_index_path"].endswith(f"test_kit-{BUMPED}.json")
    assert payload["supersedes"]["library_index_path"].endswith(f"test_kit-{VERSION}.json")
    assert payload["reason"] == REASON


def test_refresh_is_idempotent(upgrade: Upgrade) -> None:
    upgrade.admit()
    upgrade.derive()
    upgrade.bump()
    upgrade.refresh()
    new = upgrade.rooms[ROOM] / f"module_poetics_v1.{BUMPED}.json"
    bytes_before = new.read_bytes()
    events_before = len(upgrade.events())
    assert upgrade.refresh() is None
    assert new.read_bytes() == bytes_before
    assert len(upgrade.events()) == events_before


def test_refresh_refuses_to_write_through_a_symlink(upgrade: Upgrade) -> None:
    upgrade.admit()
    upgrade.derive()
    upgrade.bump()
    target = upgrade.rooms[ROOM] / f"module_poetics_v1.{BUMPED}.json"
    target.symlink_to(upgrade.draft())
    with pytest.raises(DeterministicWriteError):
        upgrade.refresh()


def test_refresh_stops_when_the_module_is_not_in_the_current_index(upgrade: Upgrade) -> None:
    upgrade.admit()
    upgrade.derive()
    upgrade.bump(pair=False, modules=[KIT, MODULE2])
    with pytest.raises(WorkflowGateError, match="no module in the current library index"):
        upgrade.refresh()


def test_refresh_records_content_changed_for_a_new_tested_socket(upgrade: Upgrade) -> None:
    """A socket moves from untested to tested, so both port lists change.

    Plan section 5.3 shows only `["ports.tested_sockets"]`; rule 5.1.6 asks for
    every content field that changed, and `ports.untested_sockets` loses the same
    socket, so the true list has both entries.
    """
    upgrade.admit()
    upgrade.derive()
    assert json.loads(upgrade.draft().read_text())["ports"]["untested_sockets"] == ["north", "south"]
    upgrade.bump(pair=True)
    upgrade.refresh()
    payload = upgrade.events()[-1]["payload"]
    assert "ports.tested_sockets" in payload["content_changed"]
    assert payload["content_changed"] == ["ports.tested_sockets", "ports.untested_sockets"]


def test_verified_draft_uses_the_newest_derived_event(upgrade: Upgrade) -> None:
    upgrade.admit()
    upgrade.derive()
    upgrade.bump()
    upgrade.refresh()
    _, index, index_sha = current_index(upgrade.root)
    entry = room_entry(upgrade.source_id, ROOM, index, upgrade.root)
    record, relative, digest = verified_draft(upgrade.events(), entry, index_sha, upgrade.root)
    assert relative.endswith(f"module_poetics_v1.{BUMPED}.json")
    assert record["library_index"]["sha256"] == index_sha and digest == sha256_file(upgrade.root / relative)


def test_verified_draft_still_rejects_the_old_draft(upgrade: Upgrade) -> None:
    upgrade.admit()
    upgrade.derive()
    upgrade.bump()
    _, index, index_sha = current_index(upgrade.root)
    entry = room_entry(upgrade.source_id, ROOM, index, upgrade.root)
    with pytest.raises(WorkflowGateError, match="stale"):
        verified_draft(upgrade.events(), entry, index_sha, upgrade.root)


# --- accept after refresh ---------------------------------------------------------


def test_accept_after_refresh_writes_the_versioned_accepted_path(upgrade: Upgrade) -> None:
    refresh_ready(upgrade)
    upgrade.refresh()
    assert upgrade.accept() == 6
    target = upgrade.rooms[ROOM] / f"module_poetics_v2.{BUMPED}.json"
    assert target.is_file()


def test_accept_after_refresh_keeps_the_old_accepted_bytes(upgrade: Upgrade) -> None:
    refresh_ready(upgrade)
    old = upgrade.accepted().read_bytes()
    upgrade.refresh()
    upgrade.accept()
    assert upgrade.accepted().read_bytes() == old


def test_accept_after_refresh_records_supersedes_accepted(upgrade: Upgrade) -> None:
    _, old_accepted = refresh_ready(upgrade)
    prior = json.loads(old_accepted.read_text(encoding="utf-8"))
    old_accepted_sha = sha256_file(old_accepted)
    upgrade.refresh()
    upgrade.accept()
    payload = upgrade.events()[-1]["payload"]
    new = upgrade.rooms[ROOM] / f"module_poetics_v2.{BUMPED}.json"
    assert payload["path"] == upgrade.relative(new)
    assert payload["sha256"] == sha256_file(new)
    assert payload["supersedes"]["path"].endswith(f"module_poetics_v1.{BUMPED}.json")
    superseded = payload["supersedes_accepted"]
    assert superseded["path"] == upgrade.relative(old_accepted)
    assert superseded["sha256"] == old_accepted_sha
    assert superseded["library_index_path"] == prior["library_index"]["path"]
    assert superseded["library_index_sha256"] == prior["library_index"]["sha256"]
    assert superseded["library_index_path"].endswith(f"test_kit-{VERSION}.json")
    assert "content_changed" in payload


# --- citation checker -------------------------------------------------------------


def test_citation_checker_flags_an_uncited_versioned_accepted_file(upgrade: Upgrade) -> None:
    refresh_ready(upgrade)
    upgrade.refresh()
    upgrade.accept()
    stray = upgrade.rooms[ROOM] / f"module_poetics_v2.{BUMPED}.9.json"
    shutil.copy(upgrade.rooms[ROOM] / f"module_poetics_v2.{BUMPED}.json", stray)
    with pytest.raises(SourceLibraryError) as raised:
        validate_decision_event_coverage(upgrade.root)
    assert upgrade.relative(stray) in str(raised.value)


def test_citation_checker_flags_a_versioned_accepted_file_whose_bytes_changed(upgrade: Upgrade) -> None:
    refresh_ready(upgrade)
    upgrade.refresh()
    upgrade.accept()
    target = upgrade.rooms[ROOM] / f"module_poetics_v2.{BUMPED}.json"
    target.write_text(target.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(SourceLibraryError, match="bytes changed"):
        validate_decision_event_coverage(upgrade.root)


def test_citation_checker_still_accepts_the_first_accepted_record(upgrade: Upgrade) -> None:
    upgrade.admit()
    upgrade.derive()
    upgrade.accept()
    validate_decision_event_coverage(upgrade.root)


# --- propose and map generation ----------------------------------------------------


def test_propose_after_refresh_and_accept_uses_the_current_map(upgrade: Upgrade) -> None:
    refresh_ready(upgrade)
    upgrade.refresh()
    upgrade.accept()
    map_path = upgrade.make_map(STANDARD, map_id="gmap-9-test")
    assert upgrade.propose(map_path) == [7]
    payload = upgrade.events()[-1]["payload"]
    proposal = json.loads((upgrade.root / payload["proposals"][0]["path"]).read_text())
    assert proposal["library_index_sha256"] == upgrade.index_sha()


def test_propose_still_rejects_a_map_bound_to_an_older_index(upgrade: Upgrade) -> None:
    upgrade.admit()
    upgrade.derive()
    old_map = upgrade.make_map(STANDARD, map_id="gmap-8-test")
    upgrade.bump()
    upgrade.refresh()
    with pytest.raises(WorkflowGateError, match="stale hash"):
        upgrade.propose(old_map)


def test_map_generation_refuses_a_rebound_seed(tmp_path: Path) -> None:
    upgrade = Upgrade(tmp_path, pair=True)
    generation_ready(upgrade)
    gm.generate(seed=7, index_path=upgrade.index_path, root=upgrade.root,
                version="gmap-0.9.0", cells=6)
    upgrade.bump()
    bind_new_index(upgrade)
    with pytest.raises(DeterministicWriteError):
        gm.generate(seed=7, index_path=upgrade.index_path, root=upgrade.root,
                    version="gmap-0.9.0", cells=6)


def test_map_generation_with_a_new_seed_binds_the_current_index(tmp_path: Path) -> None:
    upgrade = Upgrade(tmp_path, pair=True)
    generation_ready(upgrade)
    gm.generate(seed=7, index_path=upgrade.index_path, root=upgrade.root,
                version="gmap-0.9.0", cells=6)
    upgrade.bump()
    bind_new_index(upgrade)
    result = gm.generate(seed=8, index_path=upgrade.index_path, root=upgrade.root,
                         version="gmap-0.9.0", cells=6)
    document = json.loads((upgrade.maps_dir / f"{result['map_id']}.json").read_text())
    assert document["library_index"]["sha256"] == upgrade.index_sha()


# --- kit module refresh (#309) -----------------------------------------------------


def test_preflight_lists_a_kit_draft_and_its_refresh_stage(upgrade: Upgrade) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    upgrade.bump(pair=True)
    report, code = lu.preflight(
        upgrade.candidate("11.0.0"), root=upgrade.root, issue=309, date="2026-11-25",
        report_path=upgrade.root / "PREFLIGHT.json",
    )
    assert code == 0
    stale = {entry["path"] for entry in report["groups"]["already_stale"]}
    assert upgrade.relative(upgrade.kit_draft()) in stale
    assert "refresh-kit" in report["refresh_stages"]["worker"]["kit_derived_draft"]
    assert "accept-kit" in report["refresh_stages"]["operator"]["kit_accepted_metadata"]


def test_refresh_kit_writes_a_versioned_draft(upgrade: Upgrade) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    upgrade.bump(pair=True)
    assert upgrade.kit_refresh() == 1
    target = upgrade.kit_draft(catalog_version=BUMPED)
    assert target.is_file() and BUMPED in target.name
    draft = json.loads(target.read_text(encoding="utf-8"))
    assert draft["library_index"]["sha256"] == upgrade.index_sha()


def test_refresh_kit_keeps_the_old_draft_bytes(upgrade: Upgrade) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    old = upgrade.kit_draft().read_bytes()
    upgrade.bump(pair=True)
    upgrade.kit_refresh()
    assert upgrade.kit_draft().read_bytes() == old


def test_refresh_kit_logs_one_supersession_record_with_both_hashes_and_both_indices(
    upgrade: Upgrade,
) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    old_sha = sha256_file(upgrade.kit_draft())
    old_index_sha = upgrade.index_sha()
    upgrade.bump(pair=True)
    upgrade.kit_refresh()
    record = upgrade.kit_events()[-1]
    new = upgrade.kit_draft(catalog_version=BUMPED)
    assert record["event_type"] == "module_metadata_derived"
    assert record["module_id"] == KIT
    assert record["draft_path"] == upgrade.relative(new)
    assert record["draft_sha256"] == sha256_file(new)
    assert record["supersedes"]["draft_path"] == upgrade.relative(upgrade.kit_draft())
    assert record["supersedes"]["draft_sha256"] == old_sha
    assert record["library_index_sha256"] == upgrade.index_sha()
    assert record["supersedes"]["library_index_sha256"] == old_index_sha
    assert record["library_index_path"].endswith(f"test_kit-{BUMPED}.json")
    assert record["supersedes"]["library_index_path"].endswith(f"test_kit-{VERSION}.json")
    assert record["reason"] == REASON


def test_refresh_kit_is_idempotent(upgrade: Upgrade) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    upgrade.bump(pair=True)
    upgrade.kit_refresh()
    new = upgrade.kit_draft(catalog_version=BUMPED)
    bytes_before = new.read_bytes()
    events_before = len(upgrade.kit_events())
    assert upgrade.kit_refresh() is None
    assert new.read_bytes() == bytes_before
    assert len(upgrade.kit_events()) == events_before


def test_refresh_kit_refuses_a_source_module(upgrade: Upgrade) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    upgrade.bump(pair=True)
    with pytest.raises(WorkflowGateError, match="has a source video"):
        upgrade.kit_refresh(MODULE)


def test_refresh_kit_stops_when_the_module_is_not_in_the_current_index(upgrade: Upgrade) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    upgrade.bump(pair=False, modules=[MODULE, MODULE2])
    with pytest.raises(WorkflowGateError, match="Unknown module in index"):
        upgrade.kit_refresh()


def test_refresh_kit_records_content_changed_when_a_socket_becomes_tested(
    upgrade: Upgrade,
) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    old = json.loads(upgrade.kit_draft().read_text(encoding="utf-8"))
    assert old["ports"]["tested_sockets"] == [] and old["ports"]["untested_sockets"] == ["south"]
    upgrade.bump(pair=True)
    upgrade.kit_refresh()
    record = upgrade.kit_events()[-1]
    assert record["content_changed"] == ["ports.tested_sockets", "ports.untested_sockets"]


def test_refresh_kit_refuses_a_draft_that_does_not_match_its_recorded_index(
    upgrade: Upgrade,
) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    draft = json.loads(upgrade.kit_draft().read_text(encoding="utf-8"))
    draft["deriver_version"] = "a different deriver"
    upgrade.kit_draft().write_text(json.dumps(draft), encoding="utf-8")
    upgrade.bump(pair=True)
    with pytest.raises(WorkflowGateError, match="does not match a derivation"):
        upgrade.kit_refresh()


def test_postcheck_reports_a_superseded_kit_draft_as_superseded(upgrade: Upgrade) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    old = upgrade.relative(upgrade.kit_draft())
    upgrade.bump(pair=True)
    upgrade.kit_refresh()
    report, _ = lu.postcheck(root=upgrade.root)
    entries = {entry["path"]: entry for entry in report["groups"]["superseded"]}
    assert old in entries
    assert entries[old]["superseded_by"].endswith(f"{KIT}-v1.{BUMPED}.json")
    assert all(failure.get("path") != old for failure in report["failures"])


def test_accept_kit_after_refresh_writes_the_versioned_accepted_path(upgrade: Upgrade) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    upgrade.kit_accept()
    upgrade.bump(pair=True)
    upgrade.kit_refresh()
    result = upgrade.kit_accept()
    target = upgrade.root / mp_paths.KIT_DRAFT_DIR / f"{KIT}-v1.{BUMPED}.accepted.json"
    assert result["accepted"] == upgrade.relative(target)
    assert json.loads(target.read_text(encoding="utf-8"))["library_index"]["sha256"] == (
        upgrade.index_sha()
    )


def test_accept_kit_after_refresh_records_supersedes_accepted(upgrade: Upgrade) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    upgrade.kit_accept()
    old_accepted = upgrade.root / mp_paths.KIT_DRAFT_DIR / f"{KIT}-v1.accepted.json"
    old_bytes, old_sha = old_accepted.read_bytes(), sha256_file(old_accepted)
    old_index_sha = upgrade.index_sha()
    upgrade.bump(pair=True)
    upgrade.kit_refresh()
    upgrade.kit_accept()
    record = upgrade.kit_events()[-1]
    superseded = record["supersedes_accepted"]
    assert superseded["path"] == upgrade.relative(old_accepted)
    assert superseded["sha256"] == old_sha
    assert superseded["library_index_sha256"] == old_index_sha
    assert superseded["library_index_path"].endswith(f"test_kit-{VERSION}.json")
    assert "ports.tested_sockets" in record["content_changed"]
    assert old_accepted.read_bytes() == old_bytes


def test_accept_kit_after_a_second_bump_refuses_without_a_new_refresh(upgrade: Upgrade) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    upgrade.bump(pair=True)
    upgrade.kit_refresh()
    upgrade.bump("11.0.0", pair=True)
    with pytest.raises(accept.AcceptError, match="stale"):
        upgrade.kit_accept()


def test_accept_kit_refuses_a_versioned_draft_that_is_not_logged(upgrade: Upgrade) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    upgrade.bump(pair=True)
    target = upgrade.kit_draft(catalog_version=BUMPED)
    source = json.loads(upgrade.kit_draft().read_text(encoding="utf-8"))
    source["library_index"]["sha256"] = upgrade.index_sha()
    target.write_text(json.dumps(source), encoding="utf-8")
    with pytest.raises(accept.AcceptError, match="no module_metadata_derived record cites it"):
        upgrade.kit_accept()


def test_postcheck_fails_when_a_kit_ledger_citation_changed(upgrade: Upgrade) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    upgrade.kit_accept()
    accepted = upgrade.root / mp_paths.KIT_DRAFT_DIR / f"{KIT}-v1.accepted.json"
    accepted.write_text(accepted.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    report, code = lu.postcheck(root=upgrade.root)
    assert code == 1
    assert any(
        failure.get("kind") == "ledger_citation"
        and failure.get("path", "").endswith("decisions.jsonl")
        and failure.get("target") == upgrade.relative(accepted)
        for failure in report["failures"]
    )


def test_refresh_kit_after_a_second_bump_follows_the_chain(upgrade: Upgrade) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    upgrade.bump(pair=True)
    upgrade.kit_refresh()
    upgrade.bump("11.0.0", pair=True)
    upgrade.kit_refresh()
    records = [record for record in upgrade.kit_events() if record["module_id"] == KIT]
    assert [record["draft_path"] for record in records] == [
        upgrade.relative(upgrade.kit_draft(catalog_version=BUMPED)),
        upgrade.relative(upgrade.kit_draft(catalog_version="11.0.0")),
    ]
    assert records[-1]["supersedes"]["draft_path"] == records[0]["draft_path"]
    report, _ = lu.postcheck(root=upgrade.root)
    superseded = {entry["path"]: entry for entry in report["groups"]["superseded"]}
    fixed = upgrade.relative(upgrade.kit_draft())
    assert superseded[fixed]["superseded_by"] == records[-1]["draft_path"]


def test_postcheck_reports_a_superseded_kit_accepted_record(upgrade: Upgrade) -> None:
    mp.derive_all(upgrade.index_path, upgrade.root)
    upgrade.kit_accept()
    old_accepted = upgrade.relative(upgrade.root / mp_paths.KIT_DRAFT_DIR / f"{KIT}-v1.accepted.json")
    upgrade.bump(pair=True)
    upgrade.kit_refresh()
    upgrade.kit_accept()
    report, _ = lu.postcheck(root=upgrade.root)
    superseded = {entry["path"]: entry for entry in report["groups"]["superseded"]}
    assert old_accepted in superseded
    assert superseded[old_accepted]["superseded_by"].endswith(f"{KIT}-v1.{BUMPED}.accepted.json")
    current = {entry["path"] for entry in report["groups"]["current"]}
    assert any(path.endswith(f"{KIT}-v1.{BUMPED}.accepted.json") for path in current)
    assert all(failure.get("path") != old_accepted for failure in report["failures"])
