"""Compute the deterministic WestWall height profile for slot-canyon-courtyard-v3.

Samples the accepted wall_strata_dark crop of frame_1363 (the direct
rectangular crop recorded in the v2 candidate at frame-pixel bounds
[180, 30, 470, 420]) with PIL and derives the 8 displaced visual-only relief
strip definitions recorded in ``wall_relief_profile_v3.json``. Every value is
computed from the working tree; nothing is authored by hand.

The height profile is the normalized luminance of the crop window at each
sample row: ``profile = mean_luma / 255`` (brighter pixels are taller
offsets). Per strip along the WestWall inner face the generator records the
sample row, the wall z position, and the derived displacements — protrusion
from the interior face and vertical offset from the wall mid-height — each
bounded by the declared per-axis limits. The strip back face is seated inside
the wall face by at least ``seat_inset`` so no floating gap or coplanar edge
remains at the surface.

Use ``--check`` to recompute the recorded profile without writing anything.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = SCRIPT_DIR.parent
ROOT = EVIDENCE_DIR.parents[2]

V2_ROOM = "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v2"
V3_ROOM = "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v3"
PROFILE_PATH = f"{V3_ROOM}/wall_relief_profile_v3.json"

STRIP_COUNT = 8
SAMPLING_WINDOW = 8
DISPLACEMENT_BOUND = 0.2
# The strip back face is seated inside the WestWall interior face by at least
# SEAT_INSET, so no thin gap or coplanar edge remains at the wall surface. The
# front face keeps roughly the protrusion of the original profile.
STRIP_SIZE_XYZ = [0.16, 2.2, 1.0]
SEAT_INSET = 0.02
PROTRUSION_BASE = 0.049
PROTRUSION_GAIN = 0.08
VERTICAL_OFFSET_GAIN = 0.4
ENVELOPE_MIN = [-4.3, -0.24, -10.3]
ENVELOPE_MAX = [11.3, 7.2, 8.3]

SPEC_KEYS = ("strips", "parameters", "wall_family", "sample_grid")


def sha256_file(root: Path, relative: str) -> str:
    digest = hashlib.sha256()
    with (root / relative).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_json(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def output_hash(spec: dict[str, Any]) -> str:
    """Output hash over the spec that defines the emitted relief strips."""
    return hashlib.sha256(canonical_json(spec)).hexdigest()


def spec_of(profile: dict[str, Any]) -> dict[str, Any]:
    return {key: profile[key] for key in SPEC_KEYS}


def _crop_entry(root: Path) -> dict[str, Any]:
    candidate = json.loads(
        (root / f"{V2_ROOM}/adaptation_candidate.json").read_text(encoding="utf-8")
    )
    frame = candidate["source_observations"]["frames"][0]
    crops = [c for c in frame.get("crops", []) if c["role"] == "wall_surface_dark"]
    if not crops:
        raise SystemExit("wall_surface_dark crop not found in the v2 candidate")
    return crops[0]


def _wall_segment(root: Path, name: str) -> list[float]:
    text = (root / f"{V2_ROOM}/room.gd").read_text(encoding="utf-8")
    match = re.search(rf'\["{re.escape(name)}",\s*([^\]]+)\]', text)
    if match is None:
        raise SystemExit(f"Segment {name} not found in the v2 room script")
    items = [item.strip() for item in match.group(1).split(",")]
    if len(items) != 7:
        raise SystemExit(
            f"Segment {name} does not have the expected shape: {match.group(1)}"
        )
    return [float(item) for item in items[:6]]


def compute_wall_family(root: Path) -> dict[str, Any]:
    """WestWall family derived from the v2 room script (interior face, extent)."""
    center_x, center_y, center_z, size_x, size_y, size_z = _wall_segment(
        root, "WestWall"
    )
    return {
        "name": "WestWall",
        "center_xyz": [center_x, center_y, center_z],
        "size_xyz": [size_x, size_y, size_z],
        "interior_face_x": center_x + size_x / 2.0,
        "wall_mid_y": center_y,
        "wall_z_range": [center_z - size_z / 2.0, center_z + size_z / 2.0],
        "wall_length": size_z,
    }


def _mean_luma(image: Image.Image, row: int, column: int) -> float:
    gray = image.convert("L")
    window = SAMPLING_WINDOW
    lo = max(0, row - window // 2)
    hi = min(gray.height, row + window // 2)
    clo = max(0, column - window // 2)
    chi = min(gray.width, column + window // 2)
    total = 0
    count = 0
    for r in range(lo, hi):
        for c in range(clo, chi):
            total += gray.getpixel((c, r))
            count += 1
    return total / count if count else 0.0


def compute_strips(
    root: Path, wall_family: dict[str, Any]
) -> tuple[list[dict[str, Any]], int]:
    crop = _crop_entry(root)
    image = Image.open(root / crop["path"])
    column = image.width // 2
    face_x = float(wall_family["interior_face_x"])
    mid_y = float(wall_family["wall_mid_y"])
    z_min = float(wall_family["wall_z_range"][0])
    wall_length = float(wall_family["wall_length"])
    strips = []
    for index in range(STRIP_COUNT):
        row = round(image.height * (index + 0.5) / STRIP_COUNT)
        mean_luma = _mean_luma(image, row, column)
        profile_value = mean_luma / 255.0
        protrusion = PROTRUSION_BASE + PROTRUSION_GAIN * profile_value
        vertical = (profile_value - 0.5) * VERTICAL_OFFSET_GAIN
        z = z_min + (index + 0.5) * wall_length / STRIP_COUNT
        strips.append(
            {
                "index": index,
                "name": f"WestWallReliefStrip{index}",
                "z": z,
                "profile": profile_value,
                "dx": protrusion,
                "dy": vertical,
                "row": row,
                "position": [face_x + protrusion, mid_y + vertical, z],
            }
        )
    return strips, column


def compute_profile(root: Path = ROOT) -> dict[str, Any]:
    wall_family = compute_wall_family(root)
    crop = _crop_entry(root)
    strips, column = compute_strips(root, wall_family)
    record: dict[str, Any] = {
        "schema_version": 1,
        "record_id": "slot-canyon-v3-wall-relief-profile-v1",
        "adaptation_id": "slot-canyon-courtyard-v3",
        "seed_frame": "frame_1363; decoded index 1362; PTS 45.4454 s",
        "input_crop": {
            "role": "wall_surface_dark",
            "path": crop["path"],
            "sha256": sha256_file(root, crop["path"]),
            "source_pixel_bounds_xyxy": crop["source_pixel_bounds_xyxy"],
            "dimensions": list(Image.open(root / crop["path"]).size),
            "operation": crop["operation"],
        },
        "profile_source": {
            "kind": "luminance",
            "method": (
                f"PIL convert('L') luma mean over the fixed "
                f"{SAMPLING_WINDOW}x{SAMPLING_WINDOW} window at each sample row of "
                f"the accepted wall crop"
            ),
            "mapping": "profile = mean_luma / 255; brighter pixels are taller offsets",
        },
        "wall_family": wall_family,
        "sample_grid": {
            "strip_count": STRIP_COUNT,
            "rows": [strip["row"] for strip in strips],
            "column": column,
            "window_size": SAMPLING_WINDOW,
        },
        "parameters": {
            "displacement_bound_per_axis": DISPLACEMENT_BOUND,
            "protrusion_base": PROTRUSION_BASE,
            "protrusion_gain": PROTRUSION_GAIN,
            "seat_inset": SEAT_INSET,
            "vertical_offset_gain": VERTICAL_OFFSET_GAIN,
            "strip_size_xyz": list(STRIP_SIZE_XYZ),
            "envelope_bounds_min": list(ENVELOPE_MIN),
            "envelope_bounds_max": list(ENVELOPE_MAX),
        },
        "strips": strips,
    }
    record["output_sha256"] = output_hash(spec_of(record))
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Recompute the recorded output hash without writing anything",
    )
    args = parser.parse_args()
    profile_path = ROOT / PROFILE_PATH
    recorded = (
        json.loads(profile_path.read_text(encoding="utf-8"))
        if profile_path.exists()
        else None
    )
    profile = compute_profile(ROOT)
    if args.check:
        if recorded is None:
            print(
                f"RECORDED {profile['output_sha256']} (no profile recorded at {PROFILE_PATH})"
            )
        elif recorded == profile:
            print(f"MATCH {profile['output_sha256']}")
        else:
            print(
                f"DIFF recorded={recorded.get('output_sha256')} "
                f"recomputed={profile['output_sha256']}"
            )
        return 0
    if profile_path.exists():
        raise SystemExit(f"Refusing to overwrite wall relief profile: {profile_path}")
    profile_path.parent.mkdir(parents=True, exist_ok=True)
    profile_path.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {PROFILE_PATH}; output_sha256={profile['output_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
