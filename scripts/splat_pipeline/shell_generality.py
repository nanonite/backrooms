#!/usr/bin/env python3
"""Summarise the authored shell on every route the reconstruction can measure.

#358 proved the shell on one route (the FreeView cross-corridor plan).  This
module reads the carry receipts for a set of routes and reports, per route, what
the footprint was derived from, which of the ten Python checks and the Godot gate
passed, what the traversal plan contains, and where authoring was never reached.

It also reports the circularity that the walkway score carries by construction:
``shell_author`` builds a fixed-width band along the same camera path that
``walkway_covers_camera_path`` later scores.  A station on that band can pass the
walkway check because the author put it there, not because the splat shows floor
under it.  The per-station evidence recorded by ``shell_author`` (whether the
station is inside the observed column bounds and whether the splat shows floor
there) makes that measurable rather than a footnote.

Usage::

    python3 scripts/splat_pipeline/shell_generality.py summary \
        --verification evidence/godot_verification_352.json \
        --verification evidence/godot_verification_355.json \
        --out evidence/shell_generality.json

The command is read-only: it opens the route receipts, derives the summary and
writes one JSON file.  It never edits a frozen file and never admits a room.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCHEMA = "shell_generality_v1"
ISSUE = "368"

STAGE_ORDER = (
    "alignment",
    "collision",
    "traversal_plan",
    "staging",
    "godot_import",
    "godot_load",
    "traversal_battery",
    "render_capture",
)
REACHED_STATUSES = frozenset({"ok", "checks_failed", "failed"})
PYTHON_CHECKS = 10
PYTHON_CHECKS_NAMES = (
    "stages_applied",
    "room_not_filled",
    "floor_supported",
    "walkway_covers_camera_path",
    "walls_block",
    "openings_preserved",
    "capsule_clearance",
    "mesh_watertight",
    "mesh_normals_face_walkable",
    "within_budget",
)


def read_json(path: Path) -> dict[str, Any] | None:
    """Return a JSON object, or ``None`` when the file is absent."""
    if not path.is_file():
        return None
    return json.loads(path.read_text())


def step_of(entry: dict[str, Any], name: str) -> dict[str, Any]:
    """Return one stage result, or an empty record when it did not run."""
    for step in entry.get("steps", []):
        if step.get("stage") == name:
            return step
    return {}


def reached_stage(entry: dict[str, Any]) -> str | None:
    """Return the furthest stage that ran, including one that failed checks."""
    furthest = -1
    for step in entry.get("steps", []):
        if step.get("status") not in REACHED_STATUSES:
            continue
        stage = step.get("stage")
        if stage in STAGE_ORDER:
            furthest = max(furthest, STAGE_ORDER.index(stage))
    return STAGE_ORDER[furthest] if furthest >= 0 else None


def check_map(report: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Index the benchmark's verdict checks by name."""
    verdict = (report or {}).get("verdict") or {}
    return {
        check.get("name"): check
        for check in verdict.get("checks", [])
        if check.get("name")
    }


def authoring_of(
    entry: dict[str, Any], report: dict[str, Any] | None
) -> dict[str, Any]:
    """Describe the footprint derivation and whether authoring was reached."""
    alignment = step_of(entry, "alignment")
    collision = step_of(entry, "collision")
    if alignment.get("status") != "ok":
        return {
            "attempted": False,
            "succeeded": False,
            "reached_stage": "alignment",
            "reason": alignment.get("detail") or "alignment refused the capture",
            "note": "the shell author was not reached: there is no calibrated contract to author against",
        }
    evidence = ((report or {}).get("shell_authoring") or {}).get("details")
    if not evidence:
        return {
            "attempted": True,
            "succeeded": False,
            "reached_stage": "collision",
            "reason": collision.get("detail") or "the shell author refused the evidence",
            "note": "authoring ran but produced no spec",
        }
    coverage = evidence.get("station_coverage", [])
    footprint_cells = int(evidence.get("footprint_cells", 0))
    band_added = int(evidence.get("route_band_columns_added", 0))
    outside = int(evidence.get("stations_outside_observed_bounds", 0))
    band_only = int(evidence.get("stations_covered_by_route_band_only", 0))
    no_floor = int(evidence.get("stations_without_floor_evidence", 0))
    spec = ((report or {}).get("shell") or {}).get("spec") or {}
    return {
        "attempted": True,
        "succeeded": True,
        "reached_stage": "collision",
        "footprint_cells": footprint_cells,
        "footprint_area_m2": evidence.get("footprint_area_m2"),
        "footprint_rectangles": len(spec.get("footprint", [])),
        "floor_surface_m": (spec.get("floor") or {}).get("surface_m"),
        "ceiling_surface_m": (spec.get("ceiling") or {}).get("surface_m"),
        "splat_open_columns": evidence.get("splat_open_columns"),
        "route_band_columns_added": band_added,
        "route_band_share": round(band_added / footprint_cells, 4)
        if footprint_cells
        else None,
        "hole_fill_cells": evidence.get("hole_fill_cells"),
        "snap_cells_added": evidence.get("snap_cells_added"),
        "obstructed_columns_kept_solid": evidence.get(
            "obstructed_columns_kept_solid"
        ),
        "cells_dropped_as_islands": evidence.get("cells_dropped_as_islands"),
        "stations": len(coverage),
        "stations_without_floor_evidence": no_floor,
        "stations_outside_observed_bounds": outside,
        "stations_covered_by_route_band_only": band_only,
        "stations_blocked": sum(
            1 for station in coverage if station.get("state") == "blocked"
        ),
        "derivation_note": _derivation_note(
            footprint_cells, band_added, len(coverage), outside, band_only
        ),
    }


def _derivation_note(
    footprint_cells: int,
    band_added: int,
    stations: int,
    outside: int,
    band_only: int,
) -> str:
    if outside:
        return (
            "the camera path, not the splat, decides the footprint: %d of %d stations lie "
            "outside the measured column grid and the band added %d of %d plan cells"
            % (outside, stations, band_added, footprint_cells)
        )
    if band_only:
        return (
            "%d of %d stations have no splat floor evidence and are covered only by the "
            "camera band, which added %d of %d plan cells"
            % (band_only, stations, band_added, footprint_cells)
        )
    return (
        "every station sits on observed splat floor; the band added %d of %d plan cells"
        % (band_added, footprint_cells)
    )


def circularity_of(authoring: dict[str, Any]) -> dict[str, Any]:
    """State how much of the walkway score is the author scoring its own input."""
    if not authoring.get("succeeded"):
        return {
            "applicable": False,
            "rating": "not-authored",
            "note": "no footprint was derived, so the walkway score was not produced",
        }
    outside = int(authoring.get("stations_outside_observed_bounds", 0))
    band_only = int(authoring.get("stations_covered_by_route_band_only", 0))
    no_floor = int(authoring.get("stations_without_floor_evidence", 0))
    stations = int(authoring.get("stations", 0))
    share = authoring.get("route_band_share")
    if (share is not None and share >= 0.4) or (stations and outside * 2 >= stations):
        rating = "dominant"
    elif outside or band_only:
        rating = "partial"
    else:
        rating = "minor"
    return {
        "applicable": True,
        "rating": rating,
        "route_band_built_from_scored_path": True,
        "route_band_share": share,
        "stations_without_floor_evidence": no_floor,
        "stations_covered_by_route_band_only": band_only,
        "stations_outside_observed_bounds": outside,
        "note": (
            "walkway_covers_camera_path scores the camera path that shell_author used to "
            "build the footprint band; this route's score is not independent evidence that "
            "the splat shows a floor there"
        ),
    }


def traversal_of(manifest: dict[str, Any] | None) -> dict[str, Any]:
    """Return the plan's size, reachability and opening status."""
    if manifest is None:
        return {"planned": False}
    columns = manifest.get("columns") or {}
    return {
        "planned": True,
        "tested_cells": columns.get("tested_cells"),
        "open_at_test_cells": columns.get("open_at_test_cells"),
        "walkable_cells": columns.get("walkable_cells"),
        "reachable_from_spawn_cells": columns.get("reachable_from_spawn_cells"),
        "waypoints": len(manifest.get("waypoints", [])),
        "probes": [probe.get("name") for probe in manifest.get("probes", [])],
        "opening_cells": len(manifest.get("opening_cells", [])),
        "opening_note": manifest.get("opening_note", ""),
        "low_clearance_m": manifest.get("low_clearance_m"),
    }


def godot_of(receipt: dict[str, Any] | None) -> dict[str, Any]:
    """Return the headless load gate and the spawn floor detail."""
    if receipt is None:
        return {"ran": False}
    checks = receipt.get("checks", [])
    by_name = {check.get("check"): check for check in checks}
    return {
        "ran": True,
        "passed": bool(receipt.get("passed")),
        "checks_passed": sum(1 for check in checks if check.get("passed")),
        "checks_total": len(checks),
        "failed_checks": [check.get("check") for check in checks if not check.get("passed")],
        "collision_transform": (by_name.get("collision_transform_matches_manifest") or {}).get(
            "detail", ""
        ),
        "spawn_floor_body": (by_name.get("spawn_floor_body") or {}).get("detail", ""),
        "spawn_floor_hit": (by_name.get("spawn_floor_hit") or {}).get("detail", ""),
        "spawn_floor_delta": (by_name.get("spawn_floor_matches_contract") or {}).get(
            "detail", ""
        ),
    }


def route_summary(entry: dict[str, Any], route_dir: Path) -> dict[str, Any]:
    """Summarise one carried route from its receipts."""
    report = read_json(route_dir / "collision_benchmark.json")
    checks = check_map(report)
    authoring = authoring_of(entry, report)
    manifest = read_json(route_dir / "traversal_manifest.json")
    godot = godot_of(read_json(route_dir / "godot_load.json"))
    walkway = checks.get("walkway_covers_camera_path") or {}
    floor = checks.get("floor_supported") or {}
    room = checks.get("room_not_filled") or {}
    verdict = (report or {}).get("verdict") or {}
    return {
        "scene": entry.get("scene", route_dir.name),
        "clip": entry.get("clip"),
        "route": entry.get("route"),
        "source_id": entry.get("source_id"),
        "outcome": entry.get("outcome"),
        "reached_stage": reached_stage(entry),
        "authoring": authoring,
        "circularity": circularity_of(authoring),
        "checks": {
            "count": len(checks),
            "passed": sum(1 for check in checks.values() if check.get("passed")),
            "failed": [
                name for name, check in checks.items() if not check.get("passed")
            ],
            "verdict": verdict.get("passed"),
            "walkway": walkway.get("metrics") or {},
            "floor_support": floor.get("metrics") or {},
            "room_not_filled": room.get("metrics") or {},
        },
        "traversal": traversal_of(manifest),
        "godot": godot,
    }


def build_summary(verifications: list[Path]) -> dict[str, Any]:
    """Read every verification file and combine their routes in file order."""
    routes = []
    seen = set()
    for verification in verifications:
        payload = read_json(verification)
        if payload is None:
            raise FileNotFoundError("no verification receipt at %s" % verification)
        evidence_dir = verification.resolve().parent
        for entry in payload.get("routes", []):
            scene = entry.get("scene")
            if not scene or scene in seen:
                continue
            seen.add(scene)
            routes.append(route_summary(entry, evidence_dir / "routes" / scene))
    measurable = [route for route in routes if route["authoring"]["succeeded"]]
    return {
        "schema": SCHEMA,
        "issue": ISSUE,
        "routes": routes,
        "counts": {
            "routes": len(routes),
            "authoring_reached": sum(
                1 for route in routes if route["authoring"]["attempted"]
            ),
            "authoring_succeeded": len(measurable),
            "python_checks": PYTHON_CHECKS,
            "authoring_failures": [
                route["scene"]
                for route in routes
                if not route["authoring"]["succeeded"]
            ],
        },
        "framework": {
            "walkway_check": (
                "walkway_covers_camera_path is scored at the 20 camera stations; the footprint "
                "band is built from those same stations, so a pass means the shell reaches the "
                "path, not that the splat shows floor there"
            ),
            "ten_python_checks": list(PYTHON_CHECKS_NAMES),
            "godot_gate": (
                "verify_staged_scene.gd: structural load, collision transform, and the spawn "
                "ray landing on GeneratedCollision at the contract floor"
            ),
        },
        "verifications": [str(path) for path in verifications],
    }


def write_summary(path: Path, summary: dict[str, Any]) -> Path:
    """Write the summary as pretty JSON and return the path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
        handle.write("\n")
    return path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    summary = sub.add_parser("summary", help="summarise one or more carry receipts")
    summary.add_argument(
        "--verification",
        action="append",
        required=True,
        type=Path,
        help="a godot_verification.json written by carry_splat_to_godot.py (repeatable)",
    )
    summary.add_argument("--out", required=True, type=Path)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Entry point."""
    args = parse_args(argv)
    try:
        summary = build_summary(args.verification)
    except FileNotFoundError as error:
        print("MISSING INPUT: %s" % error, file=sys.stderr)
        return 3
    write_summary(args.out, summary)
    print(
        "summarised %d routes (%d authored, %d authoring failures) -> %s"
        % (
            summary["counts"]["routes"],
            summary["counts"]["authoring_succeeded"],
            len(summary["counts"]["authoring_failures"]),
            args.out,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
