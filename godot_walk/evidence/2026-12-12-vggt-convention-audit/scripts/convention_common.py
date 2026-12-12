#!/usr/bin/env python3
"""Shared paths for the #405 VGGT extrinsic-convention audit.

The helper under audit is ``godot_walk/scripts/vggt_scene_geometry.py``.  Its
default convention is the original (#376-#385) treatment of the OpenCV
world-to-camera pose as camera-to-world; ``opencv_world_to_camera`` is the
documented fix.  Nothing here edits a library room, catalog entry or frozen
file: every output lands under this evidence directory or the runtime
directory.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SCRIPTS = ROOT / "godot_walk/scripts"
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-12-vggt-convention-audit"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime")
MEASUREMENT = EVIDENCE / "measurement"
RECEIPTS = EVIDENCE / "provenance"
ROOMS = EVIDENCE / "rooms"

if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

#: One VGGT export per (source, sampling).  These are the exports whose
#: measurement receipts fed the committed lofts.
SOURCES: dict[str, dict[str, Path]] = {
    "canyon": {
        "A": RUNTIME / "vggt-measure-openworld/samples/A/export",
        "B": RUNTIME / "vggt-measure-openworld/samples/B/export",
    },
    "hall": {
        "A": RUNTIME / "measured-loft-generalize/samples/A/export",
        "B": RUNTIME / "measured-loft-generalize/samples/B/export",
    },
    "cathedral": {
        "A": RUNTIME / "matched-source-fusion/derived/samples/A/export",
        "B": RUNTIME / "matched-source-fusion/derived/samples/B/export",
    },
}

#: The committed measurement receipts each source's lofts were built from.
COMMITTED_MEASUREMENT = {
    "canyon": ROOT
    / "godot_walk/evidence/2026-12-09-vggt-measure-openworld/measurement",
    "hall": ROOT
    / "godot_walk/evidence/2026-12-09-measured-loft-generalize/measurement",
    "cathedral": RUNTIME / "matched-source-fusion/derived/measurement",
}


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, payload: object) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require_export(source: str, sample: str) -> Path:
    export = SOURCES[source][sample]
    for name in ("vggt_geometry.npz", "vggt_dense.npz", "export_meta.json"):
        if not (export / name).is_file():
            raise SystemExit(f"missing VGGT export file: {export / name}")
    return export


def relative(path: Path) -> str:
    """Repository-relative path when possible, otherwise the absolute path."""
    path = Path(path).resolve()
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)
