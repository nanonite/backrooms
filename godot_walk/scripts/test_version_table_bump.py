"""Tests for the version table bump command (issue #295 phase 6a).

Every test builds a throw-away copy of the repository data under ``tmp_path``.
No test reads or writes the live catalog, the live table, a snapshot or an
index. The bump is never applied to the working repository here.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import version_table as vt
import version_table_bump as vb
from deterministic_json import ROOT, sha256_file

CATALOG = Path("godot_walk/room_catalog/catalog.json")
TABLE = vt.TABLE_PATH
SCRIPTS = tuple(
    sorted(
        {
            "godot_walk/scripts/backfill_module_profiles.py",
            "godot_walk/scripts/module_acoustics_v4.py",
            "godot_walk/scripts/module_acoustics_v5.py",
            "godot_walk/scripts/module_acoustics_v6.py",
            *(
                entry["path"]
                for entry in vt.load_table()["entries"]
                if isinstance(entry.get("path"), str) and entry["path"].endswith(".py")
            ),
        }
    )
)
COPY_SUFFIXES = (".json", ".md", ".toml")


def _copy_data(source: Path, target: Path) -> None:
    """Copy only the files the table check reads, never the live tree."""
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(source / "godot_walk/room_catalog", target / "godot_walk/room_catalog", ignore=ignore)
    for relative in SCRIPTS:
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source / relative, destination)
    template = Path("docs/GENERATIVE_MAP_TEMPLATE_PROPOSAL.md")
    (target / template).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source / template, target / template)
    for path in (source / "godot_walk/source_library").rglob("*"):
        if path.is_file() and path.suffix in COPY_SUFFIXES:
            destination = target / path.relative_to(source)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
    table = json.loads((source / TABLE).read_text(encoding="utf-8"))
    for record in table["frozen"]:
        if not record["path"].startswith("godot_walk/room_catalog"):
            destination = target / record["path"]
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / record["path"], destination)


@pytest.fixture(scope="session")
def pristine(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("pristine") / "repo"
    _copy_data(ROOT, root)
    return root


@pytest.fixture
def repo(pristine: Path, tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    shutil.copytree(pristine, root)
    return root


def candidate(root: Path, version: str) -> Path:
    document = json.loads((root / CATALOG).read_text(encoding="utf-8"))
    document["catalog_version"] = version
    target = root.parent / f"candidate-{version}.json"
    target.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    return target


def _next_version(version_text: str) -> str:
    """The next minor token in a version string (``0.16.0`` to ``0.17.0``)."""
    match = re.search(r"(\d+)\.(\d+)\.(\d+)$", version_text)
    if match is None:
        raise ValueError(f"Cannot derive the next version from {version_text!r}")
    major, minor, _patch = (int(part) for part in match.groups())
    return f"{version_text[: match.start()]}{major}.{minor + 1}.0"


def next_catalog_version(root: Path = ROOT) -> str:
    return _next_version(vt.current_catalog_version(root))


def live_table_version(root: Path = ROOT) -> int:
    return vt.load_table(root=root)["table_version"]


def entry_version(entry_id: str, root: Path = ROOT) -> str:
    table = vt.load_table(root=root)
    return next(entry["version"] for entry in table["entries"] if entry["id"] == entry_id)


def live_index(root: Path) -> tuple[str, dict]:
    """The current library index hash and document of a repository copy."""
    catalog = json.loads((root / CATALOG).read_text(encoding="utf-8"))
    path = root / "godot_walk/room_catalog/library_index" / (
        f"{catalog['catalog_id']}-{catalog['catalog_version']}.json"
    )
    return hashlib.sha256(path.read_bytes()).hexdigest(), json.loads(
        path.read_text(encoding="utf-8")
    )


def current_accepted_rooms(root: Path) -> set[tuple[str, str]]:
    """Source rooms whose accepted metadata is bound to the live index."""
    digest, _index = live_index(root)
    rooms: set[tuple[str, str]] = set()
    for path in (root / "godot_walk/source_library").rglob("module_poetics_v2*.json"):
        record = json.loads(path.read_text(encoding="utf-8"))
        if (record.get("library_index") or {}).get("sha256") != digest:
            continue
        parts = path.parts
        index = parts.index("sources")
        rooms.add((parts[index + 1], parts[index + 3]))
    return rooms


def current_accepted_kit_modules(root: Path) -> set[str]:
    """Authored kit modules whose accepted metadata is bound to the live index."""
    digest, _index = live_index(root)
    modules: set[str] = set()
    for path in (root / "godot_walk/room_catalog/module_poetics").glob(
        "*-v*.accepted.json"
    ):
        record = json.loads(path.read_text(encoding="utf-8"))
        if (record.get("library_index") or {}).get("sha256") != digest:
            continue
        modules.add(path.name.removesuffix(".accepted.json").rsplit("-v", 1)[0])
    return modules


def tree_state(root: Path) -> dict[str, str]:
    catalog = root / "godot_walk/room_catalog"
    return {
        path.relative_to(root).as_posix(): sha256_file(path)
        for path in sorted(catalog.rglob("*"))
        if path.is_file()
    }


def _live_catalog(root: Path) -> dict:
    return json.loads((root / CATALOG).read_text(encoding="utf-8"))


def live_version(root: Path) -> str:
    return _live_catalog(root)["catalog_version"]


def next_minor(version: str) -> str:
    """The next minor version, used to simulate current -> next."""
    match = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?$", version)
    if match is None:
        raise AssertionError(f"cannot advance {version!r}")
    major, minor, _patch = match.groups()
    return f"{version[: match.start()]}{int(major)}.{int(minor) + 1}.0"


def _entry(root: Path, entry_id: str) -> dict:
    return next(
        entry for entry in vt.load_table(root=root)["entries"] if entry["id"] == entry_id
    )


def bump_catalog(root: Path, version: str | None = None) -> dict:
    version = next_minor(live_version(root)) if version is None else version
    return vb.apply_bump(
        "live_catalog",
        version,
        330,
        "fixture catalog bump",
        755,
        candidate(root, version),
        root=root,
    )


def bump_schema(root: Path, version: str | None = None) -> dict:
    version = (
        next_minor(_entry(root, "metadata_schema")["version"])
        if version is None
        else version
    )
    return vb.apply_bump(
        "metadata_schema", version, 330, "fixture schema bump", 755, None, root=root
    )


def plan_catalog(root: Path) -> tuple[dict, str]:
    version = next_minor(live_version(root))
    plan = vb.build_plan(
        "live_catalog",
        version,
        330,
        "fixture plan",
        755,
        candidate(root, version),
        root=root,
    )
    return plan, version


# --- the dry run -------------------------------------------------------------------


def test_plan_writes_nothing(repo: Path) -> None:
    before = tree_state(repo)
    version = next_catalog_version(repo)
    table_version = live_table_version(repo)
    plan = vb.build_plan(
        "live_catalog",
        version,
        330,
        "fixture plan",
        755,
        candidate(repo, version),
        root=repo,
    )
    printed = vb.public_plan(plan)

    assert printed["applied"] is False
    assert printed["table_version_before"] == table_version
    assert printed["table_version_after"] == table_version + 1
    paths = {item["path"] for item in printed["files"]}
    assert f"godot_walk/room_catalog/catalog_snapshots/godot_psx_room_kit-{version}.json" in paths
    assert f"godot_walk/room_catalog/library_index/godot_psx_room_kit-{version}.json" in paths
    assert f"godot_walk/room_catalog/version_table_receipts/{table_version + 1}.json" in paths
    assert tree_state(repo) == before
    assert not (
        repo
        / "godot_walk/room_catalog/version_table_receipts"
        / f"{table_version + 1}.json"
    ).exists()


def test_plan_prints_the_pending_worker_and_operator_work(repo: Path) -> None:
    version = next_catalog_version(repo)
    plan = vb.build_plan(
        "live_catalog",
        version,
        330,
        "fixture plan",
        755,
        candidate(repo, version),
        root=repo,
    )

    assert plan["pending_work"]
    stages = {item["stage"] for item in plan["pending_work"]}
    assert {"worker", "operator"} <= stages
    assert stages <= {"worker", "operator", "refresh"}
    assert plan["pending_worker"]
    assert plan["pending_operator"]


def test_pending_never_lists_a_map_a_fill_or_a_drawing(repo: Path) -> None:
    plan, _version = plan_catalog(repo)

    classes = {item["class"] for item in plan["pending_work"]}
    assert not classes & {"committed_map", "map_fill", "map_drawing"}

    maps = repo / "godot_walk/room_catalog/generative_maps"
    committed = [path for path in maps.glob("*.json") if not path.name.endswith(".fill.json")]
    fills = list(maps.glob("*.fill.json"))
    drawings = list(maps.glob("*.svg"))
    info = plan["informational"]
    assert committed and fills and drawings
    assert info["for_older_index"]["committed_maps"] == len(committed)
    assert info["for_older_index"]["map_fills"] == len(fills)
    assert info["never_edited"]["map_drawings"] == len(drawings)
    assert info["for_older_index"]["proposals"] == 15
    assert info["needs_attention"]["proposals"] == []


def test_pending_holds_only_current_admitted_modules(repo: Path) -> None:
    plan, _version = plan_catalog(repo)

    digest, index = live_index(repo)
    source_rooms = {
        entry["room_dir"] for entry in index["modules"] if entry.get("room_dir")
    }
    kit_modules = {
        entry["module_id"] for entry in index["modules"] if not entry.get("room_dir")
    }
    counts = Counter(item["class"] for item in plan["pending_work"])
    assert counts["source_derived_draft"] == len(source_rooms) == 16
    assert counts["source_accepted_metadata"] == len(source_rooms) == 16
    assert counts["kit_derived_draft"] == len(kit_modules) == 6
    assert counts["kit_accepted_metadata"] == len(kit_modules) == 6
    assert len(plan["pending_work"]) == 2 * (len(source_rooms) + len(kit_modules)) == 44
    for item in plan["pending_work"]:
        record = json.loads((repo / item["path"]).read_text(encoding="utf-8"))
        assert record["library_index"]["sha256"] == digest


def test_the_source_pending_set_is_the_rooms_with_current_accepted_metadata(
    repo: Path,
) -> None:
    plan, _version = plan_catalog(repo)

    expected = current_accepted_rooms(repo)
    accepted = [
        item["path"]
        for item in plan["pending_work"]
        if item["class"] == "source_accepted_metadata"
    ]
    assert len(expected) == 16
    assert len(accepted) == len(expected)
    for path in accepted:
        parts = Path(path).parts
        index = parts.index("sources")
        assert (parts[index + 1], parts[index + 3]) in expected


# --- the apply ---------------------------------------------------------------------


def test_apply_writes_one_snapshot_one_index_and_one_receipt(repo: Path) -> None:
    snapshots = repo / "godot_walk/room_catalog/catalog_snapshots"
    indexes = repo / "godot_walk/room_catalog/library_index"
    snapshots_before = len(list(snapshots.glob("*.json")))
    indexes_before = len(list(indexes.glob("*.json")))
    receipts_dir = repo / "godot_walk/room_catalog/version_table_receipts"
    receipts_before = len(list(receipts_dir.glob("*.json"))) if receipts_dir.is_dir() else 0
    table_version = live_table_version(repo)
    version = next_catalog_version(repo)

    result = bump_catalog(repo, version)

    assert result["exit_code"] == 0, result["check"]["failures"]
    table = vt.load_table(root=repo)
    assert table["table_version"] == table_version + 1
    assert version in table["known_versions"]["live_catalog"]
    assert vt.current_catalog_version(repo) == version
    assert len(list(snapshots.glob("*.json"))) == snapshots_before + 1
    assert len(list(indexes.glob("*.json"))) == indexes_before + 1
    receipts = list(receipts_dir.glob("*.json"))
    assert len(receipts) == receipts_before + 1
    receipt = json.loads((receipts_dir / f"{table_version + 1}.json").read_text(encoding="utf-8"))
    assert receipt["state"] == "pending"
    assert receipt["table_version"] == table_version + 1
    assert receipt["operator_comment"] == 755
    assert receipt["old_table_sha256"] != receipt["new_table_sha256"]
    written = {item["path"] for item in receipt["files"]}
    assert "godot_walk/room_catalog/catalog.json" in written
    assert "godot_walk/room_catalog/version_table.json" in written
    assert "godot_walk/room_catalog/version_table.json.sha256" in written
    assert (repo / TABLE).with_name(TABLE.name + vt.PIN_SUFFIX).is_file()
    block = vt.check(root=repo)
    assert block["exit_code"] == 0, block["failures"]


def test_apply_increments_table_version_by_exactly_one(repo: Path) -> None:
    table_version = live_table_version(repo)
    bump_schema(repo)

    assert vt.load_table(root=repo)["table_version"] == table_version + 1


def test_schema_apply_keeps_the_old_canonical_and_syncs_the_alias(repo: Path) -> None:
    entry = _entry(repo, "metadata_schema")
    new_version = next_minor(entry["version"])
    old_canonical = repo / entry["canonical_path"]
    new_canonical = old_canonical.with_name(
        old_canonical.name.replace(
            vb._numeric_token(entry["version"]), vb._numeric_token(new_version)
        )
    )
    bump_schema(repo, new_version)
    schemas = repo / "godot_walk/room_catalog/schemas"

    assert (schemas / new_canonical.name).is_file()
    assert (schemas / old_canonical.name).is_file()
    alias = json.loads(
        (repo / "godot_walk/room_catalog/module_metadata.schema.json").read_text(encoding="utf-8")
    )
    assert alias["properties"]["metadata_version"]["const"] == new_version
    assert (schemas / new_canonical.name).read_bytes() == (
        repo / "godot_walk/room_catalog/module_metadata.schema.json"
    ).read_bytes()
    assert vt.check(root=repo)["exit_code"] == 0


def test_a_chain_file_bump_moves_the_current_chain_row(repo: Path) -> None:
    entry = _entry(repo, "surface_mapping")
    new_version = next_minor(entry["version"])
    vb.apply_bump(
        "surface_mapping",
        new_version,
        330,
        "fixture mapping bump",
        755,
        None,
        root=repo,
    )
    table = vt.load_table(root=repo)
    row = next(row for row in table["chain_releases"] if row["current"])
    assert row["mapping_file_version"] == f"v{new_version}"
    assert vt.check(root=repo)["exit_code"] == 0


# --- the refusals ------------------------------------------------------------------


def test_a_second_apply_of_the_same_version_fails(repo: Path) -> None:
    table_version = live_table_version(repo)
    version = next_minor(_entry(repo, "metadata_schema")["version"])
    bump_schema(repo, version)
    vb.complete_bump(table_version + 1, root=repo)

    with pytest.raises(vt.VersionTableError, match="already the current version"):
        bump_schema(repo, version)


def test_an_in_place_edit_is_refused(repo: Path) -> None:
    acoustics = vt.current_chain_file_version("acoustics_file_version", root=repo)
    target = repo / "godot_walk/room_catalog" / f"module_acoustics_v{acoustics.removeprefix('v')}.json"
    document = json.loads(target.read_text(encoding="utf-8"))
    document["generator_version"] = "module-acoustics-0.7.1"
    target.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(vt.VersionTableError, match="does not pass before the bump"):
        bump_schema(repo)


def test_a_frozen_change_is_refused(repo: Path) -> None:
    target = repo / "godot_walk/room_catalog/contract_freeze_v1.json"
    target.write_bytes(target.read_bytes() + b"\n")

    with pytest.raises(vt.VersionTableError, match="does not pass before the bump"):
        bump_schema(repo)


def test_a_second_bump_while_one_is_pending_is_refused(repo: Path) -> None:
    bump_catalog(repo)

    with pytest.raises(vt.VersionTableError, match="already pending"):
        bump_catalog(repo)


def test_new_bytes_at_an_existing_path_are_refused(repo: Path) -> None:
    entry = _entry(repo, "surface_mapping")
    new_version = next_minor(entry["version"])
    target = repo / vb._versioned_name(entry["path"], entry["version"], new_version)
    target.write_text("{}\n", encoding="utf-8")

    with pytest.raises(vt.VersionTableError, match="new bytes at existing path"):
        vb.apply_bump(
            "surface_mapping",
            new_version,
            330,
            "fixture mapping bump",
            755,
            None,
            root=repo,
        )


def test_a_dirty_worktree_is_refused(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(vb, "_git_dirty", lambda root: ["godot_walk/scripts/rogue.py"])

    with pytest.raises(vt.VersionTableError, match="worktree is dirty"):
        bump_schema(repo)


def test_a_missing_operator_comment_is_refused(repo: Path) -> None:
    version = next_minor(_entry(repo, "metadata_schema")["version"])
    with pytest.raises(vt.VersionTableError, match="operator comment"):
        vb.build_plan("metadata_schema", version, 330, "fixture", 0, None, root=repo)


def test_a_catalog_candidate_version_must_match_the_request(repo: Path) -> None:
    current = live_version(repo)
    with pytest.raises(vt.VersionTableError, match="does not match --version"):
        vb.build_plan(
            "live_catalog",
            next_minor(current),
            330,
            "fixture",
            755,
            candidate(repo, current),
            root=repo,
        )


# --- the complete transition -------------------------------------------------------


def test_complete_refuses_while_the_check_reports_pending(repo: Path) -> None:
    table_version = live_table_version(repo)
    bump_catalog(repo)

    with pytest.raises(vt.VersionTableError, match="cannot complete"):
        vb.complete_bump(table_version + 1, root=repo)


def test_complete_marks_a_finished_bump_complete(repo: Path) -> None:
    table_version = live_table_version(repo)
    bump_schema(repo)

    result = vb.complete_bump(table_version + 1, root=repo)

    assert result["state"] == "complete"
    receipt = json.loads(
        (
            repo
            / "godot_walk/room_catalog/version_table_receipts"
            / f"{table_version + 1}.json"
        ).read_text(encoding="utf-8")
    )
    assert receipt["state"] == "complete"
    assert receipt["completed_date"]
    assert vt.check(root=repo)["exit_code"] == 0
