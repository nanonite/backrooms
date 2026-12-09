#!/usr/bin/env python3
"""Write the #383 hash ledger for the candidate, the evidence and frozen files."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CANDIDATE = (
    ROOT
    / "godot_walk/source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1"
)
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-09-measured-loft-generalize"
LEDGER = EVIDENCE / "provenance/pinned_hashes.json"
FROZEN = (
    "godot_walk/room_catalog/catalog.json",
    "godot_walk/scripts/player.gd",
    "godot_walk/project.godot",
    "godot_walk/room_catalog/MATERIAL_LANGUAGE.md",
    "godot_walk/scenes/player.tscn",
)


def parse(arguments: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    return parser.parse_args(arguments)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def collect(paths: list[Path]) -> dict[str, str]:
    records: dict[str, str] = {}
    for path in sorted(paths):
        if path.is_file():
            records[str(path.relative_to(ROOT))] = sha256(path)
    return records


def build() -> dict:
    candidate_files = [
        path
        for path in CANDIDATE.rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and path.suffix not in {".import"}
    ]
    evidence_files = [
        path
        for path in EVIDENCE.rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and path != LEDGER
        # evidence captures are local-only under the repository ignore rule
        and "captures" not in path.relative_to(EVIDENCE).parts
    ]
    frozen = [ROOT / relative for relative in FROZEN]
    return {
        "schema_version": 1,
        "task": "#383",
        "candidate": collect(candidate_files),
        "evidence": collect(evidence_files),
        "frozen": collect(frozen),
    }


def main() -> int:
    arguments = parse()
    ledger = build()
    payload = (json.dumps(ledger, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if arguments.check:
        if not LEDGER.is_file() or LEDGER.read_bytes() != payload:
            print("MISMATCH pinned_hashes.json")
            return 1
        print(f"MATCH {hashlib.sha256(payload).hexdigest()}")
        return 0
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_bytes(payload)
    print(
        f"Wrote {LEDGER.relative_to(ROOT)}: "
        f"{len(ledger['candidate'])} candidate, {len(ledger['evidence'])} evidence, "
        f"{len(ledger['frozen'])} frozen files; "
        f"sha256={hashlib.sha256(payload).hexdigest()}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
