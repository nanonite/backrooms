#!/usr/bin/env python3
"""Build the swatch sheets for the #383 hall candidate from its own panorama.

The #379/#380 canyon swatches came from the Antelope Hunyuan crop plan.  This
second source has its own produced panorama (attempt-005), so the same swatch
method is rebuilt from that source: direct rectangular crops of the panorama,
a fixed sRGB black-point lift, deterministic mirror/shift variants and a
smoothstep cross-fade so the sheets have no internal seam or tile boundary.

The panorama is read-only.  A manifest records its hash, the crop rectangles,
the curves and the derived sheet hashes.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
PANORAMA = (
    ROOT
    / "godot_walk/source_library/sources/video-ccf9722164a0bdc8"
    / "hunyuan/attempt-005/panorama/panorama.png"
)
ROOM_DIR = (
    ROOT
    / "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms"
    / "industrial-hall-loft-v1"
)
TEXTURE_DIR = ROOM_DIR / "textures"
MANIFEST_PATH = TEXTURE_DIR / "swatch_atlas_manifest.json"

# Crop rectangles in panorama pixels (x0, y0, x1, y1), chosen on the 512x256
# source: clean concrete floor, a wall bay, and the roof truss field.
CROPS = {
    "floor": (288, 176, 456, 250),
    "wall": (448, 96, 512, 160),
    "ceiling": (256, 8, 432, 80),
}
CURVES = {
    "floor": {"floor": 0.06, "gain": 0.82},
    "wall": {"floor": 0.08, "gain": 0.86},
    "ceiling": {"floor": 0.06, "gain": 0.90},
}
SHEETS = {
    "floor": {"name": "floor_sheet.png", "size": (256, 192), "variants": 6},
    "wall": {"name": "wall_section_sheet.png", "size": (256, 448), "variants": 8},
    "ceiling": {"name": "ceiling_sheet.png", "size": (256, 160), "variants": 6},
}
SEAM_START = 0.30
SEAM_END = 0.70


def parse(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--out-dir", type=Path, default=TEXTURE_DIR)
    return parser.parse_args(arguments)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_rgb(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float64) / 255.0


def tone_curve(source: np.ndarray, curve: dict[str, float]) -> np.ndarray:
    return np.clip(float(curve["floor"]) + float(curve["gain"]) * source, 0.0, 1.0)


def crop(source: np.ndarray, rectangle: tuple[int, int, int, int]) -> np.ndarray:
    x0, y0, x1, y1 = rectangle
    return source[y0:y1, x0:x1]


def wrap_blend(source: np.ndarray, fraction: float = 0.16) -> np.ndarray:
    width = source.shape[1]
    band = max(2, int(width * fraction))
    output = source.copy()
    for offset in range(band):
        weight = (offset + 0.5) / float(band)
        output[:, width - band + offset] = (
            source[:, width - band + offset] * (1.0 - weight)
            + source[:, offset] * weight
        )
    return output


def sample_bilinear(source: np.ndarray, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    height, width = source.shape[:2]
    px = np.clip(xs, 0.0, 1.0) * (width - 1)
    py = np.clip(ys, 0.0, 1.0) * (height - 1)
    x0 = np.floor(px).astype(np.int64)
    y0 = np.floor(py).astype(np.int64)
    x1 = np.minimum(x0 + 1, width - 1)
    y1 = np.minimum(y0 + 1, height - 1)
    fx = (px - x0)[None, :, None]
    fy = (py - y0)[:, None, None]
    top = source[y0][:, x0] * (1.0 - fx) + source[y0][:, x1] * fx
    bottom = source[y1][:, x0] * (1.0 - fx) + source[y1][:, x1] * fx
    return top * (1.0 - fy) + bottom * fy


def smoothstep(value: float, start: float, end: float) -> float:
    if value <= start:
        return 0.0
    if value >= end:
        return 1.0
    ratio = (value - start) / (end - start)
    return ratio * ratio * (3.0 - 2.0 * ratio)


def variant(
    source: np.ndarray, width: int, height: int, index: int, count: int
) -> np.ndarray:
    mirror = index % 2 == 1
    xs = (np.arange(width, dtype=np.float64) + 0.5) / float(width)
    if mirror:
        xs = 1.0 - xs
    shift = 0.08 * (index // 2) / max(1.0, float((count - 1) // 2))
    ys = shift + (1.0 - shift) * (np.arange(height, dtype=np.float64) + 0.5) / float(
        height
    )
    return sample_bilinear(source, xs, np.clip(ys, 0.0, 1.0))


def crossfade(variants: list[np.ndarray]) -> np.ndarray:
    count = len(variants)
    height, width = variants[0].shape[:2]
    output = np.empty((height, count * width, 3), dtype=np.float64)
    for column in range(count * width):
        position = column / float(width)
        first = int(np.floor(position)) % count
        second = (first + 1) % count
        fraction = smoothstep(position - np.floor(position), SEAM_START, SEAM_END)
        local = column % width
        output[:, column] = (
            variants[first][:, local] * (1.0 - fraction)
            + variants[second][:, local] * fraction
        )
    return output


def encode(image: np.ndarray) -> bytes:
    buffer = io.BytesIO()
    pixels = np.clip(image * 255.0 + 0.5, 0.0, 255.0).astype(np.uint8)
    Image.fromarray(pixels, mode="RGB").save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def build(out_dir: Path) -> dict:
    panorama = load_rgb(PANORAMA)
    sheets: dict[str, dict] = {}
    for role, sheet in SHEETS.items():
        source = crop(panorama, CROPS[role])
        source = wrap_blend(tone_curve(source, CURVES[role]))
        width, height = sheet["size"]
        variants = [
            variant(source, width, height, index, int(sheet["variants"]))
            for index in range(int(sheet["variants"]))
        ]
        payload = encode(crossfade(variants))
        path = out_dir / str(sheet["name"])
        sheets[role] = {
            "path": str(path.relative_to(ROOT)),
            "sha256": sha256_bytes(payload),
            "size_px": [width * int(sheet["variants"]), height],
            "crop_xyxy": list(CROPS[role]),
            "tone_curve": CURVES[role],
            "variants": int(sheet["variants"]),
            "payload": payload,
        }
    manifest = {
        "schema_version": 1,
        "task": "#383",
        "source_panorama": {
            "path": str(PANORAMA.relative_to(ROOT)),
            "sha256": sha256_bytes(PANORAMA.read_bytes()),
            "size_px": [panorama.shape[1], panorama.shape[0]],
        },
        "operation": (
            "direct rectangular panorama crops; fixed sRGB black-point lift; "
            "deterministic mirror/vertical-shift variants; smoothstep cross-fade"
        ),
        "sheets": {
            role: {key: value for key, value in record.items() if key != "payload"}
            for role, record in sheets.items()
        },
    }
    return {
        "manifest": manifest,
        "payloads": {role: record["payload"] for role, record in sheets.items()},
    }


def main() -> int:
    arguments = parse()
    result = build(arguments.out_dir)
    payloads: dict[str, bytes] = result["payloads"]
    manifest: dict = result["manifest"]
    if arguments.check:
        if not MANIFEST_PATH.is_file():
            print(f"MISSING {MANIFEST_PATH}")
            return 1
        committed = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        if committed != manifest:
            print("MISMATCH manifest")
            return 1
        for role, record in manifest["sheets"].items():
            path = ROOT / record["path"]
            if (
                not path.is_file()
                or sha256_bytes(path.read_bytes()) != record["sha256"]
            ):
                print(f"MISMATCH {path}")
                return 1
        print(
            f"MATCH {sha256_bytes(json.dumps(manifest, indent=2, sort_keys=True).encode())}"
        )
        return 0
    arguments.out_dir.mkdir(parents=True, exist_ok=True)
    for role, payload in payloads.items():
        (arguments.out_dir / str(SHEETS[role]["name"])).write_bytes(payload)
    MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        f"Wrote {len(payloads)} swatch sheets under {arguments.out_dir.relative_to(ROOT)}; "
        + ", ".join(
            f"{role}={record['sha256'][:12]}"
            for role, record in manifest["sheets"].items()
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
