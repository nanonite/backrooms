"""Mutation tests for the #385 candidate verifier.

Each test breaks exactly one invariant in a temporary copy of the committed
tree and asserts that ``verify_candidate.verify`` raises ``Failure``.  The real
tree is never modified.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
SCRIPT = (
    ROOT / "godot_walk/evidence/2026-12-09-canyon-fix-v2/scripts/verify_candidate.py"
)


def load_module():
    spec = importlib.util.spec_from_file_location("verify_loft_v2", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


verify_candidate = load_module()


def copy_room(tmp_path: Path) -> Path:
    destination = tmp_path / "room"
    shutil.copytree(verify_candidate.ROOM, destination)
    return destination


def read(path: Path) -> dict:
    return json.loads(path.read_text())


def write(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def test_verify_passes() -> None:
    passed = verify_candidate.verify(require_captures=True)
    assert "pinned ledger" in passed


def test_frozen_hash_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    tampered = dict(verify_candidate.FROZEN_EXPECTED)
    tampered["godot_walk/scripts/player.gd"] = "0" * 64
    monkeypatch.setattr(verify_candidate, "FROZEN_EXPECTED", tampered)
    with pytest.raises(verify_candidate.Failure, match="frozen file changed"):
        verify_candidate.verify()


def test_catalog_guard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    catalog = tmp_path / "catalog.json"
    catalog.write_text('{"rooms": ["slot-canyon-loft-v2"]}')
    monkeypatch.setattr(verify_candidate, "CATALOG", catalog)
    with pytest.raises(verify_candidate.Failure, match="leaked into catalog"):
        verify_candidate.verify()


def test_spec_wall_run_guard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    room = copy_room(tmp_path)
    spec = read(room / "geometry_spec.json")
    spec["loft"]["uv"]["u_repeat_period_m"] = 7.2
    write(room / "geometry_spec.json", spec)
    monkeypatch.setattr(verify_candidate, "ROOM", room)
    with pytest.raises(verify_candidate.Failure, match="wall UV run"):
        verify_candidate.verify()


def test_sheet_grade_guard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    room = copy_room(tmp_path)
    manifest_path = room / "textures/swatch_atlas_manifest.json"
    manifest = read(manifest_path)
    manifest["sheets"]["wall_section_sheet.png"]["mean_saturation"] = 0.31
    write(manifest_path, manifest)
    spec = read(room / "geometry_spec.json")
    spec["loft"]["uv"]["swatch_manifest_path"] = str(manifest_path)
    spec["loft"]["uv"]["swatch_manifest_sha256"] = verify_candidate.sha256(
        manifest_path
    )
    write(room / "geometry_spec.json", spec)
    monkeypatch.setattr(verify_candidate, "ROOM", room)
    with pytest.raises(verify_candidate.Failure, match="desaturated"):
        verify_candidate.verify()


def test_open_sky_wiring_guard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    room = copy_room(tmp_path)
    room_script = room / "room.gd"
    room_script.write_text(
        room_script.read_text().replace("SKY_SHADER_PATH", "PANORAMA_SKY")
    )
    monkeypatch.setattr(verify_candidate, "ROOM", room)
    with pytest.raises(verify_candidate.Failure, match="no sky shader wiring"):
        verify_candidate.verify()


def test_wedge_guard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    comparison = read(verify_candidate.COMPARISON)
    comparison["regions"]["spawn_wedge"]["after"]["mean_luminance"] = 30.0
    path = tmp_path / "capture_comparison.json"
    write(path, comparison)
    monkeypatch.setattr(verify_candidate, "COMPARISON", path)
    with pytest.raises(verify_candidate.Failure, match="lit sky"):
        verify_candidate.verify()


def test_pinned_candidate_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ledger = read(verify_candidate.LEDGER)
    first = next(iter(ledger["candidate"]))
    ledger["candidate"][first] = "0" * 64
    path = tmp_path / "pinned_hashes.json"
    write(path, ledger)
    monkeypatch.setattr(verify_candidate, "LEDGER", path)
    with pytest.raises(verify_candidate.Failure, match="pinned candidate file changed"):
        verify_candidate.verify()
