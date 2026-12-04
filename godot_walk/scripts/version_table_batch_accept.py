"""One operator batch accept for every pending mechanical record (phase 8).

After ``version_table.py bump --refresh`` has written the new drafts, the
operator would otherwise run one ``accept-module-metadata`` or ``accept-kit``
command per module. This module writes the same N accepted records from one
``accept-pending`` run with one operator approval (plan sections 14 and 15.2).

It never decides an integration and never changes ``layout_eligible``. A draft
that does not re-derive byte-for-byte from the current index is refused before
any record is written. The command is operator-run; a worker generates it but
does not execute it against the live tree.
"""

from __future__ import annotations

import datetime
import tempfile
from pathlib import Path
from typing import Any

from deterministic_json import ROOT, canonical_bytes, repo_relative, sha256_file
from library_index import load_json
from module_metadata_accept import accept_kit, flags_from_poetics
from module_poetics import derive_records_by_module, resolve_draft_path
from module_poetics_paths import draft_path as fixed_draft_path
from version_table import (
    BUMP_RECEIPT_DIR,
    _write_bytes,
    current_index,
    load_table,
    read_json,
)
from version_table_bump import _receipt_target

SOURCE_ACCEPTED = "source_accepted_metadata"
KIT_ACCEPTED = "kit_accepted_metadata"
INTEGRATION_PROPOSAL = "integration_proposal"
LAYOUT_ELIGIBLE = "layout_eligible"
OPERATOR_CLASSES = (SOURCE_ACCEPTED, KIT_ACCEPTED)
FORBIDDEN_CLASSES = (INTEGRATION_PROPOSAL, LAYOUT_ELIGIBLE)
SOURCE_PREFIX = "godot_walk/source_library/sources"
APPROVAL_COUNT = 1


class BatchAcceptError(ValueError):
    """The pending bump cannot be accepted as one batch."""


def _today() -> str:
    return datetime.datetime.now(tz=datetime.timezone.utc).date().isoformat()


def _source_room(relative: str) -> tuple[str, str] | None:
    parts = Path(relative).parts
    try:
        index = parts.index("sources")
    except ValueError:
        return None
    if len(parts) < index + 5 or parts[index + 2] != "rooms":
        return None
    return parts[index + 1], parts[index + 3]


def _kit_module_id(relative: str) -> str | None:
    name = Path(relative).name
    for suffix in (".accepted.json", ".json"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]
            break
    return name.rsplit("-v", 1)[0] if "-v" in name else None


def _pending_receipt(
    root: Path, table_version: int | None
) -> tuple[int, dict[str, Any]]:
    directory = root / BUMP_RECEIPT_DIR
    pending: list[tuple[int, dict[str, Any]]] = []
    if directory.is_dir():
        for path in sorted(directory.glob("*.json")):
            document = read_json(path)
            if isinstance(document, dict) and document.get("state") == "pending":
                pending.append((int(document.get("table_version", 0)), document))
    if table_version is not None:
        pending = [item for item in pending if item[0] == table_version]
    if not pending:
        target = f" for table_version {table_version}" if table_version else ""
        raise BatchAcceptError(f"There is no pending bump receipt{target}")
    if len(pending) > 1:
        versions = ", ".join(str(item[0]) for item in pending)
        raise BatchAcceptError(f"More than one pending bump: {versions}")
    version, receipt = pending[0]
    entry = receipt.get("entry") or {}
    if entry.get("id") != "live_catalog":
        raise BatchAcceptError(
            "accept-pending only runs the catalog flow, not "
            f"{entry.get('id')!r}"
        )
    if receipt.get("state") != "pending":
        raise BatchAcceptError(f"Bump receipt {version} is not pending")
    return version, receipt


def _entry(index: dict[str, Any], kind: str, key: str) -> dict[str, Any]:
    for candidate in index["modules"]:
        if kind == "source" and candidate.get("room_dir") == key:
            return candidate
        if kind == "kit" and candidate.get("module_id") == key and not candidate.get("room_dir"):
            return candidate
    raise BatchAcceptError(f"{key} is not admitted by the current index")


def _record(relative: str, root: Path) -> dict[str, Any]:
    try:
        record = load_json(root / relative)
    except (OSError, ValueError, KeyError) as error:
        raise BatchAcceptError(f"Cannot read the accepted record {relative}: {error}") from error
    if not isinstance(record, dict):
        raise BatchAcceptError(f"Accepted record is not an object: {relative}")
    return record


def _plan(
    item: dict[str, Any],
    index: dict[str, Any],
    index_path: Path,
    derived: dict[str, dict[str, Any]],
    reason: str,
    root: Path,
) -> dict[str, Any]:
    artifact_class = item.get("class")
    relative = str(item.get("path", ""))
    if artifact_class not in OPERATOR_CLASSES:
        raise BatchAcceptError(f"Unknown batch accept class: {artifact_class!r}")
    record = _record(relative, root)
    poetics = record.get("poetics")
    if not isinstance(poetics, dict):
        raise BatchAcceptError(f"{relative} has no poetics to carry over")
    if artifact_class == SOURCE_ACCEPTED:
        room = _source_room(relative)
        if room is None:
            raise BatchAcceptError(f"{relative} is not a source room path")
        source_id, room_id = room
        key = f"{SOURCE_PREFIX}/{source_id}/rooms/{room_id}"
        entry = _entry(index, "source", key)
    else:
        module_id = str(record.get("module_id") or _kit_module_id(relative) or "")
        entry = _entry(index, "kit", module_id)
    module_id = str(entry["module_id"])
    draft, problem = resolve_draft_path(entry, index, root)
    if problem is not None:
        raise BatchAcceptError(problem)
    if not draft.is_file():
        raise BatchAcceptError(f"No current draft for {module_id}: {draft}")
    draft_record = load_json(draft)
    expected = derived.get(module_id)
    if expected is None or canonical_bytes(draft_record) != canonical_bytes(expected):
        raise BatchAcceptError(
            f"{module_id} does not re-derive from {index_path.name}; refresh it first"
        )
    flags = flags_from_poetics(poetics, reason)
    return {
        "class": artifact_class,
        "module_id": module_id,
        "source_id": source_id if artifact_class == SOURCE_ACCEPTED else None,
        "room_id": room_id if artifact_class == SOURCE_ACCEPTED else None,
        "stale_path": relative,
        "draft": repo_relative(draft, root),
        "draft_sha256": sha256_file(draft),
        "library_index": draft_record.get("library_index"),
        "catalog_snapshot_sha256": draft_record.get("catalog_snapshot_sha256"),
        "flags": flags,
    }


def _plans(
    receipt: dict[str, Any], reason: str, root: Path
) -> tuple[list[dict[str, Any]], Path, dict[str, Any]]:
    work = [
        item
        for item in receipt.get("pending_work", [])
        if isinstance(item, dict)
    ]
    forbidden = sorted(
        {str(item.get("path", "")) for item in work if item.get("class") in FORBIDDEN_CLASSES}
    )
    if forbidden:
        raise BatchAcceptError(
            "A batch accept never decides an integration or layout_eligible: "
            + ", ".join(forbidden)
        )
    index_path, index, _digest = current_index(root)
    derived = derive_records_by_module(index_path, root)
    planned: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for item in work:
        if item.get("class") not in OPERATOR_CLASSES:
            continue
        plan = _plan(item, index, index_path, derived, reason, root)
        key = (str(plan["class"]), str(plan["module_id"]))
        if key in seen:
            continue
        seen.add(key)
        planned.append(plan)
    if not planned:
        raise BatchAcceptError("The pending bump has no accepted record to write")
    return planned, index_path, index


def _public(plan: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in plan.items() if key != "flags"}


def _apply(plans: list[dict[str, Any]], index_path: Path, root: Path) -> list[str]:
    from source_ingestion_runner import accept_module_metadata

    written: list[str] = []
    for plan in plans:
        if plan["class"] == SOURCE_ACCEPTED:
            accept_module_metadata(
                str(plan["source_id"]), str(plan["room_id"]), plan["flags"], root
            )
            target = _accepted_source_path(plan, root)
        else:
            result = accept_kit(
                index_path, str(plan["module_id"]), plan["flags"], fixed_draft_path, root
            )
            target = str(result["accepted"])
        written.append(target)
    return written


def _accepted_source_path(plan: dict[str, Any], root: Path) -> str:
    """The accepted record the source writer just created."""
    from module_metadata_refresh import accepted_target

    _index_path, index, _digest = current_index(root)
    entry = _entry(
        index,
        "source",
        f"{SOURCE_PREFIX}/{plan['source_id']}/rooms/{plan['room_id']}",
    )
    draft_relative = str(plan["draft"])
    target = accepted_target(entry, draft_relative, index["catalog_version"], root)
    if not target.is_file():
        raise BatchAcceptError(
            f"The source accept wrote no record at {repo_relative(target, root)}"
        )
    return repo_relative(target, root)


def _reconcile(receipt: dict[str, Any], root: Path) -> list[str]:
    from library_upgrade import postcheck

    with tempfile.TemporaryDirectory(prefix="batch-accept-") as directory:
        report, _code = postcheck(root=root, report_path=Path(directory) / "POSTCHECK.json")
    resolved = {
        str(item.get("path", ""))
        for group in ("current", "pinned", "frozen", "for_older_index", "superseded")
        for item in report.get("groups", {}).get(group, [])
    }
    return sorted({path for path in receipt.get("pending", []) if path not in resolved})


def accept_pending(
    issue: int,
    reason: str,
    operator_comment: int,
    dry_run: bool = False,
    root: Path = ROOT,
    table_version: int | None = None,
) -> dict[str, Any]:
    """Write every pending accepted record from one operator approval.

    ``dry_run`` prints the records that would be written and touches nothing.
    The run never calls ``decide-integration`` or changes ``layout_eligible``.
    """
    if isinstance(issue, bool) or not isinstance(issue, int) or issue < 1:
        raise BatchAcceptError("accept-pending needs a positive --issue")
    if isinstance(operator_comment, bool) or not isinstance(operator_comment, int) or operator_comment < 1:
        raise BatchAcceptError(
            "accept-pending needs the operator comment id that approves the batch"
        )
    if not isinstance(reason, str) or not reason.strip():
        raise BatchAcceptError("accept-pending needs a --reason")
    reason_text = reason.strip()
    version, receipt = _pending_receipt(root, table_version)
    table = load_table(root=root)
    if table["table_version"] != version:
        raise BatchAcceptError(
            f"Bump receipt {version} is not the current table_version "
            f"{table['table_version']}"
        )
    batch_reason = f"Batch accept for issue #{issue}: {reason_text}"
    plans, index_path, _index = _plans(receipt, batch_reason, root)
    result: dict[str, Any] = {
        "command": "accept-pending",
        "applied": not dry_run,
        "table_version": version,
        "catalog_version": receipt["entry"].get("new_version"),
        "issue": issue,
        "operator_comment": operator_comment,
        "approval_count": APPROVAL_COUNT,
        "integration_decisions": 0,
        "records": [_public(plan) for plan in plans],
        "source_records": sum(1 for plan in plans if plan["class"] == SOURCE_ACCEPTED),
        "kit_records": sum(1 for plan in plans if plan["class"] == KIT_ACCEPTED),
        "records_written": 0,
        "written": [],
        "exit_code": 0,
    }
    if dry_run:
        return result
    written = _apply(plans, index_path, root)
    receipt["pending"] = _reconcile(receipt, root)
    receipt["accept"] = {
        "date": _today(),
        "issue": issue,
        "operator_comment": operator_comment,
        "approval_count": APPROVAL_COUNT,
        "reason": reason_text,
        "source_records": result["source_records"],
        "kit_records": result["kit_records"],
        "records_written": len(written),
        "written": written,
        "integration_decisions": 0,
    }
    _write_bytes(_receipt_target(root, version), canonical_bytes(receipt))
    result["records_written"] = len(written)
    result["written"] = written
    result["pending"] = receipt["pending"]
    return result


__all__ = ["BatchAcceptError", "accept_pending"]
