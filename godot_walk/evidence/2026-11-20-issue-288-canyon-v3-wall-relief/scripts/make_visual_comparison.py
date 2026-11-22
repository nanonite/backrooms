"""Build labelled side-by-side v2-vs-v3 PNGs from paired review captures.

Reads the two capture directories and writes one comparison PNG per shared
view id plus a contact sheet. Only the images are used: no automated quality
score is computed, because appearance is an operator decision.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

LABEL_HEIGHT = 28
PAD = 6


def _font() -> ImageFont.ImageFont:
    try:
        return ImageFont.truetype("DejaVuSans.ttf", 16)
    except OSError:
        return ImageFont.load_default()


def _pair(v2_path: Path, v3_path: Path, view_id: str, output: Path) -> Image.Image:
    left = Image.open(v2_path).convert("RGB")
    right = Image.open(v3_path).convert("RGB")
    if left.size != right.size:
        raise SystemExit(
            f"capture size mismatch for {view_id}: {left.size} vs {right.size}"
        )
    width, height = left.size
    canvas = Image.new(
        "RGB", (width * 2 + PAD * 3, height + LABEL_HEIGHT + PAD * 2), (18, 18, 18)
    )
    canvas.paste(left, (PAD, LABEL_HEIGHT + PAD))
    canvas.paste(right, (width + PAD * 2, LABEL_HEIGHT + PAD))
    draw = ImageDraw.Draw(canvas)
    font = _font()
    draw.text((PAD, PAD), f"{view_id}  |  v2 baseline", fill=(235, 235, 235), font=font)
    draw.text(
        (width + PAD * 2, PAD),
        f"{view_id}  |  v3 wall relief",
        fill=(255, 190, 120),
        font=font,
    )
    canvas.save(output)
    return canvas


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v2-dir", required=True, type=Path)
    parser.add_argument("--v3-dir", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--prefix", default="compare")
    arguments = parser.parse_args()
    arguments.out_dir.mkdir(parents=True, exist_ok=True)
    shared = sorted(
        path.stem
        for path in arguments.v2_dir.glob("*.png")
        if (arguments.v3_dir / path.name).is_file()
    )
    if not shared:
        raise SystemExit("no shared capture ids found")
    sheets: list[Image.Image] = []
    for view_id in shared:
        output = arguments.out_dir / f"{arguments.prefix}_{view_id}.png"
        sheets.append(
            _pair(
                arguments.v2_dir / f"{view_id}.png",
                arguments.v3_dir / f"{view_id}.png",
                view_id,
                output,
            )
        )
        print(output)
    cell_width, cell_height = sheets[0].size
    contact = Image.new(
        "RGB",
        (cell_width * 2 + PAD * 3, cell_height * len(sheets) + PAD * (len(sheets) + 1)),
        (18, 18, 18),
    )
    for index, sheet in enumerate(sheets):
        contact.paste(sheet, (PAD, PAD + index * (cell_height + PAD)))
    contact_path = arguments.out_dir / f"{arguments.prefix}_contact_sheet.png"
    contact.save(contact_path)
    print(contact_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
