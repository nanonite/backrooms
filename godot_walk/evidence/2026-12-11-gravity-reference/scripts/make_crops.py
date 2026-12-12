#!/usr/bin/env python3
"""#401: write the small review crops committed with the evidence.

Only 320 x 180 JPEG crops are written to the repository.  The full frames and
the COLMAP models stay in the runtime directory.
"""

from __future__ import annotations

import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gravity_common as common

CROP_SIZE = (320, 180)
CATHEDRAL_FRAME = Path(
    "/mnt/sharedOs/backrooms-track-a-runtime/matched-source-fusion/derived/"
    "samples/A/chrono/frame_00_idx1005.png"
)
BEELERTZ_FRAME = common.BEELERTZ_FRAMES / "frame_000.png"


def crop(source: Path, destination: Path) -> None:
    image = cv2.imread(str(source))
    if image is None:
        raise FileNotFoundError(source)
    resized = cv2.resize(image, CROP_SIZE, interpolation=cv2.INTER_AREA)
    common.CROPS.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(destination), resized, [cv2.IMWRITE_JPEG_QUALITY, 85]):
        raise RuntimeError(f"could not write {destination}")


def main() -> int:
    crop(CATHEDRAL_FRAME, common.CROPS / "cathedral_frame0.jpg")
    crop(BEELERTZ_FRAME, common.CROPS / "beelitz84_frame0.jpg")
    print("CROPS cathedral_frame0.jpg beelitz84_frame0.jpg")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
