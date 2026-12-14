#!/usr/bin/env python3
"""Build the hash manifest for the Luanti pilot (#409).

Records, for every artifact that matters:

* the engine source commit and the build configuration;
* the `backroomtest` a25 archive hash and the extracted game tree hash;
* the probe-mod files and their media;
* the catalogue projection and the plan the Lua mod read;
* the measured mesh export and its textures;
* the screenshots and the metrics files.

Binaries, the world database and the extracted game stay in the runtime
directory; only this manifest and the small evidence files are committed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parent.parent
GAME_MEDIA_SUFFIXES = {
    ".lua",
    ".conf",
    ".txt",
    ".json",
    ".md",
    ".png",
    ".jpg",
    ".ogg",
    ".obj",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_record(path: Path) -> dict:
    return {
        "path": str(path),
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }


def tree_hash(root: Path, suffixes: set[str] | None = None) -> dict:
    entries = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if suffixes is not None and path.suffix.lower() not in suffixes:
            continue
        entries.append(f"{path.relative_to(root)}  {sha256_file(path)}")
    digest = hashlib.sha256("\n".join(entries).encode()).hexdigest()
    return {"root": str(root), "files": len(entries), "sha256": digest}


def git_output(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--runtime",
        type=Path,
        default=Path("/mnt/sharedOs/backrooms-track-a-runtime/luanti"),
    )
    parser.add_argument(
        "--out", type=Path, default=EVIDENCE / "provenance" / "manifest.json"
    )
    args = parser.parse_args()
    runtime = args.runtime

    engine = {
        "version": "5.18.1",
        "source": "https://github.com/luanti-org/luanti.git",
        "tag": "5.18.1",
        "commit": git_output(runtime / "src", "rev-parse", "HEAD"),
        "flakeref": "nixos-25.11 (see runtime flake.lock)",
        "build": "Release, RUN_IN_PLACE, BUILD_CLIENT+SERVER+UNITTESTS, ENABLE_LTO=OFF",
        "luajit": "2.1.1741730670",
        "unittests": {"modules": 50, "tests": 352, "failed": 0},
    }

    game_zip = runtime / "artifacts" / "backroomtest-a25.zip"
    game = runtime / "games" / "backroomtest"
    manifest = {
        "issue": 409,
        "workflow": "chainlink_dlffr",
        "date": "2026-12-14",
        "engine": engine,
        "game": {
            "id": "backroomtest",
            "release": "a25",
            "archive": file_record(game_zip),
            "archive_sha256_expected": "14cc260faf453a1287d5b150c31f7aef52ce72cde07438a274c1307a305b3787",
            "source_release_commit": "a61f27a3b0b3174b8fcf6c4cf3e840b217885e6d",
            "tree": tree_hash(game),
        },
        "probe_mod": tree_hash(EVIDENCE / "fixture" / "probe_mod", GAME_MEDIA_SUFFIXES),
        "plan": file_record(EVIDENCE / "fixture" / "pilot_map.json"),
        "catalog": file_record(
            EVIDENCE.parent.parent / "room_catalog" / "catalog.json"
        ),
        "mesh": {
            "obj": file_record(runtime / "assets" / "cathedral_loft_aligned.obj"),
            "merged_glb": file_record(
                runtime / "assets" / "cathedral_loft_aligned_merged.glb"
            ),
            "glb_with_embedded_images": file_record(
                runtime / "assets" / "cathedral_loft_aligned.glb"
            ),
            "textures": {
                "wall": file_record(
                    Path(
                        "/mnt/sharedOs/backrooms-workspace/godot_walk/source_library"
                        "/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique"
                        "/textures/wall_section_sheet.png"
                    )
                ),
                "floor": file_record(
                    Path(
                        "/mnt/sharedOs/backrooms-workspace/godot_walk/source_library"
                        "/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique"
                        "/textures/floor_sheet.png"
                    )
                ),
            },
        },
        "provenance": {
            name: file_record(EVIDENCE / "provenance" / name)
            for name in (
                "guard_precheck.json",
                "pilot_metrics_server.json",
                "mesh_collider_metrics.json",
                "mesh_export_report.json",
            )
            if (EVIDENCE / "provenance" / name).exists()
        },
        "runtime_config": tree_hash(EVIDENCE / "fixture" / "runtime"),
        "projection_16m": file_record(EVIDENCE / "provenance" / "pilot_map_16m.json"),
        "captures": {
            path.name: file_record(path)
            for path in sorted((EVIDENCE / "captures").glob("*.jpg"))
        },
    }
    args.out.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "out": str(args.out),
                "engine_commit": engine["commit"],
                "game_archive_sha256": manifest["game"]["archive"]["sha256"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
