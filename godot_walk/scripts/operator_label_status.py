"""Count operator labels and report readiness for the issue 290 finetune stages."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import operator_label_records as records
from deterministic_json import canonical_bytes

REPORT_VERSION = "operator-label-status-1.0.0"
EVIDENCE_DIR = Path("godot_walk/evidence/2026-11-22-issue-290-operator-labels")
TARGET_LABELS = 200
TARGET_REJECTED = 20
VERDICT_ORDER = ("accepted", "rejected", "needs-work", "tabled")


def _empty_counts() -> dict[str, int]:
    return {
        "modules": 0,
        "labeled": 0,
        "unlabeled": 0,
        **{verdict: 0 for verdict in VERDICT_ORDER},
    }


def _add(counts: dict[str, int], verdict: str | None) -> None:
    counts["modules"] += 1
    if verdict is None:
        counts["unlabeled"] += 1
        return
    counts["labeled"] += 1
    counts[verdict] += 1


def _captures(room_dir: Path | None) -> int:
    if room_dir is None:
        return 0
    return len(list(room_dir.glob("captures/*.png")))


def _module_rows(root: Path, labels: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    modules = records.known_modules(root)
    for module_id, label in labels.items():
        if module_id in modules:
            continue
        modules[module_id] = records.ModuleRef(
            module_id=module_id,
            module_version=label["module_version"],
            room_family=label["room_family"],
            origin="label_only",
            room_dir=None,
        )
    return [
        _module_row(module_id, modules[module_id], labels.get(module_id))
        for module_id in sorted(modules)
    ]


def _module_row(
    module_id: str, reference: records.ModuleRef, label: dict[str, Any] | None
) -> dict[str, Any]:
    return {
        "module_id": module_id,
        "module_version": reference.module_version,
        "room_family": reference.room_family,
        "origin": reference.origin,
        "verdict": label["verdict"] if label else "unlabeled",
        "label_source": label["source"] if label else None,
        "label_date": label["date"] if label else None,
        "evidence": [item.get("path") for item in label["evidence"] if item.get("path")]
        if label
        else [],
        "capture_images": _captures(reference.room_dir),
    }


def _family_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    families: dict[str, dict[str, int]] = {}
    for row in rows:
        counts = families.setdefault(row["room_family"], _empty_counts())
        verdict = None if row["verdict"] == "unlabeled" else row["verdict"]
        _add(counts, verdict)
    return [
        {"room_family": family, **counts} for family, counts in sorted(families.items())
    ]


def _totals(
    rows: list[dict[str, Any]], preferences: list[dict[str, Any]]
) -> dict[str, Any]:
    counts = _empty_counts()
    for row in rows:
        verdict = None if row["verdict"] == "unlabeled" else row["verdict"]
        _add(counts, verdict)
    by_source: dict[str, int] = {}
    for row in rows:
        if row["label_source"]:
            by_source[row["label_source"]] = by_source.get(row["label_source"], 0) + 1
    return {
        **counts,
        "by_verdict": {verdict: counts[verdict] for verdict in VERDICT_ORDER},
        "labels_by_source": dict(sorted(by_source.items())),
        "pairwise_preferences": len(preferences),
        "modules_with_captures": sum(1 for row in rows if row["capture_images"] > 0),
        "capture_images": sum(row["capture_images"] for row in rows),
    }


def _progress(current: int, target: int) -> dict[str, Any]:
    return {
        "current": current,
        "target": target,
        "remaining": max(target - current, 0),
        "fraction": round(min(current / target, 1.0), 4),
    }


def _blockers(totals: dict[str, Any], rows: list[dict[str, Any]]) -> list[str]:
    blockers: list[str] = []
    if totals["rejected"] < TARGET_REJECTED:
        blockers.append(
            f"only {totals['rejected']} operator-rejected rooms; {TARGET_REJECTED} required "
            "before any supervised probe"
        )
    if totals["labeled"] < TARGET_LABELS:
        blockers.append(
            f"only {totals['labeled']} room-level labels; {TARGET_LABELS} required "
            "before any supervised probe"
        )
    if totals["pairwise_preferences"] == 0:
        blockers.append("no pairwise preferences recorded yet")
    missing_captures = [
        row["module_id"]
        for row in rows
        if row["verdict"] != "unlabeled" and row["capture_images"] == 0
    ]
    if missing_captures:
        blockers.append(
            f"{len(missing_captures)} labelled modules have no capture images"
        )
    return blockers


def _progress_block(totals: dict[str, Any]) -> dict[str, Any]:
    return {
        "room_level_labels": _progress(totals["labeled"], TARGET_LABELS),
        "rejected_rooms": _progress(totals["rejected"], TARGET_REJECTED),
    }


def build_status(
    root: Path = records.ROOT, generated_on: str | None = None
) -> dict[str, Any]:
    """Build the label status report from the working tree."""
    labels = records.load_labels(root)
    preferences = records.load_preferences(root)
    rows = _module_rows(root, labels)
    totals = _totals(rows, preferences)
    return {
        "report_version": REPORT_VERSION,
        "generated_on": generated_on or records.today(),
        "targets": {
            "room_level_labels": TARGET_LABELS,
            "rejected_rooms": TARGET_REJECTED,
        },
        "totals": totals,
        "progress": _progress_block(totals),
        "families": _family_rows(rows),
        "pairwise_by_criterion": _pairwise_by_criterion(preferences),
        "unlabeled_modules": [
            row["module_id"] for row in rows if row["verdict"] == "unlabeled"
        ],
        "blockers": _blockers(totals, rows),
        "modules": rows,
    }


def _pairwise_by_criterion(preferences: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for preference in preferences:
        criterion = preference.get("criterion", "overall")
        counts[criterion] = counts.get(criterion, 0) + 1
    return dict(sorted(counts.items()))


def _table(header: list[str], rows: list[list[Any]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return lines


def _targets_section(progress: dict[str, Any]) -> list[str]:
    labels = progress["room_level_labels"]
    rejected = progress["rejected_rooms"]
    rows = [
        ["Room-level labels", labels["current"], labels["target"], labels["remaining"]],
        [
            "Operator-rejected rooms",
            rejected["current"],
            rejected["target"],
            rejected["remaining"],
        ],
    ]
    return [
        "## Targets",
        "",
        *_table(["Target", "Current", "Target", "Remaining"], rows),
        "",
    ]


def _verdicts_section(totals: dict[str, Any]) -> list[str]:
    rows = [[verdict, totals["by_verdict"][verdict]] for verdict in VERDICT_ORDER]
    summary = (
        f"Modules known: **{totals['modules']}** · labeled: **{totals['labeled']}** · "
        f"unlabeled: **{totals['unlabeled']}** · pairwise preferences: "
        f"**{totals['pairwise_preferences']}**"
    )
    return ["## Verdicts", "", *_table(["Verdict", "Count"], rows), "", summary, ""]


def _families_section(families: list[dict[str, Any]]) -> list[str]:
    header = [
        "Room family",
        "Modules",
        "Labeled",
        "Unlabeled",
        "Accepted",
        "Rejected",
        "Needs work",
        "Tabled",
    ]
    rows = [
        [
            family["room_family"],
            family["modules"],
            family["labeled"],
            family["unlabeled"],
            family["accepted"],
            family["rejected"],
            family["needs-work"],
            family["tabled"],
        ]
        for family in families
    ]
    return ["## Room families", "", *_table(header, rows), ""]


def _unlabeled_section(modules: list[str]) -> list[str]:
    items = [f"- `{module_id}`" for module_id in modules] or ["- none"]
    return ["## Unlabeled modules", "", *items, ""]


def _module_section(rows: list[dict[str, Any]]) -> list[str]:
    header = ["Module", "Family", "Verdict", "Source", "Date", "Captures"]
    cells = [
        [
            f"`{row['module_id']}`",
            row["room_family"],
            row["verdict"],
            row["label_source"] or "—",
            row["label_date"] or "—",
            row["capture_images"],
        ]
        for row in rows
    ]
    return ["## Module detail", "", *_table(header, cells), ""]


def _pairwise_section(status: dict[str, Any]) -> list[str]:
    counts = status["pairwise_by_criterion"]
    rows = [[criterion, count] for criterion, count in counts.items()]
    return [
        "## Pairwise preferences",
        "",
        f"Total: **{status['totals']['pairwise_preferences']}**",
        "",
        *_table(["Criterion", "Count"], rows),
        "",
    ]


def _sources_section(by_source: dict[str, int]) -> list[str]:
    return [
        "## Labels by source",
        "",
        *_table(
            ["Source", "Count"],
            [[source, count] for source, count in by_source.items()],
        ),
        "",
    ]


def render_markdown(status: dict[str, Any]) -> str:
    totals = status["totals"]
    sections = [
        [
            "# Operator label status — issue 290",
            "",
            f"Generated on {status['generated_on']} from the committed label records under",
            f"`{records.LABEL_DIR}/`. A missing record means **unlabeled**, never rejected;",
            "`tabled` means the experiment is paused, not rejected.",
            "",
        ],
        _targets_section(status["progress"]),
        _verdicts_section(totals),
        _families_section(status["families"]),
        [
            "## Blockers before Stage 2",
            "",
            *[f"- {item}" for item in status["blockers"]],
            "",
        ],
        _unlabeled_section(status["unlabeled_modules"]),
        _module_section(status["modules"]),
    ]
    if totals["pairwise_preferences"]:
        sections.append(_pairwise_section(status))
    if totals["labels_by_source"]:
        sections.append(_sources_section(totals["labels_by_source"]))
    return "\n".join(line for section in sections for line in section)


def write_status(status: dict[str, Any], root: Path = records.ROOT) -> list[Path]:
    """Write deterministic status JSON and Markdown, replacing older reports."""
    directory = root / EVIDENCE_DIR
    directory.mkdir(parents=True, exist_ok=True)
    json_path = directory / "label_status.json"
    markdown_path = directory / "LABEL_STATUS.md"
    json_path.write_bytes(canonical_bytes(status))
    markdown_path.write_text(render_markdown(status), encoding="utf-8")
    return [json_path, markdown_path]


def summarize(status: dict[str, Any]) -> str:
    totals = status["totals"]
    return (
        f"modules={totals['modules']} labeled={totals['labeled']} "
        f"unlabeled={totals['unlabeled']} accepted={totals['accepted']} "
        f"rejected={totals['rejected']} needs-work={totals['needs-work']} "
        f"tabled={totals['tabled']} pairwise={totals['pairwise_preferences']}"
    )


def status_json(status: dict[str, Any]) -> str:
    return json.dumps(status, indent=2, sort_keys=True)
