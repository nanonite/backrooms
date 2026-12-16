#!/usr/bin/env python3
"""Judge a demo scene against the #417 aesthetic profile and #416 atmosphere targets.

Usage:
  judge_atmosphere.py judge --label NAME --engine ENGINE \
      --frames-dir DIR --checklist CHECKLIST.json \
      --display-record DISPLAY.json --guard-record GUARD.json --out-dir OUT
  judge_atmosphere.py judge ... --metrics-json EXISTING_METRICS.json
  judge_atmosphere.py template --out CHECKLIST.json

The judge only evaluates captured frames and static checklist evidence. It does
not capture by itself: capture frames first through scripts/capture_scene.sh
(which delegates to godot_walk/scripts/virtual_display.sh, running the numeric
#346 guard on a private virtual display) and pass that run's records here.
It never edits assets, catalogs, frozen files or CLAUDE.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

JUDGE_VERSION = "1.0.0"
SKILL_DIR = Path(__file__).resolve().parents[1]
SKILL_NAME = "atmosphere-match-judge"
REPO_ROOT = SKILL_DIR.parents[2]
TARGETS_PATH = SKILL_DIR / "references" / "targets.json"
AESTHETIC_CAPTURE = REPO_ROOT / "godot_walk" / "scripts" / "aesthetic_capture.py"
AXIS_ORDER = (
    "light",
    "colour",
    "fog",
    "sound_bed",
    "pacing",
    "funnel_direction",
    "scale",
)
STRUCTURAL_AXES = ("light", "sound_bed", "funnel_direction")
CHECK_SCORES = {"pass": 1.0, "partial": 0.5, "fail": 0.0, "unknown": None}
CHECK_STATUSES = tuple(CHECK_SCORES)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_targets() -> dict:
    return load_json(TARGETS_PATH)


def flatten_metrics(payload: dict) -> dict:
    summary = payload["summary"]
    frames = payload.get("frames", [])
    linear = [
        float(frame["mean_linear_luminance"])
        for frame in frames
        if frame.get("mean_linear_luminance") is not None
    ]
    values = {
        "mean_luma": summary.get("mean_luma"),
        "mean_linear_luminance": round(sum(linear) / len(linear), 5) if linear else None,
        "saturation_mean": summary.get("saturation_mean"),
        "oklab_chroma_mean": summary.get("oklab_chroma_mean"),
        "oklab_chroma_p90": summary.get("oklab_chroma_p90"),
        "contrast_std": summary.get("contrast_std"),
        "contrast_p95_p5": summary.get("contrast_p95_p5"),
        "cct_kelvin_median": summary.get("cct_kelvin_median"),
        "warm_cool_index": summary.get("warm_cool_index"),
        "haze_rgb": summary.get("haze_rgb"),
        "vignette_index": summary.get("vignette_index"),
        "outer_to_center_ratio": summary.get("outer_to_center_ratio"),
        "radial_slope": summary.get("radial_slope"),
        "grain_sigma": summary.get("grain_sigma"),
        "bloom_halo": summary.get("bloom_halo"),
        "bright_fraction": summary.get("bright_fraction"),
        "black_fraction": summary.get("black_fraction"),
        "white_clip_fraction": summary.get("white_clip_fraction"),
    }
    percentiles = summary.get("luminance_percentiles", {})
    for key in ("p05", "p25", "p50", "p75", "p95"):
        values[f"luminance_{key}"] = percentiles.get(key)
    return values


def run_metric_tool(frames_dir: Path, out_dir: Path, label: str, args: argparse.Namespace) -> Path:
    metrics_dir = out_dir / "metrics"
    command = [
        sys.executable,
        str(AESTHETIC_CAPTURE),
        "--frames-dir",
        str(frames_dir.resolve()),
        "--out",
        str(metrics_dir.resolve()),
        "--fps",
        str(args.fps),
        "--palette-k",
        str(args.palette_k),
        "--fixed-interval",
        str(args.fixed_interval),
        "--min-section-seconds",
        str(args.min_section_seconds),
        "--label",
        label,
    ]
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        raise SystemExit(f"#417 metric tool failed:\n{completed.stderr.strip()}")
    return metrics_dir / "metrics.json"


def validate_capture_records(display_path: Path, guard_path: Path) -> dict:
    display = load_json(display_path)
    guard = load_json(guard_path)
    backend = display.get("backend")
    if backend not in {"xvfb", "offscreen-egl"}:
        raise SystemExit(f"display record backend must be xvfb or offscreen-egl, got {backend!r}")
    if display.get("guard_status") != "ok":
        raise SystemExit("display record does not show a passing guard (guard_status != ok)")
    if guard.get("ok") is not True:
        raise SystemExit("guard record is not ok; a refused run cannot be judged as passing")
    display_name = display.get("display")
    if display_name is not None:
        try:
            number = int(str(display_name).lstrip(":"))
        except ValueError as exc:
            raise SystemExit(f"invalid recorded display {display_name!r}") from exc
        if number < 90:
            raise SystemExit(f"recorded display {display_name!r} is not a private >= :90 display")
    return {
        "display_record": {
            "path": str(display_path),
            "sha256": sha256_file(display_path),
            "backend": backend,
            "display": display_name,
            "guard_status": display.get("guard_status"),
            "exit_code": display.get("exit_code"),
            "command": display.get("command"),
        },
        "guard_record": {
            "path": str(guard_path),
            "sha256": sha256_file(guard_path),
            "ok": guard.get("ok"),
            "free_vram_gib": (guard.get("gpu") or {}).get("free_gib"),
            "gpu_processes_of_ours": guard.get("gpu_processes_of_ours"),
            "total_available_gib": (guard.get("ram") or guard.get("memory") or {}).get(
                "total_available_gib"
            ),
        },
        "virtual_display_only": True,
        "operator_display_used": False,
    }


def compare_metric(key: str, spec: dict, ours: dict, policy: dict) -> dict:
    target = spec["target"]
    value = ours.get(key)
    entry = {
        "target": target,
        "axis": spec["axis"],
        "unit": spec.get("unit"),
        "tolerance": spec["tolerance"],
        "description": spec.get("description"),
        "fix_hint": spec.get("fix_hint"),
        "ours": value,
    }
    if value is None:
        entry.update({"abs_distance": None, "relative": None, "deviation": None, "status": "fail"})
        return entry
    tol_spec = spec["tolerance"]
    if isinstance(target, list):
        if not isinstance(value, list) or len(value) != len(target):
            entry.update({"abs_distance": None, "deviation": None, "status": "fail"})
            return entry
        distance = max(abs(float(a) - float(b)) for a, b in zip(value, target))
        tolerance = max(
            float(tol_spec.get("absolute", 0.0)),
            float(tol_spec.get("relative", 0.0))
            * (sum(float(item) for item in target) / len(target)),
        )
    else:
        distance = abs(float(value) - float(target))
        tolerance = max(
            float(tol_spec.get("absolute", 0.0)),
            float(tol_spec.get("relative", 0.0)) * abs(float(target)),
        )
    deviation = distance / tolerance if tolerance > 0 else float("inf")
    if deviation <= float(policy["pass_deviation_max"]):
        status = "pass"
    elif deviation <= float(policy["marginal_deviation_max"]):
        status = "marginal"
    else:
        status = "fail"
    score = max(0.0, min(1.0, 1.0 - max(0.0, deviation - 1.0) / 2.0))
    entry.update(
        {
            "ours": [round(float(item), 5) for item in value] if isinstance(value, list)
            else round(float(value), 5),
            "abs_distance": round(distance, 5),
            "relative": round(distance / max(abs(float(target)), 1e-9), 5)
            if not isinstance(target, list)
            else round(distance / max(sum(float(item) for item in target) / len(target), 1e-9), 5),
            "effective_tolerance": round(tolerance, 5),
            "deviation": round(deviation, 4),
            "status": status,
            "score": round(score, 4),
        }
    )
    return entry


def evaluate_metrics(ours: dict, targets: dict) -> dict:
    policy = targets["verdict_policy"]
    per_metric = {
        key: compare_metric(key, spec, ours, policy)
        for key, spec in targets["metrics"].items()
    }
    counts = {"pass": 0, "marginal": 0, "fail": 0}
    for item in per_metric.values():
        counts[item["status"]] += 1
    largest = sorted(
        (
            {
                "metric": key,
                "ours": item["ours"],
                "target": item["target"],
                "deviation": item["deviation"],
                "status": item["status"],
            }
            for key, item in per_metric.items()
            if item["deviation"] is not None
        ),
        key=lambda item: item["deviation"],
        reverse=True,
    )
    scores = [item["score"] for item in per_metric.values()]
    return {
        "metric_count": len(per_metric),
        "counts": counts,
        "mean_score": round(sum(scores) / len(scores), 4) if scores else None,
        "per_metric": per_metric,
        "largest_gaps": largest,
        "diagnostics": {
            "white_clip_fraction": ours.get("white_clip_fraction"),
            "oklab_chroma_p90": ours.get("oklab_chroma_p90"),
            "radial_slope": ours.get("radial_slope"),
        },
    }


def normalize_checklist(raw: dict | None, targets: dict) -> dict:
    axes: dict[str, dict] = {}
    raw_axes = (raw or {}).get("axes", {})
    for axis in AXIS_ORDER:
        checklist_spec = targets["qualitative_checks"][axis]
        raw_checks = (raw_axes.get(axis) or {}).get("checks", {})
        checks = {}
        for check_id, spec in checklist_spec.items():
            item = raw_checks.get(check_id, {"status": "unknown", "note": ""})
            if isinstance(item, str):
                item = {"status": item, "note": ""}
            status = item.get("status", "unknown")
            if status not in CHECK_STATUSES:
                raise SystemExit(f"check {axis}.{check_id} has invalid status {status!r}")
            checks[check_id] = {
                "status": status,
                "score": CHECK_SCORES[status],
                "note": item.get("note", ""),
                "question": spec["question"],
                "good": spec["good"],
                "fix_hint": spec["fix_hint"],
            }
        extra = sorted(set(raw_checks) - set(checklist_spec))
        if extra:
            raise SystemExit(f"unknown checklist ids for axis {axis}: {extra}")
        axes[axis] = {"checks": checks, "note": (raw_axes.get(axis) or {}).get("note", "")}
    return {"axes": axes}


def score_qualitative_axis(axis_payload: dict) -> dict:
    checks = axis_payload["checks"]
    known = [item["score"] for item in checks.values() if item["score"] is not None]
    statuses = [item["status"] for item in checks.values()]
    unknown_checks = [cid for cid, item in checks.items() if item["status"] == "unknown"]
    failed_checks = [cid for cid, item in checks.items() if item["status"] == "fail"]
    partial_checks = [cid for cid, item in checks.items() if item["status"] == "partial"]
    mean = round(sum(known) / len(known), 4) if known else None
    if not known:
        status = "unknown"
    elif failed_checks:
        status = "fail"
    elif partial_checks or unknown_checks:
        status = "partial"
    else:
        status = "pass"
    return {
        "score": mean,
        "status": status,
        "mean_score": mean,
        "check_count": len(checks),
        "unknown_checks": unknown_checks,
        "failed_checks": failed_checks,
        "partial_checks": partial_checks,
        "all_known": not unknown_checks and all(s != "unknown" for s in statuses),
    }


def combine_axes(metric_results: dict, qualitative: dict) -> dict:
    axes = {}
    for axis in AXIS_ORDER:
        metric_items = {
            key: item
            for key, item in metric_results["per_metric"].items()
            if item["axis"] == axis
        }
        metric_mean = (
            round(sum(item["score"] for item in metric_items.values()) / len(metric_items), 4)
            if metric_items
            else None
        )
        qual_axis = score_qualitative_axis(qualitative["axes"][axis])
        qual_mean = qual_axis["score"]
        if metric_mean is not None and qual_mean is not None:
            score = round((metric_mean + qual_mean) / 2.0, 4)
        else:
            score = metric_mean if metric_mean is not None else qual_mean
        failed_metrics = [key for key, item in metric_items.items() if item["status"] == "fail"]
        unverified = qual_mean is None or not qual_axis["all_known"]
        if score is None:
            status = "unknown"
        elif score >= 0.8 and not failed_metrics and qual_axis["status"] != "fail" and not unverified:
            status = "pass"
        elif score >= 0.5:
            status = "partial"
        else:
            status = "fail"
        axes[axis] = {
            "label": None,
            "score": score,
            "status": status,
            "metric_mean": metric_mean,
            "qualitative_mean": qual_mean,
            "qualitative_status": qual_axis["status"],
            "metric_count": len(metric_items),
            "failed_metrics": failed_metrics,
            "unverified_checks": qual_axis["unknown_checks"],
            "all_qualitative_known": qual_axis["all_known"],
        }
    return axes


def decide_verdict(axes: dict, metric_results: dict, qualitative: dict) -> tuple[str, str]:
    known_scores = [item["score"] for item in axes.values() if item["score"] is not None]
    mean_axis = sum(known_scores) / len(known_scores) if known_scores else 0.0
    structural_low = [
        axis for axis in STRUCTURAL_AXES
        if axes[axis]["score"] is not None and axes[axis]["score"] < 0.5
    ]
    if mean_axis < 0.5 or structural_low:
        reason = (
            f"mean known axis score {mean_axis:.3f}; low structural axes: "
            f"{', '.join(structural_low) if structural_low else 'none'}"
        )
        return "not_matched", reason
    unknown_checks = sum(
        len(item["unknown_checks"]) for item in (score_qualitative_axis(axis) for axis in qualitative["axes"].values())
    )
    failed_checks = sum(
        len(item["failed_checks"]) for item in (score_qualitative_axis(axis) for axis in qualitative["axes"].values())
    )
    statuses = {axis: item["status"] for axis, item in axes.items()}
    metric_failures = metric_results["counts"]["fail"]
    if (
        all(status == "pass" for status in statuses.values())
        and metric_failures == 0
        and unknown_checks == 0
        and failed_checks == 0
    ):
        return (
            "matched",
            (
                "all seven axes score >= 0.8 with no failed metric or qualitative check; static evidence only, "
                "operator walk still required for approval"
            ),
        )
    non_pass = [f"{axis}={status}" for axis, status in statuses.items() if status != "pass"]
    reason = (
        f"mean axis score {mean_axis:.3f}; metric pass/marginal/fail "
        f"{metric_results['counts']['pass']}/{metric_results['counts']['marginal']}/{metric_failures}; "
        f"non-pass axes: {', '.join(non_pass) if non_pass else 'none'}; "
        f"unknown qualitative checks: {unknown_checks}"
    )
    return "partially_matched", reason


def format_value(value) -> str:
    if isinstance(value, list):
        return "(" + ", ".join(f"{float(item):.4f}" for item in value) + ")"
    if isinstance(value, float):
        return f"{value:.5g}"
    return str(value)


def build_fix_candidates(metric_results: dict, qualitative: dict, targets: dict) -> list[dict]:
    candidates = []
    for key, item in metric_results["per_metric"].items():
        if item["status"] == "pass":
            continue
        spec = targets["metrics"][key]
        severity = float(item["deviation"] or 0.0)
        candidates.append(
            {
                "axis": item["axis"],
                "source": "metric",
                "item": key,
                "severity": round(severity, 4),
                "status": item["status"],
                "evidence": (
                    f"{key}: ours {format_value(item['ours'])} vs target {format_value(item['target'])} "
                    f"({item['deviation']}x tolerance, {item['status']})"
                ),
                "fix": spec["fix_hint"],
            }
        )
    for axis in AXIS_ORDER:
        for check_id, check in qualitative["axes"][axis]["checks"].items():
            if check["status"] == "pass":
                continue
            status = check["status"]
            severity = {"fail": 2.0, "partial": 1.0, "unknown": 0.6}[status]
            note = check.get("note") or "no evidence recorded"
            candidates.append(
                {
                    "axis": axis,
                    "source": "qualitative",
                    "item": f"{axis}.{check_id}",
                    "severity": severity,
                    "status": status,
                    "evidence": f"{axis}.{check_id} is {status}: {note}",
                    "fix": check["fix_hint"],
                }
            )
    candidates.sort(key=lambda item: (-item["severity"], item["source"], item["item"]))
    selected, seen_fixes = [], set()
    for candidate in candidates:
        if candidate["fix"] in seen_fixes:
            continue
        seen_fixes.add(candidate["fix"])
        selected.append(candidate)
        if len(selected) == 3:
            break
    return selected


def render_markdown(verdict: dict) -> str:
    lines = [
        f"# Atmosphere-match verdict: {verdict['scene']['label']}",
        "",
        f"- Engine: `{verdict['scene']['engine']}`",
        f"- Verdict: **{verdict['verdict']}**",
        f"- Reason: {verdict['verdict_reason']}",
        f"- Judge: {verdict['skill']} {verdict['judge_version']}",
        (
            f"- Capture: {verdict['capture']['display_record']['backend']} "
            f"display={verdict['capture']['display_record']['display']} (guard ok, virtual display only)"
        ),
        "",
        "## Axis scores",
        "",
        "| Axis | Score | Status | Metric mean | Qualitative mean |",
        "|---|---:|---|---:|---:|",
    ]
    for axis in AXIS_ORDER:
        item = verdict["axes"][axis]
        metric_mean = "-" if item["metric_mean"] is None else f"{item['metric_mean']:.3f}"
        qual_mean = "-" if item["qualitative_mean"] is None else f"{item['qualitative_mean']:.3f}"
        score = "-" if item["score"] is None else f"{item['score']:.3f}"
        lines.append(
            f"| {axis} | {score} | {item['status']} | {metric_mean} | {qual_mean} |"
        )
    lines += [
        "",
        "## Metric table (20 targets)",
        "",
        "| Metric | Axis | Ours | Target | Tolerance | Deviation | Status |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for key, item in verdict["metrics"]["per_metric"].items():
        tol = item.get("effective_tolerance")
        dev = item.get("deviation")
        lines.append(
            f"| {key} | {item['axis']} | {format_value(item['ours'])} | "
            f"{format_value(item['target'])} | {tol if tol is not None else '-'} | "
            f"{dev if dev is not None else '-'} | {item['status']} |"
        )
    lines += [
        "",
        (
            f"Metric counts: pass {verdict['metrics']['counts']['pass']}, "
            f"marginal {verdict['metrics']['counts']['marginal']}, "
            f"fail {verdict['metrics']['counts']['fail']}."
        ),
        "",
        "## Qualitative checklist",
        "",
    ]
    for axis in AXIS_ORDER:
        lines.append(f"### {axis}")
        lines.append("")
        for check_id, check in verdict["qualitative"]["axes"][axis]["checks"].items():
            note = check.get("note") or "-"
            lines.append(f"- `{check_id}`: **{check['status']}** — {note}")
        lines.append("")
    lines += ["## Top 3 fixes", ""]
    if verdict["top_3_fixes"]:
        for index, fix in enumerate(verdict["top_3_fixes"], start=1):
            lines.append(
                f"{index}. **{fix['axis']} / {fix['item']}** ({fix['status']}, severity "
                f"{fix['severity']}): {fix['fix']}  \n   Evidence: {fix['evidence']}"
            )
    else:
        lines.append("No metric or checklist fix required; complete the operator walk.")
    lines += [
        "",
        "## What this verdict cannot judge without the operator walking",
        "",
    ]
    for item in verdict["cannot_judge_without_operator_walk"]:
        lines.append(f"- {item}")
    lines += [
        "",
        f"Operator walk required before approval: {verdict['operator_walk_required']}.",
        "",
        "No game asset is stored in this skill; targets are numeric and own-words only.",
        "",
    ]
    return "\n".join(lines)


def build_verdict(args: argparse.Namespace, targets: dict) -> dict:
    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    metric_source = {"kind": "frames_dir" if args.frames_dir else "metrics_json"}
    if args.frames_dir:
        metrics_path = run_metric_tool(args.frames_dir, out_dir, args.label, args)
        metric_source.update(
            {
                "frames_dir": str(args.frames_dir),
                "metrics_path": str(metrics_path),
                "metrics_sha256": sha256_file(metrics_path),
            }
        )
    else:
        metrics_path = args.metrics_json.resolve()
        metric_source.update(
            {"metrics_path": str(metrics_path), "metrics_sha256": sha256_file(metrics_path)}
        )
    payload = load_json(metrics_path)
    ours = flatten_metrics(payload)
    raw_checklist = load_json(args.checklist) if args.checklist else None
    qualitative = normalize_checklist(raw_checklist, targets)
    metric_results = evaluate_metrics(ours, targets)
    axes = combine_axes(metric_results, qualitative)
    verdict_name, verdict_reason = decide_verdict(axes, metric_results, qualitative)
    capture = validate_capture_records(args.display_record, args.guard_record)
    capture.update(
        {
            "capture_mode": "measure existing captured frames supplied to judge",
            "note": "Frames must come from a capture run made through scripts/capture_scene.sh / "
            "godot_walk/scripts/virtual_display.sh; the guard and display records are verified here.",
        }
    )
    verdict = {
        "schema_version": 1,
        "skill": SKILL_NAME,
        "judge_version": JUDGE_VERSION,
        "scene": {"label": args.label, "engine": args.engine},
        "capture": capture,
        "metric_source": metric_source,
        "profile": targets["profile"],
        "metrics": metric_results,
        "qualitative": qualitative,
        "axes": axes,
        "verdict": verdict_name,
        "verdict_reason": verdict_reason,
        "top_3_fixes": build_fix_candidates(metric_results, qualitative, targets),
        "cannot_judge_without_operator_walk": targets["cannot_judge_without_operator_walk"],
        "operator_walk_required": True,
        "limitations": [
            "Verdict is static-frame and static-evidence only; it is not operator approval.",
            "Metrics are frame statistics and do not perceive spatial rhythm, sound, scale or direction-without-gates.",
            "Checklist scores depend on cited evidence; unknown checks block a matched verdict.",
            "Tolerances are explicit starting bands, to be recalibrated after operator walks.",
        ],
    }
    (out_dir / "verdict.json").write_text(
        json.dumps(verdict, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    (out_dir / "verdict.md").write_text(render_markdown(verdict), encoding="utf-8")
    return verdict


def write_template(path: Path, targets: dict) -> None:
    axes = {}
    for axis in AXIS_ORDER:
        axes[axis] = {
            "note": "",
            "checks": {
                check_id: {"status": "unknown", "note": ""}
                for check_id in targets["qualitative_checks"][axis]
            },
        }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "axes": axes,
                "source_note": "Fill status with pass/partial/fail/unknown and cite evidence in note.",
            },
            indent=1,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"wrote checklist template {path}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    judge = sub.add_parser("judge", help="judge captured frames against the rubric")
    judge.add_argument("--label", required=True)
    judge.add_argument("--engine", required=True)
    source = judge.add_mutually_exclusive_group(required=True)
    source.add_argument("--frames-dir", type=Path)
    source.add_argument("--metrics-json", type=Path)
    judge.add_argument("--checklist", type=Path)
    judge.add_argument("--display-record", type=Path, required=True)
    judge.add_argument("--guard-record", type=Path, required=True)
    judge.add_argument("--out-dir", type=Path, required=True)
    judge.add_argument("--fps", type=float, default=1.0)
    judge.add_argument("--palette-k", type=int, default=10)
    judge.add_argument("--fixed-interval", type=float, default=1.0)
    judge.add_argument("--min-section-seconds", type=float, default=1.0)
    template = sub.add_parser("template", help="write an empty qualitative checklist")
    template.add_argument("--out", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    targets = load_targets()
    if args.command == "template":
        write_template(args.out, targets)
        return 0
    verdict = build_verdict(args, targets)
    print(f"verdict: {verdict['verdict']} ({verdict['verdict_reason']})")
    print(f"wrote {args.out_dir / 'verdict.json'} and {args.out_dir / 'verdict.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
