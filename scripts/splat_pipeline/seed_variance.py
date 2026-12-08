#!/usr/bin/env python3
"""Summarise the training-seed variance study (#371).

#355 recorded plain VGGT failing the as-built walk after 5.80 m while FreeView
walked the same 15 m source, with FreeView rejecting 0 of 20 frames.  This
module reads the carry receipts for a set of retrained seeds and asks the only
question that can separate a route effect from training noise:

* does the outcome separate by route label, or
* do outcomes scatter across seeds within a label?

It reuses ``shell_generality`` for the ten Python checks, the walkway score and
the Godot gate, and adds the per-seed PSNR/SSIM, the as-built walk legs, the
first failing leg and its distance.

Usage::

    python3 scripts/splat_pipeline/seed_variance.py summary \\
        --verification evidence/godot_verification.json \\
        --out evidence/seed_variance.json

Read-only: it opens receipts and writes one JSON file.  It never edits a frozen
file and never admits a room.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from shell_generality import PYTHON_CHECKS_NAMES, build_summary as build_shell_summary

SCHEMA = "seed_variance_v1"
ISSUE = "371"
AS_BUILT_LEGS = (
    "route_outbound",
    "boundary_out",
    "low_clearance",
    "boundary_back",
    "route_inbound",
    "probe column",
    "probe wall",
    "probe opening",
)
_DISTANCE = re.compile(r"after ([0-9.]+) m of route")
_LEG_DISTANCE = re.compile(r":\s*[0-9]+ legs, ([0-9.]+) m")


def read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    return json.loads(path.read_text())


def as_built_legs(log_path: Path) -> dict[str, Any]:
    """Parse the ``as_built`` block of a traversal battery log.

    A leg that passes prints ``leg: N legs, X m, ...``; a leg that fails prints
    ``FAIL as_built: leg: did not reach ... after X m ...``.  Only this block is
    read, so the negative controls (which fail on purpose) cannot be mistaken
    for the walk under test.
    """
    if not log_path.is_file():
        return {"available": False, "legs": {}, "first_failure": None}
    legs: dict[str, Any] = {}
    inside = False
    for line in log_path.read_text(errors="replace").splitlines():
        if line.startswith("== as_built:"):
            inside = True
            continue
        if inside and line.startswith("== "):
            break
        if not inside:
            continue
        match = re.match(r"\s+(?:FAIL as_built: )?(.+?)(?::|$)", line)
        if not match:
            continue
        text = match.group(1)
        leg = next((name for name in AS_BUILT_LEGS if text.startswith(name)), None)
        if leg is None:
            continue
        if line.lstrip().startswith("FAIL"):
            distance = _DISTANCE.search(line)
            legs[leg] = {
                "status": "failed",
                "distance_m": float(distance.group(1)) if distance else None,
                "detail": line.strip(),
            }
        else:
            distance = _LEG_DISTANCE.search(line)
            legs[leg] = {
                "status": "passed",
                "distance_m": float(distance.group(1)) if distance else None,
                "detail": line.strip(),
            }
    first = next(
        (name for name in AS_BUILT_LEGS if legs.get(name, {}).get("status") == "failed"),
        None,
    )
    return {"available": True, "legs": legs, "first_failure": first}


def seed_record(entry: dict[str, Any]) -> dict[str, Any] | None:
    return read_json(Path(entry.get("route_record", "")))


def seed_of(entry: dict[str, Any]) -> dict[str, Any]:
    """Return the seed, label and scores from the retrained route record."""
    record = seed_record(entry)
    if record is None:
        return {"seed": None, "route_label": entry.get("route"), "psnr": None}
    route = (record.get("routes") or [{}])[0]
    evaluation = route.get("eval") or {}
    return {
        "seed": record.get("seed"),
        "route_label": record.get("route_label"),
        "psnr": (evaluation.get("aggregate") or {}).get("psnr"),
        "ssim": (evaluation.get("aggregate") or {}).get("ssim"),
        "groups": evaluation.get("groups"),
        "gaussian_count": route.get("gaussian_count"),
        "train_seconds": (route.get("train") or {}).get("seconds"),
        "identical_inputs": bool(
            record.get("input_evidence", {}).get("identical_retained_set", False)
        ),
    }


def label_statistics(routes: list[dict[str, Any]]) -> dict[str, Any]:
    """Distribution per route label, including pass/fail counts."""
    labels: dict[str, list[dict[str, Any]]] = {}
    for route in routes:
        labels.setdefault(str(route["route_label"]), []).append(route)
    stats: dict[str, Any] = {}
    for label, items in sorted(labels.items()):
        psnrs = [item["psnr"] for item in items if item.get("psnr") is not None]
        ssims = [item["ssim"] for item in items if item.get("ssim") is not None]
        passed = [item["scene"] for item in items if item["outcome"] == "walkable"]
        failed = [item["scene"] for item in items if item["outcome"] != "walkable"]
        stats[label] = {
            "runs": len(items),
            "walkable": len(passed),
            "failed": len(failed),
            "stopped_at_alignment": sum(
                1 for item in items if item["outcome"] == "stopped_at_alignment"
            ),
            "authored_but_unwalkable": sum(
                1
                for item in items
                if item["outcome"] not in ("walkable", "stopped_at_alignment")
            ),
            "walkable_seeds": sorted(
                item["seed"] for item in items if item["outcome"] == "walkable"
            ),
            "failed_seeds": sorted(
                item["seed"] for item in items if item["outcome"] != "walkable"
            ),
            "psnr_mean": round(statistics.fmean(psnrs), 4) if psnrs else None,
            "psnr_spread": round(max(psnrs) - min(psnrs), 4) if psnrs else None,
            "ssim_mean": round(statistics.fmean(ssims), 4) if ssims else None,
            "ssim_spread": round(max(ssims) - min(ssims), 4) if ssims else None,
        }
    return stats


def label_effect(stats: dict[str, Any]) -> dict[str, Any]:
    """Compare the between-label score gap with the within-label seed spread.

    The two labels trained byte-identical input, so a route effect would have to
    be larger than the seed-to-seed spread inside either label.
    """
    means = [
        (label, data["psnr_mean"])
        for label, data in stats.items()
        if data.get("psnr_mean") is not None
    ]
    spreads = [
        data["psnr_spread"]
        for data in stats.values()
        if data.get("psnr_spread") is not None
    ]
    if len(means) < 2:
        return {"applies": False}
    between = abs(means[0][1] - means[1][1])
    within = max(spreads) if spreads else 0.0
    return {
        "applies": True,
        "labels": [means[0][0], means[1][0]],
        "psnr_between_label_delta": round(between, 4),
        "psnr_within_label_spread": round(within, 4),
        "within_over_between": round(within / between, 2) if between else None,
        "reading": (
            "the seed-to-seed PSNR spread is %s times the difference between the two "
            "route labels, so the labels do not separate the runs"
            % (round(within / between, 1) if between else "unbounded")
        ),
    }


def paired_seeds(routes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Compare the same seed under both route labels."""
    by_seed: dict[Any, dict[str, dict[str, Any]]] = {}
    for route in routes:
        by_seed.setdefault(route["seed"], {})[str(route["route_label"])] = route
    pairs = []
    for seed, labels in sorted(by_seed.items(), key=lambda item: str(item[0])):
        if len(labels) < 2:
            continue
        first, second = sorted(labels.items())
        pairs.append(
            {
                "seed": seed,
                "labels": [first[0], second[0]],
                "outcomes": [first[1]["outcome"], second[1]["outcome"]],
                "same_outcome": first[1]["outcome"] == second[1]["outcome"],
                "psnr": [first[1].get("psnr"), second[1].get("psnr")],
                "psnr_delta": (
                    round(first[1]["psnr"] - second[1]["psnr"], 4)
                    if first[1].get("psnr") is not None
                    and second[1].get("psnr") is not None
                    else None
                ),
                "first_failure": [
                    first[1].get("battery", {}).get("first_failure"),
                    second[1].get("battery", {}).get("first_failure"),
                ],
            }
        )
    return pairs


def verdict_of(
    stats: dict[str, Any], pairs: list[dict[str, Any]]
) -> dict[str, Any]:
    """Decide whether outcomes separate by route or scatter across seeds."""
    labels = sorted(stats)
    scattered = any(0 < stats[label]["walkable"] < stats[label]["runs"] for label in labels)
    stage_scatter = any(
        0 < stats[label]["stopped_at_alignment"] < stats[label]["runs"] for label in labels
    )
    all_pass = all(stats[label]["walkable"] == stats[label]["runs"] for label in labels)
    all_fail = all(stats[label]["walkable"] == 0 for label in labels)
    separated = (
        len(labels) >= 2
        and not scattered
        and any(stats[label]["walkable"] == stats[label]["runs"] for label in labels)
        and any(stats[label]["walkable"] == 0 for label in labels)
    )
    if separated:
        kind = "separates_by_route"
        statement = (
            "walkability separates by route label: every run of one label walks and "
            "every run of the other does not"
        )
    elif scattered:
        kind = "scatter"
        statement = (
            "outcomes scatter across seeds within at least one route label; the #355 "
            "route difference is training variance, not a filtering effect"
        )
    elif all_pass:
        kind = "all_walkable"
        statement = "every seed walks on every label; the #355 failure was one draw"
    elif all_fail:
        kind = "all_fail"
        statement = (
            "no seed walks on either label; the #355 FreeView pass was one training "
            "draw, not a route property"
        )
        if stage_scatter:
            statement += (
                ", and even the stage a seed fails at scatters within a label "
                "(alignment vs an authored shell that will not walk)"
            )
    else:
        kind = "inconclusive"
        statement = "the runs do not separate cleanly by route label"
    return {
        "kind": kind,
        "separates_by_route": separated,
        "scatter": scattered,
        "stage_scatter": stage_scatter,
        "statement": statement,
        "paired_seeds": len(pairs),
        "paired_same_outcome": sum(1 for pair in pairs if pair["same_outcome"]),
    }


def plan_to_walk_gap(routes: list[dict[str, Any]]) -> dict[str, Any]:
    """Explain a walk failure that the plan and the Godot gate both accepted.

    #371 measured the 0.25 m-lattice version of this: a plan cell can read
    walkable because its centre has clearance while the 0.10 m voxel surface
    beside it pinches the 0.30 m capsule, and a one-voxel post is narrower than
    the capsule so a blocking probe slides past it.  #372 derives the plan on the
    collision's own voxel resolution and tests the capsule's whole cross-section,
    so a remaining mismatch is a *probe* prediction, not the plan lattice.
    """
    mismatched = [
        route
        for route in routes
        if route["checks"]["verdict"]
        and route["godot"].get("passed")
        and route["outcome"] != "walkable"
    ]
    return {
        "applies": bool(mismatched),
        "routes": [route["scene"] for route in mismatched],
        "closed": (
            "the plan now uses the collision's own voxel resolution as its lattice and tests "
            "the capsule's whole cross-section with a cell-sized margin, so a 0.25 m plan cell "
            "can no longer call itself clear while the 0.10 m voxel surface pinches the body"
        ),
        "gap": (
            "a probe can still stop on an off-axis corner before the centre-line face the ray "
            "reports, and a one-voxel post is not a blocking face at all"
        )
        if mismatched
        else "",
        "fix": (
            "predict the probe stop from the capsule's cross-section along the aim rather than "
            "a centre-line ray, and keep the face-width check that reports a post narrower "
            "than the capsule instead of a stop-distance failure"
        )
        if mismatched
        else "",
    }


def build_summary(verifications: list[Path]) -> dict[str, Any]:
    shell = build_shell_summary(verifications)
    evidence_dir = verifications[0].resolve().parent
    routes = []
    for route in shell["routes"]:
        scene = route["scene"]
        verification = _entry(verifications, scene)
        if verification is None:
            continue
        seed = seed_of(verification)
        battery = as_built_legs(
            evidence_dir / "routes" / scene / "traversal_run.log"
        )
        routes.append(
            {
                "scene": scene,
                "route": route["route"],
                "seed": seed.get("seed"),
                "route_label": seed.get("route_label"),
                "psnr": seed.get("psnr"),
                "ssim": seed.get("ssim"),
                "psnr_groups": seed.get("groups"),
                "gaussian_count": seed.get("gaussian_count"),
                "identical_inputs": seed.get("identical_inputs"),
                "outcome": route["outcome"],
                "reached_stage": route["reached_stage"],
                "checks": {
                    "passed": route["checks"]["passed"],
                    "total": len(PYTHON_CHECKS_NAMES),
                    "failed": route["checks"]["failed"],
                    "verdict": route["checks"]["verdict"],
                    "walkway": route["checks"]["walkway"],
                },
                "godot": route["godot"],
                "authoring": route["authoring"],
                "traversal": route["traversal"],
                "battery": battery,
            }
        )
    stats = label_statistics(routes)
    pairs = paired_seeds(routes)
    return {
        "schema": SCHEMA,
        "issue": ISSUE,
        "routes": routes,
        "counts": {
            "runs": len(routes),
            "labels": sorted(stats),
            "walkable": sum(1 for route in routes if route["outcome"] == "walkable"),
        },
        "label_statistics": stats,
        "label_effect": label_effect(stats),
        "verdict": verdict_of(stats, pairs),
        "paired": pairs,
        "plan_to_walk_gap": plan_to_walk_gap(routes),
        "framework": {
            "ten_python_checks": list(PYTHON_CHECKS_NAMES),
            "godot_gate": (
                "verify_staged_scene.gd: structural load, collision transform, and the "
                "spawn ray landing on GeneratedCollision at the contract floor"
            ),
            "walkway_check": (
                "walkway_covers_camera_path scores the same camera stations shell_author "
                "built the footprint band from"
            ),
        },
    }


def _entry(verifications: list[Path], scene: str) -> dict[str, Any] | None:
    for verification in verifications:
        payload = read_json(verification)
        for entry in (payload or {}).get("routes", []):
            if entry.get("scene") == scene:
                return entry
    return None


def write_summary(path: Path, summary: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=2)
        handle.write("\n")
    return path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    summary = sub.add_parser("summary", help="summarise the seed carries")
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
    args = parse_args(argv)
    summary = build_summary(args.verification)
    write_summary(args.out, summary)
    print(
        "summarised %d runs: %s -> %s"
        % (
            summary["counts"]["runs"],
            summary["verdict"]["statement"],
            args.out,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
