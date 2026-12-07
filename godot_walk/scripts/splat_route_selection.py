"""Apply the Godot-end selection rule to carried splat routes (#353).

The rule reads the per-route Godot receipts written by #352 and the per-route
quality metrics written by #351, then records a recommendation. It never admits
a room to the catalogue: the operator walks each result and approves; this stage
only says which route is worth that walk.

The rule, in order:

1. **Godot gate first.** A route must load, be walkable (the collision benchmark
   passed, including the spawn floor probe) and pass traversal. Quality is never
   compared across a route that failed the gate.
2. **Then quality.** Among routes that pass the gate, pick the higher aggregate
   PSNR; break ties with aggregate SSIM, far PSNR and near PSNR, in that order.
3. **INCONCLUSIVE when both are poor.** If no route passes the gate and every
   measured route is below ``INCONCLUSIVE_PSNR_DB``, the comparison is marked
   INCONCLUSIVE rather than awarding a "least bad" route. #348 measured the
   real-world ``gopro_fpv`` clip at 11.92 dB (VGGT) and 12.27 dB (COLMAP), so the
   threshold is set above that noise floor and well below the 19-24 dB the
   synthetic corridors reach.

The "loads" gate uses the structural checks in ``godot_load.json``
(``scene_loads``, ``scene_instantiates``, positive splat count, alignment basis).
``spawn_floor_hit`` is treated as part of *walkable*, not *loads*: a scene whose
splat renders but whose collision has no floor under the spawn has loaded, and
the useful blocker to report is collision, not a load failure.

Usage::

    python3 godot_walk/scripts/splat_route_selection.py \
        --verification godot_walk/evidence/2026-12-06-splat-godot/godot_verification.json \
        --evidence-dir godot_walk/evidence/2026-12-06-splat-godot \
        --out godot_walk/evidence/2026-12-06-splat-godot/route_recommendation.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]

SCHEMA = "splat_route_recommendation_v1"
RULE_VERSION = "splat-route-selection-v1"
ISSUE = "353"

GATE_ORDER = ("loads", "walkable", "traversal")
GATE_BLOCKERS = {
    "loads": "load",
    "walkable": "collision",
    "traversal": "traversal",
}
LOAD_CHECKS = (
    "scene_loads",
    "scene_instantiates",
    "splat_count_positive",
    "alignment_transform_matches_manifest",
)
SPAWN_FLOOR_CHECK = "spawn_floor_hit"
REACHED_STATUSES = frozenset({"ok", "checks_failed"})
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

QUALITY_METRIC = "aggregate_psnr"
TIE_BREAKERS = ("aggregate_ssim", "far_psnr", "near_psnr")
# 15 dB sits above #348's 11.92 / 12.27 dB GoPro noise floor and below the
# 19.82 dB of the weakest usable synthetic route, so it separates "the splat is
# not the object being judged" from "the splat is poor but visible".
INCONCLUSIVE_PSNR_DB = 15.0

BLOCKER_OPTIONS = {
    "collision": (
        {
            "rank": 1,
            "id": "authored_collision",
            "summary": (
                "Author collision for the splat room the way Hunyuan rooms are "
                "authored: keep the splat as the visual surface and build the "
                "walkable shell separately."
            ),
        },
        {
            "rank": 2,
            "id": "carve_walkway_from_voxel_mesh",
            "summary": (
                "Carve the walkway out of the generated voxel mesh using the "
                "camera path, then re-run the collision benchmark; the camera "
                "path is the one surface the capture proves was traversable."
            ),
        },
        {
            "rank": 3,
            "id": "walking_baseline_capture",
            "summary": (
                "Capture a walking baseline for the VGGT clips so they reach "
                "alignment and can be judged at all; this does not fix the "
                "voxel walkway defect, it removes the second blocker."
            ),
        },
    ),
    "alignment": (
        {
            "rank": 1,
            "id": "walking_baseline_capture",
            "summary": (
                "Capture a walking baseline with real camera translation; the "
                "20-frame sample is effectively a rotating shot, so the core "
                "window admits about 1% of the splats."
            ),
        },
    ),
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def relative_to_repo(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def gate_of(
    route: dict[str, Any], load_receipt: dict[str, Any] | None
) -> dict[str, Any]:
    """Classify one route against the Godot gate, in the documented order."""
    steps = {step.get("stage"): step for step in route.get("steps", [])}
    alignment_ok = steps.get("alignment", {}).get("status") == "ok"
    checks = {
        check.get("check"): bool(check.get("passed"))
        for check in (load_receipt or {}).get("checks", [])
    }
    structural = {name: checks.get(name, False) for name in LOAD_CHECKS}
    if load_receipt:
        loads = alignment_ok and all(structural.values())
        spawn_floor_hit: bool | None = checks.get(SPAWN_FLOOR_CHECK)
    else:
        loads = bool(route.get("loads"))
        spawn_floor_hit = None

    # A collision report that failed makes the route non-walkable even when the
    # scene loaded; a failed spawn floor probe is the same defect seen through
    # the load verifier.
    walkable = bool(route.get("collision_passed")) and spawn_floor_hit is not False
    traversal = bool(route.get("traversal_passed"))
    gate = {
        "alignment_ok": alignment_ok,
        "loads": loads,
        "walkable": walkable,
        "traversal": traversal,
        "spawn_floor_hit": spawn_floor_hit,
        "structural": structural,
    }
    gate["passed"] = loads and walkable and traversal
    return gate


def blocker_of(gate: dict[str, Any]) -> str | None:
    """Name the first gate dimension that stops the route."""
    if not gate["alignment_ok"]:
        return "alignment"
    for dimension in GATE_ORDER:
        if not gate[dimension]:
            return GATE_BLOCKERS[dimension]
    return None


def reached_stage(route: dict[str, Any]) -> str | None:
    """Return the furthest stage that ran, including a stage that ran and failed checks."""
    furthest = -1
    for step in route.get("steps", []):
        if step.get("status") not in REACHED_STATUSES:
            continue
        stage = step.get("stage")
        if stage in STAGE_ORDER:
            furthest = max(furthest, STAGE_ORDER.index(stage))
    return STAGE_ORDER[furthest] if furthest >= 0 else None


def quality_of(route: dict[str, Any]) -> dict[str, Any]:
    eval_block = route.get("eval") or {}
    aggregate = eval_block.get("aggregate") or {}
    groups = eval_block.get("groups") or {}
    far = groups.get("far") or {}
    near = groups.get("near") or {}
    psnr = aggregate.get("psnr")
    measured = psnr is not None
    return {
        "aggregate_psnr": psnr,
        "aggregate_ssim": aggregate.get("ssim"),
        "far_psnr": far.get("psnr"),
        "near_psnr": near.get("psnr"),
        "measured": measured,
        "poor": bool(measured and psnr < INCONCLUSIVE_PSNR_DB),
    }


def evaluate_route(
    route: dict[str, Any], load_receipt: dict[str, Any] | None
) -> dict[str, Any]:
    gate = gate_of(route, load_receipt)
    return {
        "scene": route["scene"],
        "clip": route.get("clip"),
        "route": route.get("route"),
        "source_id": route.get("source_id"),
        "route_record": route.get("route_record"),
        "outcome": route.get("outcome"),
        "failed_checks": route.get("failed_checks", []),
        "gate": gate,
        "gate_passed": gate["passed"],
        "blocker": blocker_of(gate),
        "reached_stage": reached_stage(route),
        "quality": quality_of(route),
    }


def _descending(value: float | None) -> float:
    return float("-inf") if value is None else -float(value)


def quality_order(route: dict[str, Any]) -> tuple[float, ...]:
    """Sort key that puts the better route first, then the scene name."""
    quality = route["quality"]
    return (
        _descending(quality["aggregate_psnr"]),
        _descending(quality["aggregate_ssim"]),
        _descending(quality["far_psnr"]),
        _descending(quality["near_psnr"]),
        route["scene"],
    )


def _stage_rank(route: dict[str, Any]) -> int:
    stage = route["reached_stage"]
    return STAGE_ORDER.index(stage) + 1 if stage in STAGE_ORDER else 0


def tuning_order(route: dict[str, Any]) -> tuple[float, ...]:
    """Sort key for "worth tuning": furthest progress first, then quality."""
    quality = route["quality"]
    return (
        -_stage_rank(route),
        _descending(quality["aggregate_psnr"]),
        _descending(quality["aggregate_ssim"]),
        route["scene"],
    )


def _first(routes: Iterable[dict[str, Any]]) -> dict[str, Any] | None:
    for route in routes:
        return route
    return None


def _tuning_rationale(route: dict[str, Any]) -> str:
    stage = route["reached_stage"] or "no stage"
    psnr = route["quality"]["aggregate_psnr"]
    quality = "unmeasured" if psnr is None else f"{psnr:.2f} dB aggregate PSNR"
    return (
        f"reached {stage} with {quality}; the gate blocker is "
        f"{route['blocker'] or 'none'}"
    )


def select_clip(clip: str, routes: list[dict[str, Any]]) -> dict[str, Any]:
    """Apply the rule to every route of one clip."""
    passing = sorted(
        (route for route in routes if route["gate_passed"]), key=quality_order
    )
    measured = [route for route in routes if route["quality"]["measured"]]
    tuning = _first(sorted(routes, key=tuning_order))
    all_poor = (
        bool(measured)
        and len(measured) >= 2
        and all(route["quality"]["poor"] for route in measured)
    )

    if passing:
        best = passing[0]
        status = "recommended"
        recommended_scene = best["scene"]
        blocker = None
        status_reason = (
            f"{best['scene']} passes the Godot gate and has the highest "
            f"{QUALITY_METRIC.replace('_', ' ')} among the passing routes"
        )
    elif all_poor:
        status = "inconclusive"
        recommended_scene = None
        blocker = tuning["blocker"] if tuning else None
        status_reason = (
            "no route passes the Godot gate and every measured route is below "
            f"{INCONCLUSIVE_PSNR_DB:.1f} dB aggregate PSNR"
        )
    else:
        status = "blocked"
        recommended_scene = None
        blocker = tuning["blocker"] if tuning else None
        status_reason = (
            f"no route passes the Godot gate; the first blocker is {blocker}"
        )

    tuning_rationale = _tuning_rationale(tuning) if tuning else "no route to tune"
    return {
        "clip": clip,
        "status": status,
        "status_reason": status_reason,
        "recommended_scene": recommended_scene,
        "route_worth_tuning": tuning["scene"] if tuning else None,
        "tuning_rationale": tuning_rationale,
        "blocker": blocker,
        "quality_poor": all_poor,
        "routes": routes,
    }


def _group_by_clip(routes: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for route in routes:
        grouped.setdefault(route.get("clip") or "unknown", []).append(route)
    return grouped


def _overall(
    clips: list[dict[str, Any]], routes: list[dict[str, Any]]
) -> dict[str, Any]:
    recommended = [
        {"clip": clip["clip"], "scene": clip["recommended_scene"]}
        for clip in clips
        if clip["recommended_scene"]
    ]
    tuning = _first(sorted(routes, key=tuning_order))
    if recommended:
        status = "recommended"
        blocker = None
        summary = (
            f"{recommended[0]['scene']} passes the Godot gate and is the route "
            "to walk; the operator still decides admission."
        )
    elif clips and all(clip["status"] == "inconclusive" for clip in clips):
        status = "inconclusive"
        blocker = tuning["blocker"] if tuning else None
        summary = (
            "No route passes the Godot gate and every measured route is below "
            f"{INCONCLUSIVE_PSNR_DB:.1f} dB aggregate PSNR; the comparison is "
            "INCONCLUSIVE."
        )
    else:
        status = "blocked"
        blocker = tuning["blocker"] if tuning else None
        summary = (
            "No route is walkable. The first blocker for the route worth tuning "
            f"is {blocker}; nothing is recommended for admission."
        )

    options = list(BLOCKER_OPTIONS.get(blocker or "", ()))
    return {
        "status": status,
        "recommended_scenes": recommended,
        "route_worth_tuning": (
            {
                "scene": tuning["scene"],
                "clip": tuning["clip"],
                "route": tuning["route"],
                "reached_stage": tuning["reached_stage"],
                "aggregate_psnr": tuning["quality"]["aggregate_psnr"],
            }
            if tuning
            else None
        ),
        "blocker": blocker,
        "options": options,
        "summary": summary,
    }


def build_recommendation(
    verification: dict[str, Any],
    load_receipts: dict[str, dict[str, Any]] | None = None,
    *,
    verification_path: Path | None = None,
) -> dict[str, Any]:
    """Build the recommendation record from #352 verification and #351 quality."""
    receipts = load_receipts or {}
    evaluations = [
        evaluate_route(route, receipts.get(route["scene"]))
        for route in verification.get("routes", [])
    ]
    clips = [
        select_clip(clip, routes)
        for clip, routes in _group_by_clip(evaluations).items()
    ]
    record: dict[str, Any] = {
        "schema": SCHEMA,
        "issue": ISSUE,
        "run_id": verification.get("run_id"),
        "rule": {
            "version": RULE_VERSION,
            "gate_order": list(GATE_ORDER),
            "gate_meaning": {
                "loads": "scene loads, instantiates and imports the splat",
                "walkable": (
                    "collision benchmark passed and the spawn floor probe hit a "
                    "collision surface"
                ),
                "traversal": "the traversal battery passed against a plan",
            },
            "quality_metric": QUALITY_METRIC,
            "tie_breakers": list(TIE_BREAKERS),
            "inconclusive_psnr_db": INCONCLUSIVE_PSNR_DB,
            "inconclusive_rule": (
                "no route passes the gate and every measured route is below the "
                "threshold"
            ),
        },
        "clips": clips,
        "recommendation": _overall(clips, evaluations),
        "operator_decision": {
            "status": "pending",
            "accepted": False,
            "walked": False,
            "catalog_entry_written": False,
            "layout_eligible_changed": False,
            "scope": (
                "The operator walks each result and approves it. This record "
                "recommends a route for tuning; it never accepts a room, writes "
                "a catalogue entry or changes layout_eligible."
            ),
        },
    }
    if verification_path is not None:
        record["source_verification"] = {
            "path": relative_to_repo(verification_path),
            "sha256": sha256_file(verification_path),
        }
    return record


def load_receipts_for(
    evidence_dir: Path, verification: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    receipts: dict[str, dict[str, Any]] = {}
    for route in verification.get("routes", []):
        path = evidence_dir / "routes" / route["scene"] / "godot_load.json"
        if path.is_file():
            receipts[route["scene"]] = json.loads(path.read_text())
    return receipts


def write_recommendation(
    verification_path: Path, evidence_dir: Path, out_path: Path
) -> Path:
    verification = json.loads(verification_path.resolve().read_text())
    record = build_recommendation(
        verification,
        load_receipts_for(evidence_dir, verification),
        verification_path=verification_path,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(record, indent=2) + "\n")
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--verification", type=Path, required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    out = args.out or args.evidence_dir.resolve() / "route_recommendation.json"
    print(write_recommendation(args.verification, args.evidence_dir, out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
