#!/usr/bin/env python3
"""Reissue the #381 vertex-AO bake receipt for the #395 candidate.

The v3 loft mesh is byte-identical to ``slot-canyon-loft-v2``: same stations,
rings, strata displacement, triangulation, normals and vertex colours.  The
per-vertex bake therefore does not need to be recomputed.  Only the spec
receipt inside ``ao_bake.json`` changes, exactly as #385 reissued the #381 bake
against its own spec.  The ``vertices`` and ``stats`` payloads are copied
verbatim, so the mesh colour hash is unchanged.

``--check`` proves the committed bake is this deterministic reissue.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SOURCE_BAKE = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-v2/ao_bake.json"
)
CANDIDATE_ROOM = (
    ROOT
    / "godot_walk/source_library/sources/video-22909eb734e4d8e2/rooms"
    / "slot-canyon-loft-v3-unique"
)
SPEC_PATH = CANDIDATE_ROOM / "geometry_spec.json"
BAKE_PATH = CANDIDATE_ROOM / "ao_bake.json"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_bake() -> dict:
    source_bytes = SOURCE_BAKE.read_bytes()
    spec_bytes = SPEC_PATH.read_bytes()
    bake = json.loads(source_bytes.decode("utf-8"))
    bake["candidate"] = "slot-canyon-loft-v3-unique"
    bake["issue"] = 395
    bake["geometry_spec_sha256"] = sha256(spec_bytes)
    bake["reissued_from"] = {
        "path": str(SOURCE_BAKE.relative_to(ROOT)),
        "sha256": sha256(source_bytes),
        "reason": "the v3 mesh is byte-identical to slot-canyon-loft-v2; only the spec receipt changes",
    }
    return bake


def serialise(bake: dict) -> bytes:
    return (json.dumps(bake, indent=2, sort_keys=True) + "\n").encode("utf-8")


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args(arguments)
    data = serialise(build_bake())
    if options.check:
        if not BAKE_PATH.exists() or BAKE_PATH.read_bytes() != data:
            print("MISMATCH")
            return 1
        print(f"MATCH {sha256(data)[:16]}…")
        return 0
    BAKE_PATH.write_bytes(data)
    print(f"WROTE {sha256(data)[:16]}…")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
