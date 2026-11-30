"""Load the global version table (issue #295, plan section 5).

The table at ``godot_walk/room_catalog/version_table.json`` is the single source
for the current version of every versioned artifact. The operator owns it. This
module reads and validates the table and exposes the phase-1 commands. It
writes no repository file.

Usage:
    python3 godot_walk/scripts/version_table.py show
    python3 godot_walk/scripts/version_table.py adopt --dry-run
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parent))

from deterministic_json import ROOT, repo_relative, sha256_file

TABLE_PATH = Path("godot_walk/room_catalog/version_table.json")
SCHEMA_PATH = Path("godot_walk/room_catalog/version_table.schema.json")
CATALOG_PATH = Path("godot_walk/room_catalog/catalog.json")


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
    """Validate one table document and return it. Fails on the first problem."""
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
    problems = list(Draft202012Validator(schema).iter_errors(document))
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
        raise VersionTableError(f"Version table is missing: {repo_relative(target, root)}")
    return validate_document(read_json(target), root)


def table_sha256(path: Path | None = None, root: Path = ROOT) -> str | None:
    """Hash the table, or return None when it does not exist yet."""
    target = _table_target(path, root)
    if not target.is_file() or target.is_symlink():
        return None
    return sha256_file(target)


def proposed_table(root: Path = ROOT) -> dict[str, Any]:
    """Build the table that ``adopt`` would write. This writes nothing."""
    from version_table_adopt import build_proposed_table

    return build_proposed_table(root)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("show", help="print the validated version table")
    adopt = commands.add_parser("adopt", help="print the proposed table for the current tree")
    adopt.add_argument("--dry-run", action="store_true", help="print the proposal and write nothing")
    adopt.add_argument("--apply", action="store_true", help="refused in phase 1")
    args = parser.parse_args(argv)
    try:
        if args.command == "show":
            print(json.dumps(load_table(), indent=2, sort_keys=True))
            return 0
        if args.apply:
            raise VersionTableError(
                "adopt --apply is phase 2 work; phase 1 supports --dry-run only"
            )
        print(json.dumps(proposed_table(), indent=2, sort_keys=True))
        return 0
    except VersionTableError as error:
        print(json.dumps({"valid": False, "error": str(error)}, indent=2))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
