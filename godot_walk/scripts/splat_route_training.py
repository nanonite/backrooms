"""Splatfacto training and evaluation helpers for the dual-route stage (#351).

These wrap the repository's existing training path instead of reimplementing it:
``scripts/splat_pipeline/train_splatfacto.sh`` stays unchanged, and ``ns-eval``
supplies the aggregate metrics while its GT|prediction montages feed the
near/far scorer.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from splat_route_execution import (
    TRAIN_SCRIPT,
    VGGT_EXPORT_SCRIPT,
    RouteExecutionError,
    require_new_directory,
    run_measured,
)


def stage_scene(scene_dir: Path, images_dir: Path, sparse_model: Path) -> None:
    """Link one route's frames and sparse model into a Splatfacto scene.

    Images are hard-linked (or copied) into a real ``images`` directory because
    ``train_splatfacto.sh`` counts them with ``find -type f``, which does not
    descend through a symlinked directory.
    """
    require_new_directory(scene_dir)
    (scene_dir / "sparse").mkdir()
    staged_images = scene_dir / "images"
    staged_images.mkdir()
    for source in sorted(images_dir.iterdir()):
        if not source.is_file():
            continue
        destination = staged_images / source.name
        try:
            os.link(source, destination)
        except OSError:
            destination.write_bytes(source.read_bytes())
    (scene_dir / "sparse" / "0").symlink_to(sparse_model.resolve())


def latest_config(output_dir: Path) -> Path:
    configs = sorted(
        output_dir.rglob("config.yml"), key=lambda path: path.stat().st_mtime
    )
    if not configs:
        raise RouteExecutionError(f"no nerfstudio config.yml under {output_dir}")
    return configs[-1]


def train_scene(
    *,
    repo_root: Path,
    scene_dir: Path,
    output_dir: Path,
    steps: int,
    eval_mode: str,
    nerfstudio_bin: Path,
    run_dir: Path,
    label: str,
    seed: int | None = None,
) -> dict[str, Any]:
    """Train the same Splatfacto budget for one route."""
    environment = os.environ.copy()
    environment["PATH"] = f"{nerfstudio_bin}:{environment.get('PATH', '')}"
    environment["NS_OUTPUT_DIR"] = str(output_dir)
    environment["PYTHONNOUSERSITE"] = "1"
    environment["TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD"] = "1"
    command = [
        "bash",
        str(repo_root / TRAIN_SCRIPT),
        str(scene_dir),
        "--max-steps",
        str(steps),
        "--eval-mode",
        eval_mode,
    ]
    if seed is not None:
        command.extend(["--seed", str(seed)])
    measured = run_measured(
        label=label,
        command=command,
        output=run_dir / "measure" / f"{label}.json",
        log_path=run_dir / "logs" / f"{label}.log",
        measure_script=repo_root / VGGT_EXPORT_SCRIPT,
        env=environment,
    )
    if measured.get("exit_code") != 0:
        raise RouteExecutionError(f"Splatfacto {label} failed")
    scene_ply = scene_dir / "scene.ply"
    if not scene_ply.is_file() or scene_ply.stat().st_size == 0:
        raise RouteExecutionError(f"Splatfacto {label} produced no scene.ply")
    return {
        "measure": measured,
        "config": latest_config(output_dir),
        "scene_ply": scene_ply,
        "dataparser_transforms": _dataparser_transforms(output_dir),
        "gaussian_count": ply_vertex_count(scene_ply),
    }


def _dataparser_transforms(output_dir: Path) -> Path | None:
    candidates = sorted(output_dir.rglob("dataparser_transforms.json"))
    return candidates[-1] if candidates else None


def evaluate_scene(
    *,
    repo_root: Path,
    config: Path,
    eval_json: Path,
    renders_dir: Path,
    nerfstudio_bin: Path,
    run_dir: Path,
    label: str,
) -> dict[str, Any]:
    """Run ns-eval and keep both its metrics and the GT|prediction montages."""
    environment = os.environ.copy()
    environment["PATH"] = f"{nerfstudio_bin}:{environment.get('PATH', '')}"
    environment["PYTHONNOUSERSITE"] = "1"
    environment["TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD"] = "1"
    command = [
        str(nerfstudio_bin / "ns-eval"),
        "--load-config",
        str(config),
        "--output-path",
        str(eval_json),
        "--render-output-path",
        str(renders_dir),
    ]
    measured = run_measured(
        label=f"{label}_eval",
        command=command,
        output=run_dir / "measure" / f"{label}_eval.json",
        log_path=run_dir / "logs" / f"{label}_eval.log",
        measure_script=repo_root / VGGT_EXPORT_SCRIPT,
        env=environment,
    )
    if measured.get("exit_code") != 0:
        raise RouteExecutionError(f"ns-eval {label} failed")
    payload = json.loads(eval_json.read_text(encoding="utf-8"))
    return {"results": payload.get("results", {}), "measure": measured}


def ply_vertex_count(path: Path) -> int:
    """Gaussian count from the PLY header."""
    with path.open("rb") as stream:
        for raw in stream:
            line = raw.decode("ascii", errors="replace").strip()
            if line.startswith("element vertex "):
                return int(line.split()[-1])
            if line == "end_header":
                break
    raise RouteExecutionError(f"PLY header has no vertex element: {path}")
