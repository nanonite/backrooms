"""Backfill operator labels from committed receipts and issue history (issue 290).

The backfill transcribes verdicts that already exist. It never turns "pending
review" into "rejected", never reads a filename as a verdict, and never writes a
label for a module with no receipt. A module with no evidence stays unlabeled.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

import operator_label_records as records
from deterministic_json import sha256_file

ISSUE_HISTORY_LINKS = records.LABEL_DIR / "issue_history_links.json"
ISSUE_DB = Path(".chainlink/issues.db")
POETICS_GLOB = "godot_walk/room_catalog/module_poetics/*.accepted.json"
DECISION_RECEIPTS = ("operator_review.json",)
DECISION_GLOBS = ("operator_decision*.json",)
ACCEPTED_GLOBS = ("*accepted*.json",)

DECISION_VERDICTS = {
    "accepted": "accepted",
    "accepted_reference": "accepted",
    "rejected": "rejected",
    "needs_work": "needs-work",
    "needs-work": "needs-work",
    "tabled": "tabled",
}


def _sha(path: Path) -> str:
    return sha256_file(path)


def _date_part(value: Any) -> str | None:
    if not isinstance(value, str) or len(value) < 10:
        return None
    candidate = value[:10]
    if records.DATE_PATTERN.match(candidate) is None:
        return None
    return candidate


def _timestamp(value: Any) -> str | None:
    if not isinstance(value, str) or records.DATE_TIME_PATTERN.match(value) is None:
        return None
    return value


def _evidence(path: Path, kind: str, root: Path) -> dict[str, Any]:
    return {
        "kind": kind,
        "path": records.repo_relative(path, root),
        "sha256": _sha(path),
    }


def _decision_of(document: dict[str, Any]) -> str | None:
    decision = document.get("decision")
    if isinstance(decision, str):
        return decision
    operator = document.get("operator_decision")
    if isinstance(operator, dict):
        return operator.get("status")
    status = document.get("status")
    return status if status == "accepted_reference" else None


def _verdict_and_date(document: dict[str, Any]) -> tuple[str, str, str] | None:
    decision = _decision_of(document)
    if decision is None:
        return None
    verdict = DECISION_VERDICTS.get(decision)
    if verdict is None:
        return None
    date = _date_part(document.get("reviewed_at_utc")) or _date_part(
        document.get("date")
    )
    if date is None:
        return None
    timestamp = _timestamp(document.get("reviewed_at_utc")) or f"{date}T00:00:00+00:00"
    return verdict, date, timestamp


def _unlabelled_reason(document: dict[str, Any]) -> str | None:
    decision = _decision_of(document)
    if decision is None:
        return None
    if decision not in DECISION_VERDICTS:
        return f"decision {decision!r} is not a known verdict"
    return f"decision {decision!r} has no usable date"


def _room_receipt_paths(room_dir: Path) -> list[Path]:
    paths = [room_dir / name for name in DECISION_RECEIPTS]
    for pattern in DECISION_GLOBS:
        paths.extend(sorted(room_dir.glob(pattern)))
    for pattern in ACCEPTED_GLOBS:
        paths.extend(sorted(room_dir.glob(pattern)))
    return [path for path in paths if path.is_file()]


def _kind_for(path: Path) -> str:
    if path.name == "operator_review.json":
        return "operator_review"
    if path.name.startswith("operator_decision"):
        return "operator_decision"
    return "accepted_reference"


def _followed_decision(path: Path, document: dict[str, Any], root: Path):
    decision_record = (document.get("operator_decision") or {}).get(
        "decision_record_path"
    )
    target = root / decision_record if decision_record else None
    if target is None or not target.is_file():
        return path, _kind_for(path), _verdict_and_date(document)
    return (
        target,
        "operator_decision",
        _verdict_and_date(json.loads(target.read_text(encoding="utf-8"))),
    )


def _room_label(room_dir: Path, root: Path) -> tuple[dict[str, Any] | None, list[str]]:
    warnings: list[str] = []
    reference = records.module_ref_from_room_dir(room_dir, root)
    for path in _room_receipt_paths(room_dir):
        document = json.loads(path.read_text(encoding="utf-8"))
        evidence_path, kind, parsed = _followed_decision(path, document, root)
        if parsed is None:
            reason = _unlabelled_reason(document)
            if reason is not None:
                warnings.append(
                    f"{records.repo_relative(path, root)}: {reason}; "
                    "module stays unlabelled"
                )
            continue
        verdict, date, timestamp = parsed
        evidence = [_evidence(evidence_path, kind, root)]
        return (
            _label_record(
                reference, verdict, date, timestamp, "receipt_backfill", evidence
            ),
            warnings,
        )
    return None, warnings


def _label_record(
    reference: records.ModuleRef,
    verdict: str,
    date: str,
    timestamp: str,
    source: str,
    evidence: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "label_version": records.LABEL_VERSION,
        "module_id": reference.module_id,
        "module_version": reference.module_version,
        "room_family": reference.room_family,
        "verdict": verdict,
        "date": date,
        "recorded_at_utc": timestamp,
        "source": source,
        "evidence": evidence,
    }


def _approval_receipts(module_id: str, root: Path) -> list[Path]:
    metadata_files = sorted(
        (root / records.MODULE_METADATA_DIR).glob(f"{module_id}-v*.json")
    )
    if not metadata_files:
        return []
    metadata = json.loads(metadata_files[-1].read_text(encoding="utf-8"))
    paths: set[Path] = set()
    for reference in metadata.get("approval_refs", {}).values():
        path = root / reference["path"]
        if path.is_file():
            paths.add(path)
    return sorted(paths)


POETICS_NOTE = (
    "Backfilled from module_poetics metadata_status=operator_accepted and "
    "poetics_status=operator_confirmed. The cited approval receipts are "
    "layer-scoped (acoustics, materials, lighting, mood); this label records "
    "the committed accepted poetics state, not a fresh walk review."
)


def _poetics_evidence(
    path: Path, module_id: str, root: Path
) -> tuple[list[dict[str, Any]], list[str]]:
    receipts = _approval_receipts(module_id, root)
    evidence = [_evidence(path, "module_poetics_accepted", root)]
    dates: list[str] = []
    for receipt in receipts:
        data = json.loads(receipt.read_text(encoding="utf-8"))
        evidence.append(
            {
                **_evidence(receipt, "layer_approval", root),
                "issue_id": int(data["issue_id"]),
            }
        )
        date = _date_part(data.get("date"))
        if date is not None:
            dates.append(date)
    return evidence, dates


def _poetics_labels(root: Path) -> tuple[list[dict[str, Any]], list[str]]:
    labels: list[dict[str, Any]] = []
    warnings: list[str] = []
    for path in sorted(root.glob(POETICS_GLOB)):
        document = json.loads(path.read_text(encoding="utf-8"))
        if document.get("metadata_status") != "operator_accepted":
            continue
        evidence, dates = _poetics_evidence(path, document["module_id"], root)
        if not dates:
            warnings.append(
                f"{records.repo_relative(path, root)}: no dated approval receipt; "
                "module stays unlabelled"
            )
            continue
        reference = records.module_ref(document["module_id"])
        label = _label_record(
            reference,
            "accepted",
            max(dates),
            f"{max(dates)}T00:00:00+00:00",
            "module_poetics_backfill",
            evidence,
        )
        label["note"] = POETICS_NOTE
        labels.append(label)
    return labels, warnings


def _issue_label_from_row(link: dict[str, Any], created_at: str, date: str) -> dict:
    label = _label_record(
        records.module_ref(link["module_id"]),
        link["verdict"],
        date,
        _timestamp(created_at) or f"{date}T00:00:00+00:00",
        "issue_history_backfill",
        [
            {
                "kind": "issue_history",
                "issue_id": int(link["issue_id"]),
                "comment_id": int(link["comment_id"]),
                "quote": link["quote"],
            }
        ],
    )
    if link.get("reason_tags"):
        label["reason_tags"] = list(link["reason_tags"])
    if link.get("note"):
        label["note"] = link["note"]
    return label


def _verified_issue_label(connection, link: dict[str, Any]):
    row = connection.execute(
        "select content, created_at from comments where id = ? and issue_id = ?",
        (link["comment_id"], link["issue_id"]),
    ).fetchone()
    label_id = f"issue {link['issue_id']} comment {link['comment_id']}"
    if row is None:
        return None, f"{label_id} not found"
    content, created_at = row
    if link["quote"] not in content:
        return None, f"{label_id}: quote not found"
    date = _date_part(created_at)
    if date is None:
        return None, f"{label_id} has no usable date"
    return _issue_label_from_row(link, created_at, date), None


def _issue_links(root: Path) -> tuple[list[dict[str, Any]], list[str]]:
    path = root / ISSUE_HISTORY_LINKS
    if not path.is_file():
        return [], []
    document = json.loads(path.read_text(encoding="utf-8"))
    database = root / ISSUE_DB
    if not database.is_file():
        return [], [
            (
                f"{ISSUE_DB} is missing; issue-history labels cannot be verified, "
                "so none are written"
            )
        ]
    labels: list[dict[str, Any]] = []
    warnings: list[str] = []
    connection = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    try:
        for link in document["links"]:
            label, warning = _verified_issue_label(connection, link)
            if warning is not None:
                warnings.append(warning)
            if label is not None:
                labels.append(label)
    finally:
        connection.close()
    return labels, warnings


def derived_labels(root: Path = records.ROOT) -> tuple[list[dict[str, Any]], list[str]]:
    """All labels that existing evidence supports, plus warnings."""
    labels: list[dict[str, Any]] = []
    warnings: list[str] = []
    for room_dir in sorted(root.glob(records.SOURCE_ROOMS_GLOB)):
        label, room_warnings = _room_label(room_dir, root)
        warnings.extend(room_warnings)
        if label is not None:
            labels.append(label)
    poetics, poetics_warnings = _poetics_labels(root)
    issue, issue_warnings = _issue_links(root)
    warnings.extend(poetics_warnings + issue_warnings)
    return labels + poetics + issue, warnings


def backfill(root: Path = records.ROOT) -> dict[str, Any]:
    """Write every evidence-supported label. Returns a status summary."""
    labels, warnings = derived_labels(root)
    seen: dict[str, str] = {}
    counts = {"created": 0, "updated": 0, "unchanged": 0, "conflicted": 0}
    written: list[str] = []
    for label in labels:
        module_id = label["module_id"]
        if module_id in seen:
            counts["conflicted"] += 1
            warnings.append(
                f"{module_id}: evidence from {seen[module_id]} and {label['source']}; "
                "kept the first"
            )
            continue
        seen[module_id] = label["source"]
        status = records.write_label(label, root, replace=True)
        counts["updated" if status == "updated" else status] += 1
        written.append(module_id)
    return {
        "labels": len(labels),
        "modules": len(written),
        "statuses": counts,
        "warnings": warnings,
    }
