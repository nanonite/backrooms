#!/usr/bin/env python3
"""Write the #402 planar-fusion specs from the library hall's own geometry.

The candidate room is a derivative, so both specs are copies of the committed
``industrial-hall-loft-v1/geometry_spec.json`` with geometry untouched:

``geometry_spec_unique.json`` adds ``loft.uv.uv_layout = unique_two_sided`` and
``geometry_spec_swatch.json`` keeps the library ``swatch`` layout (the default
when ``uv_layout`` is absent).  The two specs differ only in that one key and
its documentation, which is the G4 control: the same stations, strata and
profile must build byte-identical geometry.

Run:
    python3 generate_planar_specs.py
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-11-planar-fusion"
ROOM = EVIDENCE / "rooms/industrial-hall-unique"
LIBRARY_SPEC = (
    ROOT
    / "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms"
    / "industrial-hall-loft-v1/geometry_spec.json"
)
UNIQUE_SPEC = ROOM / "geometry_spec_unique.json"
SWATCH_SPEC = ROOM / "geometry_spec_swatch.json"

UNIQUE_NOTE = (
    "left wall in u [0.0, 0.5], right wall in u [0.5, 1.0] of one side-split "
    "wall atlas; u follows the path arc, v follows each wall side's accumulated "
    "section arc from the floor edge so vertical texel density stays uniform "
    "after the strata displacement; floor and ceiling keep their own full-width "
    "sheets. UVs only: geometry is unchanged from industrial-hall-loft-v1."
)


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text())


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main() -> int:
    library = read_json(LIBRARY_SPEC)
    unique = copy.deepcopy(library)
    unique["candidate_id"] = "industrial-hall-unique-v1"
    unique["derived_from"]["library_room"] = (
        "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/"
        "industrial-hall-loft-v1"
    )
    unique["derived_from"]["library_spec_path"] = str(LIBRARY_SPEC.relative_to(ROOT))
    unique["derived_from"]["library_spec_sha256"] = sha256_file(LIBRARY_SPEC)
    unique["loft"]["uv"]["uv_layout"] = "unique_two_sided"
    unique["loft"]["uv"]["unique_layout"] = UNIQUE_NOTE
    unique["loft"]["uv"]["unique_reference_sheet_px"] = [4608, 512]

    swatch = copy.deepcopy(library)
    swatch["candidate_id"] = "industrial-hall-swatch-control-v1"
    swatch["derived_from"]["library_room"] = (
        "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/"
        "industrial-hall-loft-v1"
    )
    swatch["derived_from"]["library_spec_path"] = str(LIBRARY_SPEC.relative_to(ROOT))
    swatch["derived_from"]["library_spec_sha256"] = sha256_file(LIBRARY_SPEC)
    swatch["loft"]["uv"]["uv_layout"] = "swatch"
    swatch["loft"]["uv"]["unique_layout"] = "control arm: the #383 swatch layout"

    write_json(UNIQUE_SPEC, unique)
    write_json(SWATCH_SPEC, swatch)
    print(
        "PLANAR_SPECS_OK "
        f"unique={UNIQUE_SPEC.relative_to(ROOT)} "
        f"swatch={SWATCH_SPEC.relative_to(ROOT)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
