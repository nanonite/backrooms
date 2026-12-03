"""Preflight and postcheck for a library-index bump (#291 plan, sections 8 and 9).

`preflight` reads a candidate catalog and the live catalog. It lists every
artifact a bump will make stale and every seal that would break. It writes one
new report and never edits an existing artifact.

`postcheck` proves that every artifact is current, pinned, frozen or a map for
an older index, and that every seal still holds.

Both commands are read-only. The operator bumps the catalog and approves pins;
the worker refreshes drafts. See docs/LIBRARY_INDEX_UPGRADE_PROCESS.md.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from deterministic_json import (
    ROOT,
    DeterministicWriteError,
    canonical_bytes,
    repo_relative,
    resolve_cli_path,
    sha256_bytes,
    sha256_file,
    write_deterministic,
)
from integration_preconditions import current_index
from kit_metadata_ledger import load_kit_events
from library_index import (
    LibraryIndexError,
    build_index_document,
    index_file_name,
    load_json,
)
from library_index_pins import (
    PINS_PATH,
    PinRegisterError,
    load_pins,
    pin_by_path,
    register_sha256,
)
from library_upgrade_inventory import (
    CATALOG_EVIDENCE,
    CATALOG_PATH,
    COMMITTED_MAP,
    EVIDENCE_LAYOUT,
    IMMUTABLE_HISTORY_CLASSES,
    INDEX_DIR,
    KIT_ACCEPTED,
    KIT_DRAFT,
    MAP_CLASSES,
    MAP_DIR,
    MAP_FILL,
    SNAPSHOT_DIR,
    SOURCE_ACCEPTED,
    SOURCE_DRAFT,
    Artifact,
    class_counts,
    collect_artifacts,
    read_document,
    seal_problems,
)
from source_event_reconciliation import validate_decision_event_coverage
from source_ingestion_policy import WorkflowGateError
from version_table import check as version_table_check
from video_source_library import SourceLibraryError

EVIDENCE_ROOT = "godot_walk/evidence"
REPORT_DIR = "{date}-issue-{issue}-library-upgrade"
PREFLIGHT_REPORT = "PREFLIGHT.json"
POSTCHECK_REPORT = "POSTCHECK.json"
EXIT_OK = 0
EXIT_HAZARD = 1
EXIT_INVALID_INPUT = 2
# Classes whose older instances a newer ledger record can supersede.
SUPERSESSION_CLASSES = (SOURCE_DRAFT, SOURCE_ACCEPTED, KIT_DRAFT, KIT_ACCEPTED)
# The stage that binds a refreshed artifact to the index in use (section 5.4).
WORKER_STAGES = {
    SOURCE_DRAFT: "refresh-module-metadata <source_id> --room-id <room> --reason <reason>",
    KIT_DRAFT: "refresh-kit --module-id <module_id> --reason <reason>",
}
OPERATOR_STAGES = {
    SOURCE_ACCEPTED: "accept-module-metadata <source_id> --room-id <room> ...",
    KIT_ACCEPTED: "accept-kit --module-id <module_id> ...",
}


def _error(code: str, message: str) -> dict[str, str]:
    return {"code": code, "message": message}


def _current_state(root: Path) -> dict[str, Any]:
    path, index, digest = current_index(root)
    return {
        "catalog_id": index["catalog_id"],
        "catalog_version": index["catalog_version"],
        "index_path": repo_relative(path, root),
        "index_sha256": digest,
        "snapshot_path": index["snapshot_path"],
        "snapshot_sha256": index["snapshot_sha256"],
    }


def _candidate_state(candidate: Path, root: Path) -> tuple[dict[str, Any], bytes, dict[str, Any]]:
    """The candidate catalog, its bytes and the index document the bump would write."""
    document = load_json(candidate)
    if not isinstance(document.get("catalog_id"), str) or not isinstance(
        document.get("catalog_version"), str
    ):
        raise LibraryIndexError("The candidate catalog needs catalog_id and catalog_version")
    data = candidate.read_bytes()
    snapshot_path = f"{SNAPSHOT_DIR}/{document['catalog_id']}-{document['catalog_version']}.json"
    index_document = build_index_document(document, snapshot_path, sha256_bytes(data))
    state = {
        "catalog_id": document["catalog_id"],
        "catalog_version": document["catalog_version"],
        "snapshot_path": snapshot_path,
        "snapshot_sha256": sha256_bytes(data),
        "index_path": f"{INDEX_DIR}/{index_file_name(index_document)}",
        "index_sha256": sha256_bytes(canonical_bytes(index_document)),
        "module_count": len(index_document["modules"]),
        "pair_count": len(index_document["connector_pairs"]),
    }
    return state, data, index_document


def _catalog_diff(current: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    keys = sorted(set(current) | set(candidate))
    changed = [key for key in keys if current.get(key) != candidate.get(key)]
    return {
        "version_change": [current.get("catalog_version"), candidate.get("catalog_version")],
        "module_count": [len(current.get("modules") or []), len(candidate.get("modules") or [])],
        "pair_count": [
            len(current.get("tested_connector_pairs") or []),
            len(candidate.get("tested_connector_pairs") or []),
        ],
        "changed_fields": changed,
    }


def _removed_identifiers(current_index_doc: dict, candidate_index_doc: dict) -> list[dict[str, str]]:
    removed: list[dict[str, str]] = []
    candidate_modules = {entry["module_id"]: entry for entry in candidate_index_doc["modules"]}
    for entry in current_index_doc["modules"]:
        candidate = candidate_modules.get(entry["module_id"])
        if candidate is None:
            removed.append({"kind": "module", "id": entry["module_id"]})
            continue
        sockets = {socket["id"] for socket in candidate["sockets"]}
        for socket in entry["sockets"]:
            if socket["id"] not in sockets:
                removed.append({
                    "kind": "socket",
                    "id": f"{entry['module_id']}:{socket['id']}",
                })
    candidate_pairs = {pair["id"] for pair in candidate_index_doc["connector_pairs"]}
    for pair in current_index_doc["connector_pairs"]:
        if pair["id"] not in candidate_pairs:
            removed.append({"kind": "connector_pair", "id": pair["id"]})
    return removed


def _cited_removals(
    removed: list[dict[str, str]], artifacts: list[Artifact], root: Path
) -> list[dict[str, str]]:
    """A frozen artifact that names a removed module, socket or pair."""
    hazards: list[dict[str, str]] = []
    for artifact in artifacts:
        if artifact.artifact_class not in (CATALOG_EVIDENCE, EVIDENCE_LAYOUT):
            continue
        try:
            text = (root / artifact.path).read_text(encoding="utf-8")
        except OSError:
            continue
        for item in removed:
            identifier = item["id"]
            if item["kind"] == "socket":
                module_id, socket_id = identifier.split(":", 1)
                if module_id not in text or f'"{socket_id}"' not in text:
                    continue
            elif identifier not in text:
                continue
            hazards.append(_error(
                "candidate_removes_cited_identifier",
                f"{artifact.path} cites the removed {item['kind']} {identifier}",
            ))
    return hazards


def _groups(
    artifacts: list[Artifact], current_sha: str
) -> dict[str, list[dict[str, str]]]:
    groups: dict[str, list[dict[str, str]]] = {
        "will_become_stale": [], "already_stale": [], "frozen": [], "unbound": [],
    }
    for artifact in artifacts:
        entry = {"path": artifact.path, "artifact_class": artifact.artifact_class}
        if artifact.kind == "frozen":
            groups["frozen"].append(entry)
        elif artifact.kind == "unbound":
            groups["unbound"].append(entry)
        elif artifact.index_sha256 == current_sha:
            groups["will_become_stale"].append(entry)
        else:
            groups["already_stale"].append(entry)
    return groups


def preflight(
    candidate_path: Path,
    root: Path = ROOT,
    issue: int | None = None,
    date: str | None = None,
    pins_path: Path | None = None,
    report_path: Path | None = None,
) -> tuple[dict[str, Any], int]:
    """Build the preflight report, write it once and return (report, exit code)."""
    day = date or datetime.now(timezone.utc).date().isoformat()
    candidate = resolve_cli_path(candidate_path, root)
    if report_path is None:
        report_path = (
            root / EVIDENCE_ROOT / REPORT_DIR.format(date=day, issue=issue or 0)
            / PREFLIGHT_REPORT
        )
    hazards: list[dict[str, str]] = []
    report: dict[str, Any] = {
        "schema_version": 1, "command": "preflight", "date": day, "issue": issue,
        "candidate_path": _display(candidate, root),
    }
    try:
        live_index_path, live_index, live_sha = current_index(root)
        live_catalog = load_json(root / CATALOG_PATH)
        candidate_state, _candidate_bytes, candidate_index = _candidate_state(candidate, root)
    except (WorkflowGateError, LibraryIndexError, OSError, ValueError, KeyError) as error:
        report["hazards"] = [_error("invalid_input", str(error))]
        report["exit_code"] = EXIT_INVALID_INPUT
        _write_report(report_path, report, root)
        return report, EXIT_INVALID_INPUT
    current_state = {
        "catalog_id": live_index["catalog_id"],
        "catalog_version": live_index["catalog_version"],
        "index_path": repo_relative(live_index_path, root),
        "index_sha256": live_sha,
    }
    candidate_catalog = load_json(candidate)
    artifacts, unreadable = collect_artifacts(root)
    groups = _groups(artifacts, live_sha)
    seal_list, seals_checked = seal_problems(root, artifacts)
    removed = _removed_identifiers(live_index, candidate_index)
    report |= {
        "current": current_state,
        "candidate": candidate_state,
        "catalog_diff": _catalog_diff(live_catalog, candidate_catalog),
        "removed_identifiers": removed,
        "groups": groups,
        "classes": class_counts(artifacts),
        "refresh_stages": {"worker": WORKER_STAGES, "operator": OPERATOR_STAGES},
        "seals": {"checked": seals_checked, "would_break": [], "existing_problems": seal_list},
    }
    if candidate_state["catalog_version"] == live_index["catalog_version"]:
        hazards.append(_error(
            "candidate_version_already_used",
            f"The candidate version {candidate_state['catalog_version']} is already live",
        ))
    for key in ("snapshot", "index"):
        target = root / candidate_state[f"{key}_path"]
        if target.is_file() and sha256_file(target) != candidate_state[f"{key}_sha256"]:
            hazards.append(_error(
                "candidate_artifact_exists_with_different_bytes",
                f"{candidate_state[f'{key}_path']} already exists with different bytes",
            ))
    try:
        load_pins(pins_path, root, allow_missing=True)
    except PinRegisterError as error:
        hazards.append(_error("pin_register_broken", str(error)))
    hazards += [
        _error("artifact_unreadable", f"{problem['path']}: {problem['reason']}")
        for problem in unreadable
    ]
    hazards += _cited_removals(removed, artifacts, root)
    breaking = [
        problem for problem in seal_list
        if problem.get("target") in (candidate_state["snapshot_path"], candidate_state["index_path"])
    ]
    report["seals"]["would_break"] = breaking
    if breaking:
        hazards.append(_error(
            "seal_would_break",
            "A seal names a file that the bump would rewrite",
        ))
    report["hazards"] = hazards
    report["exit_code"] = EXIT_HAZARD if hazards else EXIT_OK
    _write_report(report_path, report, root)
    return report, report["exit_code"]


def _display(path: Path, root: Path) -> str:
    try:
        return repo_relative(path, root)
    except ValueError:
        return str(path)


def _write_report(path: Path, report: dict[str, Any], root: Path) -> None:
    try:
        write_deterministic(path, canonical_bytes(report))
    except DeterministicWriteError as error:
        raise WorkflowGateError(
            f"Report path already holds different content: {_display(path, root)}"
        ) from error


def _pinned_state(
    artifact: Artifact, pins: dict[str, dict[str, Any]], accepted_modules: set[str]
) -> str | None:
    pin = pins.get(artifact.path)
    if pin is None:
        return None
    if pin["library_index_sha256"] != artifact.index_sha256:
        return "pin_cites_a_different_index"
    if artifact.module_id is not None and artifact.module_id in accepted_modules:
        return "pin_covers_an_accepted_integration"
    return "pinned"


def _decided_accept_modules(root: Path) -> set[str]:
    modules: set[str] = set()
    for ledger in sorted((root / "godot_walk/source_library/sources").glob("*/events.jsonl")):
        for line in ledger.read_text(encoding="utf-8").splitlines():
            if not line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            payload = event.get("payload") or {}
            if event.get("event_type") == "integration_proposal_decided" and payload.get("choice") == "accept":
                module_id = payload.get("module_id")
                if isinstance(module_id, str):
                    modules.add(module_id)
    return modules


def _ledger_events(root: Path) -> list[dict[str, Any]]:
    """Every draft/accepted event from the source ledgers and the kit ledger."""
    events: list[dict[str, Any]] = []
    for ledger in sorted((root / "godot_walk/source_library/sources").glob("*/events.jsonl")):
        for line in ledger.read_text(encoding="utf-8").splitlines():
            if not line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(event, dict):
                events.append(event)
    try:
        events.extend(load_kit_events(root))
    except (OSError, ValueError):
        pass
    return events


def _event_links(event: dict[str, Any]) -> tuple[str | None, str | None]:
    """(current path, superseded path) for one derived or accepted event."""
    payload = event.get("payload")
    record = payload if isinstance(payload, dict) else event
    kind = event.get("event_type")
    if kind == "module_metadata_derived":
        supersedes = record.get("supersedes") or {}
        return record.get("draft_path"), supersedes.get("draft_path")
    if kind == "module_metadata_accepted":
        supersedes = record.get("supersedes_accepted") or {}
        return record.get("path"), supersedes.get("path")
    return None, None


def _supersession_map(root: Path) -> dict[str, str]:
    """Old path -> newest logged path, for the source and kit supersession chains.

    The newest record decides (plan section 5.1.5). A derived record supersedes
    the draft it replaces; an accepted record supersedes the prior accepted
    record in `supersedes_accepted`. An older file that a newer record
    supersedes is history: no stage reads it.
    """
    chains: dict[tuple[str, Any, Any], list[str]] = {}
    superseded: dict[str, str] = {}
    for event in _ledger_events(root):
        kind = event.get("event_type")
        if kind not in ("module_metadata_derived", "module_metadata_accepted"):
            continue
        payload = event.get("payload")
        record = payload if isinstance(payload, dict) else event
        current, prior = _event_links(event)
        if not isinstance(current, str):
            continue
        if isinstance(prior, str) and prior != current:
            superseded[prior] = current
        key = (kind, record.get("module_id"), record.get("version"))
        chains.setdefault(key, []).append(current)
    for paths in chains.values():
        newest = paths[-1]
        for path in paths[:-1]:
            if path != newest:
                superseded[path] = newest
    return superseded


def _newest_target(path: str, superseded: dict[str, str]) -> str | None:
    """Follow the supersession links to the newest path (None when not superseded)."""
    seen: set[str] = set()
    while path in superseded and path not in seen:
        seen.add(path)
        path = superseded[path]
    return path if seen else None


def _map_state(
    artifact: Artifact, current: dict[str, Any], root: Path,
    failures: list[dict[str, str]],
) -> str:
    if artifact.artifact_class not in MAP_CLASSES:
        raise ValueError("not a map artifact")
    if artifact.artifact_class == MAP_FILL:
        target = root / artifact.map_path if artifact.map_path else None
        if target is None or not target.is_file() or sha256_file(target) != artifact.map_sha256:
            failures.append(_failure(
                artifact, "stale", "the fill cites a missing or changed map file"
            ))
            return "stale"
    if artifact.index_sha256 == current["index_sha256"]:
        if artifact.artifact_class == COMMITTED_MAP and artifact.snapshot_sha256 != current["snapshot_sha256"]:
            failures.append(_failure(
                artifact, "stale", "the map cites a different catalog snapshot"
            ))
            return "stale"
        return "current"
    cited = root / artifact.index_path if artifact.index_path else None
    if cited is not None and cited.is_file() and sha256_file(cited) == artifact.index_sha256:
        return "for_older_index"
    failures.append(_failure(
        artifact, "stale", "the map cites a library index that is missing or changed"
    ))
    return "stale"


def _failure(artifact: Artifact, state: str, reason: str) -> dict[str, str]:
    return {
        "kind": "artifact", "path": artifact.path,
        "artifact_class": artifact.artifact_class, "state": state, "reason": reason,
    }


def _proposal_map_problem(artifact: Artifact, root: Path) -> str | None:
    """Why an integration proposal no longer matches the map it names, if it does not."""
    document = read_document(root / artifact.path)
    if document is None:
        return "the proposal is not a readable JSON object"
    map_id = document.get("map_id")
    if not isinstance(map_id, str):
        return "the proposal names no map"
    map_path = root / MAP_DIR / f"{map_id}.json"
    if not map_path.is_file():
        return "the proposal cites a map that is missing"
    committed = read_document(map_path)
    if committed is None:
        return "the proposal cites a map that is unreadable"
    if (committed.get("library_index") or {}).get("sha256") != artifact.index_sha256:
        return "the proposal cites a map bound to a different library index"
    if (committed.get("catalog_snapshot") or {}).get("sha256") != artifact.snapshot_sha256:
        return "the proposal cites a map bound to a different catalog snapshot"
    return None


def _proposal_state(
    artifact: Artifact, current: dict[str, Any], root: Path
) -> tuple[str | None, str]:
    """State of an immutable integration proposal, plus the reason it is not history.

    A proposal is a decided record, not a view of the live library: while the
    index it cites is present and unchanged, and the map it names is still bound
    to that index, it is `for_older_index`. An unknown or altered index, or a
    map that is missing or rebound, still fails (issue #307, Option A).
    """
    problem = _proposal_map_problem(artifact, root)
    if problem is not None:
        return None, problem
    if artifact.index_sha256 == current["index_sha256"]:
        return "current", ""
    cited = root / artifact.index_path if artifact.index_path else None
    if cited is not None and cited.is_file() and sha256_file(cited) == artifact.index_sha256:
        return "for_older_index", ""
    return None, "the proposal cites a library index that is missing or changed"


def _pin_or_fail(
    artifact: Artifact,
    pins: dict[str, dict[str, Any]],
    accepted_modules: set[str],
    reason: str,
    failures: list[dict[str, str]],
) -> str | None:
    """`pinned`, or record one failure and return None."""
    pinned = _pinned_state(artifact, pins, accepted_modules)
    if pinned == "pinned":
        return "pinned"
    if pinned is not None:
        failures.append(_failure(artifact, "stale", pinned.replace("_", " ")))
    else:
        failures.append(_failure(artifact, "stale", reason))
    return None


def postcheck(
    root: Path = ROOT, pins_path: Path | None = None, report_path: Path | None = None
) -> tuple[dict[str, Any], int]:
    """Prove every artifact is current, pinned, frozen or for an older index.

    The report also carries the ``version_table`` block from
    ``version_table.check()``. Since phase 7 (#334) the block is blocking: any
    table check failure makes the postcheck exit 1 (A1.5).
    """
    table_block = version_table_check(root)
    table_problem = table_block.get("exit_code", 2) != 0
    try:
        current = _current_state(root)
    except (WorkflowGateError, LibraryIndexError, OSError, ValueError, KeyError) as error:
        report = {
            "schema_version": 1, "command": "postcheck",
            "current": None,
            "failures": [_error("current_index_unavailable", str(error))],
            "version_table": table_block,
            "exit_code": EXIT_INVALID_INPUT,
        }
        if report_path is not None:
            _write_report(report_path, report, root)
        return report, EXIT_INVALID_INPUT
    artifacts, unreadable = collect_artifacts(root)
    failures: list[dict[str, str]] = [
        {"kind": "artifact", "path": problem["path"], "state": "unreadable", "reason": problem["reason"]}
        for problem in unreadable
    ]
    register_problem: str | None = None
    try:
        pins = load_pins(pins_path, root, allow_missing=True)
        by_path = pin_by_path(pins)
    except PinRegisterError as error:
        pins, by_path, register_problem = [], {}, str(error)
        failures.append({
            "kind": "pin_register", "path": _pins_name(pins_path, root), "reason": register_problem,
        })
    accepted_modules = _decided_accept_modules(root)
    superseded_by = _supersession_map(root)
    groups: dict[str, list[dict[str, str]]] = {
        "current": [], "pinned": [], "frozen": [], "for_older_index": [],
        "superseded": [], "unbound": [],
    }
    for artifact in artifacts:
        entry = {"path": artifact.path, "artifact_class": artifact.artifact_class}
        if artifact.kind == "frozen":
            groups["frozen"].append(entry)
            continue
        if artifact.kind == "unbound":
            groups["unbound"].append(entry)
            continue
        if artifact.artifact_class in MAP_CLASSES:
            state = _map_state(artifact, current, root, failures)
            if state == "stale":
                continue
        elif artifact.artifact_class in IMMUTABLE_HISTORY_CLASSES:
            state, reason = _proposal_state(artifact, current, root)
            if state is None:
                state = _pin_or_fail(
                    artifact, by_path, accepted_modules, reason, failures
                )
                if state is None:
                    continue
        elif artifact.index_sha256 == current["index_sha256"]:
            state = "current"
        else:
            state = _pin_or_fail(
                artifact,
                by_path,
                accepted_modules,
                "stale for the current library index and not pinned",
                failures,
            )
            if state is None:
                continue
        groups[state].append(entry)
    current_paths = {entry["path"] for entry in groups["current"]}
    remaining: list[dict[str, str]] = []
    for failure in failures:
        target = _newest_target(str(failure.get("path", "")), superseded_by)
        if failure.get("artifact_class") in SUPERSESSION_CLASSES and target in current_paths:
            groups["superseded"].append({
                "path": failure["path"], "artifact_class": failure["artifact_class"],
                "superseded_by": target,
            })
        else:
            remaining.append(failure)
    failures = remaining
    seal_list, seals_checked = seal_problems(root, artifacts)
    failures += [{"kind": "seal", **problem} for problem in seal_list]
    try:
        validate_decision_event_coverage(root)
        coverage = True
    except (SourceLibraryError, OSError, KeyError, ValueError) as error:
        coverage = False
        failures.append({"kind": "decision_event_coverage", "reason": str(error)})
    if table_problem:
        failures.append({
            "kind": "version_table",
            "path": "godot_walk/room_catalog/version_table.json",
            "reason": (
                "version_table check failed with exit "
                f"{table_block.get('exit_code')}"
            ),
        })
    report = {
        "schema_version": 1, "command": "postcheck",
        "current": current,
        "pins": {
            "path": _pins_name(pins_path, root),
            "sha256": register_sha256(pins_path, root),
            "count": len(pins),
        },
        "groups": groups,
        "seals": {"checked": seals_checked, "problems": seal_list},
        "decision_event_coverage": coverage,
        "version_table": table_block,
        "failures": failures,
        "exit_code": EXIT_HAZARD if failures else EXIT_OK,
    }
    if report_path is not None:
        _write_report(report_path, report, root)
    return report, report["exit_code"]


def _pins_name(pins_path: Path | None, root: Path) -> str:
    return _display(root / PINS_PATH if pins_path is None else pins_path, root)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pre = commands.add_parser("preflight", help="List what a catalog bump will make stale")
    pre.add_argument("--candidate", type=Path, required=True)
    pre.add_argument("--issue", type=int, required=True)
    pre.add_argument("--date", help="Report date (default: today, UTC)")
    pre.add_argument("--pins", type=Path)
    pre.add_argument("--report", type=Path)
    post = commands.add_parser("postcheck", help="Prove every artifact is current, pinned or frozen")
    post.add_argument("--pins", type=Path)
    post.add_argument("--report", type=Path)
    arguments = parser.parse_args(argv)
    try:
        if arguments.command == "preflight":
            report, code = preflight(
                arguments.candidate, issue=arguments.issue, date=arguments.date,
                pins_path=arguments.pins, report_path=arguments.report,
            )
        else:
            report, code = postcheck(pins_path=arguments.pins, report_path=arguments.report)
    except (WorkflowGateError, LibraryIndexError, PinRegisterError, OSError, ValueError, KeyError) as error:
        print(f"library_upgrade: {error}", file=sys.stderr)
        return EXIT_HAZARD
    print(json.dumps(report, indent=2, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
