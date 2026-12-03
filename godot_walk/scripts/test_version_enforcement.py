"""Tests for the phase 7 version enforcement scripts (issue #334)."""

from __future__ import annotations

import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from deterministic_json import ROOT

SCRIPTS = ROOT / "godot_walk/scripts"
CHECK_VERSIONS = SCRIPTS / "check_versions.sh"
INSTALL_HOOK = SCRIPTS / "install_version_hook.sh"
HOOK_TEMPLATE = SCRIPTS / "pre-commit-version-check.sh"


@pytest.mark.parametrize(
    "path", [CHECK_VERSIONS, INSTALL_HOOK, HOOK_TEMPLATE], ids=lambda path: path.name
)
def test_enforcement_script_is_executable_and_parses(path: Path) -> None:
    assert path.is_file()
    assert path.stat().st_mode & stat.S_IXUSR
    completed = subprocess.run(
        ["bash", "-n", str(path)], capture_output=True, text=True, check=False
    )
    assert completed.returncode == 0, completed.stderr


def test_check_versions_runs_every_version_check() -> None:
    text = CHECK_VERSIONS.read_text(encoding="utf-8")
    assert 'version_table.py" check' in text
    assert 'module_chain_versions.py" check' in text
    assert 'version_table.py" literals' in text
    assert 'version_table.py" staged' in text
    assert "--staged" in text


def copy_installer(tmp_path: Path) -> Path:
    scripts = tmp_path / "godot_walk/scripts"
    scripts.mkdir(parents=True)
    for source in (INSTALL_HOOK, HOOK_TEMPLATE):
        shutil.copy(source, scripts / source.name)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    return scripts / INSTALL_HOOK.name


def test_installer_refuses_to_overwrite_and_force_replaces(tmp_path: Path) -> None:
    installer = copy_installer(tmp_path)
    hooks = tmp_path / ".git/hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    existing = hooks / "pre-commit"
    existing.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")

    refused = subprocess.run(
        ["bash", str(installer)], capture_output=True, text=True, check=False
    )
    assert refused.returncode == 1
    assert "refusing to overwrite" in refused.stderr
    assert existing.read_text(encoding="utf-8") == "#!/bin/sh\nexit 0\n"

    installed = subprocess.run(
        ["bash", str(installer), "--force"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert installed.returncode == 0, installed.stderr
    assert existing.stat().st_mode & stat.S_IXUSR
    assert "check_versions.sh" in existing.read_text(encoding="utf-8")
