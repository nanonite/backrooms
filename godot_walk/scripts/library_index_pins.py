"""Loader for the library-index pin register (#291 plan section 9.3).

A pin is an operator decision. It records that one artifact stays bound to an
older library index on purpose. The register changes no artifact. This module
only reads and checks the register, and it fails closed on every bad pin.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parent))

from deterministic_json import ROOT, repo_relative, sha256_file
from library_index import LibraryIndexError, load_json

PINS_PATH = "godot_walk/room_catalog/library_index_pins.json"
SCHEMA_PATH = "godot_walk/room_catalog/library_index_pins.schema.json"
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


__all__ = [
    "PINS_PATH",
    "SCHEMA_PATH",
    "LibraryIndexError",
    "PinRegisterError",
    "load_pins",
    "pin_by_path",
    "register_sha256",
]
