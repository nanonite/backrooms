"""#414 regression guard: agent scripts must never target the operator display.

Every agent GUI/render/capture command runs through
`godot_walk/scripts/virtual_display.sh`, which discards the caller's DISPLAY
and creates a private display (Xvfb >= :90) or a headless offscreen EGL
context.  This test fails if any live agent script sets the operator display
(DISPLAY=:1, a `":1"` default, or `DISPLAY:-:1`) again.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SELF = Path(__file__).resolve()
WRAPPER = REPO / "godot_walk" / "scripts" / "virtual_display.sh"
SCAN_ROOTS = (
    REPO / "godot_walk" / "scripts",
    REPO / "godot_walk" / "tools",
    REPO / "scripts",
    REPO / "environment",
)
SUFFIXES = {".py", ".sh", ".bash", ".gd"}
EXCLUDED_DIRS = {"__pycache__", ".venv", "evidence", "node_modules"}

FORBIDDEN_PATTERNS = (
    ("shell/assignment", re.compile(r"""\bDISPLAY\s*=\s*["']?:1(?![0-9])""")),
    ("shell/expansion", re.compile(r"""\$\{DISPLAY:-:1(?![0-9])""")),
    ("env/mapping", re.compile(r"""["']DISPLAY["']\s*:\s*["']:1["']""")),
    (
        "display/default",
        re.compile(r"""(?i)\b(?:display|default_display)\b[^\n]{0,80}["']:1["']"""),
    ),
    ("argparse/default", re.compile(r"""(?i)\bdefault\s*=\s*["']:1["']""")),
)


def _iterate_scripts() -> list[Path]:
    files: list[Path] = []
    for root in SCAN_ROOTS:
        if not root.exists():
            continue
        for path in sorted(root.rglob("*")):
            if path.resolve() == SELF:
                continue
            if not path.is_file() or path.suffix not in SUFFIXES:
                continue
            if any(part in EXCLUDED_DIRS for part in path.parts):
                continue
            files.append(path)
    return files


def scan_text(text: str) -> list[tuple[str, int, str]]:
    """Return (pattern, line_number, line) for every operator-display use."""
    findings: list[tuple[str, int, str]] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        for name, pattern in FORBIDDEN_PATTERNS:
            if pattern.search(line):
                findings.append((name, line_number, line.strip()))
    return findings


def scan_repository() -> list[str]:
    violations: list[str] = []
    for path in _iterate_scripts():
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for name, line_number, line in scan_text(text):
            relative = path.relative_to(REPO).as_posix()
            violations.append(f"{relative}:{line_number}: [{name}] {line}")
    return violations


def test_no_agent_script_sets_operator_display() -> None:
    violations = scan_repository()
    assert not violations, "agent scripts still target the operator display:\n" + "\n".join(
        violations
    )


def test_scanner_flags_shell_python_and_argparse_forms(tmp_path: Path) -> None:
    samples = {
        "shell.sh": "export DISPLAY=:1\n",
        "python_env.py": 'env["DISPLAY"] = ":1"\n',
        "argparse_default.py": 'parser.add_argument("--display", default=":1")\n',
        "fallback.sh": 'export DISPLAY="${DISPLAY:-:1}"\n',
        "gdscript_comment.gd": "##   DISPLAY=:1 godot4 --path godot_walk\n",
    }
    for name, content in samples.items():
        path = tmp_path / name
        path.write_text(content, encoding="utf-8")
        assert scan_text(path.read_text(encoding="utf-8")), name


def test_committed_wrapper_delegates_to_runtime_helper(tmp_path: Path) -> None:
    assert WRAPPER.is_file()
    assert os.access(WRAPPER, os.X_OK)
    fake_helper = tmp_path / "virtual_display.sh"
    record = tmp_path / "args.txt"
    fake_helper.write_text(
        "#!/usr/bin/env bash\nprintf '%s\\n' \"$@\" > \"$FAKE_RECORD\"\n",
        encoding="utf-8",
    )
    fake_helper.chmod(0o755)
    env = os.environ.copy()
    env["VIRTUAL_DISPLAY_HELPER"] = str(fake_helper)
    env["FAKE_RECORD"] = str(record)
    completed = subprocess.run(
        [str(WRAPPER), "--backend", "xvfb", "--", "echo", "hi"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert record.read_text(encoding="utf-8").splitlines() == [
        "--backend",
        "xvfb",
        "--",
        "echo",
        "hi",
    ]
