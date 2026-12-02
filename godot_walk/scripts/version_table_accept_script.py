"""Generate the one operator accept script for a pending bump (issue #295 phase 6b).

The script lists exactly the mechanical operator commands a bump needs:

- ``accept-module-metadata`` for every stale source room;
- ``accept-kit`` for every stale kit module;
- a comment for every integration proposal that still needs a per-proposal
  ``decide-integration`` decision (those are never batched).

The file is written under ``godot_walk/evidence/<date>-bump-<table_version>/``.
Neither this module nor the refresh command runs it. It contains no
``decide-integration`` command, only the comment that marks the decision.
"""

from __future__ import annotations

import json
import re
import shlex
from pathlib import Path
from typing import Any

from deterministic_json import ROOT, repo_relative
from version_table import (
    VersionTableError,
    current_index,
    read_json,
    version_key,
)
from version_table_bump import _receipt_target

SOURCE_ACCEPTED = "source_accepted_metadata"
KIT_ACCEPTED = "kit_accepted_metadata"
INTEGRATION_PROPOSAL = "integration_proposal"
SOURCE_PREFIX = "godot_walk/source_library/sources"
EVIDENCE_ROOT = "godot_walk/evidence"
DECISION_MARKER = "DECISION NEEDED"


def _quote(value: Any) -> str:
    return shlex.quote(str(value))


def _number(value: Any) -> str:
    return f"{float(value):g}"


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


def _path_version(relative: str) -> str:
    """The last numeric version token in a path; ``0.0.0`` when there is none."""
    matches = re.findall(r"\d+(?:\.\d+)+", Path(relative).name)
    return matches[-1] if matches else "0.0.0"


def _accept_flags(poetics: dict[str, Any], accepted: str, version: str, issue: Any) -> list[str]:
    reason = (
        f"Carry over the operator-confirmed poetics from {accepted} unchanged for "
        f"catalog {version} (issue #{issue}); no new poetics decision."
    )
    lines = [
        f"  --form-role {_quote(poetics.get('form_role'))}",
        f"  --rarity-tier {int(poetics.get('rarity_tier'))}",
        f"  --apollonian {_number(poetics.get('apollonian'))}",
        f"  --dionysian {_number(poetics.get('dionysian'))}",
    ]
    for tag in sorted(poetics.get("style_tags") or []):
        lines.append(f"  --style-tag {_quote(tag)}")
    for detail in poetics.get("unique_details") or []:
        value = f"{detail['source_frame']}::{detail['description']}"
        lines.append(f"  --unique-detail {_quote(value)}")
    lines.append(f"  --surface-salience {_quote(poetics.get('surface_salience'))}")
    lines.append(f"  --reason {_quote(reason)}")
    return lines


def _join(head: str, lines: list[str]) -> str:
    body = " \\\n".join(lines)
    return f"{head} \\\n{body}"


def _source_command(
    relative: str, record: dict[str, Any], version: str, issue: Any
) -> str | None:
    room = _source_room(relative)
    if room is None:
        return None
    source_id, room_id = room
    lines = _accept_flags(record["poetics"], relative, version, issue)
    head = (
        "python3 godot_walk/scripts/source_ingestion_runner.py "
        f"accept-module-metadata {_quote(source_id)} --room-id {_quote(room_id)}"
    )
    return _join(head, lines)


def _kit_command(
    relative: str, record: dict[str, Any], version: str, issue: Any, index_relative: str
) -> str | None:
    module_id = _module_id(relative)
    if module_id is None:
        return None
    lines = _accept_flags(record["poetics"], relative, version, issue)
    head = (
        "python3 godot_walk/scripts/module_poetics.py accept-kit "
        f"--index {_quote(index_relative)} --module-id {_quote(module_id)}"
    )
    return _join(head, lines)


def _decided_proposals(root: Path) -> set[str]:
    decided: set[str] = set()
    for ledger in (root / SOURCE_PREFIX).glob("*/events.jsonl"):
        try:
            lines = ledger.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if event.get("event_type") != "integration_decision_recorded":
                continue
            path = (event.get("payload") or {}).get("proposal_path")
            if isinstance(path, str):
                decided.add(path)
    return decided


def _proposal_comment(relative: str, root: Path) -> str:
    try:
        record = read_json(root / relative)
    except (OSError, ValueError, KeyError):
        record = {}
    return (
        f"# {DECISION_MARKER}: {relative} "
        f"(proposal {record.get('proposal_id', '?')}, map {record.get('map_id', '?')}). "
        "Run decide-integration per proposal; do not batch."
    )


def _decision_comments(
    work: list[dict[str, Any]], informational: dict[str, Any], root: Path
) -> list[str]:
    """A comment only for a proposal that is not immutable history."""
    paths = [
        str(item.get("path", ""))
        for item in work
        if item.get("class") == INTEGRATION_PROPOSAL
    ]
    attention = (informational.get("needs_attention") or {}).get("proposals") or []
    paths.extend(str(path) for path in attention)
    decided = _decided_proposals(root)
    return [
        _proposal_comment(relative, root)
        for relative in paths
        if relative and relative not in decided
    ]


def generate_accept_script(table_version: int, root: Path = ROOT) -> dict[str, Any]:
    target = _receipt_target(root, table_version)
    if not target.is_file():
        raise VersionTableError(f"No bump receipt for table_version {table_version}")
    receipt = read_json(target)
    if not isinstance(receipt, dict):
        raise VersionTableError(f"Bump receipt is not an object: {target}")
    if receipt.get("state") != "pending":
        raise VersionTableError(
            f"Bump receipt {table_version} is {receipt.get('state')!r}, not 'pending'"
        )
    version = str((receipt.get("entry") or {}).get("new_version"))
    issue = receipt.get("issue")
    work = [
        item
        for item in receipt.get("pending_work", [])
        if isinstance(item, dict) and item.get("class") in (SOURCE_ACCEPTED, KIT_ACCEPTED)
    ]
    informational = receipt.get("informational")
    if not isinstance(informational, dict):
        informational = {}
    index_path, _index, _sha = current_index(root)
    index_relative = repo_relative(index_path, root)
    accepted: list[tuple[str, str, dict[str, Any]]] = []
    for item in work:
        artifact_class = item.get("class")
        relative = str(item.get("path", ""))
        if artifact_class not in (SOURCE_ACCEPTED, KIT_ACCEPTED):
            continue
        try:
            record = read_json(root / relative)
        except (OSError, ValueError, KeyError):
            continue
        if not isinstance(record, dict) or "poetics" not in record:
            continue
        module_id = record.get("module_id") or _module_id(relative)
        accepted.append((str(module_id), str(artifact_class), (relative, record)))
    newest: dict[tuple[str, str], tuple[str, tuple[str, tuple[str, dict[str, Any]]]]] = {}
    for module_id, artifact_class, item in accepted:
        key = (module_id, artifact_class)
        current_version = newest.get(key)
        if current_version is None or version_key(_path_version(item[0])) > version_key(
            _path_version(current_version[1][1][0])
        ):
            newest[key] = (module_id, (artifact_class, item))
    source_commands: list[str] = []
    kit_commands: list[str] = []
    source_count = 0
    kit_count = 0
    for module_id_value, (artifact_class, (relative, record)) in sorted(
        newest.values(), key=lambda item: (item[0], item[1][0])
    ):
        comment = f"# {module_id_value}  (accepted record: {relative})"
        if artifact_class == SOURCE_ACCEPTED:
            command = _source_command(relative, record, version, issue)
            if command is not None:
                source_count += 1
                source_commands.extend([comment, command])
        else:
            command = _kit_command(relative, record, version, issue, index_relative)
            if command is not None:
                kit_count += 1
                kit_commands.extend([comment, command])
    comments = _decision_comments(work, informational, root)
    modules = sorted({module_id for module_id, _class, _item in accepted if module_id})
    history_proposals = int(
        (informational.get("for_older_index") or {}).get("proposals") or 0
    )
    lines = [
        "#!/usr/bin/env bash",
        f"# Issue #{issue}: operator accept commands for catalog {version}.",
        "#",
        "# NOT RUN. The worker generated this script from bump receipt",
        f"# table_version {table_version} and executed no accept command.",
        "#",
        "# The worker refreshed the drafts against the new library index:",
        f"#   {index_relative}",
        "# Review the supersession chain in the ledgers before you run this.",
        "# Every poetics value is copied from the stale accepted record named",
        "# beside each command. The only new value is --reason.",
        "#",
        f"# {history_proposals} integration proposals stay for_older_index: the",
        "# index they cite is present and unchanged and their map is intact.",
        "# They are history; a bump edits nothing and needs no decision for them.",
        "#",
        "# Run from the repository root (or leave the cd below in place).",
        "set -euo pipefail",
        "",
        'cd "$(dirname "$0")/../../.."',
        "",
        "# --- source rooms: accept-module-metadata ---",
    ]
    for command in source_commands:
        lines.append(command)
        lines.append("")
    lines.append("# --- kit modules: accept-kit ---")
    for command in kit_commands:
        lines.append(command)
        lines.append("")
    if comments:
        lines.append("# --- integration decisions: not batched (D10 intent) ---")
        lines.extend(comments)
        lines.append("")
    data = ("\n".join(lines).rstrip() + "\n").encode("utf-8")
    date = str(receipt.get("date") or "unknown")
    directory = f"{EVIDENCE_ROOT}/{date}-bump-{table_version}"
    relative = f"{directory}/accept_bump_{version}.sh"
    destination = root / relative
    if destination.is_symlink():
        raise VersionTableError(f"Refusing to write through a symlink: {relative}")
    if destination.is_file():
        if destination.read_bytes() != data:
            raise VersionTableError(f"Refusing to overwrite a different accept script: {relative}")
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    return {
        "command": "bump --accept-script",
        "table_version": table_version,
        "catalog_version": version,
        "script": relative,
        "source_commands": source_count,
        "kit_commands": kit_count,
        "decision_comments": len(comments),
        "modules": modules,
    }


__all__ = ["generate_accept_script"]
