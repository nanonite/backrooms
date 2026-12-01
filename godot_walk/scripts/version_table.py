"""Load the global version table (issue #295, plan section 5).

The table at ``godot_walk/room_catalog/version_table.json`` is the single source
for the current version of every versioned artifact. The operator owns it. This
module reads and validates the table, exposes the adoption command and runs the
report-only consistency check (phase 2). It writes no file unless ``adopt
--apply`` is called with an operator comment id.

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
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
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
PIN_SUFFIX = ".sha256"
NEVER = "never"
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PHASE_LABEL_PATTERN = re.compile(r"^phase-[0-9]+[a-z]?$")
FILE_NAME_VERSION = re.compile(r"_v([0-9][0-9A-Za-z._-]*)\.[A-Za-z0-9]+$")
RECEIPT_DIR = Path("godot_walk/room_catalog/operator_approval_receipts")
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


INDEX_ENTRY_CLASS = "library_index_generator"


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
) -> dict[str, Any]:
    """Report-only consistency check of the table against the tree.

    Returns the ``version_table`` block of ``POSTCHECK.json``:
    ``table_version``, ``entries_checked``, ``failures`` and ``exit_code``.
    Exit 0 means every checked artifact agrees, 1 means at least one disagrees,
    2 means the table is missing or invalid. The check never writes a file.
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
    failures.extend(_frozen_failures(table["frozen"], root))
    failures.extend(_exception_failures(table["exceptions"]))
    return _block(
        table["table_version"],
        len(entries),
        failures,
        1 if failures else 0,
    )


def _block(
    table_version: int | None,
    entries_checked: int,
    failures: list[dict[str, Any]],
    exit_code: int,
) -> dict[str, Any]:
    return {
        "table_version": table_version,
        "entries_checked": entries_checked,
        "failures": failures,
        "exit_code": exit_code,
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


def _entry_version(target: Path, entry: dict[str, Any]) -> str | None:
    """The version the entry names, read from the file's version_field.

    ``version_field`` is a dotted path inside the JSON document (for example
    ``properties.schema_version.const`` in a schema or ``template_ref.version``
    in a module profile) or ``file_name`` for a token in the file name.
    """
    if entry["version_field"] == "file_name":
        match = FILE_NAME_VERSION.search(target.name)
        return match.group(1) if match else None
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
    try:
        found = _entry_version(target, entry)
    except VersionTableError as error:
        failures.append(_failure("artifact_unreadable", relative, entry["version"], str(error)))
        return failures
    if found != entry["version"]:
        failures.append(_failure("version_mismatch", relative, entry["version"], found))
    return failures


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


def _exception_failures(exceptions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Validate the exception rows against A1.6 and the expiry contract.

    ``issue`` is the operator-approved issue that admits the row. ``expires``
    names when the row is removed: ``never``, an ISO date, or a plan phase
    label such as ``phase-3a`` (A1.6). Phase issues for the drift recorded in
    phase 2b are not filed yet, so the baseline uses phase labels. The check
    cannot test whether a phase issue is closed offline; it only rejects a row
    that names no readable removal condition.
    """
    failures: list[dict[str, Any]] = []
    today = datetime.datetime.now(tz=datetime.timezone.utc).date()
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
            continue
        if isinstance(expires, str) and PHASE_LABEL_PATTERN.match(expires):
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
    return failures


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
    sync_command = commands.add_parser(
        "schema-sync", help="print or write canonical schema files and their aliases"
    )
    sync_command.add_argument(
        "--apply", action="store_true", help="write the canonical files and the aliases"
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
        if args.command == "schema-sync":
            records = write_schema_aliases(apply=args.apply)
            print(json.dumps({"schemas": records}, indent=2, sort_keys=True))
            return 0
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
