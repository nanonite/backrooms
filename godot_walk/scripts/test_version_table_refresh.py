"""Tests for the bump refresh and accept-script stages (issue #295 phase 6b).

Every test runs against a throw-away copy of the repository data. The live
catalog, table, snapshot, index, receipts and evidence are never read for a
write and never changed. The accept commands are simulated by the test only;
the tool itself never runs one.
"""

from __future__ import annotations

import ast
import json
import re
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import chain_rebuild as cr
import module_chain_versions as mcv
import test_version_table_bump as base
import version_table as vt
import version_table_accept_script as accept_script
import version_table_batch_accept as batch_accept
import version_table_bump as vb
import version_table_refresh as refresh
from deterministic_json import ROOT, sha256_file

CATALOG = Path("godot_walk/room_catalog/catalog.json")
TABLE = vt.TABLE_PATH
SOURCE_LIBRARY = Path("godot_walk/source_library")
PROBE_FILES = (
    "godot_walk/evidence/2026-11-11-issue-216/module_acoustics_probe_results.json",
    "godot_walk/evidence/2026-11-25-issue-308/module_acoustics_probe_results_chevron_v2.json",
    "godot_walk/evidence/2026-11-27-issue-318/module_acoustics_probe_results_wooden.json",
    "godot_walk/evidence/2026-11-27-issue-317-chevron-pair/module_acoustics_probe_corridor.json",
    "godot_walk/evidence/2026-11-27-issue-317-chevron-pair/module_acoustics_probe_cross.json",
)
DATA_SUFFIXES = (".json", ".jsonl", ".md", ".toml", ".tscn")


def _copy_tree(root: Path) -> None:
    base._copy_data(ROOT, root)
    for path in (ROOT / SOURCE_LIBRARY).rglob("*"):
        if not path.is_file() or path.suffix not in DATA_SUFFIXES:
            continue
        destination = root / path.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
    pictures = ROOT / "data/pictures"
    if pictures.is_dir():
        shutil.copytree(pictures, root / "data/pictures")
    for relative in ("docs/GENERATIVE_MAP_TEMPLATE_PROPOSAL.md", *PROBE_FILES):
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / relative, destination)


def _source_index(root: Path) -> dict:
    for candidate in sorted((root / SOURCE_LIBRARY).glob("*.json")):
        document = json.loads(candidate.read_text(encoding="utf-8"))
        if isinstance(document, dict) and "sources" in document:
            return document
    return {"sources": []}


def _stub_media(root: Path) -> None:
    """Empty video files and frame files so the copy needs no media bytes."""
    videos = root / "data/videos"
    videos.mkdir(parents=True, exist_ok=True)
    for entry in _source_index(root)["sources"]:
        source_path = entry.get("source_path")
        if not source_path or not source_path.startswith("data/videos/"):
            continue
        target = root / source_path
        if not target.is_file():
            target.write_bytes(b"")
    for accepted in (root / SOURCE_LIBRARY).rglob("module_poetics_v2*.json"):
        record = json.loads(accepted.read_text(encoding="utf-8"))
        for detail in (record.get("poetics") or {}).get("unique_details") or []:
            frame = root / detail["source_frame"]
            frame.parent.mkdir(parents=True, exist_ok=True)
            if not frame.exists():
                frame.write_bytes(b"")


@pytest.fixture(scope="session")
def pristine(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("pristine") / "repo"
    _copy_tree(root)
    _stub_media(root)
    return root


@pytest.fixture
def repo(pristine: Path, tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    shutil.copytree(pristine, root)
    return root


@pytest.fixture
def media(monkeypatch: pytest.MonkeyPatch, repo: Path) -> None:
    """Accept the copy's placeholder media as the registered bytes."""
    import video_source_library as source_library

    digests = {
        str((repo / entry["source_path"]).resolve()): entry["source_sha256"]
        for entry in _source_index(repo)["sources"]
        if entry.get("source_path", "").startswith("data/videos/")
    }
    original = source_library.sha256_file

    def fake_sha256(path: Path) -> str:
        return digests.get(str(Path(path).resolve()), original(path))

    monkeypatch.setattr(source_library, "sha256_file", fake_sha256)
    monkeypatch.setattr(
        source_library, "_verify_artifact_reference", lambda reference, root: None
    )


def _candidate(root: Path, version: str | None = None) -> Path:
    version = (
        _next_catalog_version(root) if version is None else version
    )
    document = json.loads((root / CATALOG).read_text(encoding="utf-8"))
    document["catalog_version"] = version
    target = root.parent / f"candidate-{version}.json"
    target.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    return target


def _next_minor(version: str) -> str:
    match = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?$", version)
    if match is None:
        raise AssertionError(f"cannot advance {version!r}")
    major, minor, _patch = match.groups()
    return f"{version[: match.start()]}{int(major)}.{int(minor) + 1}.0"


def _next_catalog_version(root: Path) -> str:
    return _next_minor(
        json.loads((root / CATALOG).read_text(encoding="utf-8"))["catalog_version"]
    )


def _poetics_version(catalog_version: str) -> str:
    return "1.0." + catalog_version.split(".", 1)[1]


def _bump(root: Path) -> dict:
    version = _next_catalog_version(root)
    return vb.apply_bump(
        "live_catalog", version, 331, "fixture catalog bump", 755, _candidate(root, version), root=root
    )


def _bump_version(root: Path) -> int:
    return vt.load_table(root=root)["table_version"]


def _module_ids(root: Path) -> tuple[set[str], set[str]]:
    index_path, _, _ = vt.current_index(root)
    index = json.loads(index_path.read_text())
    source = {entry["module_id"] for entry in index["modules"] if entry.get("room_dir")}
    kit = {entry["module_id"] for entry in index["modules"] if not entry.get("room_dir")}
    return source, kit


def simulate_accepts(root: Path) -> int:
    """Test-only operator accept simulation; the tool never calls these."""
    from module_metadata_accept import AcceptFlags, accept_kit
    from module_poetics_paths import draft_path as kit_draft_path
    from source_ingestion_runner import accept_module_metadata

    index_path, _, _ = vt.current_index(root)
    table_version = _bump_version(root)
    receipt = json.loads(
        (root / "godot_walk/room_catalog/version_table_receipts" / f"{table_version}.json").read_text()
    )
    seen: set[tuple[str, str]] = set()
    for item in receipt["pending_work"]:
        relative = item["path"]
        if item["class"] == "source_accepted_metadata":
            parts = Path(relative).parts
            index = parts.index("sources")
            source_id, room_id = parts[index + 1], parts[index + 3]
            key = ("source", source_id, room_id)
        elif item["class"] == "kit_accepted_metadata":
            module_id = Path(relative).name.removesuffix(".accepted.json").rsplit("-v", 1)[0]
            key = ("kit", module_id)
            source_id = room_id = None
        else:
            continue
        if key in seen:
            continue
        seen.add(key)
        record = json.loads((root / relative).read_text(encoding="utf-8"))
        poetics = record["poetics"]
        flags = AcceptFlags(
            form_role=poetics["form_role"],
            rarity_tier=poetics["rarity_tier"],
            apollonian=poetics["apollonian"],
            dionysian=poetics["dionysian"],
            style_tags=tuple(poetics["style_tags"]),
            unique_details=tuple(
                f"{detail['source_frame']}::{detail['description']}"
                for detail in poetics["unique_details"]
            ),
            surface_salience=poetics["surface_salience"],
            reason="simulated operator accept for the fixture",
        )
        if key[0] == "source":
            accept_module_metadata(source_id, room_id, flags, root=root)
        else:
            accept_kit(index_path, key[1], flags, kit_draft_path, root=root)
    return len(seen)


def _tree_hashes(root: Path, paths: list[Path]) -> dict[str, str]:
    return {path.relative_to(root).as_posix(): sha256_file(path) for path in paths}


# --- the refresh stage -------------------------------------------------------------


def test_refresh_writes_versioned_drafts_and_keeps_the_old_files(repo: Path, media: None) -> None:
    old_catalog = base.live_version(repo)
    old_row = vt.current_chain_release(root=repo)
    _bump(repo)
    bump_version = _bump_version(repo)
    new_catalog = vt.current_catalog_version(repo)
    old_poetics = _poetics_version(old_catalog)
    new_poetics = _poetics_version(new_catalog)
    old_drafts = sorted(
        list((repo / SOURCE_LIBRARY).rglob(f"module_poetics_v{old_poetics}.json"))
        + list((repo / "godot_walk/room_catalog/module_poetics").glob(f"*-v{old_poetics}.json"))
    )
    old_chain = sorted(
        list(
            (repo / "godot_walk/room_catalog/module_profiles").glob(
                f"*-{old_row['profile_file_version']}.json"
            )
        )
        + list(
            (repo / "godot_walk/room_catalog/module_surface_palettes").glob(
                f"*-{old_row['descriptor_file_version']}*.json"
            )
        )
    )
    before_drafts = _tree_hashes(repo, old_drafts)
    before_chain = _tree_hashes(repo, old_chain)

    result = refresh.refresh_bump(bump_version, root=repo)

    assert result["exit_code"] == 0
    stages = {stage["name"]: stage for stage in result["stages"]}
    assert stages["refresh-module-metadata"]["status"] == "ran"
    assert len(stages["refresh-module-metadata"]["written"]) == 16
    assert stages["refresh-kit"]["status"] == "ran"
    assert len(stages["refresh-kit"]["written"]) == 6
    assert stages["chain-rebuild"]["status"] == "deferred"
    assert stages["propose-integrations"]["status"] == "skipped"
    assert "for_older_index" in stages["propose-integrations"]["reason"]
    new_drafts = list((repo / SOURCE_LIBRARY).rglob(f"module_poetics_v{new_poetics}.json"))
    new_kit = list(
        (repo / "godot_walk/room_catalog/module_poetics").glob(f"*-v{new_poetics}.json")
    )
    assert len(new_drafts) == 16
    assert len(new_kit) == 6
    assert _tree_hashes(repo, old_drafts) == before_drafts
    assert _tree_hashes(repo, old_chain) == before_chain
    assert not list(
        (repo / SOURCE_LIBRARY).rglob(f"module_poetics_v2.{new_poetics}.json")
    )
    receipt = json.loads(
        (
            repo
            / "godot_walk/room_catalog/version_table_receipts"
            / f"{bump_version}.json"
        ).read_text()
    )
    assert receipt["state"] == "pending"
    assert receipt["refresh"]["stages"]
    assert len(receipt["pending"]) < 370


def test_a_second_refresh_writes_nothing_new(repo: Path, media: None) -> None:
    _bump(repo)
    bump_version = _bump_version(repo)
    refresh.refresh_bump(bump_version, root=repo)
    second = refresh.refresh_bump(bump_version, root=repo)

    assert second["written"] == []
    stages = {stage["name"]: stage for stage in second["stages"]}
    assert stages["refresh-module-metadata"]["status"] == "skipped"
    assert stages["refresh-kit"]["status"] == "skipped"


def test_refresh_refuses_a_completed_or_foreign_bump(repo: Path) -> None:
    _bump(repo)
    with pytest.raises(refresh.RefreshError):
        refresh.refresh_bump(99, root=repo)


# --- the accept script -------------------------------------------------------------


def test_accept_script_lists_every_module_and_nothing_else(
    repo: Path, media: None
) -> None:
    expected_rooms = base.current_accepted_rooms(repo)
    expected_kits = base.current_accepted_kit_modules(repo)
    _bump(repo)
    bump_version = _bump_version(repo)
    refresh.refresh_bump(bump_version, root=repo)
    result = accept_script.generate_accept_script(bump_version, root=repo)

    script = (repo / result["script"]).read_text(encoding="utf-8")
    source_modules, kit_modules = _module_ids(repo)
    source_lines = [
        line for line in script.splitlines() if line.startswith("python3 ") and " accept-module-metadata " in line
    ]
    kit_lines = [
        line for line in script.splitlines() if line.startswith("python3 ") and " accept-kit " in line
    ]
    assert len(expected_rooms) == 16
    assert len(expected_kits) == 6
    assert len(source_lines) == len(source_modules) == len(expected_rooms)
    assert len(kit_lines) == len(kit_modules) == len(expected_kits)
    for source_id, room_id in expected_rooms:
        assert f"accept-module-metadata {source_id} --room-id {room_id}" in script
    for module_id in expected_kits:
        assert f"--module-id {module_id}" in script
    for module_id in source_modules | kit_modules:
        assert script.count(module_id) >= 1
    assert not [
        line
        for line in script.splitlines()
        if line.startswith("python3 ") and "decide-integration" in line
    ]
    # The fifteen proposals cite a present older index and an intact map, so
    # the for_older_index rule leaves them alone and no decision is pending.
    assert script.count("DECISION NEEDED") == 0
    assert "15 integration proposals stay for_older_index" in script
    assert 'cd "$(dirname "$0")/../../.."' in script
    assert result["script"].startswith("godot_walk/evidence/")
    assert f"-bump-{bump_version}/" in result["script"]
    assert result["source_commands"] == len(expected_rooms)
    assert result["kit_commands"] == len(expected_kits)
    assert result["decision_comments"] == 0
    assert len(result["modules"]) == 22


def test_the_bump_pending_set_excludes_maps_and_fills(repo: Path, media: None) -> None:
    _bump(repo)
    bump_version = _bump_version(repo)
    receipt = json.loads(
        (
            repo
            / "godot_walk/room_catalog/version_table_receipts"
            / f"{bump_version}.json"
        ).read_text()
    )

    maps = repo / "godot_walk/room_catalog/generative_maps"
    committed = [path for path in maps.glob("*.json") if not path.name.endswith(".fill.json")]
    fills = list(maps.glob("*.fill.json"))
    classes = {item["class"] for item in receipt["pending_work"]}
    assert not classes & {"committed_map", "map_fill", "map_drawing"}
    assert receipt["informational"]["for_older_index"]["committed_maps"] == len(committed)
    assert receipt["informational"]["for_older_index"]["map_fills"] == len(fills)
    assert receipt["informational"]["for_older_index"]["proposals"] == 15


# --- the batch accept -------------------------------------------------------------


def _decision_events(root: Path) -> int:
    total = 0
    for ledger in (root / SOURCE_LIBRARY).glob("*/events.jsonl"):
        for line in ledger.read_text(encoding="utf-8").splitlines():
            if line.strip() and json.loads(line).get("event_type") == "integration_decision_recorded":
                total += 1
    return total


def _accepted_files(root: Path) -> list[str]:
    return sorted(
        path.relative_to(root).as_posix()
        for path in list((root / SOURCE_LIBRARY).rglob("module_poetics_v2*.json"))
        + list((root / "godot_walk/room_catalog/module_poetics").glob("*.accepted.json"))
    )


def test_batch_accept_dry_run_writes_nothing(repo: Path, media: None) -> None:
    _bump(repo)
    bump_version = _bump_version(repo)
    refresh.refresh_bump(bump_version, root=repo)
    receipt = (
        repo
        / "godot_walk/room_catalog/version_table_receipts"
        / f"{bump_version}.json"
    )
    receipt_before = receipt.read_bytes()
    accepted_before = _accepted_files(repo)

    result = batch_accept.accept_pending(
        336, "fixture batch accept", 755, dry_run=True, root=repo
    )

    assert result["applied"] is False
    assert result["records_written"] == 0
    assert result["source_records"] == 16
    assert result["kit_records"] == 6
    assert result["approval_count"] == 1
    assert result["operator_comment"] == 755
    assert result["integration_decisions"] == 0
    assert len(result["records"]) == 22
    assert _accepted_files(repo) == accepted_before
    assert receipt.read_bytes() == receipt_before


def test_batch_accept_writes_every_record_with_one_approval(
    repo: Path, media: None
) -> None:
    _bump(repo)
    bump_version = _bump_version(repo)
    refresh.refresh_bump(bump_version, root=repo)
    decisions_before = _decision_events(repo)

    result = batch_accept.accept_pending(
        336, "fixture batch accept", 755, root=repo
    )

    assert result["applied"] is True
    assert result["records_written"] == 22
    assert result["source_records"] == 16
    assert result["kit_records"] == 6
    assert result["approval_count"] == 1
    assert result["operator_comment"] == 755
    assert result["integration_decisions"] == 0
    assert _decision_events(repo) == decisions_before
    assert len(result["written"]) == 22
    for relative in result["written"]:
        assert (repo / relative).is_file()

    receipt = json.loads(
        (
            repo
            / "godot_walk/room_catalog/version_table_receipts"
            / f"{bump_version}.json"
        ).read_text()
    )
    assert receipt["accept"]["operator_comment"] == 755
    assert receipt["accept"]["approval_count"] == 1
    assert receipt["accept"]["records_written"] == 22
    assert receipt["accept"]["integration_decisions"] == 0

    refresh.refresh_bump(bump_version, root=repo)
    assert vb.complete_bump(bump_version, root=repo)["state"] == "complete"


def test_batch_accept_refuses_a_draft_that_does_not_rederive(
    repo: Path, media: None
) -> None:
    _bump(repo)
    bump_version = _bump_version(repo)
    refresh.refresh_bump(bump_version, root=repo)
    planned = batch_accept.accept_pending(
        336, "fixture batch accept", 755, dry_run=True, root=repo
    )
    draft = repo / planned["records"][0]["draft"]
    record = json.loads(draft.read_text(encoding="utf-8"))
    record["layers"]["light"]["note"] = "hand edited"
    draft.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    with pytest.raises(batch_accept.BatchAcceptError, match="does not re-derive"):
        batch_accept.accept_pending(
            336, "fixture batch accept", 755, root=repo
        )


# --- the whole sequence ------------------------------------------------------------


def test_the_full_sequence_completes_only_after_the_accepts(
    repo: Path, media: None
) -> None:
    old_row = vt.current_chain_release(root=repo)
    _bump(repo)
    bump_version = _bump_version(repo)
    new_catalog = vt.current_catalog_version(repo)
    expected_row = cr.next_chain_row(old_row, new_catalog)
    refresh.refresh_bump(bump_version, root=repo)
    with pytest.raises(vt.VersionTableError, match="cannot complete"):
        vb.complete_bump(bump_version, root=repo)

    old_acoustics = (
        repo
        / "godot_walk/room_catalog"
        / f"module_acoustics_v{old_row['acoustics_file_version'].removeprefix('v')}.json"
    )
    old_coverage = (
        repo
        / "godot_walk/room_catalog"
        / f"module_surface_palette_coverage_v{old_row['coverage_file_version'].removeprefix('v')}.json"
    )
    before = _tree_hashes(repo, [old_acoustics, old_coverage])

    accepted = simulate_accepts(repo)
    assert accepted == 22
    second = refresh.refresh_bump(bump_version, root=repo)
    stages = {stage["name"]: stage for stage in second["stages"]}
    assert stages["chain-rebuild"]["status"] == "ran"
    assert stages["chain-rebuild"]["written"]
    assert _tree_hashes(repo, [old_acoustics, old_coverage]) == before
    new_acoustics = (
        repo
        / "godot_walk/room_catalog"
        / f"module_acoustics_v{expected_row['acoustics_file_version'].removeprefix('v')}.json"
    )
    new_coverage = (
        repo
        / "godot_walk/room_catalog"
        / f"module_surface_palette_coverage_v{expected_row['coverage_file_version'].removeprefix('v')}.json"
    )
    assert new_acoustics.is_file()
    assert new_coverage.is_file()
    assert not mcv.check(root=repo)
    block = vt.check(root=repo)
    assert block["exit_code"] == 0, block["failures"]
    assert not [failure for failure in block["failures"] if failure["code"] == "pending"]
    table = vt.load_table(root=repo)
    row = next(row for row in table["chain_releases"] if row["current"])
    assert row["chain_id"] == expected_row["chain_id"]
    assert row["catalog_version"] == new_catalog
    assert row["profile_file_version"] == expected_row["profile_file_version"]
    prior = next(
        item for item in table["chain_releases"] if item["chain_id"] == old_row["chain_id"]
    )
    assert prior["current"] is False
    third = refresh.refresh_bump(bump_version, root=repo)
    assert third["written"] == []
    third_stages = {stage["name"]: stage for stage in third["stages"]}
    assert third_stages["chain-rebuild"]["status"] == "ran"
    assert third_stages["chain-rebuild"]["written"] == []
    assert vb.complete_bump(bump_version, root=repo)["state"] == "complete"


def test_pending_shrinks_as_accepts_are_simulated(repo: Path, media: None) -> None:
    _bump(repo)
    bump_version = _bump_version(repo)
    first = refresh.refresh_bump(bump_version, root=repo)
    simulate_accepts(repo)
    second = refresh.refresh_bump(bump_version, root=repo)

    assert len(first["pending"]) > len(second["pending"])


def test_a_rebuild_never_drops_a_prior_chain_row() -> None:
    row = {
        "chain_id": "chain-4",
        "catalog_version": "0.15.0",
        "profile_file_version": "v4",
        "t6_file_version": "v4",
        "descriptor_file_version": "v4",
        "metadata_file_version": "v4",
        "acoustics_file_version": "v0.7.0",
        "coverage_file_version": "v0.6.0",
        "mapping_file_version": "v0.6.0",
        "current": True,
    }
    table = {"chain_releases": [dict(row)]}
    advanced = cr.next_chain_row(row, "0.16.0")

    cr._record_chain_release(table, row, advanced)

    assert [item["chain_id"] for item in table["chain_releases"]] == [
        "chain-4",
        "chain-5",
    ]
    assert [item["current"] for item in table["chain_releases"]] == [False, True]
    assert table["chain_releases"][0]["catalog_version"] == "0.15.0"

    cr._record_chain_release(table, advanced, advanced)

    assert [item["chain_id"] for item in table["chain_releases"]] == [
        "chain-4",
        "chain-5",
    ]


# --- the operator-command guard ----------------------------------------------------


def test_the_tool_cannot_reach_an_operator_command() -> None:
    scripts = (
        Path("version_table_refresh.py"),
        Path("version_table_accept_script.py"),
        Path("chain_rebuild.py"),
    )
    forbidden = (
        "accept_module_metadata",
        "accept_kit",
        "decide_integration",
        "plan_accept",
        "plan_decide",
        "layout_eligible",
        "subprocess",
    )
    for name in scripts:
        source = (Path(__file__).resolve().parent / name).read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id in forbidden:
                raise AssertionError(f"{name} references {node.id}")
            if isinstance(node, ast.Attribute) and node.attr in forbidden:
                raise AssertionError(f"{name} references {node.attr}")


def test_the_chain_row_tokens_move_one_step() -> None:
    row = {
        "profile_file_version": "v4",
        "t6_file_version": "v4",
        "descriptor_file_version": "v4",
        "metadata_file_version": "v4",
        "acoustics_file_version": "v0.7.0",
        "coverage_file_version": "v0.6.0",
        "mapping_file_version": "v0.6.0",
        "chain_id": "chain-4",
        "catalog_version": "0.15.0",
    }
    new = cr.next_chain_row(row, "0.16.0")
    assert new["profile_file_version"] == "v5"
    assert new["acoustics_file_version"] == "v0.8.0"
    assert new["coverage_file_version"] == "v0.7.0"
    assert new["mapping_file_version"] == "v0.7.0"
    assert new["chain_id"] == "chain-5"
    assert new["catalog_version"] == "0.16.0"
