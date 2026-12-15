#!/usr/bin/env python3
"""Build the #412 evidence manifest (hashes of evidence + key runtime files)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_entry(path: Path) -> dict:
    return {"bytes": path.stat().st_size, "sha256": sha256(path)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    runtime = args.runtime
    evidence = args.evidence

    ignored_parts = {"__pycache__", ".pytest_cache", ".ruff_cache"}
    evidence_files = {}
    for path in sorted(evidence.rglob("*")):
        relative = path.relative_to(evidence)
        if ignored_parts & set(relative.parts):
            continue
        if path.is_file() and path.name != "manifest.json":
            evidence_files[str(relative)] = file_entry(path)
    runtime_rel_paths = [
        "src/bin/luanti",
        "src/bin/luantiserver",
        "artifacts/backroomtest-a25.zip",
        "flake.nix",
        "flake.lock",
        "guard_precheck.py",
        "prepare_host_libs.sh",
        "gpu_capture.sh",
        "maze_walk.sh",
        "worlds/maze/maze_plan.json",
        "worlds/maze/maze_metrics.json",
        "logs/maze_measure.json",
        "logs/maze_gpu_capped_metrics.json",
        "logs/maze_gpu_uncapped_metrics.json",
        "logs/guard_maze_gpu_capped.json",
        "logs/guard_maze_gpu_uncapped.json",
    ]
    runtime_files = {}
    for rel in runtime_rel_paths:
        path = runtime / rel
        if path.is_file():
            runtime_files[rel] = file_entry(path)
    for folder in ("config", "mods/maze", "mods/maze/textures", "mods/maze/scenes"):
        directory = runtime / folder
        if directory.is_dir():
            for path in sorted(directory.iterdir()):
                if path.is_file() and path.name.startswith(
                    (
                        "maze",
                        "init",
                        "util",
                        "voxel",
                        "rooms",
                        "doors",
                        "portals",
                        "tour",
                        "mod",
                        "cathedral",
                        "hall",
                        "voxel_",
                    )
                ):
                    rel = str(path.relative_to(runtime))
                    if rel not in runtime_files:
                        runtime_files[rel] = file_entry(path)

    host_libs = {}
    for overlay in ["host-glvnd-libs", "host-x11-libs"]:
        folder = runtime / overlay
        if folder.is_dir():
            host_libs[overlay] = {
                link.name: os.readlink(link)
                for link in sorted(folder.iterdir())
                if link.is_symlink()
            }

    manifest = {
        "schema": "luanti-maze-manifest/1",
        "issue": 412,
        "date": "2026-12-14",
        "note": (
            "Worlds, engine source/build, full-size raw screenshots and full logs "
            "stay in the runtime dir; only small metrics, manifests, hashes, scripts, "
            "configs and 1280x720 JPEG captures/crops are under this evidence directory."
        ),
        "evidence_files": evidence_files,
        "runtime_files": runtime_files,
        "host_lib_overlay": host_libs,
    }
    out = evidence / "provenance/manifest.json"
    out.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {"evidence_files": len(evidence_files), "runtime_files": len(runtime_files)}
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
