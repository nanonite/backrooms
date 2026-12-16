"""Build #417 evidence thumbnails and before/after comparison sheets.

Reference-game frames never enter the repository above 320 px wide: the tool
decodes a selected frame into a temporary directory, downsizes it to at most
320 px and records source-video SHA-256 + timestamp provenance.  Prototype
captures are our own Godot/Luanti renders and are kept as JPEGs plus
before/after sheets.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

REFERENCE_THUMB_WIDTH = 320
PANEL_WIDTH = 640
PANEL_HEIGHT = 360


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def make_reference_thumbnails(
    video: Path, selections: list[dict], out_dir: Path
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    video_hash = _sha256(video)
    records = []
    with tempfile.TemporaryDirectory() as tmp:
        for item in selections:
            time_seconds = float(item["time_seconds"])
            label = str(item["label"])
            raw = Path(tmp) / f"{label}.png"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error", "-ss", f"{time_seconds:.3f}",
                    "-i", str(video), "-frames:v", "1", str(raw),
                ],
                check=True,
            )
            image = Image.open(raw).convert("RGB")
            scale = min(1.0, REFERENCE_THUMB_WIDTH / max(image.width, 1))
            size = (max(1, int(round(image.width * scale))), max(1, int(round(image.height * scale))))
            image = image.resize(size, Image.Resampling.LANCZOS)
            thumb = out_dir / f"thumb_{label}_{time_seconds:07.2f}s.png"
            image.save(thumb)
            records.append(
                {
                    "label": label,
                    "time_seconds": time_seconds,
                    "file": thumb.name,
                    "width": image.width,
                    "height": image.height,
                    "sha256": _sha256(thumb),
                }
            )
    provenance = {
        "schema_version": 1,
        "source_video": str(video),
        "source_video_sha256": video_hash,
        "thumbnail_max_width_px": REFERENCE_THUMB_WIDTH,
        "thumbnails": records,
        "note": "Only <=320 px thumbnails are committed; full frames stay runtime-only.",
    }
    (out_dir / "provenance.json").write_text(
        json.dumps(provenance, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    return provenance


def build_comparison_sheet(
    before_path: Path, after_path: Path, output_path: Path, label: str
) -> None:
    before = Image.open(before_path).convert("RGB").resize(
        (PANEL_WIDTH, PANEL_HEIGHT), Image.Resampling.LANCZOS
    )
    after = Image.open(after_path).convert("RGB").resize(
        (PANEL_WIDTH, PANEL_HEIGHT), Image.Resampling.LANCZOS
    )
    sheet = Image.new("RGB", (PANEL_WIDTH * 2, PANEL_HEIGHT), (16, 16, 16))
    sheet.paste(before, (0, 0))
    sheet.paste(after, (PANEL_WIDTH, 0))
    draw = ImageDraw.Draw(sheet)
    draw.rectangle((0, 0, 86, 18), fill=(0, 0, 0))
    draw.text((4, 3), f"before: {label}", fill=(255, 255, 255))
    draw.rectangle((PANEL_WIDTH, 0, PANEL_WIDTH + 80, 18), fill=(0, 0, 0))
    draw.text((PANEL_WIDTH + 4, 3), f"after: {label}", fill=(255, 255, 255))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output_path, quality=88)


def _prototype_sheet(args: argparse.Namespace) -> int:
    raw_dir = Path(args.prototype_raw_dir)
    out_dir = Path(args.prototype_out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((raw_dir / "capture_manifest.json").read_text(encoding="utf-8"))
    for record in manifest["views"]:
        image = Image.open(raw_dir / record["file"]).convert("RGB")
        jpg = out_dir / record["file"].replace(".png", ".jpg")
        image.save(jpg, quality=88)
    poses = []
    for record in manifest["views"]:
        if record["state"] == "before" and record["pose_id"] not in poses:
            poses.append(record["pose_id"])
    for pose in poses:
        build_comparison_sheet(
            raw_dir / f"before_{pose}.png",
            raw_dir / f"after_{pose}.png",
            out_dir / f"compare_{pose}.jpg",
            pose,
        )
    return 0


def _reference_main(args: argparse.Namespace) -> int:
    selections = json.loads(Path(args.selections).read_text(encoding="utf-8"))
    make_reference_thumbnails(Path(args.video), selections, Path(args.reference_out_dir))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    ref = sub.add_parser("reference")
    ref.add_argument("--video", required=True)
    ref.add_argument("--selections", required=True)
    ref.add_argument("--reference-out-dir", required=True)
    top = sub.add_parser("prototype")
    top.add_argument("--prototype-raw-dir", required=True)
    top.add_argument("--prototype-out-dir", required=True)
    args = parser.parse_args()
    if args.command == "reference":
        return _reference_main(args)
    return _prototype_sheet(args)


if __name__ == "__main__":
    raise SystemExit(main())
