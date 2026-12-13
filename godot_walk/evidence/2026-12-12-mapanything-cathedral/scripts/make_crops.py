#!/usr/bin/env python3
"""#404: two 320 x 180 review crops (Committing full frames is not allowed)."""

from __future__ import annotations

import cv2
import ma_common
import numpy as np

FRAME = "frame_17_idx1139.png"


def depth_crop() -> None:
    with np.load(ma_common.POINT_MAPS, allow_pickle=False) as bundle:
        names = [str(value) for value in bundle["frame_names"]]
        index = names.index("frame_10_idx1084.png")
        depth = bundle["depth_z"][index][..., 0].astype(np.float32)
        mask = bundle["mask"][index]
    depth = np.where(mask, depth, np.nan)
    low, high = np.nanpercentile(depth, 5), np.nanpercentile(depth, 95)
    normalized = np.clip((depth - low) / max(high - low, 1e-6), 0.0, 1.0)
    image = cv2.applyColorMap(
        np.nan_to_num(normalized * 255.0, nan=0.0).astype(np.uint8), cv2.COLORMAP_TURBO
    )
    ma_common.review_crop(image, ma_common.CROPS / "depth_frame10.jpg")


def main() -> int:
    raw = cv2.imread(str(ma_common.FRAMES_DIR / FRAME), cv2.IMREAD_COLOR)
    if raw is None:
        raise RuntimeError(f"missing frame {FRAME}")
    ma_common.review_crop(raw, ma_common.CROPS / "frame17.jpg")
    depth_crop()
    print("CROPS_WRITTEN")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
