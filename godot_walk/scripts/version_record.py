"""Read-only common version record for one catalog and library index pair (#322).

The record is an export view. It is not the version table. The table stays the
single source for the current versions, so this module keeps no version the
table already stores. It reads the catalog version through
``version_table.current_catalog_version`` and the index identity through
``version_table.current_index``.

One record has six fields with one meaning in Backrooms, Ligature and Failure
Atlas:
- ``artifact_id``: the repository-relative path that exactly identifies the
  stored bytes.
- ``revision``: the artifact's own revision, kept native. A string stays a
  string and an integer stays an integer. The value is ``unknown`` when the
  source gives none.
- ``schema_version``: the artifact's own format version, kept native, or
  ``unknown``.
- ``producer_version``: the generator release or source commit that the source
  record gives, kept native, or ``unknown``. It is never inferred.
- ``sha256``: the SHA-256 of the stored bytes.
- ``inputs``: the artifacts this artifact was built from. Each reference uses
  the same ``artifact_id``, ``revision`` and ``sha256`` meanings. A hash is the
  value the source pins, or ``unknown`` when the source gives none.

``origin`` is present only when a migration produced the artifact. No migration
writes a record in this pilot. A later migration must keep the source revision
in ``origin`` and preserve the values that the operator set.

The export view reports the table version for context and one catalog record
plus one index record. Nothing here writes a file. An explicit ``--index`` names
a pinned historical pair and reads it through the existing history reader
``library_index.load_verified_index``; the default pair is current.

Usage:
    python3 godot_walk/scripts/version_record.py export
    python3 godot_walk/scripts/version_record.py export --index <history index>
    python3 godot_walk/scripts/version_record.py check
    python3 godot_walk/scripts/version_record.py check --record <exported view>
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import version_table as vt
from deterministic_json import (
    ROOT,
    repo_relative,
    resolve_cli_path,
    sha256_file,
)
from library_index import LibraryIndexError, load_verified_index

UNKNOWN = "unknown"
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
PRODUCER_FIELDS = (
    "producer_version",
    "index_generator_version",
    "generator_version",
    "source_commit",
)
REQUIRED_FIELDS = (
    "artifact_id",
    "revision",
    "schema_version",
    "producer_version",
    "sha256",
    "inputs",
)
INDEX_HELP = (
    "a named history index; the default is the current pair from the version table"
)


class VersionRecordError(ValueError):
    """A pair or an exported record violates the common record contract."""


def _native(value: Any) -> Any:
    """Keep a native version value; name an absent value explicitly."""
    if isinstance(value, bool) or value is None:
        return UNKNOWN
    if isinstance(value, (int, str)):
        return value
    return UNKNOWN


def _producer_version(document: dict[str, Any]) -> Any:
    """The generator release or source commit the source record gives, if any."""
    for field in PRODUCER_FIELDS:
        value = _native(document.get(field))
        if value != UNKNOWN:
            return value
    return UNKNOWN


def _hash_or_unknown(value: Any) -> Any:
    """The source hash, or an explicit unknown when the source gives none."""
    if isinstance(value, str) and value:
        return value
    return UNKNOWN


def _artifact_id(path: Path, root: Path) -> str:
    try:
        return repo_relative(path, root)
    except ValueError as error:
        raise VersionRecordError(
            f"Artifact is outside the repository: {path}"
        ) from error


def _catalog_record(path: Path, revision: Any, root: Path) -> dict[str, Any]:
    document = vt.read_json(path)
    if not isinstance(document, dict):
        raise VersionRecordError(f"{path} is not a JSON object")
    return {
        "artifact_id": _artifact_id(path, root),
        "revision": _native(revision),
        "schema_version": _native(document.get("schema_version")),
        "producer_version": _producer_version(document),
        "sha256": sha256_file(path),
        "inputs": [],
    }


def _index_inputs(document: dict[str, Any]) -> list[dict[str, Any]]:
    """The catalog snapshot that the index pins, when the source pins one."""
    snapshot_path = document.get("snapshot_path")
    if not isinstance(snapshot_path, str) or not snapshot_path:
        return []
    return [
        {
            "artifact_id": snapshot_path,
            "revision": _native(document.get("catalog_version")),
            "sha256": _hash_or_unknown(document.get("snapshot_sha256")),
        }
    ]


def _index_record(
    path: Path, document: dict[str, Any], digest: str, root: Path
) -> dict[str, Any]:
    return {
        "artifact_id": _artifact_id(path, root),
        "revision": _native(document.get("catalog_version")),
        "schema_version": _native(document.get("schema_version")),
        "producer_version": _producer_version(document),
        "sha256": digest,
        "inputs": _index_inputs(document),
    }


def current_pair(root: Path = ROOT) -> tuple[dict[str, Any], dict[str, Any]]:
    """The current catalog record and library index record.

    The catalog version comes from ``catalog.json`` through
    ``version_table.current_catalog_version``. The index path, document and hash
    come from ``version_table.current_index``. No second version reader exists.
    """
    catalog = _catalog_record(
        root / vt.CATALOG_PATH, vt.current_catalog_version(root), root
    )
    index_path, index, digest = vt.current_index(root)
    return catalog, _index_record(index_path, index, digest, root)


def history_pair(
    index_path: Path, root: Path = ROOT
) -> tuple[dict[str, Any], dict[str, Any]]:
    """The catalog snapshot and index records for one pinned historical pair.

    The explicit path selects the existing history reader
    ``library_index.load_verified_index``, which checks the snapshot hash the
    older index pins against the stored bytes. A live reader never calls this.
    """
    resolved = index_path if index_path.is_absolute() else root / index_path
    index = load_verified_index(resolved, root)
    snapshot_path = index.get("snapshot_path")
    if not isinstance(snapshot_path, str) or not snapshot_path:
        raise VersionRecordError(f"{resolved} pins no catalog snapshot")
    snapshot_file = root / snapshot_path
    snapshot = vt.read_json(snapshot_file)
    if not isinstance(snapshot, dict):
        raise VersionRecordError(f"{snapshot_path} is not a JSON object")
    catalog = _catalog_record(snapshot_file, snapshot.get("catalog_version"), root)
    return catalog, _index_record(resolved, index, sha256_file(resolved), root)


def export(index_path: Path | None = None, root: Path = ROOT) -> dict[str, Any]:
    """Build the read-only export view for one catalog and index pair.

    The view reports ``table_version`` for context and carries two records. It
    writes no file. An explicit ``index_path`` selects a pinned historical pair
    through the history reader; the default is the current pair from the table.
    """
    table = vt.load_table(root=root)
    records = (
        current_pair(root) if index_path is None else history_pair(index_path, root)
    )
    return {"table_version": table["table_version"], "records": list(records)}


def _failure(code: str, path: str, expected: Any, found: Any) -> dict[str, Any]:
    return {"code": code, "path": path, "expected": expected, "found": found}


def _record_path(artifact_id: Any, root: Path) -> Path:
    if not isinstance(artifact_id, str) or not artifact_id:
        raise VersionRecordError("A record needs an artifact_id")
    candidate = root / artifact_id
    try:
        repo_relative(candidate, root)
    except ValueError as error:
        raise VersionRecordError(
            f"Artifact is outside the repository: {artifact_id}"
        ) from error
    return candidate


def _input_failures(ref: dict[str, Any], root: Path) -> list[dict[str, Any]]:
    artifact_id = ref.get("artifact_id")
    try:
        path = _record_path(artifact_id, root)
    except VersionRecordError as error:
        return [
            _failure(
                "input_outside_root",
                str(artifact_id),
                "a path below the root",
                str(error),
            )
        ]
    expected = ref.get("sha256")
    if expected == UNKNOWN:
        return []
    if not path.is_file():
        return [
            _failure("input_missing", str(artifact_id), expected, "file is missing")
        ]
    if not isinstance(expected, str) or not SHA256_PATTERN.fullmatch(expected):
        return [
            _failure(
                "input_hash_invalid",
                str(artifact_id),
                "a sha256 or 'unknown'",
                expected,
            )
        ]
    actual = sha256_file(path)
    if actual != expected:
        return [_failure("input_hash_mismatch", str(artifact_id), expected, actual)]
    return []


def verify_record(record: dict[str, Any], root: Path = ROOT) -> list[dict[str, Any]]:
    """Every failure that proves one record does not match the stored bytes."""
    if not isinstance(record, dict):
        return [_failure("record_invalid", "<record>", "a record object", record)]
    missing = [field for field in REQUIRED_FIELDS if field not in record]
    if missing:
        return [_failure("record_field_missing", "<record>", REQUIRED_FIELDS, missing)]
    failures: list[dict[str, Any]] = []
    artifact_id = record.get("artifact_id")
    try:
        path = _record_path(artifact_id, root)
    except VersionRecordError as error:
        return [
            _failure(
                "artifact_outside_root",
                str(artifact_id),
                "a path below the root",
                str(error),
            )
        ]
    expected = record.get("sha256")
    if not path.is_file():
        return [
            _failure("artifact_missing", str(artifact_id), expected, "file is missing")
        ]
    if not isinstance(expected, str) or not SHA256_PATTERN.fullmatch(expected):
        failures.append(
            _failure("artifact_hash_invalid", str(artifact_id), "a sha256", expected)
        )
    else:
        actual = sha256_file(path)
        if actual != expected:
            failures.append(
                _failure("artifact_hash_mismatch", str(artifact_id), expected, actual)
            )
    inputs = record.get("inputs")
    if not isinstance(inputs, list):
        failures.append(
            _failure("inputs_invalid", str(artifact_id), "an input array", inputs)
        )
        return failures
    for ref in inputs:
        if not isinstance(ref, dict):
            failures.append(
                _failure("input_invalid", str(artifact_id), "an input object", ref)
            )
            continue
        failures.extend(_input_failures(ref, root))
    return failures


def _pair_failures(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if len(records) != 2:
        return [
            _failure(
                "pair_incomplete",
                "<view>",
                "one catalog record and one index record",
                len(records),
            )
        ]
    catalog, index = records
    failures: list[dict[str, Any]] = []
    if catalog.get("revision") != index.get("revision"):
        failures.append(
            _failure(
                "revision_mismatch",
                str(index.get("artifact_id")),
                catalog.get("revision"),
                index.get("revision"),
            )
        )
    by_id = {record.get("artifact_id"): record.get("sha256") for record in records}
    inputs = index.get("inputs")
    for ref in inputs if isinstance(inputs, list) else []:
        if not isinstance(ref, dict):
            continue
        pinned = by_id.get(ref.get("artifact_id"))
        if pinned is not None and pinned != ref.get("sha256"):
            failures.append(
                _failure(
                    "input_hash_mismatch",
                    str(ref.get("artifact_id")),
                    pinned,
                    ref.get("sha256"),
                )
            )
    return failures


def _block(
    table_version: Any,
    records_checked: int,
    failures: list[dict[str, Any]],
    exit_code: int,
) -> dict[str, Any]:
    return {
        "table_version": table_version,
        "records_checked": records_checked,
        "failures": failures,
        "exit_code": exit_code,
    }


def _view_records(view: Any) -> list[dict[str, Any]]:
    records = view.get("records") if isinstance(view, dict) else None
    if not isinstance(records, list) or not all(
        isinstance(record, dict) for record in records
    ):
        raise VersionRecordError("An export view needs a records array")
    return records


def check(
    index_path: Path | None = None,
    record: dict[str, Any] | None = None,
    root: Path = ROOT,
) -> dict[str, Any]:
    """Check one pair against the stored bytes. This writes no file.

    Exit 0 means every record and every pinned input matches the bytes on disk,
    1 means an artifact or a record disagrees, and 2 means the version table is
    missing or invalid. A supplied ``record`` is an earlier export view; its
    fields are checked against the stored bytes.
    """
    if record is not None:
        try:
            records = _view_records(record)
        except VersionRecordError as error:
            return _block(
                None,
                0,
                [_failure("view_invalid", "<record>", "an export view", str(error))],
                1,
            )
        view = record
    else:
        try:
            view = export(index_path, root)
            records = _view_records(view)
        except vt.VersionTableError as error:
            return _block(
                None,
                0,
                [
                    _failure(
                        "table_invalid",
                        vt.TABLE_PATH.as_posix(),
                        "a valid version table",
                        str(error),
                    )
                ],
                2,
            )
        except (LibraryIndexError, OSError, ValueError, KeyError) as error:
            return _block(
                None,
                0,
                [
                    _failure(
                        "artifact_unavailable",
                        str(index_path or ""),
                        "a readable catalog and index pair",
                        str(error),
                    )
                ],
                1,
            )
    failures: list[dict[str, Any]] = []
    for entry in records:
        failures.extend(verify_record(entry, root))
    failures.extend(_pair_failures(records))
    return _block(
        view.get("table_version"),
        len(records),
        failures,
        1 if failures else 0,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    export_command = commands.add_parser(
        "export", help="print the common version record view"
    )
    export_command.add_argument("--index", type=Path, default=None, help=INDEX_HELP)
    check_command = commands.add_parser(
        "check", help="check one pair against the stored bytes (exit 0, 1 or 2)"
    )
    source = check_command.add_mutually_exclusive_group()
    source.add_argument("--index", type=Path, default=None, help=INDEX_HELP)
    source.add_argument(
        "--record",
        type=Path,
        default=None,
        help="an exported view to verify against the stored bytes",
    )
    arguments = parser.parse_args(argv)
    try:
        if arguments.command == "export":
            index_path = (
                resolve_cli_path(arguments.index)
                if arguments.index is not None
                else None
            )
            print(json.dumps(export(index_path), indent=2, sort_keys=True))
            return 0
        index_path = (
            resolve_cli_path(arguments.index) if arguments.index is not None else None
        )
        record = (
            vt.read_json(resolve_cli_path(arguments.record))
            if arguments.record is not None
            else None
        )
        block = check(index_path, record)
        print(json.dumps(block, indent=2, sort_keys=True))
        return block["exit_code"]
    except (
        VersionRecordError,
        LibraryIndexError,
        vt.VersionTableError,
        OSError,
        ValueError,
        KeyError,
    ) as error:
        print(json.dumps({"valid": False, "error": str(error)}, indent=2))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
