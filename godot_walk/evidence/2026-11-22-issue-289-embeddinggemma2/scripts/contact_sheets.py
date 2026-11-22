#!/usr/bin/env python3
"""Build contact sheets and an intake report so every embedded image is seen/checked."""

from __future__ import annotations

import json

from PIL import Image, ImageDraw
from spike_common import EVIDENCE_DIR, REPO_ROOT, save_json

CELL = (320, 180)
LABEL_HEIGHT = 26


def load_manifest() -> dict:
    return json.loads((EVIDENCE_DIR / "manifest.json").read_text(encoding="utf-8"))


def intake_row(capture: dict) -> dict:
    with Image.open(REPO_ROOT / capture["path"]) as image:
        rgb = image.convert("RGB")
        small = rgb.resize((64, 64))
        pixels = list(small.getdata())
    mean = [round(sum(channel) / len(pixels), 3) for channel in zip(*pixels)]
    variance = sum(
        (value - sum(channel) / len(pixels)) ** 2
        for channel in zip(*pixels)
        for value in channel
    )
    return {
        "path": capture["path"],
        "width": capture["width"],
        "height": capture["height"],
        "mean_rgb": mean,
        "std_rgb": round((variance / (len(pixels) * 3)) ** 0.5, 3),
        "blank": max(mean) < 3 or (variance / (len(pixels) * 3)) ** 0.5 < 1.0,
    }


def build_sheet(entries: list[tuple[str, str]], path) -> None:
    columns = 5
    rows = (len(entries) + columns - 1) // columns
    width = columns * CELL[0]
    height = rows * (CELL[1] + LABEL_HEIGHT)
    sheet = Image.new("RGB", (width, height), (24, 24, 24))
    draw = ImageDraw.Draw(sheet)
    for index, (label, image_path) in enumerate(entries):
        column, row = index % columns, index // columns
        with Image.open(REPO_ROOT / image_path) as image:
            thumb = image.convert("RGB")
            thumb.thumbnail(CELL)
            x = column * CELL[0] + (CELL[0] - thumb.width) // 2
            y = row * (CELL[1] + LABEL_HEIGHT) + (CELL[1] - thumb.height) // 2
            sheet.paste(thumb, (x, y))
        draw.text(
            (column * CELL[0] + 3, row * (CELL[1] + LABEL_HEIGHT) + CELL[1] + 5),
            label[:52],
            fill=(235, 235, 235),
        )
    sheet.save(path)


def main() -> None:
    manifest = load_manifest()
    intake = []
    accepted, pending, designated = [], [], []
    for module in manifest["modules"]:
        for capture in module["captures"]:
            intake.append(intake_row(capture))
            entry = (
                f"{module['room']}/{capture['path'].split('/')[-1]}",
                capture["path"],
            )
            if module["label"] == "pending_review":
                pending.append(entry)
            elif module["label"] == "task_designated_accepted":
                designated.append(entry)
            else:
                accepted.append(entry)
    build_sheet(accepted, EVIDENCE_DIR / "captures" / "contact_sheet_accepted.png")
    build_sheet(
        designated, EVIDENCE_DIR / "captures" / "contact_sheet_task_designated.png"
    )
    build_sheet(pending, EVIDENCE_DIR / "captures" / "contact_sheet_pending.png")
    canyon = {}
    for module in manifest["modules"]:
        if module["room"].startswith("slot-canyon-courtyard"):
            canyon[module["room"]] = {
                capture["path"].split("/")[-1]: capture["path"]
                for capture in module["captures"]
            }
    drift_entries = []
    for pose in sorted(
        set(canyon["slot-canyon-courtyard-v1"])
        & set(canyon["slot-canyon-courtyard-v2"])
    ):
        for room in (
            "slot-canyon-courtyard-v1",
            "slot-canyon-courtyard-v2",
            "slot-canyon-courtyard-v3",
        ):
            if pose in canyon.get(room, {}):
                drift_entries.append((f"{room}/{pose}", canyon[room][pose]))
    build_sheet(
        drift_entries, EVIDENCE_DIR / "captures" / "contact_sheet_canyon_drift.png"
    )
    save_json(
        EVIDENCE_DIR / "results" / "image_intake.json",
        {
            "schema_version": 1,
            "images": intake,
            "blank_images": [row["path"] for row in intake if row["blank"]],
            "capture_sheets": [
                "captures/contact_sheet_accepted.png",
                "captures/contact_sheet_task_designated.png",
                "captures/contact_sheet_pending.png",
                "captures/contact_sheet_canyon_drift.png",
            ],
        },
    )
    print(
        json.dumps(
            {
                "images": len(intake),
                "blank": sum(row["blank"] for row in intake),
                "accepted": len(accepted),
                "pending": len(pending),
                "drift": len(drift_entries),
            }
        )
    )


if __name__ == "__main__":
    main()
