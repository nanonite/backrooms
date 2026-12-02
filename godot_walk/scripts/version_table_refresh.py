"""Run the worker refresh stages of a pending catalog bump (issue #295 phase 6b).

After ``version_table.py bump --apply`` leaves a receipt in ``state: pending``,
this module runs only the stages a worker may run:

1. ``library_upgrade.py postcheck`` for the pre- and post-state (read-only);
2. ``refresh-module-metadata`` for every stale source room;
3. ``refresh-kit`` for every stale kit module;
4. the chain rebuild for every admitted module (only when the new catalog has
   accepted metadata; otherwise the stage is deferred to a later run);
5. ``propose-integrations`` for maps that already cite the new index (maps and
   proposals for an older index stay as history, the ``for_older_index`` rule).

The command writes drafts and worker-owned chain files. It never runs
``accept-module-metadata``, ``accept-kit``, ``decide-integration`` or a
``layout_eligible`` change. ``bump --accept-script`` writes the operator
commands for those steps and never runs them.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

import chain_rebuild
from deterministic_json import ROOT, canonical_bytes, repo_relative
from kit_metadata_refresh import refresh_kit
from library_index import load_json
from module_poetics_paths import versioned_draft_path
from source_ingestion_policy import WorkflowGateError
from version_table import (
    BUMP_RECEIPT_DIR,
    _write_bytes,
    current_index,
    load_table,
    read_json,
)
from version_table_bump import _receipt_target

SOURCE_DRAFT = "source_derived_draft"
KIT_DRAFT = "kit_derived_draft"
SOURCE_ACCEPTED = "source_accepted_metadata"
KIT_ACCEPTED = "kit_accepted_metadata"
INTEGRATION_PROPOSAL = "integration_proposal"
SOURCE_PREFIX = "godot_walk/source_library/sources"
GENERATIVE_MAPS = "godot_walk/room_catalog/generative_maps"
EVIDENCE_ROOT = "godot_walk/evidence"
# A bump never edits a map, a fill, a drawing or an integration proposal
# (plan sections 7.4 and 9.4). Even a receipt written by an older planner is
# filtered here so a refresh can never pick one up.
PENDING_CLASSES = frozenset({SOURCE_DRAFT, KIT_DRAFT, SOURCE_ACCEPTED, KIT_ACCEPTED})


class RefreshError(ValueError):
    """A pending bump cannot be refreshed."""


def _today() -> str:
    import datetime

    return datetime.datetime.now(tz=datetime.timezone.utc).date().isoformat()


def _stage(name: str, status: str, **detail: Any) -> dict[str, Any]:
    return {"name": name, "status": status, **detail}


def _pending_work(receipt: dict[str, Any]) -> list[dict[str, Any]]:
    work = receipt.get("pending_work")
    if not isinstance(work, list):
        return []
    return [
        item
        for item in work
        if isinstance(item, dict) and item.get("class") in PENDING_CLASSES
    ]


def _source_room(relative: str) -> tuple[str, str] | None:
    parts = Path(relative).parts
    try:
        index = parts.index("sources")
        return parts[index + 1], parts[index + 3]
    except (ValueError, IndexError):
        return None


def _module_id(relative: str) -> str | None:
    name = Path(relative).name
    if name.endswith(".accepted.json"):
        name = name.removesuffix(".accepted.json")
    else:
        name = name.removesuffix(".json")
    if "-v" not in name:
        return None
    return name.rsplit("-v", 1)[0]


def _indexed_entry(index: dict[str, Any], source_id: str, room_id: str) -> dict[str, Any] | None:
    wanted = f"{SOURCE_PREFIX}/{source_id}/rooms/{room_id}"
    for entry in index["modules"]:
        if entry.get("source_id") == source_id and entry.get("room_dir") == wanted:
            return entry
    return None


def _kit_entry(index: dict[str, Any], module_id: str) -> dict[str, Any] | None:
    for entry in index["modules"]:
        if entry.get("module_id") == module_id and entry.get("room_dir") is None:
            return entry
    return None


def _receipt(table_version: int, root: Path) -> dict[str, Any]:
    target = _receipt_target(root, table_version)
    if not target.is_file():
        raise RefreshError(f"No bump receipt for table_version {table_version}")
    receipt = read_json(target)
    if not isinstance(receipt, dict):
        raise RefreshError(f"Bump receipt is not an object: {target}")
    if receipt.get("state") != "pending":
        raise RefreshError(
            f"Bump receipt {table_version} is {receipt.get('state')!r}, not 'pending'"
        )
    entry = receipt.get("entry") or {}
    if entry.get("id") != "live_catalog":
        raise RefreshError(
            "bump --refresh only runs the catalog flow, not "
            f"{entry.get('id')!r}"
        )
    table = load_table(root=root)
    if table["table_version"] != table_version:
        raise RefreshError(
            f"Bump receipt {table_version} is not the current table_version "
            f"{table['table_version']}"
        )
    return receipt


def _postcheck(root: Path) -> dict[str, Any]:
    """The current postcheck report, written to a throw-away path."""
    from library_upgrade import postcheck

    with tempfile.TemporaryDirectory(prefix="bump-refresh-") as directory:
        report, _code = postcheck(root=root, report_path=Path(directory) / "POSTCHECK.json")
    return report


def _resolved_paths(report: dict[str, Any]) -> set[str]:
    return {
        str(item.get("path", ""))
        for group in ("current", "pinned", "frozen", "for_older_index", "superseded")
        for item in report.get("groups", {}).get(group, [])
    }


def refresh_source_drafts(
    work: list[dict[str, Any]], reason: str, root: Path
) -> dict[str, Any]:
    from source_ingestion_runner import refresh_module_metadata

    _index_path, index, _sha = current_index(root)
    written: list[str] = []
    skipped: list[dict[str, str]] = []
    errors: list[dict[str, str]] = []
    for item in work:
        if item.get("class") != SOURCE_DRAFT:
            continue
        room = _source_room(str(item.get("path", "")))
        if room is None:
            errors.append({"path": str(item.get("path", "")), "reason": "not a source room path"})
            continue
        source_id, room_id = room
        entry = _indexed_entry(index, source_id, room_id)
        if entry is None:
            skipped.append({"path": str(item.get("path", "")), "reason": "not in the current index"})
            continue
        try:
            sequence = refresh_module_metadata(source_id, room_id, reason, root)
        except (WorkflowGateError, OSError, KeyError, ValueError) as error:
            skipped.append({"path": str(item.get("path", "")), "reason": str(error)})
            continue
        target = versioned_draft_path(entry, index["catalog_version"], root)
        if sequence is not None and target.is_file():
            written.append(repo_relative(target, root))
    status = "ran" if written else "skipped"
    return _stage("refresh-module-metadata", status, written=written, skipped=skipped, errors=errors)


def refresh_kit_drafts(
    work: list[dict[str, Any]], reason: str, root: Path
) -> dict[str, Any]:
    index_path, index, _sha = current_index(root)
    written: list[str] = []
    skipped: list[dict[str, str]] = []
    errors: list[dict[str, str]] = []
    for item in work:
        if item.get("class") != KIT_DRAFT:
            continue
        module_id = _module_id(str(item.get("path", "")))
        if module_id is None:
            errors.append({"path": str(item.get("path", "")), "reason": "not a kit draft path"})
            continue
        entry = _kit_entry(index, module_id)
        if entry is None:
            skipped.append({"path": str(item.get("path", "")), "reason": "not a kit module"})
            continue
        try:
            sequence = refresh_kit(index_path, module_id, reason, root)
        except (WorkflowGateError, OSError, KeyError, ValueError) as error:
            skipped.append({"path": str(item.get("path", "")), "reason": str(error)})
            continue
        target = versioned_draft_path(entry, index["catalog_version"], root)
        if sequence is not None and target.is_file():
            written.append(repo_relative(target, root))
    status = "ran" if written else "skipped"
    return _stage("refresh-kit", status, written=written, skipped=skipped, errors=errors)


def rebuild_chain(table: dict[str, Any], root: Path) -> dict[str, Any]:
    try:
        result = chain_rebuild.apply_chain_rebuild(table, root)
    except chain_rebuild.ChainRebuildDeferred as error:
        return _stage("chain-rebuild", "deferred", reason=str(error), written=[])
    return _stage(
        "chain-rebuild",
        "ran",
        written=result["files"],
        row=result["row"],
        table_sha256=result["table_sha256"],
    )


def _current_maps(root: Path, index_path: Path, index: dict[str, Any]) -> list[Path]:
    from deterministic_json import sha256_file

    digest = sha256_file(index_path)
    maps: list[Path] = []
    for path in sorted((root / GENERATIVE_MAPS).glob("gmap-*.json")):
        try:
            record = load_json(path)
        except (OSError, ValueError, KeyError):
            continue
        if (record.get("library_index") or {}).get("sha256") != digest:
            continue
        if (record.get("catalog_snapshot") or {}).get("sha256") != index["snapshot_sha256"]:
            continue
        maps.append(path)
    return maps


def propose_integrations(
    index_path: Path, index: dict[str, Any], root: Path
) -> dict[str, Any]:
    from source_ingestion_runner import propose_integrations as run_propose

    maps = _current_maps(root, index_path, index)
    if not maps:
        return _stage(
            "propose-integrations",
            "skipped",
            reason="for_older_index: no committed map cites the new library index",
            written=[],
        )
    written: list[str] = []
    skipped: list[dict[str, str]] = []
    for entry in index["modules"]:
        room_dir = entry.get("room_dir")
        if not room_dir or not room_dir.startswith(SOURCE_PREFIX + "/"):
            continue
        source_id = str(entry.get("source_id"))
        room_id = str(room_dir).rsplit("/", 1)[-1]
        try:
            sequences = run_propose(source_id, room_id, maps, root)
        except (WorkflowGateError, OSError, KeyError, ValueError) as error:
            skipped.append({"module_id": str(entry.get("module_id")), "reason": str(error)})
            continue
        if not sequences:
            continue
        from source_ingestion_runner import load_source

        _, events, _ = load_source(source_id, root)
        for event in events:
            if event.get("sequence") not in sequences:
                continue
            for proposal in event.get("payload", {}).get("proposals", []):
                path = str(proposal.get("path", ""))
                if path and path not in written:
                    written.append(path)
    return _stage(
        "propose-integrations",
        "ran",
        maps=[repo_relative(path, root) for path in maps],
        written=written,
        skipped=skipped,
    )


def _written_paths(stages: list[dict[str, Any]]) -> list[str]:
    paths: list[str] = []
    for stage in stages:
        for path in stage.get("written", []):
            if path not in paths:
                paths.append(str(path))
    return paths


def _reconcile_pending(pending: list[str], report: dict[str, Any]) -> list[str]:
    """The paths a bump still has to finish.

    Every path that the postcheck now reports as current, pinned, frozen,
    superseded or for_older_index is done and leaves the set. A file a stage
    wrote is either one of those (a refreshed draft is `current`) or a chain
    output that no bump pending entry names; the receipt records it under
    ``refresh.written`` instead of pretending it is unfinished work.
    """
    resolved = _resolved_paths(report)
    return sorted({path for path in pending if path not in resolved})


def refresh_bump(table_version: int, root: Path = ROOT) -> dict[str, Any]:
    """Run every worker stage for one pending catalog bump."""
    receipt = _receipt(table_version, root)
    table = load_table(root=root)
    before = _postcheck(root)
    reason = (
        f"Worker refresh for catalog {receipt['entry']['new_version']} "
        f"(bump table_version {table_version}, issue {receipt.get('issue')}): "
        f"{receipt.get('reason', '')}"
    ).strip()
    work = _pending_work(receipt)
    stages = [
        refresh_source_drafts(work, reason, root),
        refresh_kit_drafts(work, reason, root),
    ]
    table = load_table(root=root)
    stages.append(rebuild_chain(table, root))
    table = load_table(root=root)
    index_path, index, _sha = current_index(root)
    stages.append(propose_integrations(index_path, index, root))
    written = _written_paths(stages)
    after = _postcheck(root)
    pending = _reconcile_pending(list(receipt.get("pending", [])), after)
    receipt["pending"] = pending
    receipt["refresh"] = {
        "date": _today(),
        "catalog_version": receipt["entry"]["new_version"],
        "stages": [
            {key: value for key, value in stage.items() if key != "written"}
            for stage in stages
        ],
        "written": written,
        "postcheck_before": before.get("exit_code"),
        "postcheck_after": after.get("exit_code"),
    }
    _write_bytes(_receipt_target(root, table_version), canonical_bytes(receipt))
    return {
        "command": "bump --refresh",
        "table_version": table_version,
        "catalog_version": receipt["entry"]["new_version"],
        "stages": stages,
        "written": written,
        "pending": pending,
        "postcheck_before": before.get("exit_code"),
        "postcheck_after": after.get("exit_code"),
        "exit_code": 1 if any(stage.get("errors") for stage in stages) else 0,
    }


__all__ = [
    "BUMP_RECEIPT_DIR",
    "EVIDENCE_ROOT",
    "INTEGRATION_PROPOSAL",
    "KIT_ACCEPTED",
    "KIT_DRAFT",
    "SOURCE_ACCEPTED",
    "SOURCE_DRAFT",
    "RefreshError",
    "refresh_bump",
]
