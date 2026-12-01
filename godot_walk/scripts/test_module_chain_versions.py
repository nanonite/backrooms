"""The newest-name guard for the chain-4 module set (#317)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

import module_acoustics_v7 as acoustics
import module_chain_versions as chain
import module_metadata as metadata
from backfill_module_profiles import expected_profiles
from deterministic_json import ROOT, sha256_file
from library_index import load_json
from module_profile_t6 import t6_path
from module_surface_palette import descriptor_path
from version_table import current_index


def _copy_chain(root: Path) -> list:
    modules = expected_profiles(ROOT)
    index_path, index, _ = current_index(ROOT)
    relatives = {
        index_path.resolve().relative_to(ROOT.resolve()),
        Path("godot_walk/room_catalog/catalog.json"),
        Path(index["snapshot_path"]),
        Path("docs/GENERATIVE_MAP_TEMPLATE_PROPOSAL.md"),
        acoustics.OUTPUT,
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
        relative_profile = module.path.resolve().relative_to(ROOT.resolve())
        item = {
            "module_id": module.module_id,
            "profile": module.path,
            "origin": "authored_kit"
            if relative_profile.parent.name == "module_profiles"
            else "source_room",
        }
        relatives.add(
            metadata._output_path(item, ROOT).resolve().relative_to(ROOT.resolve())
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
    profile["poetics_ref"]["path"] = profile["poetics_ref"]["path"].replace(
        "0.15.0", "0.14.0"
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
    document = json.loads((tmp_path / acoustics.OUTPUT).read_text(encoding="utf-8"))
    document["modules"][next(iter(document["modules"]))][
        "measurement_carry_forward"
    ]["values_changed"] = True
    (tmp_path / acoustics.OUTPUT).write_text(json.dumps(document), encoding="utf-8")
    errors = chain.check(tmp_path)
    assert any("value-preserving carry" in error for error in errors)
