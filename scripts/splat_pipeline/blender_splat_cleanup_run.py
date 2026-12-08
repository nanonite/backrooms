#!/usr/bin/env python3
"""Headless driver for the GDGS Splat Cleanup Blender 5.3 extension.

Run inside Blender, not with the system interpreter::

    blender --background --python scripts/splat_pipeline/blender_splat_cleanup_run.py -- \
        --input  godot_walk/assets/<scene>/scene.ply \
        --manifest godot_walk/assets/<scene>/alignment_manifest.json \
        --output /mnt/sharedOs/backrooms-track-a-runtime/<run>/cleaned.ply \
        --report /mnt/sharedOs/backrooms-track-a-runtime/<run>/cleaned.json \
        --drop-floaters

The add-on itself lives in ``scripts/blender_splat_cleanup_addon`` and is also
installable with *Get Extensions > Install from Disk*. This driver only adds the
repository paths and calls the same ``clean_and_export`` function the operator
uses, so the headless and interactive routes cannot drift.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import blender_splat_cleanup_addon.operators as operators  # noqa: E402


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, help="source 3DGS PLY")
    parser.add_argument("--manifest", required=True, help="alignment manifest for the source")
    parser.add_argument("--output", required=True, help="canonical 3DGS PLY to write")
    parser.add_argument("--report", required=True, help="cleanup report JSON to write")
    parser.add_argument("--margin-m", type=float, default=0.5)
    parser.add_argument("--max-extent-m", type=float, default=0.30)
    parser.add_argument("--min-opacity", type=float, default=0.0)
    parser.add_argument(
        "--drop-floaters",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="enable the voxel-density floater stage (default: on)",
    )
    parser.add_argument("--floater-cell-m", type=float, default=0.20)
    parser.add_argument("--floater-min-splats", type=int, default=3)
    return parser.parse_args(argv)


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    args = parse_args(argv)
    report = operators.clean_and_export(
        input_ply=args.input,
        manifest=args.manifest,
        output_ply=args.output,
        report=args.report,
        settings={
            "margin_m": args.margin_m,
            "max_extent_m": args.max_extent_m,
            "min_opacity": args.min_opacity,
            "drop_floaters": args.drop_floaters,
            "floater_cell_m": args.floater_cell_m,
            "floater_min_splats": args.floater_min_splats,
        },
    )
    print(
        "CLEANED %s -> %s (%d -> %d splats, removed %s)"
        % (
            args.input,
            args.output,
            report["input"]["splat_count"],
            report["output"]["splat_count"],
            json.dumps(report["removed"]),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
