"""Apply the #417 aesthetic profile to a copy of a Luanti node-tile palette.

Luanti's 16x16 ``voxel_palette.png`` is the colour table for `paramtype2 =
"color"` nodes.  This tool reads a palette PNG, maps every table entry through
the profile LUT, writes a new palette PNG to a caller-chosen runtime/output
path and records the old-to-new mapping as JSON.  It never edits the source
palette or any world/mod in place.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from aesthetic_lut import sample_lut
from aesthetic_oklab import rgb_to_hex
from PIL import Image


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def transform_palette(
    source_png: Path, profile: dict, out_png: Path, out_json: Path | None = None
) -> dict:
    image = Image.open(source_png).convert("RGB")
    rgb01 = np.asarray(image, dtype=np.float64) / 255.0
    mapped = np.clip(np.round(sample_lut(rgb01, profile["lut"]) * 255.0), 0, 255).astype(np.uint8)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(mapped, mode="RGB").save(out_png)
    source_pixels = rgb01.reshape(-1, 3)
    mapped_pixels = mapped.reshape(-1, 3)
    unique_before = np.unique(np.round(source_pixels * 255).astype(np.uint8), axis=0)
    unique_after = np.unique(mapped_pixels, axis=0)
    entries = []
    for index, (before, after) in enumerate(zip(np.round(source_pixels * 255).astype(np.uint8), mapped_pixels)):
        entries.append(
            {
                "index": index,
                "before_hex": rgb_to_hex(before.astype(np.float64) / 255.0),
                "after_hex": rgb_to_hex(after.astype(np.float64) / 255.0),
            }
        )
    payload = {
        "schema_version": 1,
        "profile_id": profile.get("profile_id"),
        "profile_version": profile.get("profile_version"),
        "source_palette_sha256": _sha256(source_png),
        "width": image.width,
        "height": image.height,
        "pixel_count": len(entries),
        "unique_before": len(unique_before),
        "unique_after": len(unique_after),
        "entries": entries,
    }
    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return payload


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", type=Path, required=True)
    parser.add_argument("--palette", type=Path, required=True)
    parser.add_argument("--out-png", type=Path, required=True)
    parser.add_argument("--out-json", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    profile = json.loads(args.profile.read_text(encoding="utf-8"))
    payload = transform_palette(args.palette, profile, args.out_png, args.out_json)
    print(
        f"mapped {payload['pixel_count']} palette entries "
        f"({payload['unique_before']} -> {payload['unique_after']} unique) -> {args.out_png}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
