"""Run one COLMAP SfM variant on an extracted frame directory (#351).

The stage needs both COLMAP matchers on the same frames as the VGGT export, and
the result as a small JSON receipt. ``pycolmap`` lives in the nerfstudio conda
environment, not the base interpreter, so the dual-route stage invokes this
module through the environment's Python. Importing this module is safe without
``pycolmap``; the dependency is imported only when a run starts.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path
from typing import Any

MATCH_MODES = ("sequential", "exhaustive")


class ColmapRouteError(RuntimeError):
    """A COLMAP variant could not run or produced no readable model."""


def run_colmap(images_dir: Path, work_dir: Path, mode: str) -> dict[str, object]:
    """Extract SIFT, match with ``mode``, map incrementally and keep the best model.

    The previous run at ``work_dir`` is replaced: this receipt describes exactly
    one attempt on one frame directory.
    """
    if mode not in MATCH_MODES:
        raise ColmapRouteError(f"unknown matcher {mode!r}; expected {MATCH_MODES}")
    images = images_dir.resolve()
    if not images.is_dir():
        raise ColmapRouteError(f"images directory not found: {images}")
    work = work_dir.resolve()
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)

    try:
        import pycolmap
    except ImportError as error:  # pragma: no cover - depends on the conda env
        raise ColmapRouteError(
            "pycolmap is not importable in this interpreter"
        ) from error

    database = work / "database.db"
    started = time.time()
    pycolmap.extract_features(database, images, camera_mode=pycolmap.CameraMode.SINGLE)
    matched = time.time()
    if mode == "exhaustive":
        pycolmap.match_exhaustive(database)
    else:
        pycolmap.match_sequential(database)
    reconstructed = time.time()
    maps = pycolmap.incremental_mapping(database, images, work / "sparse")
    best = (
        max(maps.values(), key=lambda model: model.num_reg_images()) if maps else None
    )

    result: dict[str, object] = {
        "mode": mode,
        "images": len([path for path in images.iterdir() if path.is_file()]),
        "reconstructions": len(maps),
        "registered_images": 0,
        "points3D": 0,
        "best_model": None,
        "feature_seconds": round(matched - started, 2),
        "match_seconds": round(reconstructed - matched, 2),
        "total_seconds": round(time.time() - started, 2),
    }
    if best is not None:
        output = work / "best"
        output.mkdir(exist_ok=True)
        best.write(output)
        result.update(
            {
                "registered_images": best.num_reg_images(),
                "points3D": best.num_points3D(),
                "best_model": str(output),
                "reprojection_error_px": _reprojection_error(best),
            }
        )
    (work / "result.json").write_text(
        json.dumps(result, indent=2, sort_keys=True), encoding="utf-8"
    )
    return result


def _reprojection_error(reconstruction: Any) -> dict[str, float]:
    """Reprojection error over the model's 3D points, in pixels."""
    errors = sorted(
        float(point.error)
        for point in reconstruction.points3D.values()
        if point.error is not None
    )
    if not errors:
        return {}
    return {
        "mean": round(sum(errors) / len(errors), 4),
        "median": round(_percentile(errors, 50.0), 4),
        "p95": round(_percentile(errors, 95.0), 4),
        "max": round(errors[-1], 4),
    }


def _percentile(sorted_values: list[float], percentile: float) -> float:
    if len(sorted_values) == 1:
        return sorted_values[0]
    position = (len(sorted_values) - 1) * percentile / 100.0
    lower = int(position)
    upper = min(lower + 1, len(sorted_values) - 1)
    fraction = position - lower
    return (
        sorted_values[lower] + (sorted_values[upper] - sorted_values[lower]) * fraction
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=MATCH_MODES)
    parser.add_argument("images_dir", type=Path)
    parser.add_argument("work_dir", type=Path)
    arguments = parser.parse_args(argv)
    result = run_colmap(arguments.images_dir, arguments.work_dir, arguments.mode)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
