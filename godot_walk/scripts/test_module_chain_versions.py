"""The newest-name guard for the chain-4 module set (#317)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import module_acoustics_v7 as acoustics
import module_chain_versions as chain
import pytest
import version_table as vt
from backfill_module_profiles import expected_profiles
from deterministic_json import ROOT, sha256_file
from library_index import load_json
from module_profile_t6 import t6_path
from module_surface_palette import descriptor_path
from version_table import current_index


def _copy_chain(root: Path) -> list:
    modules = expected_profiles(ROOT)
    index_path, index, _ = current_index(ROOT)
    row = chain.current_chain_release(root=ROOT)
    relatives = {
        index_path.resolve().relative_to(ROOT.resolve()),
        Path("godot_walk/room_catalog/catalog.json"),
        Path("godot_walk/room_catalog/version_table.json"),
        Path("godot_walk/room_catalog/version_table.json.sha256"),
        Path("godot_walk/room_catalog/version_table.schema.json"),
        Path(index["snapshot_path"]),
        Path("docs/GENERATIVE_MAP_TEMPLATE_PROPOSAL.md"),
        Path("godot_walk/room_catalog")
        / f"module_surface_palette_coverage_v{row['coverage_file_version'].removeprefix('v')}.json",
        Path("godot_walk/room_catalog")
        / f"module_surface_palette_mapping_v{row['mapping_file_version'].removeprefix('v')}.md",
        acoustics.output_path(ROOT).resolve().relative_to(ROOT.resolve()),
    }
    for module in modules:
        relatives.add(module.path.resolve().relative_to(ROOT.resolve()))
        relatives.add(Path(module.record["poetics_ref"]["path"]))
        relatives.add(
            t6_path(module.path).resolve().relative_to(ROOT.resolve())
        )
        relatives.add(
            descriptor_path(module.path, ROOT).resolve().relative_to(ROOT.resolve())
        )
        relatives.add(
            chain._expected_metadata_path(module, module.path, row, ROOT)
            .resolve()
            .relative_to(ROOT.resolve())
        )
    for relative in relatives:
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, target)
    return modules


def test_committed_chain_is_bound_to_the_newest_versions_only() -> None:
    assert chain.check(ROOT) == []


def test_the_chain_check_reads_the_current_index_from_the_table(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    old_path = ROOT / "godot_walk/room_catalog/library_index/godot_psx_room_kit-0.14.0.json"
    old_index = load_json(old_path)
    monkeypatch.setattr(
        chain,
        "current_index",
        lambda root=ROOT: (old_path, old_index, sha256_file(old_path)),
    )

    errors = chain.check(ROOT)

    assert any("acoustic source index is superseded" in error for error in errors)
    assert any("bound to a superseded snapshot" in error for error in errors)


def test_a_profile_bound_to_superseded_poetics_fails_loudly(tmp_path: Path) -> None:
    modules = _copy_chain(tmp_path)
    profile_path = tmp_path / modules[0].path.resolve().relative_to(ROOT.resolve())
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    current = vt.current_catalog_version(ROOT)
    history = next(
        row["catalog_version"]
        for row in vt.load_table()["chain_releases"]
        if row["chain_id"] == "chain-3"
    )
    profile["poetics_ref"]["path"] = profile["poetics_ref"]["path"].replace(
        current, history
    )
    profile_path.write_text(json.dumps(profile), encoding="utf-8")
    errors = chain.check(tmp_path)
    assert any("superseded poetics" in error for error in errors)


def test_a_t6_overlay_bound_to_a_superseded_profile_fails_loudly(
    tmp_path: Path,
) -> None:
    modules = _copy_chain(tmp_path)
    base = modules[0].path.resolve().relative_to(ROOT.resolve())
    t6 = t6_path(base)
    t6_path_value = tmp_path / t6
    record = json.loads(t6_path_value.read_text(encoding="utf-8"))
    record["base_profile"]["path"] = (
        "godot_walk/room_catalog/module_profiles/old-profile-v1.json"
    )
    t6_path_value.write_text(json.dumps(record), encoding="utf-8")
    errors = chain.check(tmp_path)
    assert any("T6 overlay is bound to a superseded profile" in error for error in errors)


def test_a_superseded_acoustic_version_fails_loudly(tmp_path: Path) -> None:
    _copy_chain(tmp_path)
    document = json.loads(acoustics.output_path(tmp_path).read_text(encoding="utf-8"))
    document["modules"][next(iter(document["modules"]))][
        "measurement_carry_forward"
    ]["values_changed"] = True
    acoustics.output_path(tmp_path).write_text(json.dumps(document), encoding="utf-8")
    errors = chain.check(tmp_path)
    assert any("value-preserving carry" in error for error in errors)


def _copy_table(root: Path) -> dict:
    return json.loads((root / vt.TABLE_PATH).read_text(encoding="utf-8"))


def _write_table(root: Path, document: dict) -> None:
    (root / vt.TABLE_PATH).write_text(json.dumps(document), encoding="utf-8")


def test_the_current_row_comes_from_the_table(tmp_path: Path) -> None:
    _copy_chain(tmp_path)
    document = _copy_table(tmp_path)
    row = next(row for row in document["chain_releases"] if row["current"])
    row["profile_version"] = "module-profile-0.2.0"
    _write_table(tmp_path, document)

    errors = chain.check(tmp_path)

    assert errors
    assert all("leftover_chain_file" in error for error in errors)
    assert all("module-profile-0.2.0" in error for error in errors)


def test_a_profile_citing_a_non_current_row_fails(tmp_path: Path) -> None:
    modules = _copy_chain(tmp_path)
    relative = modules[0].path.resolve().relative_to(ROOT.resolve())
    profile_path = tmp_path / relative
    profile = json.loads(profile_path.read_text(encoding="utf-8"))
    profile["profile_version"] = "module-profile-0.2.0"
    profile_path.write_text(json.dumps(profile), encoding="utf-8")

    errors = chain.check(tmp_path)

    assert any(
        "leftover_chain_file" in error
        and modules[0].module_id in error
        and "profile cites module-profile-0.2.0" in error
        for error in errors
    )


def test_a_missing_current_chain_file_fails(tmp_path: Path) -> None:
    modules = _copy_chain(tmp_path)
    relative = t6_path(modules[0].path.resolve().relative_to(ROOT.resolve()))
    (tmp_path / relative).unlink()

    errors = chain.check(tmp_path)

    assert any(
        "missing_chain_file" in error and relative.name in error for error in errors
    )


def test_the_live_table_records_one_current_chain_row() -> None:
    table = vt.load_table()
    rows = table["chain_releases"]
    history = [row for row in rows if not row["current"]]
    current = [row for row in rows if row["current"]]

    assert len(current) == 1
    assert [row["chain_id"] for row in history[:4]] == [
        "chain-1",
        "chain-2",
        "chain-3",
        "chain-4",
    ]
    assert current[0]["catalog_version"] == vt.current_catalog_version()
    assert chain.current_chain_release() == current[0]
