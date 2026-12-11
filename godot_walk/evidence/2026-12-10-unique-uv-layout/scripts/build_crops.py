#!/usr/bin/env python3
"""Write the small committed review crops for issue 395.

The full 1152 x 648 captures are large; only 320 x 180 JPEG crops are committed.
They come from the same matched poses for both arms, so the wall change is easy
to see side by side.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-10-unique-uv-layout"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/unique-uv-layout")
V2_DIR = RUNTIME / "captures/loft-v2"
V3_DIR = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-v3-unique/captures"
)
CROPS = EVIDENCE / "crops"
POSES = ("spawn_up_corridor", "west_wall_strata", "open_sky_slot", "bend_exit")
SIZE = (320, 180)


def crop(source: Path, destination: Path) -> None:
    image = Image.open(source).convert("RGB")
    image = image.resize(SIZE, Image.Resampling.LANCZOS)
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination, format="JPEG", quality=88, optimize=False)


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(arguments)
    for arm, directory in (("loft-v2", V2_DIR), ("loft-v3", V3_DIR)):
        for pose in POSES:
            crop(directory / f"{pose}.png", CROPS / f"{arm}_{pose}.jpg")
    print(f"CROPS: {len(POSES) * 2} files in {CROPS.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
