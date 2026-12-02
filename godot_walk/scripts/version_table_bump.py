"""Plan, apply and complete a global version table bump (issue #295 phase 6a).

The operator runs the one sanctioned command that moves the live set:

    python3 godot_walk/scripts/version_table.py bump \\
      --entry live_catalog --version 0.16.0 --issue 330 \\
      --reason "..." --operator-comment 755 --candidate candidate.json --apply

``--plan`` is the default and writes no repository file. ``--apply`` writes the
class-specific files, the table, its hash pin and one bump receipt. The receipt
starts ``pending`` and becomes ``complete`` only through ``bump --complete``,
which re-runs the check and refuses while any dependent file is unfinished
(Amendment 1, A1.2).

The command is operator-only by convention plus receipt, never by a technical
lock (Amendment 1, A1.5). ``catalog.json`` stays the owner of
``catalog_version`` (A1.4); a catalog bump moves it and the table records only
the historical ``known_versions`` list.

Usage:
    python3 godot_walk/scripts/version_table.py bump --entry live_catalog ...
    python3 godot_walk/scripts/version_table.py bump --complete 2
"""

from __future__ import annotations

import datetime
import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from deterministic_json import (
    ROOT,
    DeterministicWriteError,
    canonical_bytes,
    repo_relative,
    sha256_bytes,
    sha256_file,
    write_deterministic,
)
from library_index import build_index_document, index_file_name
from version_table import (
    BUMP_RECEIPT_DIR,
    BUMP_STATES,
    CATALOG_PATH,
    PIN_SUFFIX,
    TABLE_PATH,
    VersionTableError,
    _bump_state,
    _display,
    _write_bytes,
    check,
    current_catalog_version,
    current_index,
    load_table,
    read_json,
    table_sha256,
    validate_document,
    version_key,
)

LIVE_CATALOG = "live_catalog"
SNAPSHOT_DIR = "godot_walk/room_catalog/catalog_snapshots"
INDEX_DIR = "godot_walk/room_catalog/library_index"
SCHEMA_DIR = "godot_walk/room_catalog/schemas"
MAP_DIR = "godot_walk/room_catalog/generative_maps"
VERSION_TOKEN = re.compile(r"\d+(?:\.\d+)+")
CHAIN_FAILURE_CODES = frozenset(
    {"leftover_chain_file", "missing_chain_file", "chain_drift"}
)
WORKER = "worker"
OPERATOR = "operator"


def _today() -> str:
    return datetime.datetime.now(tz=datetime.timezone.utc).date().isoformat()


def _table_target(root: Path, table_path: Path | None) -> Path:
    if table_path is None:
        return root / TABLE_PATH
    return table_path if table_path.is_absolute() else root / table_path


def _receipt_target(root: Path, table_version: int) -> Path:
    return root / BUMP_RECEIPT_DIR / f"{table_version}.json"


def _numeric_token(version: str) -> str | None:
    matches = VERSION_TOKEN.findall(version)
    return matches[-1] if matches else None


def _versioned_name(path: str, old_version: str, new_version: str) -> str:
    """Replace the old numeric version token in a file name with the new one."""
    old_token = _numeric_token(old_version)
    new_token = _numeric_token(new_version)
    if old_token is None or new_token is None:
        raise VersionTableError(
            f"Cannot derive a versioned file name from {old_version!r} and {new_version!r}"
        )
    if old_token not in Path(path).name:
        raise VersionTableError(
            f"{path} does not carry the current version token {old_token}"
        )
    name = Path(path).name.replace(old_token, new_token)
    return (Path(path).parent / name).as_posix()


def _entry_by_id(table: dict[str, Any], entry_id: str) -> dict[str, Any]:
    for entry in table["entries"]:
        if entry["id"] == entry_id:
            return entry
    raise VersionTableError(f"The version table has no entry {entry_id}")


def _refuse_known_version(
    known: dict[str, Any], class_: str, version: str, current: str
) -> None:
    values = known.get(class_, [])
    if not isinstance(values, list):
        raise VersionTableError(f"known_versions.{class_} must be an array")
    if version == current:
        raise VersionTableError(
            f"{class_} {version} is already the current version; a bump needs a new one"
        )
    if version in values:
        raise VersionTableError(
            f"{class_} {version} is already in known_versions; a version never has two contents"
        )


def _refuse_frozen(table: dict[str, Any], entry: dict[str, Any]) -> None:
    frozen = {record["path"] for record in table["frozen"]}
    for key in ("path", "canonical_path", "alias_path"):
        relative = entry.get(key)
        if relative in frozen:
            raise VersionTableError(f"{relative} is frozen and cannot be bumped")
    if entry.get("history_only") is True:
        raise VersionTableError(f"{entry['id']} is history_only and cannot be bumped")


def _refuse_pending(root: Path, table: dict[str, Any]) -> None:
    state = _bump_state(
        root,
        table,
        datetime.datetime.now(tz=datetime.timezone.utc).date(),
    )
    receipts = root / BUMP_RECEIPT_DIR
    if receipts.is_dir():
        for path in sorted(receipts.glob("*.json")):
            document = read_json(path)
            if isinstance(document, dict) and document.get("state") == "pending":
                raise VersionTableError(
                    f"A bump is already pending at table_version "
                    f"{document.get('table_version')}; complete it first (A1.2)"
                )
    if state["failures"]:
        raise VersionTableError(
            "The bump state is invalid: "
            + "; ".join(failure["code"] for failure in state["failures"])
        )


def _git_dirty(root: Path) -> list[str]:
    """Worktree paths git reports as changed, or an empty list outside git."""
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--show-toplevel"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    top = completed.stdout.strip()
    try:
        status = subprocess.run(
            ["git", "-C", top, "status", "--porcelain"],
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as error:
        raise VersionTableError(f"Cannot read the git worktree: {error}") from error
    base = Path(top)
    paths: list[str] = []
    for line in status.stdout.splitlines():
        if not line.strip():
            continue
        raw = line[3:]
        if " -> " in raw:
            raw = raw.split(" -> ", 1)[1]
        raw = raw.strip().strip('"')
        target = Path(raw)
        target = target if target.is_absolute() else base / target
        try:
            paths.append(repo_relative(target, base))
        except ValueError:
            paths.append(raw)
    return paths


def _refuse_dirty(root: Path, allowed: set[str]) -> None:
    unexpected = sorted(path for path in _git_dirty(root) if path not in allowed)
    if unexpected:
        raise VersionTableError(
            "The worktree is dirty outside the candidate and the files this bump writes: "
            + ", ".join(unexpected)
        )


def _read_candidate(candidate: Path, version: str) -> dict[str, Any]:
    document = read_json(candidate)
    if not isinstance(document, dict):
        raise VersionTableError("The candidate catalog is not a JSON object")
    catalog_id = document.get("catalog_id")
    catalog_version = document.get("catalog_version")
    if not isinstance(catalog_id, str) or not catalog_id:
        raise VersionTableError("The candidate catalog has no catalog_id")
    if not isinstance(catalog_version, str) or not catalog_version:
        raise VersionTableError("The candidate catalog has no catalog_version")
    if catalog_version != version:
        raise VersionTableError(
            f"The candidate catalog version {catalog_version} does not match --version {version}"
        )
    return document


def _preflight(candidate: Path, root: Path, issue: int) -> dict[str, Any]:
    """Run library_upgrade preflight against a throw-away report path."""
    from library_upgrade import preflight

    with tempfile.TemporaryDirectory(prefix="version-table-bump-") as directory:
        report, code = preflight(
            candidate,
            root=root,
            issue=issue,
            report_path=Path(directory) / "PREFLIGHT.json",
        )
    if code != 0:
        hazards = ", ".join(item["code"] for item in report.get("hazards", []))
        raise VersionTableError(f"The candidate catalog preflight stopped the bump: {hazards}")
    return report


def _json_document(data: bytes, label: str) -> Any:
    try:
        return json.loads(data)
    except json.JSONDecodeError as error:
        raise VersionTableError(f"{label} is not valid JSON") from error


def _file_item(path: str, action: str, data: bytes) -> dict[str, Any]:
    return {
        "path": path,
        "action": action,
        "sha256": sha256_bytes(data),
        "data": data,
    }


def _catalog_files(
    candidate: Path, candidate_document: dict[str, Any]
) -> list[dict[str, Any]]:
    data = candidate.read_bytes()
    catalog_id = candidate_document["catalog_id"]
    version = candidate_document["catalog_version"]
    snapshot_path = f"{SNAPSHOT_DIR}/{catalog_id}-{version}.json"
    index_document = build_index_document(
        candidate_document, snapshot_path, sha256_bytes(data)
    )
    index_data = canonical_bytes(index_document)
    index_path = f"{INDEX_DIR}/{index_file_name(index_document)}"
    return [
        _file_item(CATALOG_PATH.as_posix(), "update", data),
        _file_item(snapshot_path, "create", data),
        _file_item(index_path, "create", index_data),
    ]


def _schema_files(
    entry: dict[str, Any], new_version: str, root: Path, table: dict[str, Any]
) -> list[dict[str, Any]]:
    canonical_rel = entry.get("canonical_path")
    if not isinstance(canonical_rel, str):
        raise VersionTableError(f"{entry['id']} has no canonical_path")
    canonical = root / canonical_rel
    alias_rel = entry.get("alias_path", entry["path"])
    alias = root / alias_rel
    if not canonical.is_file() or not alias.is_file():
        raise VersionTableError(f"{entry['id']} is missing its canonical schema or alias")
    canonical_data = canonical.read_bytes()
    alias_data = alias.read_bytes()
    if canonical_data != alias_data and entry["class"] != "receipt_schema":
        raise VersionTableError(f"{entry['id']} alias differs from its canonical schema")
    document = _json_document(canonical_data, canonical_rel)
    _set_dotted(document, entry["version_field"], new_version)
    new_canonical_data = canonical_bytes(document)
    new_canonical_rel = _versioned_name(canonical_rel, entry["version"], new_version)
    if Path(new_canonical_rel).parent.as_posix() != Path(canonical_rel).parent.as_posix():
        raise VersionTableError(f"{entry['id']} canonical file must stay under {SCHEMA_DIR}")
    new_alias_data = new_canonical_data
    if entry["class"] == "receipt_schema":
        from version_table import receipt_issue_ids, receipt_schema_bytes

        new_alias_data = receipt_schema_bytes(
            new_canonical_data, receipt_issue_ids(root, table)
        )
    return [
        {
            "path": new_canonical_rel,
            "action": "create",
            "sha256": sha256_bytes(new_canonical_data),
            "data": new_canonical_data,
        },
        {
            "path": alias_rel,
            "action": "update",
            "sha256": sha256_bytes(new_alias_data),
            "data": new_alias_data,
        },
    ]


def _set_dotted(document: Any, pointer: str, value: Any) -> None:
    parts = pointer.split(".")
    current = document
    for part in parts[:-1]:
        if not isinstance(current, dict) or part not in current:
            raise VersionTableError(f"Cannot set {pointer}: {part} is missing")
        current = current[part]
    if not isinstance(current, dict):
        raise VersionTableError(f"Cannot set {pointer}: the parent is not an object")
    current[parts[-1]] = value


def _entry_paths(entry: dict[str, Any], root: Path) -> list[str]:
    if "path" in entry:
        return [entry["path"]]
    if "path_glob" in entry:
        return [repo_relative(path, root) for path in sorted(root.glob(entry["path_glob"]))]
    paths: list[str] = []
    for pattern in entry.get("path_globs", []):
        paths.extend(repo_relative(path, root) for path in sorted(root.glob(pattern)))
    return paths


def _versioned_entry_files(
    entry: dict[str, Any], new_version: str, root: Path
) -> list[dict[str, Any]]:
    files: list[dict[str, Any]] = []
    for relative in _entry_paths(entry, root):
        source = root / relative
        if not source.is_file():
            raise VersionTableError(f"{entry['id']} names a missing file: {relative}")
        data = source.read_bytes()
        if entry["version_field"] != "file_name":
            if not relative.endswith(".json"):
                raise VersionTableError(
                    f"{entry['id']} needs a JSON version field, not {relative}"
                )
            document = _json_document(data, relative)
            _set_dotted(document, entry["version_field"], new_version)
            data = canonical_bytes(document)
        path_version = _numeric_token(Path(relative).name)
        old_version = entry["version"] if path_version is None else path_version
        new_rel = _versioned_name(relative, old_version, new_version)
        if new_rel == relative:
            raise VersionTableError(f"{entry['id']} did not produce a new file name")
        files.append(
            {"path": new_rel, "action": "create", "sha256": sha256_bytes(data), "data": data}
        )
    if not files:
        raise VersionTableError(f"{entry['id']} has no file to bump")
    return files


CHAIN_ROW_FIELDS = {
    "module_acoustics": ("acoustics_version", "acoustics_file_version"),
    "surface_coverage": (None, "coverage_file_version"),
    "surface_mapping": (None, "mapping_file_version"),
}
FILE_VERSION = re.compile(r"[-_]v([0-9][0-9.]*)\.[A-Za-z0-9]+$")


def _file_version(path: str) -> str | None:
    match = FILE_VERSION.search(Path(path).name)
    return f"v{match.group(1)}" if match else None


def _update_chain_row(
    table: dict[str, Any],
    entry_id: str,
    version: str,
    files: list[dict[str, Any]],
) -> None:
    """Move the current chain row with a chain-file bump (Amendment 1, A1.3)."""
    if entry_id not in CHAIN_ROW_FIELDS:
        return
    version_field, file_field = CHAIN_ROW_FIELDS[entry_id]
    rows = [row for row in table.get("chain_releases", []) if row.get("current") is True]
    if len(rows) != 1:
        raise VersionTableError(
            f"{entry_id} needs exactly one current chain row; found {len(rows)}"
        )
    file_version = _file_version(files[0]["path"])
    if file_version is None:
        raise VersionTableError(f"Cannot derive a file version from {files[0]['path']}")
    if version_field is not None:
        rows[0][version_field] = version
    rows[0][file_field] = file_version


def _entry_changes(
    entry: dict[str, Any], new_version: str, files: list[dict[str, Any]]
) -> dict[str, Any]:
    changes: dict[str, Any] = {"version": new_version}
    if "canonical_path" in entry:
        canonical, alias = files[0], files[1]
        changes["canonical_path"] = canonical["path"]
        changes["sha256"] = canonical["sha256"]
        changes["alias_path"] = alias["path"]
        changes["alias_sha256"] = alias["sha256"]
        return changes
    if "path" in entry:
        inner = files[0]
        changes["path"] = inner["path"]
        changes["sha256"] = inner["sha256"]
        if "file_version" in entry:
            token = _numeric_token(new_version)
            if token is None:
                raise VersionTableError(f"Cannot derive a file_version from {new_version}")
            changes["file_version"] = f"v{token}"
        return changes
    return changes


SOURCE_DRAFT = "source_derived_draft"
KIT_DRAFT = "kit_derived_draft"
SOURCE_ACCEPTED = "source_accepted_metadata"
KIT_ACCEPTED = "kit_accepted_metadata"
COMMITTED_MAP = "committed_map"
MAP_FILL = "map_fill"
MAP_DRAWING = "map_drawing"
INTEGRATION_PROPOSAL = "integration_proposal"

# Artifacts bound to the live index that a bump makes stale. Each one needs a
# refresh (draft) or an operator accept (accepted metadata) before completion.
CURRENT_VIEW_CLASSES = frozenset({SOURCE_DRAFT, KIT_DRAFT, SOURCE_ACCEPTED, KIT_ACCEPTED})
MAP_CLASSES = frozenset({COMMITTED_MAP, MAP_FILL, MAP_DRAWING})
WORKER_CLASSES = frozenset({SOURCE_DRAFT, KIT_DRAFT})
OPERATOR_CLASSES = frozenset({SOURCE_ACCEPTED, KIT_ACCEPTED})


def _stage(artifact_class: str) -> str:
    if artifact_class in WORKER_CLASSES:
        return WORKER
    if artifact_class in OPERATOR_CLASSES:
        return OPERATOR
    return "refresh"


def _source_room_dir(relative: str) -> str | None:
    """`godot_walk/source_library/sources/<source>/rooms/<room>` for a room file."""
    parts = Path(relative).parts
    try:
        index = parts.index("sources")
    except ValueError:
        return None
    if len(parts) < index + 5 or parts[index + 2] != "rooms":
        return None
    return "/".join(parts[: index + 4])


def _kit_module_id(relative: str) -> str | None:
    name = Path(relative).name
    for suffix in (".accepted.json", ".json"):
        if name.endswith(suffix):
            name = name[: -len(suffix)]
            break
    if "-v" not in name:
        return None
    return name.rsplit("-v", 1)[0]


def _module_key(relative: str, artifact_class: str) -> tuple[str, str, str] | None:
    """(artifact class, kind, module) so each module is planned once per class."""
    if artifact_class in (SOURCE_DRAFT, SOURCE_ACCEPTED):
        room_dir = _source_room_dir(relative)
        return (artifact_class, "source", room_dir) if room_dir else None
    if artifact_class in (KIT_DRAFT, KIT_ACCEPTED):
        module_id = _kit_module_id(relative)
        return (artifact_class, "kit", module_id) if module_id else None
    return None


def _admitted_modules(root: Path) -> tuple[set[str], set[str]]:
    """Source room dirs and kit module ids the current library index admits."""
    _path, index, _sha = current_index(root)
    rooms: set[str] = set()
    kits: set[str] = set()
    for entry in index.get("modules", []):
        room_dir = entry.get("room_dir")
        module_id = entry.get("module_id")
        if room_dir:
            rooms.add(str(room_dir))
        elif isinstance(module_id, str):
            kits.add(module_id)
    return rooms, kits


def _is_admitted(
    key: tuple[str, str, str], source_rooms: set[str], kit_modules: set[str]
) -> bool:
    _class, kind, module = key
    return module in source_rooms if kind == "source" else module in kit_modules


def _path_version(relative: str) -> str:
    matches = VERSION_TOKEN.findall(Path(relative).name)
    return matches[-1] if matches else "0.0.0"


def _index_paths_by_sha(root: Path) -> dict[str, str]:
    return {
        sha256_file(path): path.as_posix()
        for path in sorted((root / INDEX_DIR).glob("*.json"))
    }


def _proposal_is_history(
    relative: str, root: Path, index_paths: dict[str, str]
) -> bool:
    """True while a proposal is immutable history (plan section 9.4, issue #307).

    The cited index must still be present and unchanged and the map it names
    must stay bound to that same index and snapshot. Such a proposal is
    `for_older_index`: the bump edits nothing and needs no decision.
    """
    try:
        record = read_json(root / relative)
    except (OSError, ValueError):
        return False
    if not isinstance(record, dict):
        return False
    digest = record.get("library_index_sha256")
    snapshot = record.get("catalog_snapshot_sha256")
    map_id = record.get("map_id")
    if (
        not isinstance(digest, str)
        or digest not in index_paths
        or not isinstance(snapshot, str)
        or not isinstance(map_id, str)
    ):
        return False
    try:
        map_record = read_json(root / MAP_DIR / f"{map_id}.json")
    except (OSError, ValueError):
        return False
    if not isinstance(map_record, dict):
        return False
    return (
        (map_record.get("library_index") or {}).get("sha256") == digest
        and (map_record.get("catalog_snapshot") or {}).get("sha256") == snapshot
    )


def _informational(groups: dict[str, Any], root: Path) -> dict[str, Any]:
    """Counts for the artifacts a bump leaves alone (plan sections 7.4 and 9.4)."""
    stale = list(groups.get("will_become_stale", [])) + list(
        groups.get("already_stale", [])
    )
    unbound = list(groups.get("unbound", []))

    def count(classes: frozenset[str], items: list[dict[str, Any]]) -> int:
        return len(
            {
                str(item.get("path", ""))
                for item in items
                if item.get("artifact_class") in classes and item.get("path")
            }
        )

    proposals = sorted(
        {
            str(item.get("path", ""))
            for item in stale
            if item.get("artifact_class") == INTEGRATION_PROPOSAL and item.get("path")
        }
    )
    index_paths = _index_paths_by_sha(root)
    history = [path for path in proposals if _proposal_is_history(path, root, index_paths)]
    attention = [path for path in proposals if path not in history]
    return {
        "for_older_index": {
            "committed_maps": count({COMMITTED_MAP}, stale),
            "map_fills": count({MAP_FILL}, stale),
            "proposals": len(history),
        },
        "never_edited": {"map_drawings": count({MAP_DRAWING}, unbound)},
        "needs_attention": {"proposals": attention},
    }


def _pending_from_preflight(
    report: dict[str, Any], root: Path
) -> tuple[list[str], list[dict[str, Any]], dict[str, Any]]:
    """The work a catalog bump really creates.

    Only the current view of an admitted module needs work: the newest draft
    and the current accepted record bound to the live index. Older records are
    history (#292, #309). Maps, fills, drawings and integration proposals are
    never edited by a bump (plan sections 7.4 and 9.4); they are reported as
    informational counts instead of pending work.
    """
    pending: list[str] = [TABLE_PATH.as_posix()]
    groups = report.get("groups", {})
    source_rooms, kit_modules = _admitted_modules(root)
    chosen: dict[tuple[str, str, str], tuple[str, str, str]] = {}
    for item in groups.get("will_become_stale", []):
        artifact_class = str(item.get("artifact_class", ""))
        path = str(item.get("path", ""))
        if artifact_class not in CURRENT_VIEW_CLASSES or not path:
            continue
        key = _module_key(path, artifact_class)
        if key is None or not _is_admitted(key, source_rooms, kit_modules):
            continue
        current = chosen.get(key)
        if current is None or version_key(_path_version(path)) > version_key(current[0]):
            chosen[key] = (_path_version(path), path, artifact_class)
    work: list[dict[str, Any]] = []
    for _version, path, artifact_class in sorted(chosen.values(), key=lambda item: item[1]):
        pending.append(path)
        work.append({"path": path, "class": artifact_class, "stage": _stage(artifact_class)})
    return pending, work, _informational(groups, root)


def build_plan(
    entry_id: str,
    version: str,
    issue: int,
    reason: str,
    operator_comment: int,
    candidate: Path | None = None,
    root: Path = ROOT,
    table_path: Path | None = None,
) -> dict[str, Any]:
    """Build one bump plan without writing a repository file."""
    if not isinstance(operator_comment, int) or operator_comment < 1:
        raise VersionTableError(
            "bump needs the operator comment id that approves it; 0 is a placeholder"
        )
    if not isinstance(issue, int) or issue < 1:
        raise VersionTableError("bump needs a positive --issue")
    if not reason.strip():
        raise VersionTableError("bump needs a --reason")
    if not version:
        raise VersionTableError("bump needs a --version")
    target = _table_target(root, table_path)
    table = load_table(target, root)
    if table.get("approved_by") != "operator":
        raise VersionTableError("bump refuses a table that is not approved_by operator")
    _refuse_pending(root, table)

    is_catalog = entry_id == LIVE_CATALOG
    if is_catalog and candidate is None:
        raise VersionTableError("a live_catalog bump needs --candidate")
    entry: dict[str, Any] | None = None
    if not is_catalog:
        entry = _entry_by_id(table, entry_id)
        _refuse_frozen(table, entry)

    preflight_report: dict[str, Any] | None = None
    files: list[dict[str, Any]] = []
    pending: list[str] = []
    work: list[dict[str, Any]] = []
    informational: dict[str, Any] = {}
    known = table.get("known_versions", {})
    update_paths: set[str] = set()
    candidate_version: str | None = None
    if candidate is not None:
        if is_catalog:
            candidate_document = _read_candidate(candidate, version)
        else:
            candidate_document = read_json(candidate)
            if not isinstance(candidate_document, dict):
                raise VersionTableError("The candidate catalog is not a JSON object")
        if candidate_document.get("catalog_id") != table["catalog_id"]:
            raise VersionTableError(
                f"The candidate catalog_id {candidate_document.get('catalog_id')} "
                f"does not match the table {table['catalog_id']}"
            )
        candidate_version = candidate_document.get("catalog_version")
        if not isinstance(candidate_version, str) or not candidate_version:
            raise VersionTableError("The candidate catalog has no catalog_version")
        _refuse_known_version(
            known, LIVE_CATALOG, candidate_version, current_catalog_version(root)
        )
        files.extend(_catalog_files(candidate, candidate_document))
        update_paths.add(CATALOG_PATH.as_posix())
        preflight_report = _preflight(candidate, root, issue)
        pending, work, informational = _pending_from_preflight(preflight_report, root)

    new_table = json.loads(json.dumps(table))
    known = new_table.setdefault("known_versions", {})
    if candidate_version is not None:
        versions = known.setdefault(LIVE_CATALOG, [])
        if candidate_version not in versions:
            versions.append(candidate_version)
    if is_catalog:
        if preflight_report is None:
            raise VersionTableError("a live_catalog bump needs --candidate")
    else:
        assert entry is not None
        current_version = entry["version"]
        _refuse_known_version(known, entry["class"], version, current_version)
        if version_key(version) <= version_key(current_version):
            raise VersionTableError(
                f"{entry_id} must move forward from {current_version} to a newer version"
            )
        current_entry = _entry_by_id(new_table, entry_id)
        if "canonical_path" in current_entry:
            entry_files = _schema_files(current_entry, version, root, table)
            update_paths.add(str(current_entry.get("alias_path", current_entry["path"])))
        else:
            entry_files = _versioned_entry_files(current_entry, version, root)
        files.extend(entry_files)
        current_entry.update(_entry_changes(current_entry, version, entry_files))
        _update_chain_row(new_table, entry_id, version, entry_files)
        versions = known.setdefault(entry["class"], [])
        if version not in versions:
            versions.append(version)

    new_table["table_version"] = table["table_version"] + 1
    new_table["comment_id"] = operator_comment
    new_table["issue"] = issue
    new_table["date"] = _today()
    validate_document(new_table, root)

    receipt_rel = _receipt_target(root, new_table["table_version"]).relative_to(root).as_posix()
    old_sha = table_sha256(target, root)
    new_table_data = canonical_bytes(new_table)
    table_rel = _display(target, root)
    if not (root / table_rel).resolve().is_relative_to(root.resolve()):
        raise VersionTableError("The version table must live below the repository root")
    pin_rel = table_rel + PIN_SUFFIX
    pin_data = f"{sha256_bytes(new_table_data)}  {target.name}\n".encode()
    table_files = [
        _file_item(table_rel, "update", new_table_data),
        _file_item(pin_rel, "update", pin_data),
    ]
    update_paths.update(item["path"] for item in table_files)
    receipt = {
        "schema_version": 1,
        "table_version": new_table["table_version"],
        "previous_table_version": table["table_version"],
        "state": "pending",
        "date": _today(),
        "issue": issue,
        "operator_comment": operator_comment,
        "reason": reason,
        "entry": {
            "id": entry_id,
            "class": LIVE_CATALOG if is_catalog else entry["class"],
            "old_version": None if is_catalog else entry["version"],
            "new_version": version,
        },
        "old_table_sha256": old_sha,
        "new_table_sha256": sha256_bytes(new_table_data),
        "files": [
            {
                "path": item["path"],
                "action": item["action"],
                "sha256": item["sha256"],
            }
            for item in files + table_files
        ],
        "pending": pending,
        "pending_work": work,
        "informational": informational,
    }
    receipt_data = canonical_bytes(receipt)
    receipt_files = [_file_item(receipt_rel, "create", receipt_data)]
    allowed = {item["path"] for item in files + table_files + receipt_files}
    if candidate is not None:
        try:
            allowed.add(repo_relative(candidate, root))
        except ValueError:
            pass
    return {
        "command": "bump",
        "applied": False,
        "entry": entry_id,
        "class": LIVE_CATALOG if is_catalog else entry["class"],
        "old_version": None if is_catalog else entry["version"],
        "new_version": version,
        "table_version_before": table["table_version"],
        "table_version_after": new_table["table_version"],
        "files": files + table_files + receipt_files,
        "receipt": receipt,
        "receipt_path": receipt_rel,
        "pending": pending,
        "pending_work": work,
        "informational": informational,
        "pending_worker": [item["path"] for item in work if item["stage"] == WORKER],
        "pending_operator": [item["path"] for item in work if item["stage"] == OPERATOR],
        "allowed_paths": allowed,
        "update_paths": update_paths,
        "old_table_sha256": old_sha,
    }


def _write_file(root: Path, item: dict[str, Any], allow_update: bool = False) -> None:
    target = root / item["path"]
    if target.is_symlink():
        raise VersionTableError(f"Refusing to write through a symlink: {item['path']}")
    if target.is_file():
        existing = target.read_bytes()
        if existing == item["data"]:
            return
        if not allow_update:
            raise VersionTableError(
                f"Refusing to write new bytes at existing path {item['path']}"
            )
        _write_bytes(target, item["data"])
        return
    try:
        write_deterministic(target, item["data"])
    except DeterministicWriteError as error:
        raise VersionTableError(str(error)) from error


def _rewrite_receipt(root: Path, plan: dict[str, Any], pending: list[str]) -> None:
    receipt = dict(plan["receipt"])
    receipt["pending"] = pending
    target = root / plan["receipt_path"]
    _write_bytes(target, canonical_bytes(receipt))


def _chain_pending(failures: list[dict[str, Any]]) -> list[str]:
    return sorted(
        {
            failure["path"]
            for failure in failures
            if failure["code"] in CHAIN_FAILURE_CODES and failure["code"] != "pending"
        }
    )


def apply_bump(
    entry_id: str,
    version: str,
    issue: int,
    reason: str,
    operator_comment: int,
    candidate: Path | None = None,
    root: Path = ROOT,
    table_path: Path | None = None,
) -> dict[str, Any]:
    """Apply one planned bump and write its receipt in the ``pending`` state."""
    plan = build_plan(
        entry_id, version, issue, reason, operator_comment, candidate, root, table_path
    )
    if candidate is not None:
        try:
            plan["allowed_paths"].add(repo_relative(candidate, root))
        except ValueError:
            pass
    _refuse_dirty(root, plan["allowed_paths"])
    before = check(root=root, table_path=table_path)
    if before["exit_code"] != 0:
        raise VersionTableError(
            "The table check does not pass before the bump: "
            + ", ".join(failure["code"] for failure in before["failures"])
        )

    for item in plan["files"]:
        _write_file(root, item, allow_update=item["path"] in plan["update_paths"])
    plan["applied"] = True
    after = check(root=root, table_path=table_path)
    if plan["class"] == LIVE_CATALOG and after["exit_code"] != 0:
        extra = _chain_pending(after["failures"])
        if extra:
            pending = sorted(set(plan["pending"]) | set(extra))
            _rewrite_receipt(root, plan, pending)
            plan["pending"] = pending
            after = check(root=root, table_path=table_path)
    plan["check"] = after
    plan["exit_code"] = after["exit_code"]
    return plan


def complete_bump(
    table_version: int, root: Path = ROOT, table_path: Path | None = None
) -> dict[str, Any]:
    """Mark one pending receipt complete after the check proves every file is done."""
    target = _receipt_target(root, table_version)
    if not target.is_file():
        raise VersionTableError(f"No bump receipt for table_version {table_version}")
    receipt = read_json(target)
    if not isinstance(receipt, dict):
        raise VersionTableError(f"Bump receipt is not an object: {_display(target, root)}")
    if receipt.get("state") not in BUMP_STATES:
        raise VersionTableError(f"Bump receipt has an unknown state: {receipt.get('state')!r}")
    if receipt.get("state") == "complete":
        return {"command": "bump --complete", "table_version": table_version, "state": "complete"}
    table = load_table(root=root)
    if receipt.get("table_version") != table["table_version"]:
        raise VersionTableError(
            f"Bump receipt {table_version} is not the current table_version "
            f"{table['table_version']}"
        )
    block = check(root=root, table_path=table_path)
    unfinished = [failure for failure in block["failures"] if failure["code"] == "pending"]
    if block["exit_code"] != 0 or unfinished:
        codes = sorted({failure["code"] for failure in block["failures"]})
        raise VersionTableError(
            "The bump cannot complete while the check reports "
            + ", ".join(codes or ["pending"])
        )
    receipt["state"] = "complete"
    receipt["completed_date"] = _today()
    _write_bytes(target, canonical_bytes(receipt))
    return {
        "command": "bump --complete",
        "table_version": table_version,
        "state": "complete",
        "receipt": _display(target, root),
    }


def public_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """Strip in-memory bytes so a plan prints as JSON."""
    return {
        key: value
        for key, value in plan.items()
        if key not in ("files", "allowed_paths", "update_paths")
    } | {
        "files": [
            {"path": item["path"], "action": item["action"], "sha256": item["sha256"]}
            for item in plan["files"]
        ]
    }
