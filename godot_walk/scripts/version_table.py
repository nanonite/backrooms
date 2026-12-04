"""Load the global version table (issue #295, plan section 5).

The table at ``godot_walk/room_catalog/version_table.json`` is the single source
for the current version of every versioned artifact. The operator owns it. This
module reads and validates the table, exposes the adoption command, runs the
consistency check (phase 2) and dispatches the single bump command (phase 6a)
and its worker refresh, accept-script and operator batch-accept modes (phases
6b and 8). It writes no file unless ``adopt --apply``, ``bump --apply``,
``bump --refresh``, ``bump --accept-script``, ``bump --complete`` or
``accept-pending`` is called.

``catalog.json`` owns ``catalog_version`` (Amendment 1, A1.4). The table never
stores a copy: ``current_catalog_version`` reads the catalog and
``current_index`` derives the index path from that value. The
``library_index_generator`` entry stores the index generator version only and
``resolve_entry`` fills its path from ``current_index`` (Amendment 2, G1).

Usage:
    python3 godot_walk/scripts/version_table.py show
    python3 godot_walk/scripts/version_table.py adopt --dry-run
    python3 godot_walk/scripts/version_table.py adopt --apply --comment-id <id>
    python3 godot_walk/scripts/version_table.py check [--report <path>]
    python3 godot_walk/scripts/version_table.py literals [--report <path>]
    python3 godot_walk/scripts/version_table.py staged [--report <path>]
    python3 godot_walk/scripts/version_table.py bump --entry <id> ... [--plan|--apply]
    python3 godot_walk/scripts/version_table.py bump --refresh <table_version>
    python3 godot_walk/scripts/version_table.py bump --accept-script <table_version>
    python3 godot_walk/scripts/version_table.py bump --complete <table_version>
    python3 godot_walk/scripts/version_table.py accept-pending --issue <n> --reason "<text>" --operator-comment <id> [--dry-run]
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parent))

from deterministic_json import (
    ROOT,
    canonical_bytes,
    repo_relative,
    sha256_bytes,
    sha256_file,
)

TABLE_PATH = Path("godot_walk/room_catalog/version_table.json")
SCHEMA_PATH = Path("godot_walk/room_catalog/version_table.schema.json")
CATALOG_PATH = Path("godot_walk/room_catalog/catalog.json")
INDEX_DIR = Path("godot_walk/room_catalog/library_index")
SCRIPT_DIR = Path("godot_walk/scripts")
PIN_SUFFIX = ".sha256"
INDEX_LITERAL_PATTERN = re.compile(
    r"godot_psx_room_kit-[0-9]+\.[0-9]+\.[0-9]+\.json"
)
CATALOG_VERSION_LITERAL_PATTERN = re.compile(
    r"catalog_version[\"']?\s*[:=]\s*[\"']([0-9]+\.[0-9]+\.[0-9]+)[\"']"
)
NEVER = "never"
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PHASE_LABEL_PATTERN = re.compile(r"^phase-[0-9]+[a-z]?$")
FILE_NAME_VERSION = re.compile(r"_v([0-9][0-9A-Za-z._-]*)\.[A-Za-z0-9]+$")
FILE_TOKEN_PATTERN = re.compile(r"[-_]v([0-9][0-9.]*)\.[A-Za-z0-9]+$")
RECEIPT_DIR = Path("godot_walk/room_catalog/operator_approval_receipts")
BUMP_RECEIPT_DIR = Path("godot_walk/room_catalog/version_table_receipts")
BUMP_STATES = ("pending", "complete")
PENDING_MAX_AGE_DAYS = 7
RUNTIME_LAYER = "runtime_layer"
PROCESS_CONTRACT = "process_contract"
# Consts that belong to the runtime-layer and process-contract classes in plan
# section 4.8. A new const in one of these families must be classified.
TRACKED_CONST_SUFFIXES = (
    "LAYER_VERSION",
    "CONTRACT_VERSION",
    "LABEL_VERSION",
    "PREFERENCE_VERSION",
    "SPEC_VERSION",
    "SAVE_VERSION",
    "CACHE_KEY_VERSION",
    "ALGORITHM_VERSION",
    "INDEX_SCHEMA_VERSION",
    "REPORT_VERSION",
)
# Consts that describe a tool or a policy, not a committed artifact. They are
# admitted only through an excluded_classes[] member with a reason.
EXCLUDED_CONST_SUFFIXES = (
    "SCRIPT_VERSION",
    "TOOL_VERSION",
    "PREPROCESSING_VERSION",
    "POLICY_VERSION",
)
PYTHON_CONST_ASSIGNMENT = re.compile(
    r"^([A-Z][A-Z0-9_]*VERSION[A-Z0-9_]*)\s*=\s*"
    r"(?:\"([^\"\n]*)\"|'([^'\n]*)'|([0-9]+))\s*(?:#.*)?$",
    re.MULTILINE,
)
RECEIPT_ENUM_POINTERS = (
    "properties.issue_id.enum",
    "properties.source.properties.issue_id.enum",
)
RECEIPT_ENUM_PATTERN = re.compile(rb'("issue_id":\s*\{"enum":\s*)\[[^\]]*\]')


class VersionTableError(ValueError):
    """The table, or one request against it, violates the table contract."""


def read_json(path: Path) -> Any:
    """Read one JSON document, or fail with the table error type."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise VersionTableError(f"File is unreadable: {path}") from error
    except json.JSONDecodeError as error:
        raise VersionTableError(f"File is not valid JSON: {path}") from error


def load_schema(root: Path = ROOT) -> dict[str, Any]:
    """Read the table schema. A missing schema is a hard error."""
    document = read_json(root / SCHEMA_PATH)
    if not isinstance(document, dict):
        raise VersionTableError(f"Table schema is not an object: {SCHEMA_PATH.as_posix()}")
    return document


def entry_classes(root: Path = ROOT) -> tuple[str, ...]:
    """The classes an entry may carry, read from the schema enum."""
    schema = load_schema(root)
    values = schema["$defs"]["entry"]["properties"]["class"]["enum"]
    return tuple(values)


def validate_document(document: Any, root: Path = ROOT) -> dict[str, Any]:
    """Validate one table document and return it. Fails on the first problem.

    Catalog-derived entry paths are filled in before the schema runs (Amendment
    2, G1): the stored table names the generator version only and the loader
    supplies the current index path. The document itself is returned unchanged.
    """
    if not isinstance(document, dict):
        raise VersionTableError("The version table must be a JSON object")
    classes = set(entry_classes(root))
    entries = document.get("entries")
    if not isinstance(entries, list):
        raise VersionTableError("The version table needs an entries array")
    seen: set[str] = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise VersionTableError("Every table entry must be a JSON object")
        entry_id = entry.get("id")
        if entry_id in seen:
            raise VersionTableError(f"Duplicate entry id: {entry_id}")
        seen.add(entry_id)
        if entry.get("class") not in classes:
            raise VersionTableError(
                f"Unknown class in entry {entry_id}: {entry.get('class')}"
            )
    schema = load_schema(root)
    resolved = {**document, "entries": resolve_entries(entries, root)}
    problems = list(Draft202012Validator(schema).iter_errors(resolved))
    if problems:
        first = problems[0]
        raise VersionTableError(
            f"Version table fails {SCHEMA_PATH.as_posix()} at "
            f"{first.json_path}: {first.message}"
        )
    return document


def _table_target(path: Path | None, root: Path) -> Path:
    if path is None:
        return root / TABLE_PATH
    return path if path.is_absolute() else root / path


def load_table(path: Path | None = None, root: Path = ROOT) -> dict[str, Any]:
    """Read and validate the version table. There is no fallback."""
    target = _table_target(path, root)
    if not target.is_file() or target.is_symlink():
        raise VersionTableError(f"Version table is missing: {_display(target, root)}")
    return validate_document(read_json(target), root)


def table_sha256(path: Path | None = None, root: Path = ROOT) -> str | None:
    """Hash the table, or return None when it does not exist yet."""
    target = _table_target(path, root)
    if not target.is_file() or target.is_symlink():
        return None
    return sha256_file(target)


def current_catalog_version(root: Path = ROOT) -> str:
    """The catalog version that ``catalog.json`` owns (Amendment 1, A1.4)."""
    catalog = read_json(root / CATALOG_PATH)
    version = catalog.get("catalog_version") if isinstance(catalog, dict) else None
    if not isinstance(version, str) or not version:
        raise VersionTableError(f"{CATALOG_PATH.as_posix()} has no catalog_version")
    return version


def current_index(root: Path = ROOT) -> tuple[Path, dict[str, Any], str]:
    """The index path, document and hash derived from the current catalog version."""
    catalog = read_json(root / CATALOG_PATH)
    if not isinstance(catalog, dict):
        raise VersionTableError(f"{CATALOG_PATH.as_posix()} is not an object")
    catalog_id = catalog.get("catalog_id")
    version = current_catalog_version(root)
    if not isinstance(catalog_id, str) or not catalog_id:
        raise VersionTableError(f"{CATALOG_PATH.as_posix()} has no catalog_id")
    path = root / INDEX_DIR / f"{catalog_id}-{version}.json"
    if not path.is_file():
        raise VersionTableError(
            f"No library index for catalog {catalog_id} {version}: {_display(path, root)}"
        )
    document = read_json(path)
    if not isinstance(document, dict):
        raise VersionTableError(f"Library index is not an object: {_display(path, root)}")
    return path, document, sha256_file(path)


def current_chain_release(
    table: dict[str, Any] | None = None, root: Path = ROOT
) -> dict[str, Any]:
    """The single ``chain_releases[]`` row with ``current: true``."""
    document = load_table(root=root) if table is None else table
    rows = document.get("chain_releases")
    if not isinstance(rows, list):
        raise VersionTableError("The version table needs a chain_releases array")
    current = [row for row in rows if row.get("current") is True]
    if len(current) != 1:
        raise VersionTableError(
            f"chain_releases must hold exactly one current row; found {len(current)}"
        )
    return current[0]


def current_chain_file_version(
    field: str,
    table: dict[str, Any] | None = None,
    root: Path = ROOT,
) -> str:
    """One file token from the current chain row (``v5``, ``v0.8.0``)."""
    value = current_chain_release(table, root).get(field)
    if not isinstance(value, str) or not value:
        raise VersionTableError(f"The current chain row has no {field}")
    return value


INDEX_ENTRY_CLASS = "library_index_generator"
HISTORY_READERS_KEY = "history_readers"


def history_reader_rows(table: dict[str, Any]) -> tuple[dict[str, Any], ...]:
    """The recorded history readers, empty when the table carries none."""
    rows = table.get(HISTORY_READERS_KEY, [])
    if not isinstance(rows, list):
        raise VersionTableError("The version table history_readers must be an array")
    return tuple(rows)


def history_reader_index(
    script: str,
    root: Path = ROOT,
    table: dict[str, Any] | None = None,
) -> Path:
    """The historical index one history-only script reads, from the table.

    The table is the only source for a history builder's index (phase 9). A
    script must have exactly one row, the artifact must exist and its own
    ``catalog_version`` must equal the recorded value. A row that names the
    current index is refused: a history reader never reads the live index.
    """
    document = load_table(root=root) if table is None else table
    rows = [row for row in history_reader_rows(document) if row["path"] == script]
    if len(rows) != 1:
        raise VersionTableError(
            f"History reader {script} needs exactly one table row; found {len(rows)}"
        )
    row = rows[0]
    artifact = root / row["artifact"]
    if not artifact.is_file():
        raise VersionTableError(f"History artifact is missing: {row['artifact']}")
    recorded = read_json(artifact)
    found = recorded.get("catalog_version") if isinstance(recorded, dict) else None
    if found != row["catalog_version"]:
        raise VersionTableError(
            f"{row['artifact']} names catalog {found}, not the recorded "
            f"{row['catalog_version']}"
        )
    if found == current_catalog_version(root):
        raise VersionTableError(
            f"{row['artifact']} is the current index; a history reader must not read it"
        )
    return artifact


def resolve_entry(entry: dict[str, Any], root: Path = ROOT) -> dict[str, Any]:
    """One entry with its catalog-derived path filled in from ``current_index``.

    The ``library_index_generator`` entry stores the generator version only
    (Amendment 2, G1). Its path is derived here so a catalog bump moves the
    entry without a second stored copy of ``catalog_version`` (A1.4). Every
    other entry is returned unchanged.
    """
    if entry.get("class") != INDEX_ENTRY_CLASS:
        return entry
    path, _, _ = current_index(root)
    resolved = {
        key: value
        for key, value in entry.items()
        if key not in ("path", "path_glob", "path_globs")
    }
    resolved["path"] = _display(path, root)
    return resolved


def resolve_entries(
    entries: list[dict[str, Any]], root: Path = ROOT
) -> list[dict[str, Any]]:
    """Apply ``resolve_entry`` to every entry in order."""
    return [resolve_entry(entry, root) for entry in entries]


def approval_issues(table: dict[str, Any]) -> tuple[int, ...]:
    """The operator-approved receipt issue ids recorded in the table.

    Plan section 10.1 moves the receipt ``issue_id`` enum to
    ``approval_issues[]`` in the table. The list is the only source for an
    approved issue; a missing or malformed list fails closed.
    """
    issues = table.get("approval_issues")
    if not isinstance(issues, list) or not issues:
        raise VersionTableError("The version table needs a non-empty approval_issues array")
    values: set[int] = set()
    for issue in issues:
        if isinstance(issue, bool) or not isinstance(issue, int) or issue < 1:
            raise VersionTableError(f"approval_issues holds an invalid issue id: {issue!r}")
        if issue in values:
            raise VersionTableError(f"approval_issues repeats issue id: {issue}")
        values.add(issue)
    return tuple(sorted(values))


def _receipt_file_issue_ids(root: Path) -> frozenset[int]:
    directory = root / RECEIPT_DIR
    if not directory.is_dir():
        raise VersionTableError(f"Receipt directory is missing: {RECEIPT_DIR.as_posix()}")
    issues: set[int] = set()
    for path in sorted(directory.glob("*.json")):
        document = read_json(path)
        issue = document.get("issue_id") if isinstance(document, dict) else None
        if isinstance(issue, bool) or not isinstance(issue, int) or issue < 1:
            raise VersionTableError(f"Receipt has no issue_id: {_display(path, root)}")
        issues.add(issue)
    if not issues:
        raise VersionTableError(f"Receipt directory has no receipts: {RECEIPT_DIR.as_posix()}")
    return frozenset(issues)


def receipt_issue_ids(
    root: Path = ROOT, table: dict[str, Any] | None = None
) -> tuple[int, ...]:
    """Generate the receipt issue list from the receipt files and the table.

    The table records the approved ids and the committed receipts must name
    exactly the same ids. A mismatch fails closed instead of guessing.
    """
    if table is None:
        table = load_table(root=root)
    approved = approval_issues(table)
    observed = _receipt_file_issue_ids(root)
    if set(approved) != observed:
        missing = sorted(observed - set(approved))
        extra = sorted(set(approved) - observed)
        raise VersionTableError(
            "Receipt issues disagree with the table: "
            f"receipts without a table row {missing}, table rows without a receipt {extra}"
        )
    return approved


def receipt_schema_bytes(source: bytes, issue_ids: tuple[int, ...]) -> bytes:
    """Rewrite both generated receipt enums in one schema document.

    Only the two ``issue_id`` enum arrays change; every other byte of the
    canonical file is preserved, so a generation over unchanged receipts is
    byte-identical to the committed alias.
    """
    enum = b"[" + b", ".join(str(issue).encode("ascii") for issue in issue_ids) + b"]"

    def replace(match: re.Match[bytes]) -> bytes:
        return match.group(1) + enum

    generated, count = RECEIPT_ENUM_PATTERN.subn(replace, source)
    if count != len(RECEIPT_ENUM_POINTERS):
        raise VersionTableError(
            f"Receipt schema needs {len(RECEIPT_ENUM_POINTERS)} generated issue_id enums; "
            f"found {count}"
        )
    return generated


def schema_alias_bytes(
    entry: dict[str, Any],
    root: Path = ROOT,
    table: dict[str, Any] | None = None,
) -> bytes:
    """Generate the canonical bytes for one entry with a canonical schema.

    The canonical file is the source once it exists; the alias supplies the
    bytes before the first generation. A receipt schema has its two
    ``issue_id`` enums generated from the receipt files and the table.
    """
    canonical = root / entry["canonical_path"]
    source = canonical if canonical.is_file() else root / entry["path"]
    try:
        data = source.read_bytes()
    except OSError as error:
        raise VersionTableError(f"Cannot read schema source: {source}") from error
    if entry["class"] != "receipt_schema":
        return data
    return receipt_schema_bytes(data, receipt_issue_ids(root, table))


def write_schema_aliases(
    root: Path = ROOT,
    table: dict[str, Any] | None = None,
    apply: bool = False,
) -> list[dict[str, Any]]:
    """Generate canonical schema files and their byte-identical aliases.

    Returns one record per schema entry: ``canonical_path``, ``alias_path`` and
    ``sha256``. ``apply=False`` writes nothing; ``apply=True`` writes both
    copies. The alias is always a byte copy of the canonical file.
    """
    if table is None:
        table = load_table(root=root)
    records: list[dict[str, Any]] = []
    for entry in table["entries"]:
        if "canonical_path" not in entry:
            continue
        alias_rel = entry.get("alias_path", entry["path"])
        data = schema_alias_bytes(entry, root, table)
        canonical = root / entry["canonical_path"]
        alias = root / alias_rel
        if apply:
            _write_bytes(canonical, data)
            _write_bytes(alias, data)
        records.append(
            {
                "canonical_path": entry["canonical_path"],
                "alias_path": alias_rel,
                "sha256": sha256_bytes(data),
                "written": apply,
            }
        )
    return records



def resolved_table(table: dict[str, Any], root: Path = ROOT) -> dict[str, Any]:
    """A copy of the table whose entries carry their catalog-derived paths."""
    return {**table, "entries": resolve_entries(table["entries"], root)}


def version_key(version: str) -> tuple[tuple[int, int | str], ...]:
    """Sort key that puts numeric version chunks before textual ones."""
    parts: list[tuple[int, int | str]] = []
    for chunk in re.split(r"[._-]", version):
        parts.append((0, int(chunk)) if chunk.isdigit() else (1, chunk))
    return tuple(parts)


def proposed_table(root: Path = ROOT) -> dict[str, Any]:
    """Build the table that ``adopt`` would write. This writes nothing."""
    from version_table_adopt import build_proposed_table

    return build_proposed_table(root)


def apply_baseline(
    comment_id: int | None,
    root: Path = ROOT,
    table_path: Path | None = None,
) -> dict[str, Any]:
    """Write the baseline table and its hash pin at ``table_version 1``.

    ``comment_id`` is the real operator comment that authorises the baseline.
    The placeholder ``0`` is refused (issue #321). An existing baseline is not
    replaced; a bump moves the table (phase 6).
    """
    if isinstance(comment_id, bool) or not isinstance(comment_id, int) or comment_id < 1:
        raise VersionTableError(
            "adopt --apply needs the operator comment id that approves the baseline; "
            "0 is a placeholder"
        )
    target = _table_target(table_path, root)
    existing = _existing_document(target)
    if existing is not None and existing.get("entries"):
        raise VersionTableError(
            f"{_display(target, root)} already holds a baseline at table_version "
            f"{existing.get('table_version')}; only a bump moves the table"
        )
    document = dict(proposed_table(root))
    document["comment_id"] = comment_id
    validate_document(document, root)
    data = canonical_bytes(document)
    _write_bytes(target, data)
    _write_bytes(
        _pin_target(target), f"{sha256_bytes(data)}  {target.name}\n".encode()
    )
    return document


def table_bump(
    issue: int,
    reason: str,
    operator_comment: int,
    root: Path = ROOT,
    table_path: Path | None = None,
    apply: bool = False,
    document: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Bump ``table_version`` for a table-only classification change.

    A runtime-layer or process-contract row does not change an artifact version,
    but the table still moves as one reviewed edit. ``apply=False`` returns the
    plan and writes nothing; ``apply=True`` writes the table, its pin and a
    complete bump receipt through the same deterministic helpers as ``adopt``
    and an artifact bump. No catalog file is touched.

    ``document`` is the pre-bump table content when the caller made the row
    edits in memory. It keeps ``old_table_sha256`` at the committed state
    instead of an intermediate on-disk copy.
    """
    if isinstance(issue, bool) or not isinstance(issue, int) or issue < 1:
        raise VersionTableError("a table bump needs a positive --issue")
    approved = isinstance(operator_comment, int) and not isinstance(
        operator_comment, bool
    )
    if not approved or operator_comment < 1:
        raise VersionTableError(
            "a table bump needs the operator comment id that approves it; "
            "0 is a placeholder"
        )
    if not reason.strip():
        raise VersionTableError("a table bump needs a --reason")
    target = _table_target(table_path, root)
    table = load_table(target, root)
    updated = json.loads(json.dumps(table if document is None else document))
    if updated.get("table_version") != table["table_version"]:
        raise VersionTableError(
            "A table bump document must start from the current table_version"
        )
    updated["table_version"] = table["table_version"] + 1
    updated["issue"] = issue
    updated["comment_id"] = operator_comment
    updated["date"] = datetime.datetime.now(tz=datetime.timezone.utc).date().isoformat()
    validate_document(updated, root)
    data = canonical_bytes(updated)
    table_rel = _display(target, root)
    pin_rel = table_rel + PIN_SUFFIX
    pin_data = f"{sha256_bytes(data)}  {target.name}\n".encode()
    receipt_rel = (BUMP_RECEIPT_DIR / f"{updated['table_version']}.json").as_posix()
    receipt_target = root / receipt_rel
    if receipt_target.exists():
        raise VersionTableError(
            f"A bump receipt already exists at {receipt_rel}; a version never has two bumps"
        )
    receipt = {
        "schema_version": 1,
        "table_version": updated["table_version"],
        "previous_table_version": table["table_version"],
        "state": "complete",
        "date": updated["date"],
        "completed_date": updated["date"],
        "issue": issue,
        "operator_comment": operator_comment,
        "reason": reason,
        "entry": {
            "id": "version_table",
            "class": "version_table",
            "old_version": table["table_version"],
            "new_version": updated["table_version"],
        },
        "old_table_sha256": table_sha256(target, root),
        "new_table_sha256": sha256_bytes(data),
        "files": [
            {"path": table_rel, "action": "update", "sha256": sha256_bytes(data)},
            {"path": pin_rel, "action": "update", "sha256": sha256_bytes(pin_data)},
        ],
        "pending": [],
        "pending_work": [],
        "informational": {},
    }
    result = {
        "command": "bump --table",
        "applied": apply,
        "table_version_before": table["table_version"],
        "table_version_after": updated["table_version"],
        "files": [item["path"] for item in receipt["files"]],
        "receipt": receipt_rel,
        "receipt_document": receipt,
    }
    if not apply:
        return result
    _write_bytes(target, data)
    _write_bytes(_pin_target(target), pin_data)
    _write_bytes(receipt_target, canonical_bytes(receipt))
    after = check(root=root, table_path=table_path)
    result["check"] = after
    result["exit_code"] = after["exit_code"]
    return result


def _existing_document(target: Path) -> dict[str, Any] | None:
    if not target.is_file() or target.is_symlink():
        return None
    document = read_json(target)
    return document if isinstance(document, dict) else None


def _pin_target(target: Path) -> Path:
    return target.with_name(target.name + PIN_SUFFIX)


def _write_bytes(target: Path, data: bytes) -> None:
    if target.is_symlink():
        raise VersionTableError(f"Refusing to write through a symlink: {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)


def _display(path: Path, root: Path) -> str:
    try:
        return repo_relative(path, root)
    except ValueError:
        return path.as_posix()


def _failure(code: str, path: str, expected: Any, found: Any) -> dict[str, Any]:
    return {"code": code, "path": path, "expected": expected, "found": found}


def check(
    root: Path = ROOT,
    table_path: Path | None = None,
    pin_path: Path | None = None,
    pins_path: Path | None = None,
) -> dict[str, Any]:
    """Consistency check of the table against the tree.

    Returns the ``version_table`` block of ``POSTCHECK.json``:
    ``table_version``, ``entries_checked``, ``failures`` and ``exit_code``.
    Exit 0 means every checked artifact agrees, 1 means at least one disagrees,
    2 means the table is missing or invalid. The check never writes a file.

    A ``pending`` bump is tolerated (Amendment 1, A1.2): its unfinished files
    are reported with the code ``pending`` and do not change the exit code. A
    pending bump older than seven days, or a bump that started while one was
    pending, fails. An ``exceptions[]`` row suppresses the one failure it names
    while the row is active (Amendment 1, A1.6).
    """
    target = _table_target(table_path, root)
    try:
        table = load_table(target, root)
    except VersionTableError as error:
        return _block(
            None,
            0,
            [_failure("table_invalid", _display(target, root), "a valid version table", str(error))],
            2,
        )
    today = datetime.datetime.now(tz=datetime.timezone.utc).date()
    failures: list[dict[str, Any]] = []
    if isinstance(table.get("comment_id"), int) and table["comment_id"] < 1:
        failures.append(
            _failure(
                "comment_missing",
                _display(target, root),
                "the operator comment id that approved the table",
                table["comment_id"],
            )
        )
    failures.extend(_pin_failures(target, pin_path, root))
    resolved = resolved_table(table, root)
    entries = resolved["entries"]
    for entry in entries:
        failures.extend(_entry_failures(entry, root))
        failures.extend(_schema_alias_failures(entry, root, table))
    failures.extend(_chain_failures(root, table))
    failures.extend(_history_reader_failures(table, root))
    failures.extend(_pin_register_failures(table, root, pins_path))
    failures.extend(unclassified_const_failures(table, root))
    failures.extend(_frozen_failures(table["frozen"], root))
    exceptions = table["exceptions"]
    exception_failures, active_exceptions = _exception_rows(exceptions, today)
    failures.extend(exception_failures)
    bump = _bump_state(root, table, today)
    failures.extend(bump["failures"])
    failures = _mark_pending(
        failures, bump["pending_paths"], bump["pending_version"]
    )
    failures = _suppress_exceptions(failures, active_exceptions)
    blocking = [failure for failure in failures if failure["code"] != "pending"]
    return _block(
        table["table_version"],
        len(entries),
        failures,
        1 if blocking else 0,
        runtime_layers=_class_rows(table, RUNTIME_LAYER),
        process_contracts=_class_rows(table, PROCESS_CONTRACT),
    )


def _block(
    table_version: int | None,
    entries_checked: int,
    failures: list[dict[str, Any]],
    exit_code: int,
    runtime_layers: list[dict[str, Any]] | None = None,
    process_contracts: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "table_version": table_version,
        "entries_checked": entries_checked,
        "failures": failures,
        "exit_code": exit_code,
        "runtime_layers": runtime_layers or [],
        "process_contracts": process_contracts or [],
    }


def _pin_failures(target: Path, pin_path: Path | None, root: Path) -> list[dict[str, Any]]:
    pin = _pin_target(target) if pin_path is None else pin_path
    if not pin.is_file() or pin.is_symlink():
        return []
    try:
        expected = pin.read_text(encoding="utf-8").split()[0]
    except (OSError, IndexError):
        return [_failure("table_hash_changed", _display(pin, root), "a sha256 pin", "unreadable pin")]
    found = table_sha256(target, root)
    if expected != found:
        return [_failure("table_hash_changed", _display(pin, root), expected, found)]
    return []


def _pin_register_failures(
    table: dict[str, Any], root: Path, pins_path: Path | None
) -> list[dict[str, Any]]:
    """A pin may only name a frozen artifact (phase 8 retirement)."""
    from library_index_pins import retirement_failures

    return retirement_failures(table, root, pins_path)


def python_const_assignments(text: str) -> dict[str, str]:
    """Version constants assigned in one Python module, by name.

    The parser accepts a quoted string or an integer literal. It is deliberately
    narrow so a guard cannot mistake another kind of constant for a version.
    """
    values: dict[str, str] = {}
    for match in PYTHON_CONST_ASSIGNMENT.finditer(text):
        value = next(part for part in match.groups()[1:] if part is not None)
        values[match.group(1)] = value
    return values


def _python_const_version(target: Path, name: str) -> str | None:
    try:
        text = target.read_text(encoding="utf-8")
    except OSError as error:
        raise VersionTableError(f"File is unreadable: {target}") from error
    return python_const_assignments(text).get(name)


def _entry_version(target: Path, entry: dict[str, Any]) -> str | None:
    """The version the entry names, read from the file's version_field.

    ``version_field`` is a dotted path inside the JSON document (for example
    ``properties.schema_version.const`` in a schema or ``template_ref.version``
    in a module profile), ``file_name`` for a token in the file name, or the
    name of a version constant when the artifact is a Python module (a runtime
    layer or process contract that keeps its literal).
    """
    if entry["version_field"] == "file_name":
        match = FILE_NAME_VERSION.search(target.name)
        return match.group(1) if match else None
    if target.suffix == ".py":
        return _python_const_version(target, str(entry["version_field"]))
    value: Any = read_json(target)
    for part in str(entry["version_field"]).split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return None if value is None else str(value)


def _entry_failures(entry: dict[str, Any], root: Path) -> list[dict[str, Any]]:
    if "path" in entry:
        return _single_entry_failures(entry, root)
    return _glob_entry_failures(entry, root)


def _single_entry_failures(entry: dict[str, Any], root: Path) -> list[dict[str, Any]]:
    relative = entry["path"]
    target = root / relative
    if not target.is_file():
        return [_failure("missing_artifact", relative, entry["version"], "file is missing")]
    failures: list[dict[str, Any]] = []
    if "sha256" in entry:
        try:
            found_hash = sha256_file(target)
        except OSError as error:
            return [_failure("artifact_unreadable", relative, entry["sha256"], str(error))]
        if found_hash != entry["sha256"]:
            failures.append(
                _failure("artifact_changed", relative, entry["sha256"], found_hash)
            )
    failures.extend(_file_version_failures(entry, target, relative))
    try:
        found = _entry_version(target, entry)
    except VersionTableError as error:
        failures.append(_failure("artifact_unreadable", relative, entry["version"], str(error)))
        return failures
    if found != entry["version"]:
        failures.append(_failure("version_mismatch", relative, entry["version"], found))
    return failures


def _file_version_failures(
    entry: dict[str, Any], target: Path, relative: str
) -> list[dict[str, Any]]:
    """A file name version token must equal the entry's ``file_version``.

    The coverage report's file token and its ``report_version`` are two
    different values the table records (plan section 10.2). A file whose name
    token disagrees with ``file_version`` fails.
    """
    expected = entry.get("file_version")
    if expected is None:
        return []
    match = FILE_TOKEN_PATTERN.search(target.name)
    found = match.group(1) if match else None
    if found is not None and found == str(expected).lstrip("v"):
        return []
    return [_failure("file_version_mismatch", relative, expected, found)]


def _glob_entry_failures(entry: dict[str, Any], root: Path) -> list[dict[str, Any]]:
    patterns = list(entry.get("path_globs") or [entry["path_glob"]])
    matches = sorted({path for pattern in patterns for path in root.glob(pattern)})
    if not matches:
        return [_failure("missing_artifact", patterns[0], entry["version"], "no file matches")]
    failures: list[dict[str, Any]] = []
    found: dict[str, str] = {}
    for target in matches:
        if not target.is_file():
            continue
        try:
            value = _entry_version(target, entry)
        except VersionTableError as error:
            failures.append(
                _failure(
                    "artifact_unreadable",
                    _display(target, root),
                    entry["version"],
                    str(error),
                )
            )
            continue
        if value is not None:
            found[_display(target, root)] = value
    if "path_glob" in entry:
        failures.extend(_newest_glob_failure(entry, found))
    elif entry["version"] not in set(found.values()):
        failures.append(
            _failure(
                "version_mismatch",
                patterns[0],
                entry["version"],
                sorted(set(found.values()), key=version_key),
            )
        )
    return failures


def _newest_glob_failure(
    entry: dict[str, Any], found: dict[str, str]
) -> list[dict[str, Any]]:
    if not found:
        return [
            _failure(
                "version_mismatch",
                entry["path_glob"],
                entry["version"],
                "no file carries the version field",
            )
        ]
    newest_path = max(found, key=lambda path: version_key(found[path]))
    newest = found[newest_path]
    if newest != entry["version"]:
        return [_failure("version_mismatch", newest_path, entry["version"], newest)]
    return []


def _schema_alias_failures(
    entry: dict[str, Any], root: Path, table: dict[str, Any]
) -> list[dict[str, Any]]:
    """Check one canonical schema and its generated stable alias.

    ``sha256`` seals the canonical bytes and ``alias_sha256`` seals the alias
    bytes (plan section 8.2). An edited alias is ``schema_alias_drift``; an
    edited canonical file without a bumped table row is
    ``schema_canonical_changed``.
    """
    canonical_rel = entry.get("canonical_path")
    alias_rel = entry.get("alias_path")
    if canonical_rel is None and alias_rel is None:
        return []
    path = entry["path"]
    if canonical_rel is None or not isinstance(canonical_rel, str):
        return [_failure("schema_alias_drift", path, "canonical_path in the table", canonical_rel)]
    if alias_rel is None:
        alias_rel = path
    failures: list[dict[str, Any]] = []
    if entry.get("path") != alias_rel:
        failures.append(
            _failure("schema_alias_drift", alias_rel, entry.get("path"), alias_rel)
        )
    canonical = root / canonical_rel
    canonical_bytes_value: bytes | None = None
    if not canonical.is_file():
        failures.append(
            _failure("schema_canonical_changed", canonical_rel, entry.get("sha256"), "file is missing")
        )
    else:
        canonical_bytes_value = canonical.read_bytes()
        canonical_hash = sha256_bytes(canonical_bytes_value)
        expected = entry.get("sha256")
        if canonical_hash != expected:
            failures.append(
                _failure("schema_canonical_changed", canonical_rel, expected, canonical_hash)
            )
    alias = root / alias_rel
    alias_bytes_value: bytes | None = None
    if not alias.is_file():
        failures.append(
            _failure("schema_alias_drift", alias_rel, entry.get("alias_sha256"), "file is missing")
        )
    else:
        alias_bytes_value = alias.read_bytes()
        alias_hash = sha256_bytes(alias_bytes_value)
        expected_alias = entry.get("alias_sha256")
        if not expected_alias:
            failures.append(
                _failure("schema_alias_drift", alias_rel, "alias_sha256 in the table", None)
            )
        elif alias_hash != expected_alias:
            failures.append(
                _failure("schema_alias_drift", alias_rel, expected_alias, alias_hash)
            )
    if (
        canonical_bytes_value is not None
        and alias_bytes_value is not None
        and canonical_bytes_value != alias_bytes_value
    ):
        failures.append(
            _failure(
                "schema_alias_drift",
                alias_rel,
                "the canonical schema bytes",
                "the alias bytes differ",
            )
        )
    if entry["class"] == "receipt_schema":
        failures.extend(_receipt_enum_failures(entry, root, table, alias_rel))
    return failures


def _receipt_enum_failures(
    entry: dict[str, Any], root: Path, table: dict[str, Any], alias_rel: str
) -> list[dict[str, Any]]:
    """The receipt schema enums must equal the generated issue list."""
    try:
        expected = list(receipt_issue_ids(root, table))
    except VersionTableError as error:
        return [
            _failure(
                "receipt_enum_mismatch",
                alias_rel,
                "receipt issues that agree with the table",
                str(error),
            )
        ]
    try:
        document = read_json(root / alias_rel)
    except VersionTableError as error:
        return [_failure("receipt_enum_mismatch", alias_rel, expected, str(error))]
    failures: list[dict[str, Any]] = []
    for pointer in RECEIPT_ENUM_POINTERS:
        found = _dig(document, pointer)
        if found != expected:
            failures.append(_failure("receipt_enum_mismatch", alias_rel, expected, found))
    return failures


def _dig(document: Any, pointer: str) -> Any:
    value = document
    for part in pointer.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def _frozen_failures(frozen: list[dict[str, Any]], root: Path) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    for record in frozen:
        relative = record["path"]
        target = root / relative
        if not target.is_file():
            failures.append(_failure("frozen_missing", relative, record["sha256"], "file is missing"))
            continue
        try:
            found = sha256_file(target)
        except OSError as error:
            failures.append(_failure("frozen_changed", relative, record["sha256"], str(error)))
            continue
        if found != record["sha256"]:
            failures.append(_failure("frozen_changed", relative, record["sha256"], found))
    return failures


def _history_reader_failures(table: dict[str, Any], root: Path) -> list[dict[str, Any]]:
    """Every history reader names one existing, non-current historical index.

    The rows make the history-only index reads visible in the table (phase 9).
    A missing script, a missing artifact, a catalog-version disagreement, a
    current-index artifact and a repeated row all fail.
    """
    failures: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    try:
        rows = history_reader_rows(table)
    except VersionTableError as error:
        return [
            _failure(
                "history_reader_invalid",
                TABLE_PATH.as_posix(),
                "an array",
                str(error),
            )
        ]
    current: str | None
    try:
        current = current_catalog_version(root)
    except VersionTableError:
        current = None
    for row in rows:
        script = str(row.get("path", ""))
        artifact_relative = str(row.get("artifact", ""))
        key = (script, artifact_relative)
        if key in seen:
            failures.append(
                _failure("history_reader_duplicate", script, "one row", artifact_relative)
            )
            continue
        seen.add(key)
        if not (root / script).is_file():
            failures.append(
                _failure("history_reader_missing", script, "an existing script", "missing")
            )
        artifact = root / artifact_relative
        if not artifact.is_file():
            failures.append(
                _failure(
                    "history_reader_artifact_missing",
                    artifact_relative,
                    "an existing history artifact",
                    "missing",
                )
            )
            continue
        try:
            document = read_json(artifact)
        except VersionTableError as error:
            failures.append(
                _failure(
                    "history_reader_artifact_unreadable",
                    artifact_relative,
                    "valid JSON",
                    str(error),
                )
            )
            continue
        found = document.get("catalog_version") if isinstance(document, dict) else None
        if found != row.get("catalog_version"):
            failures.append(
                _failure(
                    "history_reader_version_mismatch",
                    artifact_relative,
                    row.get("catalog_version"),
                    found,
                )
            )
        if found == current:
            failures.append(
                _failure(
                    "history_reader_not_history",
                    artifact_relative,
                    "a historical catalog version",
                    found,
                )
            )
    return failures


def _exception_rows(
    exceptions: list[dict[str, Any]], today: datetime.date
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Validate the exception rows against A1.6 and return the active ones.

    ``issue`` is the operator-approved issue that admits the row. ``expires``
    names when the row is removed: ``never``, an ISO date, or a plan phase
    label such as ``phase-3a`` (A1.6). Phase issues for the drift recorded in
    phase 2b are not filed yet, so the baseline uses phase labels. The check
    cannot test whether a phase issue is closed offline; it rejects a row that
    names no readable removal condition and a row whose date has passed. Only a
    valid, unexpired row suppresses a failure.
    """
    failures: list[dict[str, Any]] = []
    active: list[dict[str, Any]] = []
    for row in exceptions:
        relative = str(row.get("path", ""))
        issue = row.get("issue")
        if isinstance(issue, bool) or not isinstance(issue, int) or issue < 1:
            failures.append(
                _failure(
                    "exception_without_phase_issue",
                    relative,
                    "the operator issue that approves this exception",
                    issue,
                )
            )
            continue
        expires = row.get("expires")
        if expires == NEVER:
            active.append(row)
            continue
        if isinstance(expires, str) and PHASE_LABEL_PATTERN.match(expires):
            active.append(row)
            continue
        if not isinstance(expires, str) or not DATE_PATTERN.match(expires):
            failures.append(
                _failure(
                    "exception_expires_invalid",
                    relative,
                    "a date, 'never' or a phase label such as 'phase-3a'",
                    expires,
                )
            )
        elif datetime.date.fromisoformat(expires) < today:
            failures.append(
                _failure("exception_expired", relative, "an expiry today or later", expires)
            )
        else:
            active.append(row)
    return failures, active


def _tracked_const(name: str) -> bool:
    """True for a runtime-layer, process-contract, tool or policy const."""
    return name.endswith(TRACKED_CONST_SUFFIXES + EXCLUDED_CONST_SUFFIXES)


def _classified_consts(
    table: dict[str, Any],
) -> tuple[set[tuple[str, str]], set[tuple[str, str]]]:
    """The (script, const) pairs the table classifies or excludes."""
    entries: set[tuple[str, str]] = set()
    for entry in table.get("entries", []):
        path = entry.get("path")
        if isinstance(path, str) and path.endswith(".py"):
            entries.add((path, str(entry["version_field"])))
    excluded: set[tuple[str, str]] = set()
    for row in table.get("excluded_classes", []):
        for member in row.get("members", []):
            if isinstance(member, dict):
                excluded.add((str(member.get("path", "")), str(member.get("const", ""))))
    return entries, excluded


def unclassified_const_failures(
    table: dict[str, Any], root: Path = ROOT
) -> list[dict[str, Any]]:
    """A tracked version const that is neither a table row nor an exclusion.

    Runtime layers and process contracts keep their literal when moving it into
    the table would change behavior. The table row (or an excluded_classes[]
    member with a reason) is what makes the literal intentional, so a new const
    fails until it gets a row.
    """
    entries, excluded = _classified_consts(table)
    directory = root / SCRIPT_DIR
    if not directory.is_dir():
        return []
    failures: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*.py")):
        if not path.is_file() or path.is_symlink() or path.name.startswith("test_"):
            continue
        relative = _display(path, root)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as error:
            failures.append(
                _failure("const_unreadable", relative, "a readable script", str(error))
            )
            continue
        for name, value in sorted(python_const_assignments(text).items()):
            if not _tracked_const(name):
                continue
            if (relative, name) in entries or (relative, name) in excluded:
                continue
            failures.append(
                _failure(
                    "unclassified_version_const",
                    relative,
                    "a table entry or an excluded_classes member with a reason",
                    f"{name}={value}",
                )
            )
    return failures


def _class_rows(table: dict[str, Any], class_: str) -> list[dict[str, Any]]:
    """The table rows of one class, in the order the table lists them."""
    return [
        {
            "id": entry["id"],
            "path": entry.get("path"),
            "version": entry["version"],
            "version_field": entry["version_field"],
        }
        for entry in table.get("entries", [])
        if entry.get("class") == class_
    ]


def _chain_failures(root: Path, table: dict[str, Any]) -> list[dict[str, Any]]:
    """The current chain row against every admitted module (plan section 10.2).

    The module chain guard owns the check; this module maps its structured
    issues onto the table check's failure codes: ``missing_chain_file``,
    ``leftover_chain_file`` and ``chain_drift``.
    """
    rows = table.get("chain_releases") or []
    current = [row for row in rows if row.get("current") is True]
    if not current:
        return []
    if len(current) > 1:
        return [
            _failure(
                "chain_drift",
                TABLE_PATH.as_posix(),
                "exactly one current chain row",
                len(current),
            )
        ]
    if not (root / CATALOG_PATH).is_file():
        return []
    from module_chain_versions import VersionTableError as ChainError
    from module_chain_versions import issues as chain_issues

    try:
        catalog_version = current_catalog_version(root)
    except VersionTableError as error:
        return [_failure("chain_drift", TABLE_PATH.as_posix(), "a readable catalog", str(error))]
    failures: list[dict[str, Any]] = []
    row = current[0]
    if row.get("catalog_version") != catalog_version:
        failures.append(
            _failure(
                "chain_drift",
                TABLE_PATH.as_posix(),
                catalog_version,
                row.get("catalog_version"),
            )
        )
    try:
        issues = chain_issues(root, table)
    except (ChainError, OSError, ValueError, KeyError) as error:
        failures.append(
            _failure("chain_drift", TABLE_PATH.as_posix(), "a readable chain", str(error))
        )
        return failures
    for issue in issues:
        failures.append(
            _failure(issue["code"], issue["path"], issue["expected"], issue["found"])
        )
    return failures


def _read_bump_receipt(path: Path, root: Path) -> dict[str, Any]:
    display = _display(path, root)
    document = read_json(path)
    if not isinstance(document, dict):
        raise VersionTableError(f"Bump receipt is not an object: {display}")
    return {**document, "_path": display}


def _receipt_problems(receipt: dict[str, Any]) -> list[str]:
    problems: list[str] = []
    version = receipt.get("table_version")
    if isinstance(version, bool) or not isinstance(version, int) or version < 2:
        problems.append("table_version must be an integer of 2 or more")
    if receipt.get("state") not in BUMP_STATES:
        problems.append(f"state must be one of {', '.join(BUMP_STATES)}")
    date = receipt.get("date")
    if not isinstance(date, str) or not DATE_PATTERN.match(date):
        problems.append("date must be YYYY-MM-DD")
    issue = receipt.get("issue")
    if isinstance(issue, bool) or not isinstance(issue, int) or issue < 1:
        problems.append("issue must be a positive integer")
    comment = receipt.get("operator_comment")
    if isinstance(comment, bool) or not isinstance(comment, int) or comment < 1:
        problems.append("operator_comment must be a positive integer")
    pending = receipt.get("pending", [])
    if not isinstance(pending, list) or not all(isinstance(item, str) for item in pending):
        problems.append("pending must be an array of paths")
    return problems


def _bump_state(root: Path, table: dict[str, Any], today: datetime.date) -> dict[str, Any]:
    """Read the bump receipts and return the A1.2 state of the table.

    A bump is ``pending`` until every worker refresh and operator accept is
    done. A fresh pending bump is tolerated; its ``pending[]`` paths are
    reported with the code ``pending``. A pending bump older than seven days,
    a bump that started while one was pending, and any other state fail.
    """
    directory = root / BUMP_RECEIPT_DIR
    failures: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []
    if directory.is_dir():
        for path in sorted(directory.glob("*.json")):
            display = _display(path, root)
            try:
                receipt = _read_bump_receipt(path, root)
            except VersionTableError as error:
                failures.append(
                    _failure("bump_receipt_invalid", display, "a bump receipt", str(error))
                )
                continue
            problems = _receipt_problems(receipt)
            if problems:
                failures.append(
                    _failure(
                        "bump_receipt_invalid", display, "a valid bump receipt", "; ".join(problems)
                    )
                )
                continue
            receipts.append(receipt)
    seen: dict[int, str] = {}
    for receipt in receipts:
        version = receipt["table_version"]
        if version in seen:
            failures.append(
                _failure(
                    "bump_receipt_invalid",
                    receipt["_path"],
                    f"one receipt for table_version {version}",
                    seen[version],
                )
            )
        seen[version] = receipt["_path"]
    ordered = sorted(receipts, key=lambda receipt: receipt["table_version"])
    pending_paths: list[str] = []
    pending_version: int | None = None
    for receipt in ordered:
        if receipt["state"] != "pending":
            continue
        later = [
            other
            for other in ordered
            if other["table_version"] > receipt["table_version"]
        ]
        if later or receipt["table_version"] < table["table_version"]:
            failures.append(
                _failure(
                    "bump_started_while_pending",
                    receipt["_path"],
                    f"no bump after table_version {receipt['table_version']}",
                    later[0]["table_version"]
                    if later
                    else table["table_version"],
                )
            )
            continue
        age = (today - datetime.date.fromisoformat(receipt["date"])).days
        if age > PENDING_MAX_AGE_DAYS:
            failures.append(
                _failure(
                    "pending_bump_expired",
                    receipt["_path"],
                    f"a pending bump no older than {PENDING_MAX_AGE_DAYS} days",
                    f"{age} days old",
                )
            )
            continue
        pending_paths = [item for item in receipt.get("pending", [])]
        pending_version = receipt["table_version"]
    if table["table_version"] > 1 and table["table_version"] not in seen:
        failures.append(
            _failure(
                "bump_receipt_missing",
                TABLE_PATH.as_posix(),
                f"a bump receipt for table_version {table['table_version']}",
                "no receipt",
            )
        )
    return {
        "failures": failures,
        "pending_paths": pending_paths,
        "pending_version": pending_version,
    }


def _mark_pending(
    failures: list[dict[str, Any]],
    pending_paths: list[str],
    pending_version: int | None,
) -> list[dict[str, Any]]:
    """Report a failure on a pending bump path as ``pending``, not a failure."""
    if not pending_paths:
        return failures
    pending = set(pending_paths)
    marked: list[dict[str, Any]] = []
    for failure in failures:
        if failure["code"] == "pending" or failure["path"] not in pending:
            marked.append(failure)
            continue
        marked.append(
            _failure(
                "pending",
                failure["path"],
                failure["expected"],
                f"pending bump {pending_version}: {failure['found']}",
            )
        )
    return marked


def _suppress_exceptions(
    failures: list[dict[str, Any]], exceptions: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Drop the one failure an active exception row names (A1.6).

    A row suppresses only the failure on its path whose expected or found value
    is the row's ``retired_literal``. A different value on the same path still
    fails, so a recorded exception cannot hide a new drift.
    """
    if not exceptions:
        return failures
    remaining: list[dict[str, Any]] = []
    for failure in failures:
        if failure["code"] != "pending" and _is_excepted(failure, exceptions):
            continue
        remaining.append(failure)
    return remaining


def _is_excepted(
    failure: dict[str, Any], exceptions: list[dict[str, Any]]
) -> bool:
    for row in exceptions:
        if str(row.get("path", "")) != failure["path"]:
            continue
        literal = str(row.get("retired_literal", ""))
        if literal and literal in {str(failure["expected"]), str(failure["found"])}:
            return True
    return False


def _literal_allowlist(table: dict[str, Any]) -> dict[str, set[str]]:
    """Literals that the table admits for one live script.

    A ``history_readers[]`` row admits the history artifact file name and its
    catalog version. An ``exceptions[]`` row admits only its named retired
    literal (Amendment 1, A1.6).
    """
    allowed: dict[str, set[str]] = {}
    for row in table.get("history_readers", []):
        path = str(row.get("path", ""))
        artifact = str(row.get("artifact", ""))
        admitted = allowed.setdefault(path, set())
        if artifact:
            admitted.add(artifact.rsplit("/", 1)[-1])
        version = str(row.get("catalog_version", ""))
        if version:
            admitted.add(version)
    for row in table.get("exceptions", []):
        path = str(row.get("path", ""))
        literal = str(row.get("retired_literal", ""))
        if literal:
            admitted = allowed.setdefault(path, set())
            admitted.add(literal)
            admitted.add(literal.rsplit("/", 1)[-1])
    return allowed


def literal_failures(root: Path = ROOT) -> list[dict[str, Any]]:
    """Retired index and catalog-version literals in live scripts.

    A live Python script under ``godot_walk/scripts`` must read the current
    index and catalog version from the table. It may name a history artifact
    only when a table row admits that exact literal. Test modules are exempt.
    """
    failures: list[dict[str, Any]] = []
    table = load_table(root=root)
    allowed = _literal_allowlist(table)
    directory = root / SCRIPT_DIR
    if not directory.is_dir():
        return failures
    seen: set[tuple[str, str, str]] = set()
    for path in sorted(directory.glob("*.py")):
        if not path.is_file() or path.is_symlink() or path.name.startswith("test_"):
            continue
        relative = _display(path, root)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as error:
            failures.append(
                _failure("literal_unreadable", relative, "a readable script", str(error))
            )
            continue
        admitted = allowed.get(relative, set())
        matches = (
            ("retired_literal", match.group(0))
            for match in INDEX_LITERAL_PATTERN.finditer(text)
        )
        version_matches = (
            ("retired_catalog_version", match.group(1))
            for match in CATALOG_VERSION_LITERAL_PATTERN.finditer(text)
        )
        for code, literal in (*matches, *version_matches):
            if literal in admitted:
                continue
            key = (relative, code, literal)
            if key in seen:
                continue
            seen.add(key)
            failures.append(
                _failure(code, relative, "a version table read", literal)
            )
    return failures


def _receipt_rows(root: Path) -> list[dict[str, Any]]:
    """Every valid bump receipt. The check reports invalid ones separately."""
    directory = root / BUMP_RECEIPT_DIR
    rows: list[dict[str, Any]] = []
    if not directory.is_dir():
        return rows
    for path in sorted(directory.glob("*.json")):
        try:
            receipt = _read_bump_receipt(path, root)
        except VersionTableError:
            continue
        if _receipt_problems(receipt):
            continue
        rows.append(receipt)
    return rows


def _versioned_paths(table: dict[str, Any], root: Path) -> set[str]:
    """Every live path the table versions, including glob-entry matches."""
    paths: set[str] = set()
    for entry in table.get("entries", []):
        for key in ("path", "canonical_path", "alias_path"):
            value = entry.get(key)
            if isinstance(value, str) and value:
                paths.add(value)
        patterns: list[str] = []
        if isinstance(entry.get("path_glob"), str):
            patterns.append(entry["path_glob"])
        globs = entry.get("path_globs")
        if isinstance(globs, list):
            patterns.extend(item for item in globs if isinstance(item, str))
        for pattern in patterns:
            for match in root.glob(pattern):
                if match.is_file():
                    paths.add(_display(match, root))
    paths.add(TABLE_PATH.as_posix())
    paths.add(TABLE_PATH.as_posix() + PIN_SUFFIX)
    return paths


STAGED_DELETED = "deleted"


def _staged_names(root: Path, diff_filter: str) -> list[str]:
    completed = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "diff",
            "--cached",
            "--name-only",
            f"--diff-filter={diff_filter}",
            "-z",
        ],
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        message = completed.stderr.decode("utf-8", "replace").strip()
        raise VersionTableError(f"Cannot read the staged files: {message}")
    return [
        raw.decode("utf-8", "surrogateescape")
        for raw in completed.stdout.split(b"\0")
        if raw
    ]


def _staged_blobs(root: Path) -> dict[str, str]:
    """The staged path and content hash of every added, modified or deleted file."""
    staged: dict[str, str] = {}
    for relative in _staged_names(root, "ACMRT"):
        blob = subprocess.run(
            ["git", "-C", str(root), "show", f":{relative}"],
            capture_output=True,
            check=False,
        )
        if blob.returncode != 0:
            message = blob.stderr.decode("utf-8", "replace").strip()
            raise VersionTableError(f"Cannot read staged file {relative}: {message}")
        staged[relative] = sha256_bytes(blob.stdout)
    for relative in _staged_names(root, "D"):
        staged[relative] = STAGED_DELETED
    return staged


def _receipt_allowlist(
    table: dict[str, Any], receipts: list[dict[str, Any]]
) -> tuple[set[str], dict[str, set[str]]]:
    """Paths a current bump admits: pending work, or a matching file hash."""
    pending: set[str] = set()
    hashed: dict[str, set[str]] = {}
    for receipt in receipts:
        if receipt["table_version"] != table["table_version"]:
            continue
        is_pending = receipt["state"] == "pending"
        if is_pending:
            pending.update(str(item) for item in receipt.get("pending", []))
            for item in receipt.get("pending_work", []):
                if isinstance(item, dict) and isinstance(item.get("path"), str):
                    pending.add(item["path"])
        for item in receipt.get("files", []):
            if not isinstance(item, dict):
                continue
            path, digest = item.get("path"), item.get("sha256")
            if isinstance(path, str) and isinstance(digest, str):
                hashed.setdefault(path, set()).add(digest)
    return pending, hashed


def staged_failures(
    root: Path = ROOT, staged: dict[str, str] | None = None
) -> list[dict[str, Any]]:
    """Staged edits to versioned files that no bump receipt or pending bump admits.

    ``staged`` maps a repository-relative path to its staged content hash. When
    it is omitted, the guard reads ``git diff --cached``. A complete receipt
    admits a path only when its recorded hash equals the staged content, so a
    later in-place edit still fails. A pending receipt admits its declared
    pending work.
    """
    table = load_table(root=root)
    versioned = _versioned_paths(table, root)
    changes = _staged_blobs(root) if staged is None else staged
    pending, hashed = _receipt_allowlist(table, _receipt_rows(root))
    failures: list[dict[str, Any]] = []
    for relative in sorted(changes):
        if relative not in versioned:
            continue
        digest = changes[relative]
        if relative in pending or digest in hashed.get(relative, set()):
            continue
        failures.append(
            _failure(
                "in_place_edit",
                relative,
                "a bump receipt that records this content, or a pending bump",
                digest,
            )
        )
    return failures


def _bump_command(args: Any) -> int:
    """Dispatch ``bump --plan``, ``--apply``, ``--complete``, ``--refresh`` and ``--accept-script``."""
    from version_table_bump import (
        apply_bump,
        build_plan,
        complete_bump,
        public_plan,
    )

    if args.complete is not None:
        result = complete_bump(args.complete)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    if args.refresh is not None:
        from version_table_refresh import refresh_bump

        result = refresh_bump(args.refresh)
        print(json.dumps(result, indent=2, sort_keys=True))
        return int(result.get("exit_code", 0))
    if args.accept_script is not None:
        from version_table_accept_script import generate_accept_script

        result = generate_accept_script(args.accept_script)
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    if args.table:
        missing = [
            name
            for name in ("issue", "reason", "operator_comment")
            if getattr(args, name) in (None, "")
        ]
        if missing:
            raise VersionTableError(
                "bump --table needs "
                + ", ".join("--" + name.replace("_", "-") for name in missing)
            )
        result = table_bump(
            args.issue,
            args.reason,
            args.operator_comment,
            apply=args.apply,
        )
        result.pop("receipt_document", None)
        print(json.dumps(result, indent=2, sort_keys=True))
        return int(result.get("exit_code", 0))
    missing = [
        name
        for name in ("entry", "version", "issue", "reason", "operator_comment")
        if getattr(args, name) in (None, "")
    ]
    if missing:
        raise VersionTableError(
            "bump needs " + ", ".join("--" + name.replace("_", "-") for name in missing)
        )
    if args.apply:
        result = apply_bump(
            args.entry,
            args.version,
            args.issue,
            args.reason,
            args.operator_comment,
            args.candidate,
        )
        print(json.dumps(public_plan(result), indent=2, sort_keys=True))
        return int(result.get("exit_code", 0))
    plan = build_plan(
        args.entry,
        args.version,
        args.issue,
        args.reason,
        args.operator_comment,
        args.candidate,
    )
    print(json.dumps(public_plan(plan), indent=2, sort_keys=True))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("show", help="print the validated version table")
    adopt = commands.add_parser("adopt", help="print or write the baseline table")
    adopt.add_argument("--dry-run", action="store_true", help="print the proposal and write nothing")
    adopt.add_argument("--apply", action="store_true", help="write the baseline table and its pin")
    adopt.add_argument(
        "--comment-id",
        type=int,
        default=None,
        help="operator comment id that approves the baseline (required with --apply)",
    )
    check_command = commands.add_parser(
        "check", help="run the report-only consistency check (exit 0, 1 or 2)"
    )
    check_command.add_argument(
        "--report",
        type=Path,
        default=None,
        help="optional path for the JSON report (standard output still carries it)",
    )
    literals_command = commands.add_parser(
        "literals", help="fail on retired version literals in live scripts"
    )
    literals_command.add_argument(
        "--report", type=Path, default=None, help="optional path for the JSON report"
    )
    staged_command = commands.add_parser(
        "staged", help="fail on a staged versioned edit without a bump receipt"
    )
    staged_command.add_argument(
        "--report", type=Path, default=None, help="optional path for the JSON report"
    )
    sync_command = commands.add_parser(
        "schema-sync", help="print or write canonical schema files and their aliases"
    )
    sync_command.add_argument(
        "--apply", action="store_true", help="write the canonical files and the aliases"
    )
    bump_command = commands.add_parser(
        "bump", help="plan, apply or complete one global version table bump"
    )
    bump_command.add_argument("--entry", help="the table entry id, or live_catalog")
    bump_command.add_argument("--version", help="the new version")
    bump_command.add_argument("--issue", type=int, help="the issue that requests the bump")
    bump_command.add_argument("--reason", help="why the artifact changed")
    bump_command.add_argument(
        "--operator-comment",
        type=int,
        default=None,
        help="the operator comment id that approves the bump",
    )
    bump_command.add_argument(
        "--candidate", type=Path, default=None, help="the candidate catalog.json"
    )
    mode = bump_command.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true", help="print the plan and write nothing")
    mode.add_argument("--apply", action="store_true", help="write the bump")
    bump_command.add_argument(
        "--table",
        action="store_true",
        help="bump table_version for a table-only classification change",
    )
    mode.add_argument(
        "--refresh",
        type=int,
        default=None,
        help="run the worker refresh stages for this pending table_version",
    )
    mode.add_argument(
        "--accept-script",
        type=int,
        default=None,
        dest="accept_script",
        help="write the operator accept script for this pending table_version",
    )
    bump_command.add_argument(
        "--complete",
        type=int,
        default=None,
        help="mark the pending bump receipt for this table_version complete",
    )
    accept_pending = commands.add_parser(
        "accept-pending",
        help="operator: write every pending accepted record in one batch",
    )
    accept_pending.add_argument("--issue", type=int, required=True, help="the accepting issue")
    accept_pending.add_argument("--reason", required=True, help="the one reason for the batch")
    accept_pending.add_argument(
        "--operator-comment",
        type=int,
        required=True,
        help="the one operator comment id that approves the batch",
    )
    accept_pending.add_argument(
        "--table-version",
        type=int,
        default=None,
        help="the pending bump table_version (default: the only pending bump)",
    )
    accept_pending.add_argument(
        "--dry-run", action="store_true", help="print the records and write nothing"
    )
    args = parser.parse_args(argv)
    try:
        if args.command == "show":
            print(json.dumps(resolved_table(load_table()), indent=2, sort_keys=True))
            return 0
        if args.command == "check":
            block = check()
            payload = json.dumps(block, indent=2, sort_keys=True)
            if args.report is not None:
                _write_bytes(args.report, (payload + "\n").encode("utf-8"))
            print(payload)
            return block["exit_code"]
        if args.command in ("literals", "staged"):
            failures = (
                literal_failures() if args.command == "literals" else staged_failures()
            )
            payload = json.dumps(
                {"valid": not failures, "failures": failures}, indent=2, sort_keys=True
            )
            if args.report is not None:
                _write_bytes(args.report, (payload + "\n").encode("utf-8"))
            print(payload)
            return 0 if not failures else 1
        if args.command == "schema-sync":
            records = write_schema_aliases(apply=args.apply)
            print(json.dumps({"schemas": records}, indent=2, sort_keys=True))
            return 0
        if args.command == "bump":
            return _bump_command(args)
        if args.command == "accept-pending":
            from version_table_batch_accept import BatchAcceptError, accept_pending

            try:
                result = accept_pending(
                    args.issue,
                    args.reason,
                    args.operator_comment,
                    dry_run=args.dry_run,
                    table_version=args.table_version,
                )
            except BatchAcceptError as error:
                print(json.dumps({"valid": False, "error": str(error)}, indent=2))
                return 2
            print(json.dumps(result, indent=2, sort_keys=True))
            return int(result.get("exit_code", 0))
        if args.apply:
            document = apply_baseline(args.comment_id)
            print(json.dumps(document, indent=2, sort_keys=True))
            return 0
        print(json.dumps(proposed_table(), indent=2, sort_keys=True))
        return 0
    except (VersionTableError, OSError) as error:
        print(json.dumps({"valid": False, "error": str(error)}, indent=2))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
