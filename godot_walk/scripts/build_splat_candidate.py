"""Assemble a splat-route room candidate record (#352).

The Hunyuan route stops at a candidate folder carrying a provenance list, a
candidate identity and a pending operator decision. This does the same for a
carried splat route, from the receipts the carry run already wrote. It
deliberately does **not** write `catalog.json`, a library room, or the
`layout_eligible` flag: catalogue admission is an operator decision and is out of
scope for every #349 child.

The record is a splat-specific schema. It does not impersonate the frozen
`godot_video_room_completion` v3 candidate schema, whose required fields
(texture crops, design rounds, standalone mechanics receipt) a splat route does
not have.

Usage::

    python3 godot_walk/scripts/build_splat_candidate.py \
        --verification godot_walk/evidence/2026-12-06-splat-godot/godot_verification.json \
        --evidence-dir godot_walk/evidence/2026-12-06-splat-godot
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "splat_route_candidate_v1"

STAGE_ROLES = {
    "alignment_manifest.json": "alignment contract (#83 schema v2)",
    "alignment.log": "alignment stage log (present when the route stopped there)",
    "collision_benchmark.json": "collision acceptance report (#84)",
    "traversal_manifest.json": "traversal plan (#85)",
    "scene_manifest.json": "staged scene provenance",
    "godot_load.json": "headless load and alignment receipt",
    "traversal_run.log": "traversal battery log",
    "renders/capture_manifest.json": "render capture receipt",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def provenance(route_dir: Path) -> list[dict[str, str]]:
    """List every evidence artifact that backs this candidate, with its hash."""
    entries: list[dict[str, str]] = []
    for relative, role in STAGE_ROLES.items():
        path = route_dir / relative
        if not path.is_file():
            continue
        entries.append(
            {
                "role": role,
                "path": str(path.relative_to(REPO_ROOT)),
                "sha256": sha256_file(path),
            }
        )
    captures = route_dir / "renders"
    if captures.is_dir():
        for png in sorted(captures.glob("*.png")):
            entries.append(
                {
                    "role": "render capture",
                    "path": str(png.relative_to(REPO_ROOT)),
                    "sha256": sha256_file(png),
                }
            )
    return entries


def candidate_identity(entries: list[dict[str, str]]) -> str:
    """Hash the (path, sha256) list so a decision binds exact bytes.

    Sorted by path, so two runs that gathered the same artifacts bind the same
    identity regardless of collection order.
    """
    canonical = json.dumps(
        sorted(
            ([entry["path"], entry["sha256"]] for entry in entries),
            key=lambda pair: pair[0],
        ),
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def build(route: dict[str, Any], route_dir: Path) -> dict[str, Any]:
    entries = provenance(route_dir)
    stages = [
        {
            "stage_id": step["stage"],
            "status": step["status"],
            "detail": step.get("detail", ""),
            "log": step.get("log", ""),
        }
        for step in route.get("steps", [])
    ]
    mechanical = (
        "passed"
        if route.get("loads")
        and route.get("collision_passed")
        and route.get("traversal_passed")
        else "failed"
    )
    return {
        "schema": SCHEMA,
        "issue": "352",
        "candidate_id": route["scene"],
        "candidate_identity": candidate_identity(entries),
        "source_id": route.get("source_id"),
        "clip": route.get("clip"),
        "route": route.get("route"),
        "run_id": route.get("run_id"),
        "source_sha256": route.get("source_sha256", ""),
        "catalog_admission": "candidate_not_admitted",
        "catalog_entry_written": False,
        "layout_eligible_changed": False,
        "registration_accepted": False,
        "scale_calibrated": False,
        "scene_ply_sha256": route.get("scene_ply_sha256", ""),
        "gaussian_count": route.get("gaussian_count"),
        "validation": {
            "mechanical_status": mechanical,
            "loads": bool(route.get("loads")),
            "collision_passed": bool(route.get("collision_passed")),
            "traversal_passed": bool(route.get("traversal_passed")),
            "stages": stages,
        },
        "operator_decision": {
            "status": "pending",
            "scope": (
                "Headless load, collision acceptance, traversal and render captures are "
                "recorded. Walking the scene and any catalogue admission are operator steps."
            ),
            "decision_record_path": None,
            "candidate_fingerprint": None,
        },
        "source_provenance": entries,
    }


def write_candidates(verification_path: Path, evidence_dir: Path) -> list[Path]:
    evidence_dir = evidence_dir.resolve()
    payload = json.loads(verification_path.resolve().read_text())
    written: list[Path] = []
    for route in payload.get("routes", []):
        route_dir = evidence_dir / "routes" / route["scene"]
        record = build(route, route_dir)
        out_dir = evidence_dir / "candidates" / route["scene"]
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / "route_candidate.json"
        out.write_text(json.dumps(record, indent=2) + "\n")
        written.append(out)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--verification", type=Path, required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    for path in write_candidates(args.verification, args.evidence_dir):
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
