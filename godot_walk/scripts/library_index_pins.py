"""Loader and retirement helpers for the library-index pin register.

A pin is an operator decision. It records that one artifact stays bound to an
older library index on purpose. The register changes no artifact. This module
reads and checks the register and fails closed on every bad pin.

Phase 8 (#336) retires the register for versioned artifacts: the file is a
frozen historical record and a pin is valid only as a ``frozen[]`` record.
``retirement_failures`` fails a pin that still names a live artifact and
``frozen_records`` is the migration helper that turns a valid pin into the
frozen record with its reason.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path, PurePosixPath
from typing import Any

from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parent))

from deterministic_json import ROOT, repo_relative, sha256_file
from library_index import LibraryIndexError, load_json

PINS_PATH = "godot_walk/room_catalog/library_index_pins.json"
SCHEMA_PATH = "godot_walk/room_catalog/library_index_pins.schema.json"
LIVE_CATALOG_PATH = "godot_walk/room_catalog/catalog.json"
APPROVED_BY = "operator"
PIN_FIELDS = (
    "path", "sha256", "library_index_sha256", "reason", "issue", "approved_by", "date",
)


class PinRegisterError(ValueError):
    """The pin register, or one pin in it, violates the register contract."""


def _safe_relative(path: Any, root: Path) -> Path:
    if not isinstance(path, str) or not path:
        raise PinRegisterError("A pin path must be a non-empty string")
    relative = Path(path)
    if relative.is_absolute() or any(part in ("", ".", "..") for part in relative.parts):
        raise PinRegisterError(f"A pin path must stay inside the repository: {path}")
    current = root.resolve()
    for part in relative.parts:
        current /= part
        if current.is_symlink():
            raise PinRegisterError(f"A pin must not name a symlink: {path}")
    return root / relative


def _check_pin(pin: dict[str, Any], root: Path) -> None:
    missing = [field for field in PIN_FIELDS if field not in pin]
    if missing:
        raise PinRegisterError(f"A pin is missing required fields: {missing}")
    if not str(pin["reason"]).strip():
        raise PinRegisterError(f"A pin needs a reason: {pin['path']}")
    issue = pin["issue"]
    if not isinstance(issue, int) or isinstance(issue, bool) or issue < 1:
        raise PinRegisterError(f"A pin needs a positive issue number: {pin['path']}")
    if pin["approved_by"] != APPROVED_BY:
        raise PinRegisterError(f"Only the operator may approve a pin: {pin['path']}")
    target = _safe_relative(pin["path"], root)
    if not target.is_file():
        raise PinRegisterError(f"Pinned file is missing: {pin['path']}")
    digest = sha256_file(target)
    if digest != pin["sha256"]:
        raise PinRegisterError(
            f"Pinned hash does not match the file: {pin['path']} (pin {pin['sha256']}, file {digest})"
        )


def load_pins(
    path: Path | None = None, root: Path = ROOT, allow_missing: bool = False
) -> list[dict[str, Any]]:
    """Read and check the pin register. Every pin must be complete and current."""
    target = root / PINS_PATH if path is None else path
    if not target.is_file() or target.is_symlink():
        if allow_missing:
            return []
        raise PinRegisterError(f"Pin register is missing: {repo_relative(target, root)}")
    try:
        raw = target.read_text(encoding="utf-8")
    except OSError as error:
        raise PinRegisterError(f"Pin register is unreadable: {target}") from error
    try:
        document = json.loads(raw)
    except json.JSONDecodeError as error:
        raise PinRegisterError(f"Pin register is not valid JSON: {target}") from error
    schema = load_json(root / SCHEMA_PATH)
    problems = [error.message for error in Draft202012Validator(schema).iter_errors(document)]
    if problems:
        raise PinRegisterError(f"Pin register fails {SCHEMA_PATH}: {problems[0]}")
    pins = document["pins"]
    for pin in pins:
        _check_pin(pin, root)
    return pins


def pin_by_path(pins: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Index pins by artifact path; a duplicate path is a register error."""
    indexed: dict[str, dict[str, Any]] = {}
    for pin in pins:
        path = pin["path"]
        if path in indexed:
            raise PinRegisterError(f"Two pins name the same artifact: {path}")
        indexed[path] = pin
    return indexed


def register_sha256(path: Path | None = None, root: Path = ROOT) -> str | None:
    target = root / PINS_PATH if path is None else path
    if not target.is_file() or target.is_symlink():
        return None
    return sha256_file(target)


def _matches_entry(path: str, entry: dict[str, Any]) -> bool:
    for key in ("path", "canonical_path", "alias_path"):
        if entry.get(key) == path:
            return True
    return any(PurePosixPath(path).match(glob) for glob in entry.get("path_globs") or [])


def live_artifact_path(table: dict[str, Any], path: str) -> bool:
    """True when ``path`` is a live (non-history) versioned table entry."""
    if path == LIVE_CATALOG_PATH:
        return True
    for entry in table.get("entries") or []:
        if entry.get("history_only") is True:
            continue
        if _matches_entry(path, entry):
            return True
    return False


def _failure(path: str, code: str, found: Any) -> dict[str, Any]:
    return {
        "code": code,
        "path": path,
        "expected": "a frozen[] record with a reason",
        "found": found,
    }


def retirement_failures(
    table: dict[str, Any],
    root: Path = ROOT,
    pins_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Fail every pin that still names a live versioned artifact (phase 8).

    A pin is a frozen decision, not a version. After retirement the only valid
    place for it is ``frozen[]``. A pin on a live artifact hides a stale file
    from the reader, so the check fails it. A pin whose path is already frozen
    passes: the frozen record carries the reason and the hash.
    """
    frozen = {record.get("path") for record in table.get("frozen") or []}
    try:
        pins = load_pins(pins_path, root, allow_missing=True)
    except PinRegisterError as error:
        target = root / PINS_PATH if pins_path is None else pins_path
        return [_failure(_display(target, root), "pin_register_invalid", str(error))]
    failures: list[dict[str, Any]] = []
    for pin in pins:
        path = pin["path"]
        if path in frozen:
            continue
        if live_artifact_path(table, path):
            failures.append(_failure(path, "pin_on_live_artifact", "a pin"))
        else:
            failures.append(_failure(path, "pin_not_frozen", "a pin"))
    return failures


def frozen_record(pin: dict[str, Any], since_table_version: int) -> dict[str, Any]:
    """The ``frozen[]`` record a retired pin becomes."""
    if isinstance(since_table_version, bool) or since_table_version < 1:
        raise PinRegisterError("A frozen record needs a positive since_table_version")
    return {
        "path": pin["path"],
        "sha256": pin["sha256"],
        "reason": pin["reason"],
        "since_table_version": since_table_version,
        "issue": pin["issue"],
        "approved_by": pin["approved_by"],
    }


def frozen_records(
    table: dict[str, Any],
    since_table_version: int,
    root: Path = ROOT,
    pins_path: Path | None = None,
) -> list[dict[str, Any]]:
    """Every valid pin as a frozen record; a live pin refuses the migration."""
    failures = retirement_failures(table, root, pins_path)
    if failures:
        raise PinRegisterError(
            "Cannot migrate pins: "
            + "; ".join(f"{failure['code']} {failure['path']}" for failure in failures)
        )
    pins = load_pins(pins_path, root, allow_missing=True)
    return [frozen_record(pin, since_table_version) for pin in pins]


def _display(path: Path, root: Path) -> str:
    try:
        return repo_relative(path, root)
    except ValueError:
        return path.as_posix()


__all__ = [
    "LIVE_CATALOG_PATH",
    "PINS_PATH",
    "SCHEMA_PATH",
    "LibraryIndexError",
    "PinRegisterError",
    "frozen_record",
    "frozen_records",
    "live_artifact_path",
    "load_pins",
    "pin_by_path",
    "register_sha256",
    "retirement_failures",
]
