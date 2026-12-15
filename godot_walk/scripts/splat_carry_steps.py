"""Run the documented splat-to-Godot stages for one route (#352).

Every stage here is an existing repository entry point, invoked unchanged:
``measure_splat_frame.py``, ``generate_collision.py``, ``traversal_plan.py``,
``stage_godot.sh``, and the Godot verifier/capture scripts added for this task.
The wrappers exist so the orchestrator can record a per-stage outcome —
including a refusal — instead of aborting the whole run on the first one.

A stage's exit code is not collapsed into "ok": ``generate_collision.py``
returns 1 when its checks fail *and still writes the benchmark*, which is the
useful record, so callers have to distinguish "ran and failed" from "could not
run".
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
PIPELINE = REPO_ROOT / "scripts" / "splat_pipeline"
GODOT_PROJECT = REPO_ROOT / "godot_walk"

MEASURE_SCRIPT = PIPELINE / "measure_splat_frame.py"
COLLISION_SCRIPT = PIPELINE / "generate_collision.py"
TRAVERSAL_SCRIPT = PIPELINE / "traversal_plan.py"
STAGE_SCRIPT = PIPELINE / "stage_godot.sh"

VERIFY_SCENE_SCRIPT = "res://scripts/verify_staged_scene.gd"
VERIFY_TRAVERSAL_SCRIPT = "res://scripts/verify_traversal.gd"
CAPTURE_SCRIPT = "res://scripts/capture_staged_scene.gd"
VIRTUAL_DISPLAY_WRAPPER = REPO_ROOT / "godot_walk/scripts/virtual_display.sh"
OPERATOR_DISPLAYS = {":0", ":1"}

DEFAULT_STAGE_TIMEOUT_S = 3600


@dataclass
class StageResult:
    """One stage's outcome, kept separable from the artifacts it wrote."""

    name: str
    status: str
    exit_code: int | None = None
    seconds: float = 0.0
    log_path: str = ""
    detail: str = ""
    artifacts: dict[str, str] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "stage": self.name,
            "status": self.status,
            "exit_code": self.exit_code,
            "seconds": round(self.seconds, 2),
            "log": self.log_path,
            "detail": self.detail,
        }
        if self.artifacts:
            payload["artifacts"] = self.artifacts
        return payload


def _tail(text: str, lines: int = 12) -> str:
    return "\n".join(text.strip().splitlines()[-lines:])


def run_stage(
    result: StageResult,
    command: list[str],
    *,
    log_dir: Path,
    env: dict[str, str] | None = None,
    timeout: int = DEFAULT_STAGE_TIMEOUT_S,
    ok_codes: tuple[int, ...] = (0,),
) -> StageResult:
    """Run one command, record its timing and log, and classify its exit code."""
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"{result.name}.log"
    started = time.monotonic()
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
            cwd=str(REPO_ROOT),
            check=False,
        )
        output = completed.stdout + completed.stderr
        result.exit_code = completed.returncode
    except subprocess.TimeoutExpired as expired:
        output = (expired.stdout or "") + (expired.stderr or "")
        result.exit_code = None
        result.status = "timeout"
        result.seconds = time.monotonic() - started
        log_path.write_text(output)
        result.log_path = str(log_path)
        result.detail = f"timed out after {timeout} s"
        return result
    result.seconds = time.monotonic() - started
    log_path.write_text(output)
    result.log_path = str(log_path)
    if result.exit_code in ok_codes:
        if result.status == "pending":
            result.status = "ok"
    elif result.status == "pending":
        result.status = "failed"
        result.detail = _tail(output)
    return result


def measure(
    *,
    ply: Path,
    sparse_model: Path,
    dataparser: Path,
    scene_id: str,
    out: Path,
    work: Path,
    target_clear_height_m: float,
    footage_kind: str = "synthetic",
) -> StageResult:
    result = StageResult(name="alignment", status="pending")
    run_stage(
        result,
        [
            "python3",
            str(MEASURE_SCRIPT),
            "--ply",
            str(ply),
            "--colmap-model",
            str(sparse_model),
            "--dataparser-transforms",
            str(dataparser),
            "--scene-id",
            scene_id,
            "--target-clear-height",
            f"{target_clear_height_m:.2f}",
            "--footage-kind",
            footage_kind,
            "--out",
            str(out),
        ],
        log_dir=work / "logs",
    )
    if result.status == "ok":
        result.artifacts["alignment_manifest"] = str(out)
    return result


def collision(
    *,
    manifest: Path,
    ply: Path,
    out_stem: Path,
    report: Path,
    work: Path,
    node_modules: Path | None,
    shell_spec: Path | None = None,
    author_shell: bool = False,
) -> StageResult:
    """Generate the collision mesh; a failed check still writes the benchmark.

    ``shell_spec`` builds the collision from an authored shell instead of the
    pinned splat-transform run, and ``author_shell`` derives that spec from the
    splat's floor evidence first.  Both are CPU-only, which is why the shell
    backend can be used on a host where the tool has no WebGPU adapter.
    """
    result = StageResult(name="collision", status="pending")
    env = None
    if node_modules is not None:
        env = os.environ.copy()
        env["SPLAT_TRANSFORM_NODE_MODULES"] = str(node_modules)
    command = [
        "python3",
        str(COLLISION_SCRIPT),
        "--manifest",
        str(manifest),
        "--ply",
        str(ply),
        "--out",
        str(out_stem),
        "--report",
        str(report),
    ]
    if shell_spec is not None:
        command += ["--shell-spec", str(shell_spec)]
    if author_shell:
        command.append("--author-shell")
    run_stage(
        result,
        command,
        log_dir=work / "logs",
        env=env,
        ok_codes=(0, 1),
    )
    if result.exit_code == 1 and result.status == "ok":
        result.status = "checks_failed"
        result.detail = _tail(Path(result.log_path).read_text(), 6)
    if Path(str(out_stem) + ".collision.glb").is_file():
        result.artifacts["collision_glb"] = str(out_stem) + ".collision.glb"
    if report.is_file():
        result.artifacts["collision_benchmark"] = str(report)
    for suffix in (".shell.json", ".shell_geometry.json"):
        candidate = Path(str(out_stem) + suffix)
        if candidate.is_file():
            result.artifacts["collision" + suffix.replace(".", "_")] = str(candidate)
    return result


def traversal(
    *, manifest: Path, report: Path, glb: Path, out: Path, work: Path,
    allow_no_opening: bool = False,
) -> StageResult:
    result = StageResult(name="traversal_plan", status="pending")
    command = [
        "python3",
        str(TRAVERSAL_SCRIPT),
        "--manifest",
        str(manifest),
        "--report",
        str(report),
        "--glb",
        str(glb),
        "--out",
        str(out),
    ]
    if allow_no_opening:
        command.append("--allow-no-opening")
    run_stage(
        result,
        command,
        log_dir=work / "logs",
    )
    if result.status == "ok":
        result.artifacts["traversal_manifest"] = str(out)
    return result


def stage(
    *,
    scene_dir: Path,
    assets_root: Path,
    work: Path,
    allow_missing_traversal: bool,
) -> StageResult:
    result = StageResult(name="staging", status="pending")
    command = ["bash", str(STAGE_SCRIPT), str(scene_dir)]
    if allow_missing_traversal:
        command.append("--allow-missing-traversal")
    env = os.environ.copy()
    env["GODOT_ASSETS_ROOT"] = str(assets_root)
    run_stage(result, command, log_dir=work / "logs", env=env)
    if result.status == "ok":
        result.artifacts["scene_dir"] = str(assets_root / scene_dir.name)
    return result


def import_assets(*, scene_dir: str, work: Path, timeout: int = 900) -> StageResult:
    """Build the PLY/GLB import artifacts without the editor's import pass.

    `godot4 --headless --import` completes in this project without importing
    anything, so the staged assets are decoded by the same GDGS importer classes
    through `scripts/import_staged_assets.gd`. The sidecars it writes use
    Godot's own artifact names, so a later editor pass agrees with them.
    """
    result = StageResult(name="godot_import", status="pending")
    run_stage(
        result,
        [
            godot_binary(),
            "--headless",
            "--path",
            str(GODOT_PROJECT),
            "--script",
            "res://scripts/import_staged_assets.gd",
            "--",
            f"--scene-dir={scene_dir}",
        ],
        log_dir=work / "logs",
        timeout=timeout,
    )
    return result


def godot_binary() -> str:
    binary = shutil.which("godot4")
    if binary is None:
        raise RuntimeError("godot4 is not on PATH")
    return binary


def verify_scene(
    *, scene: str, manifest: str, receipt: Path, work: Path
) -> StageResult:
    result = StageResult(name="godot_load", status="pending")
    run_stage(
        result,
        [
            godot_binary(),
            "--headless",
            "--path",
            str(GODOT_PROJECT),
            "--script",
            VERIFY_SCENE_SCRIPT,
            "--",
            f"--scene={scene}",
            f"--manifest={manifest}",
            f"--out={receipt}",
        ],
        log_dir=work / "logs",
        ok_codes=(0, 1),
    )
    if result.exit_code == 0:
        result.status = "ok"
    elif result.exit_code == 1:
        result.status = "checks_failed"
        result.detail = _tail(Path(result.log_path).read_text(), 4)
    if receipt.is_file():
        result.artifacts["receipt"] = str(receipt)
    return result


def verify_traversal(
    *, scene: str, plan: str, log_path: Path, work: Path
) -> StageResult:
    result = StageResult(name="traversal_battery", status="pending")
    run_stage(
        result,
        [
            godot_binary(),
            "--headless",
            "--path",
            str(GODOT_PROJECT),
            "--script",
            VERIFY_TRAVERSAL_SCRIPT,
            "--",
            f"--scene={scene}",
            f"--plan={plan}",
            f"--log={log_path}",
        ],
        log_dir=work / "logs",
        ok_codes=(0, 1),
    )
    if result.exit_code == 0:
        result.status = "ok"
    elif result.exit_code == 1:
        result.status = "checks_failed"
        result.detail = _tail(Path(result.log_path).read_text(), 4)
    if log_path.is_file():
        result.artifacts["battery_log"] = str(log_path)
    return result


def capture(
    *, scene: str, manifest: str, out_dir: Path, work: Path, display: str | None = None
) -> StageResult:
    """Render the fixed view set on a private virtual display, not plain headless."""
    result = StageResult(name="render_capture", status="pending")
    env = os.environ.copy()
    for key in ("DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY"):
        env.pop(key, None)
    command = [
        godot_binary(),
        "--path",
        str(GODOT_PROJECT),
        "--rendering-driver",
        "vulkan",
        "--resolution",
        "960x540",
        "--script",
        CAPTURE_SCRIPT,
        "--",
        f"--scene={scene}",
        f"--manifest={manifest}",
        f"--out={out_dir}",
    ]
    if display is not None:
        if display in OPERATOR_DISPLAYS:
            raise RuntimeError(
                "refusing the operator display; omit --display or pass a private display >= :90"
            )
        if not re.fullmatch(r":\d+", display) or int(display[1:]) < 90:
            raise RuntimeError(
                f"display {display!r} is not a private high display (>= :90); "
                "omit --display to use virtual_display.sh"
            )
        env["DISPLAY"] = display
    else:
        if not VIRTUAL_DISPLAY_WRAPPER.is_file():
            raise RuntimeError(f"virtual-display wrapper not found: {VIRTUAL_DISPLAY_WRAPPER}")
        helper_log_dir = work / "logs" / "virtual-display"
        helper_log_dir.mkdir(parents=True, exist_ok=True)
        command = [
            str(VIRTUAL_DISPLAY_WRAPPER),
            "--backend",
            "xvfb",
            "--log-dir",
            str(helper_log_dir),
            "--",
            *command,
        ]
    run_stage(
        result,
        command,
        log_dir=work / "logs",
        env=env,
        timeout=1200,
    )
    if (out_dir / "capture_manifest.json").is_file():
        result.artifacts["capture_manifest"] = str(out_dir / "capture_manifest.json")
    return result
